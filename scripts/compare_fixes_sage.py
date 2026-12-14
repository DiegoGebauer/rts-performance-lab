"""Mide las correcciones de docs/tasks/benchmark_fixes_1.md contra SAGE, frente a su baseline.

Las 30 partidas ya se usaron para diagnosticar: esto es regresión, no una evaluación independiente.
La atribución por entidad de las cotas v3 se vuelve a implementar aquí a propósito, para contrastar la del motor.
"""

import argparse
from bisect import bisect_right
from collections import Counter, defaultdict
import json
from pathlib import Path
from statistics import median
import sys
from typing import Any
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

from rtslab.analysis import game_state as v1, game_state_v2 as v2, game_state_v3 as v3, military  # noqa: E402
from rtslab.events.parse import parse_replay  # noqa: E402
from rtslab.ingest import initial_objects, queue_commands, sync_samples, unit_commands  # noqa: E402
from rtslab.knowledge import catalog as knowledge, refdata  # noqa: E402
import validate_game_state_sage as p1  # noqa: E402
import validate_tactical_sage as tactical_validator  # noqa: E402

TREBUCHETS = {42, 331}
NON_VILLAGER_BUILDS = {199, 598, 1665}
MOBILE_BUILDINGS = {1808}
GROUPS = ("units", "villagers")


def _matches(sage, selection):
    rows = json.loads(Path(selection).read_text(encoding="utf-8"))
    rows = rows if isinstance(rows, list) else rows["matches"]
    new = [(r["prefix"], sage / "benchmark1", "new") for r in rows]
    return new + [(p, sage, "previous") for p in ("01328", "00804", "01509", "01864", "01892", "02117",
                                                  "02280", "02298", "02314", "02684")]


def _entity_rows(export) -> dict[int, dict[str, Any]]:
    """Primera fila por ID y su instante de creación."""
    import pyarrow.parquet as pq

    columns = [p1.WINDOW, "id", "ownerId", "masterId", "refMasterId", "type", p1.CREATION]
    with ZipFile(export) as archive:
        with p1._member(archive, "world") as stream:
            world = {r[p1.WINDOW]: r["time"] for r in pq.read_table(stream, columns=[p1.WINDOW, "time"]).to_pylist()}
        first = {}
        with p1._member(archive, "entities") as stream:
            for batch in pq.ParquetFile(stream).iter_batches(columns=columns):
                for row in batch.to_pylist():
                    at = world.get(row[p1.WINDOW])
                    if row["id"] is not None and at is not None and (row["id"] not in first or at < first[row["id"]][0]):
                        first[row["id"]] = at, row
    return {ident: row for ident, (_, row) in first.items()}


def _is_trebuchet(row: dict[str, Any]) -> bool:
    return row["type"] == 80 and bool({row["masterId"], row["refMasterId"]} & TREBUCHETS)


def _claims(replay, catalog, initial, commands):
    """Segunda implementación de las reglas 1-4: (jugador, id, es_aldeano, instante) y carros por jugador."""
    events, _, _ = v2._event_rows(replay, commands)
    rows = {o["instance_id"]: o for o in initial["objects"] if v1._instance(o["instance_id"])}
    maximum = max(rows)
    buildings = v1._building_orders(events, catalog)
    producers, _ = v1._catalog_rules(catalog)
    links, conflicts = v1._positional_links(events, buildings, maximum)
    v2._producer_links(events, buildings, maximum, links, conflicts, producers)
    excluded, fishing = set(links), set()
    seen, selected, builders = {}, {}, set()
    for event in sorted(events, key=lambda e: (e["t_ms"], e["seq"])):
        for ident in [*event["ids"], event.get("target")]:
            if v1._instance(ident) and ident > maximum:
                seen.setdefault(ident, event["t_ms"])
        if event["action"] in v1.EXCLUDED_SELECTION or "cancel" in event:
            excluded.update(event["ids"])
        if event["player"] is None or event["action"] not in v1.UNIT_SELECTION:
            continue
        for ident in event["ids"]:
            selected.setdefault(ident, (event["player"], event["t_ms"]))
            building = event["p"].get("building_id")
            if event["action"] == "BUILD" and building == 199:
                fishing.add(ident)
            if event["action"] == "WALL" or event["action"] == "BUILD" and building not in NON_VILLAGER_BUILDS:
                builders.add(ident)
    exists, running = {}, float("inf")
    for ident in sorted(seen, reverse=True):
        running = min(running, seen[ident])
        exists[ident] = running
    ordered = sorted(exists)

    def exists_by(ident):
        index = bisect_right(ordered, ident - 1)
        return exists[ordered[index]] if index < len(ordered) else float("inf")

    claims = []
    for ident, (player, at) in selected.items():
        if ident <= maximum or ident in excluded:
            continue
        claims.append((player, ident, False, min(at, exists_by(ident))))
        if ident in builders and ident not in fishing:  # Existía ya en su primera selección.
            claims.append((player, ident, True, min(at, exists_by(ident))))
    linked: Any = links
    linked_seqs = {link["build_seq"] for link in linked.values()}
    carts = defaultdict(list)
    for seq, site in buildings.items():
        if site["building_id"] in MOBILE_BUILDINGS and seq not in linked_seqs:
            carts[site["player"]].append(site["ordered"]["t_ms"])
    return claims, carts


def _value(point, group):
    return point["production"].get("lower_bound_" + group, {}).get("value")


def _truth(point, group):
    return point["truth"]["villager"] if group == "villagers" else sum(point["truth"].values())


def _engine_checks(rec, export, catalog) -> tuple[Any, Any, dict[str, Any] | None]:
    replay = parse_replay(rec)
    initial = initial_objects.read(rec)
    if initial["status"] != "ok":
        return replay, initial, None
    commands, sync = queue_commands.read(rec), sync_samples.read(rec)
    states = {"v2": v2.build(replay, catalog, initial, sync, commands=commands),
              "v3": v3.build(replay, catalog, initial, sync, commands=commands)}
    maximum = states["v2"]["initial_max_id"]["value"]
    reference = p1.read_reference(export, maximum)
    entities = _entity_rows(export)
    original = {p: {g: list(t) for g, t in groups.items()} for p, groups in reference.unit_times.items()}
    corrected = {p: {g: list(t) for g, t in groups.items()} for p, groups in original.items()}
    for ident, row in entities.items():
        created = row[p1.CREATION]
        if _is_trebuchet(row) and ident > maximum and created and created > 0 and row["ownerId"] in corrected:
            corrected[row["ownerId"]]["military"].append(created)
    for groups in corrected.values():
        groups["military"].sort()
    points = {}
    for oracle, times in (("original", original), ("corrected", corrected)):
        reference.unit_times = times
        for name, state in states.items():
            points[oracle, name], _ = p1._at_checkpoints(state, reference)

    claims, carts = _claims(replay, catalog, initial, commands)
    counts = Counter()
    for player, ident, villager, at in claims:
        row = entities.get(ident)
        right = bool(row and (row["type"] == 70 or _is_trebuchet(row)) and row["ownerId"] == player
                     and row[p1.CREATION] and 0 < row[p1.CREATION] <= at
                     and (not villager or {row["masterId"], row["refMasterId"]} & refdata.villager_ids()))
        counts["claims"] += 1
        counts["claims_right"] += right
        cart = bool(row and {row["masterId"], row["refMasterId"]} & MOBILE_BUILDINGS)
        counts["claims_wrong_not_cart"] += not right and not cart
    disagreements = 0
    for point in points["original", "v3"]:
        player, at = point["player"], point["t_ms"]
        units = sum(p == player and not villager and t <= at for p, _, villager, t in claims)
        villagers = sum(p == player and villager and t <= at for p, _, villager, t in claims)
        units = max(villagers, units - sum(t <= at for t in carts.get(player, ())))
        disagreements += (_value(point, "units"), _value(point, "villagers")) != (units, villagers)

    bounds = {}
    for oracle in ("original", "corrected"):
        for name in ("v2", "v3"):
            for group in GROUPS:
                pairs = [(_value(pt, group), _truth(pt, group)) for pt in points[oracle, name]
                         if _value(pt, group) is not None]
                bounds[f"{oracle}.{name}.{group}"] = dict(
                    n=len(pairs), violations=sum(v > t for v, t in pairs),
                    ratios=[v / t for v, t in pairs if t > 0])
    errors, upper = {}, Counter()
    for oracle in ("original", "corrected"):
        for group in ("villager", "military"):
            rows = []
            for before, after in zip(points[oracle, "v2"], points[oracle, "v3"]):
                pair = [pt["production"]["groups"][group]["estimated"]["value"] for pt in (before, after)]
                if None not in pair:
                    truth = before["truth"][group]
                    rows.append((abs(pair[0] - truth), abs(pair[1] - truth)))
                ceiling = after["production"]["groups"][group]["ordered_max"]["value"]
                if ceiling is not None:
                    upper[oracle + "_n"] += 1
                    upper[oracle + "_violations"] += ceiling < after["truth"][group]
            errors[f"{oracle}.{group}"] = rows
    return replay, initial, dict(bounds=bounds, errors=errors, upper=upper, claims=counts,
                                 disagreements=disagreements, checkpoints=len(points["original", "v3"]))


def _entity_checks(replay, initial, rec, truth):
    commands = unit_commands.read(rec)
    objects = initial["objects"] if initial["status"] == "ok" else []
    result = {}
    for rules in (1, 2):
        counts = Counter()
        inferred = military.infer(replay["events"], commands, objects, None, players=replay["players"], rules=rules)
        for ident, entity in inferred["entities"].items():
            if entity["initial"] or entity["first_selection"] is None:
                continue
            label = entity["class"]["value"]
            kind = tactical_validator._kind(truth["entities"].get(ident))
            counts["total"] += 1
            counts["truth_" + str(kind)] += 1
            counts["unknown"] += label == "unknown"
            if label != "unknown" and kind is not None:
                counts[label + "_n"] += 1
                if label == "fishing_ship":
                    row = truth["entities"][ident]
                    counts[label + "_right"] += "Fishing Ship" in {refdata.obj(row["masterId"]),
                                                                  refdata.obj(row["refMasterId"])}
                else:
                    counts[label + "_right"] += kind == label
        result[rules] = counts
    decode, _ = tactical_validator._decode(commands, truth["commands"])
    special = decode.get("SPECIAL", {})
    return result, dict(mismatches=commands["layout_mismatch"].get("SPECIAL", 0),
                        ids_n=special.get("ids_n", 0), ids_correct=special.get("ids_correct", 0))


def _bucket() -> dict[str, Any]:
    return dict(bounds=defaultdict(lambda: dict(n=0, violations=0, ratios=[])), errors=defaultdict(list),
                upper=Counter(), claims=Counter(), disagreements=0, checkpoints=0,
                entities={1: Counter(), 2: Counter()}, special=Counter(), matches=0, initial_ok=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sage", type=Path)
    parser.add_argument("catalog", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    root = args.sage.resolve()
    output = p1.output_path(args.output)
    catalog = knowledge.load_folder(args.catalog)
    total: Any = defaultdict(_bucket)
    for prefix, folder, group in _matches(root, root / "benchmark1" / "selection.json"):
        rec = next(p for p in (folder / "aoe2rec").glob("*.aoe2record") if prefix in p.stem.split("_"))
        export = folder / "export60" / prefix / "export60_parquet.zip"
        replay, initial, engines = _engine_checks(rec, export, catalog)
        entities, special = _entity_checks(replay, initial, rec, tactical_validator.read_reference(export))
        bucket = total[group]
        bucket["matches"] += 1
        bucket["initial_ok"] += initial["status"] == "ok"
        for rules in (1, 2):
            bucket["entities"][rules] += entities[rules]
        bucket["special"].update(special)
        if engines is None:
            continue
        for key, value in engines["bounds"].items():
            target = bucket["bounds"][key]
            target["n"] += value["n"]
            target["violations"] += value["violations"]
            target["ratios"] += value["ratios"]
        for key, rows in engines["errors"].items():
            bucket["errors"][key] += rows
        for key in ("upper", "claims"):
            bucket[key] += engines[key]
        bucket["disagreements"] += engines["disagreements"]
        bucket["checkpoints"] += engines["checkpoints"]

    report: dict[str, dict[str, Any]] = {}
    for group, raw in total.items():
        bounds = {key: dict(n=v["n"], violations=v["violations"],
                            median_bound_over_truth=median(v["ratios"]) if v["ratios"] else None)
                  for key, v in sorted(raw["bounds"].items())}
        errors = {key: dict(n=len(rows), v2_mae=sum(a for a, _ in rows) / len(rows),
                            v3_mae=sum(b for _, b in rows) / len(rows))
                  for key, rows in sorted(raw["errors"].items()) if rows}
        report[group] = dict(raw, bounds=bounds, errors=errors)
    p1.write_new(output, json.dumps(report, ensure_ascii=False, sort_keys=True, allow_nan=False, indent=2) + "\n")
    print(f"Comparación escrita: {sum(d["matches"] for d in report.values())} partidas.")


if __name__ == "__main__":
    main()
