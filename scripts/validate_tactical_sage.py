"""Valida Tactical experimental/1 con las particiones de referencia de SAGE."""

import argparse
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from contextlib import contextmanager
from dataclasses import replace
from itertools import combinations, product
import json
from math import dist, isfinite
from pathlib import Path
from random import Random
import re
from shutil import copyfileobj
from statistics import median
import sys
from tempfile import TemporaryFile
from time import perf_counter
from typing import TypedDict
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rtslab.analysis import military, spatial, tactical, threat
from rtslab.events.parse import parse_replay
from rtslab.ingest import initial_objects, start_positions, unit_commands
from rtslab.knowledge import refdata

if __package__:
    from .spatial_report import output_path, select_catalog, write_new
else:
    from spatial_report import output_path, select_catalog, write_new

BUILD = 175278
DEVELOPMENT = "01328"
EVALUATION = ("00804", "01509", "01864", "01892", "02117", "02280", "02298", "02314", "02684")
FINE = {DEVELOPMENT, "01864", "02280"}
SEED = 175278
MODEL, WINDOW = "sage:modelType", "sage:windowId"
COMMAND_COLUMNS = [MODEL, "worldTime", "issuer", "unitIds", "targetIds", "location1X", "location1Y", "waypoints"]
EVENT_COLUMNS = [MODEL, "worldTime", "worldX", "worldY", "objectEntity", "subjectEntity",
                 "objectPlayerId", "subjectPlayerId"]
ENTITY_COLUMNS = [WINDOW, "id", "type", "masterId", "refMasterId", "ownerId", "worldX", "worldY",
                  "hp", "sage:creationTime", "sage:deletionTime"]
COMMAND_NAMES = dict(MOVE="move", ORDER="interact", SPECIAL="unitorder", FORMATION="formformation",
                     STANCE="unitaistate", UNGARRISON="unload", PATROL="patrol", DE_ATTACK_MOVE="attackmove",
                     STOP="stop", FOLLOW="follow", GUARD="guard", ATTACK_GROUND="attackground", BUILD="build",
                     WALL="buildwall", REPAIR="repair", GATHER_POINT="setgatherpoint", DE_AUTOSCOUT="autoscout",
                     BACK_TO_WORK="gobacktowork", DELETE="delete")
ALIASES = {**{name: action for action, name in COMMAND_NAMES.items()}, "cancelbuild": "DELETE",
           "deleteobject": "DELETE", "deleteunit": "DELETE", "ungarrison": "UNGARRISON",
           "toggleautoscout": "DE_AUTOSCOUT", "deautoscout": "DE_AUTOSCOUT"}
COORD_ACTIONS = {"MOVE", "ORDER", "SPECIAL", "UNGARRISON", "PATROL", "DE_ATTACK_MOVE", "ATTACK_GROUND",
                 "BUILD", "WALL", "GATHER_POINT"}
TARGET_ACTIONS = {"ORDER", "SPECIAL", "UNGARRISON", "FOLLOW", "GUARD", "REPAIR", "GATHER_POINT"}
GROUPED = {"DELETE", "BACK_TO_WORK"}
PRESSURE = {"T6": ("contact_candidate", None), "T7": ("economic_pressure_candidate", "villager"),
            "T8": ("building_pressure_candidate", "building")}
REVIEW_PROTOCOL = dict(top=5, hit_before_ms=10_000, hit_after_ms=30_000, hit_tiles=20,
                       onset_before_ms=45_000, onset_after_ms=15_000, onset_tiles=25, significant_events=3,
                       rv1_precision=.80, rv2_recall=.50, rv2_precision_gain=.10, min_aggregate_n=20)
VARIANT_ID = "hostile_target/1"
VARIANT_PROTOCOL = dict(precision=.75, recall=.70, f1_gain=.05)


class Manifest(TypedDict):
    build: int
    development: tuple[str, ...]
    evaluation: tuple[str, ...]
    fine: tuple[str, ...]
    independent: bool


def _manifest_ids(values) -> tuple[str, ...]:
    if not isinstance(values, list) or any(not isinstance(x, str) or not re.fullmatch(r"[0-9]+", x) for x in values):
        raise ValueError("Las particiones deben contener identificadores numéricos como cadenas.")
    if len(set(values)) != len(values):
        raise ValueError("La partición contiene identificadores repetidos.")
    return tuple(values)


def _read_manifest(path: Path | None) -> Manifest:
    if path is None:
        return {"build": BUILD, "development": (DEVELOPMENT,), "evaluation": EVALUATION,
                "fine": tuple(sorted(FINE)), "independent": False}
    data = json.loads(path.read_text(encoding="utf-8"))
    if (not isinstance(data, dict) or data.keys() != {"build", "development", "evaluation", "fine", "independent"}
            or type(data["build"]) is not int or data["build"] <= 0 or type(data["independent"]) is not bool):
        raise ValueError("El manifiesto requiere build, development, evaluation, fine e independent.")
    dev = data["development"]
    development = _manifest_ids([dev] if isinstance(dev, str) else dev)
    evaluation, fine = _manifest_ids(data["evaluation"]), _manifest_ids(data["fine"])
    if not evaluation or set(development) & set(evaluation) or set(fine) - set(development + evaluation):
        raise ValueError("Las particiones deben ser disjuntas y fine debe referirse a partidas declaradas.")
    return {"build": data["build"], "development": development, "evaluation": evaluation,
            "fine": fine, "independent": data["independent"]}


class Rates(TypedDict):
    predicted: int
    matched: int
    covered: int
    significant: int
    precision: float | None
    recall: float | None
    f1: float | None


@contextmanager
def _member(archive, table):
    # Parquet necesita acceso aleatorio. La copia temporal permite procesar entidades por lotes.
    with archive.open(table + ".parquet") as source, TemporaryFile() as stream:
        copyfileobj(source, stream)
        stream.seek(0)
        yield stream


def _rows(archive, table, columns):
    import pyarrow.parquet as pq

    with _member(archive, table) as stream:
        for batch in pq.ParquetFile(stream).iter_batches(columns=columns):
            yield from batch.to_pylist()


def _players(archive):
    players = {}
    for row in _rows(archive, "players", [WINDOW, "id", "civilization"]):
        p = row["id"]
        if p in (1, 2) and (p not in players or row[WINDOW] < players[p][WINDOW]):
            players[p] = row
    return {p: players[p]["civilization"] for p in sorted(players)}


def read_reference(path):
    with ZipFile(path) as archive:
        players = _players(archive)
        times = {r[WINDOW]: r["time"] for r in _rows(archive, "world", [WINDOW, "time"])}
        commands = list(_rows(archive, "commands", COMMAND_COLUMNS))
        events = [r for r in _rows(archive, "events", EVENT_COLUMNS)
                  if r[MODEL] == "damage" and {r["subjectPlayerId"], r["objectPlayerId"]} == {1, 2}]
        entities = {}
        for row in _rows(archive, "entities", ENTITY_COLUMNS):
            key = times.get(row[WINDOW])
            ident = row["id"]
            if ident is not None and key is not None and (ident not in entities or key < entities[ident]["time"]):
                entities[ident] = dict(row, time=key)
    return dict(civs=players, commands=commands, events=events, entities=entities)


def _kind(row):
    if row is None:
        return None
    if row["type"] == 80:
        return "building"
    ids = {row["masterId"], row["refMasterId"]} - {None}
    if ids & refdata.villager_ids():
        return "villager"
    if any(initial_objects.CATEGORIES.get(i) in {"herdable", "huntable", "predator"} for i in ids):
        return "animal"
    if row["ownerId"] == 0:
        return "gaia_other"
    if row["ownerId"] in (1, 2) and row["type"] == 70 and ids:
        return "other_unit" if any(military._non_military(i) for i in ids) else "military"
    return None


def _ids(values):
    return [int(i) for i in (values or ()) if i is not None and isfinite(i) and i > 0]


def _waypoints(values):
    """La referencia guarda ternas (x, y, z), con z sin valor."""
    values = values or ()
    return [point for x, y in zip(values[::3], values[1::3]) if (point := spatial.position((x, y))) is not None]


def _equal_coords(one, two):
    return len(one) == len(two) and all(dist(a, b) <= 0.001 for a, b in zip(one, two))


def _coordinates(action, row, ref):
    location = spatial.position((ref["location1X"], ref["location1Y"]))
    path = _waypoints(ref["waypoints"])
    point = spatial.position((row.get("x"), row.get("y")))
    if action in unit_commands.ROUTES:
        actual = [p for wp in row.get("waypoints", ()) if (p := spatial.position(wp)) is not None]
        if path:
            return _equal_coords(actual, path)
        return _equal_coords([point] if point else [], [location] if location else [])
    if action == "WALL" and path:
        end = spatial.position((row.get("x_end"), row.get("y_end")))
        actual = [p for p in (point, end) if p is not None]
        expected = path if len(path) > 1 or location is None or path[0] == location else [location, *path]
        return _equal_coords(actual, expected)
    return _equal_coords([point] if point else [], [location] if location else [])


def _record(counts, key, correct):
    counts[key + "_n"] += 1
    counts[key + "_correct"] += int(correct)


def _grouped(action, rows):
    """La referencia reúne en un comando lo que la grabación envía objeto a objeto."""
    if action not in GROUPED or len(rows) < 2 or any(r.get("layout_mismatch") for r in rows):
        return rows
    return [dict(rows[0], ids=[i for r in rows for i in r["ids"]])]


def _decode(commands, truth):
    """Empareja por tipo, jugador e instante, para que un sobrante no desplace el resto."""
    actual, expected = defaultdict(list), defaultdict(list)
    for _, row in sorted(commands["by_seq"].items()):
        if row["action"] in COMMAND_NAMES:
            actual[row["action"], row["player"], row["t_ms"]].append(row)
    for row in truth:
        model = "".join(c for c in row[MODEL].lower() if c.isalnum()) if row[MODEL] else ""
        if model in ALIASES:
            expected[ALIASES[model], row["issuer"], row["worldTime"]].append(row)
    counts: dict[str, Counter] = defaultdict(Counter)
    paired = []
    for key in sorted(actual.keys() | expected.keys(), key=lambda k: (k[0], k[1] or 0, k[2])):
        action = key[0]
        rows, refs = _grouped(action, actual.get(key, [])), expected.get(key, [])
        if action in GROUPED and len(refs) > 1:
            refs = [dict(refs[0], unitIds=[i for r in refs for i in _ids(r["unitIds"])])]
        stats = counts[action]
        stats.update(actual=len(rows), expected=len(refs), unpaired=abs(len(rows) - len(refs)))
        for i in range(max(len(rows), len(refs))):
            row = rows[i] if i < len(rows) else {}
            ref = refs[i] if i < len(refs) else {}
            valid = bool(row and ref and not row.get("layout_mismatch"))
            ids_ok = valid and row["ids_source"] != "unknown" and (
                sorted(row["ids"]) == sorted(_ids(ref["unitIds"])) if action in GROUPED
                else row["ids"] == _ids(ref["unitIds"]))
            _record(stats, "ids", ids_ok)
            _record(stats, "selection_reuse" if row.get("n") == -1 else "ids_without_reuse", ids_ok)
            if action in COORD_ACTIONS:
                _record(stats, "coordinates", valid and _coordinates(action, row, ref))
            if action in TARGET_ACTIONS:
                _record(stats, "targets", valid and _ids([row.get("target_id")]) == _ids(ref["targetIds"]))
            if valid:
                _record(stats, "timestamp", row["t_ms"] == ref["worldTime"])
                paired.append((row, ref))
    return dict(counts), paired


def _entity_checks(state, truth, commands, paired, catalog):
    counts = Counter()
    entities = state.get("entities", {})
    selected = {i for ref in truth["commands"] if ref["issuer"] in (1, 2) for i in _ids(ref["unitIds"])}
    selected.update(i for i, e in entities.items() if e["first_selection"] is not None)
    for ident in selected:
        entity = entities.get(ident)
        ref = truth["entities"].get(ident)
        actual = _kind(ref)
        predicted = entity["class"]["value"] if entity else "unknown"
        if actual == "military":
            _record(counts, "military_recall", predicted == actual)
        if entity is None:
            continue
        owner = entity["owner"]
        counts["eligible_owners"] += 1
        if owner["value"] is not None and owner["evidence"] == "reconstructed":
            counts["assigned_owners"] += 1
            if ref is not None and ref["ownerId"] is not None:
                _record(counts, "owner", ref["ownerId"] == owner["value"])
        if predicted in {"military", "villager", "building"}:
            counts["assigned_" + predicted] += 1
            if actual is not None:
                _record(counts, predicted, actual == predicted)
        if predicted == "military" and not entity["initial"]:
            counts["family_eligible"] += 1
            line = entity["family"]["value"]
            if line is not None:
                counts["family_assigned"] += 1
                if ref is not None:
                    civ = truth["civs"].get(ref["ownerId"])
                    identifiers = {ref["masterId"], ref["refMasterId"]} - {None}
                    lines = ({catalog.line_root(civ, i) for i in identifiers} - {None}
                             if catalog is not None else identifiers)
                    if lines:
                        _record(counts, "family", line in lines and actual == "military")
    by_seq = {row["seq"]: ref for row, ref in paired if row["action"] == "ORDER"}
    for seq, row in commands["by_seq"].items():
        if row["action"] != "ORDER" or row["player"] not in (1, 2):
            continue
        counts["target_eligible"] += 1
        p = row["player"]
        rival = 3 - p
        predicted = tactical.target_class(row.get("target_id"), p, rival, entities)
        if predicted == "unknown":
            continue
        counts["target_assigned"] += 1
        reference = by_seq.get(seq)
        if reference is None:
            continue
        ids = _ids(reference["targetIds"])
        ref = truth["entities"].get(ids[0]) if len(ids) == 1 else None
        if not ids:
            _record(counts, "target", False)
        elif ref is not None and ref["ownerId"] is not None:
            actual = ref["ownerId"]
            kind = _kind(ref)
            expected = ("own" if actual == p else "gaia" if actual == 0 else
                        "enemy_" + (kind if kind in {"villager", "military", "building"} else "unknown")
                        if actual == rival else "unknown")
            _record(counts, "target", predicted == expected)
    return counts


def _damage(truth):
    rows = []
    for row in truth["events"]:
        point = spatial.position((row["worldX"], row["worldY"]))
        if point is not None and row["worldTime"] is not None:
            rows.append(dict(start_ms=row["worldTime"], end_ms=row["worldTime"], point=point,
                             player=row["subjectPlayerId"], victim=_kind(truth["entities"].get(row["objectEntity"]))))
    return sorted(rows, key=lambda r: r["start_ms"])


def _matching(predicted, reference, *, same_attacker=False, threshold=20, significant=3):
    covered = set()
    spatial_errors, time_errors = [], []
    for order in predicted:
        hits = []
        for j, ref in enumerate(reference):
            if ref["start_ms"] > order["end_ms"] + 60_000:
                break
            if ref["end_ms"] < order["start_ms"] - 10_000 or (same_attacker and order["player"] != ref["player"]):
                continue
            distance = dist(order["point"], ref["point"])
            if distance <= threshold:
                error = (order["start_ms"] - ref["start_ms"]) / 1000
                hits.append((distance, abs(error), error, j))
                if len(ref["rows"]) >= significant:
                    covered.add(j)
        if hits:
            distance, _, error, _ = min(hits)
            spatial_errors.append(distance)
            time_errors.append(error)
    return dict(predicted=len(predicted), matched=len(spatial_errors), covered=len(covered),
                significant=sum(len(r["rows"]) >= significant for r in reference),
                spatial_errors=spatial_errors, time_errors=time_errors)


def _moment_hits(moments, damage):
    times = [r["start_ms"] for r in damage]
    found = set()
    matched = 0
    for moment in moments:
        left = bisect_left(times, moment["start_ms"] - 10_000)
        right = bisect_right(times, moment["end_ms"] + 60_000)
        hits = {j for j in range(left, right) if dist(moment["point"], damage[j]["point"]) <= 25}
        if hits:
            matched += 1
            found.update(hits)
    return dict(predicted=len(moments), matched=matched, covered=len(found), significant=len(damage))


def _review_checks(state, volume, damage, episodes) -> tactical.Row:
    protocol = REVIEW_PROTOCOL
    times = [row["start_ms"] for row in damage]
    points = state["review_moments"]
    top = [r for r in points if r["rank"] <= protocol["top"]]

    def count_hits(anchors, time_key):
        matched = 0
        for anchor in anchors:
            t = anchor[time_key]
            left = bisect_left(times, t - protocol["hit_before_ms"])
            right = bisect_right(times, t + protocol["hit_after_ms"])
            matched += any(dist(anchor["point"], damage[i]["point"]) <= protocol["hit_tiles"]
                           for i in range(left, right))
        return dict(predicted=len(anchors), matched=matched)

    significant = [ep for ep in episodes if len(ep["rows"]) >= protocol["significant_events"]]
    point_times = [r["t_ms"] for r in points]
    covered = 0
    for episode in significant:
        t = episode["start_ms"]
        left = bisect_left(point_times, t - protocol["onset_before_ms"])
        right = bisect_right(point_times, t + protocol["onset_after_ms"])
        covered += any(dist(episode["rows"][0]["point"], points[i]["point"]) <= protocol["onset_tiles"]
                       for i in range(left, right))
    return dict(
        review=count_hits(top, "t_ms"), review_all=count_hits(points, "t_ms"),
        moments=count_hits(state["moments"][:protocol["top"]], "start_ms"),
        volume=count_hits(volume[:protocol["top"]], "start_ms"),
        episode_start=count_hits([e for e in state["events"] if e["type"] == "contact_candidate"], "start_ms"),
        tiers={tier: count_hits([p for p in points if p["evidence_tier"] == tier], "t_ms")
               for tier in ("identified_target", "proximity_only")},
        covered=covered, significant=len(significant), points=len(points), absorbed=sum(p["absorbed"] for p in points),
        durations_ms=[m["end_ms"] - m["start_ms"] for m in state["moments"]],
    )


def _fine_checks(path, prefix, orders, *, evaluation=EVALUATION):
    if path is None or not orders:
        return dict(cohesion=[], random_cohesion=[], destinations=0, destinations_met=0)
    rng = Random(SEED)
    fine = {"cohesion": [], "random_cohesion": [], "destinations": 0, "destinations_met": 0}
    relevant = {i for o in orders for i in o["ids"]}
    with ZipFile(path) as archive:
        times = {r[WINDOW]: r["time"] for r in _rows(archive, "world", [WINDOW, "time"])}
        timeline = sorted((time, w) for w, time in times.items() if time is not None)
        clock = [time for time, _ in timeline]
        if not clock:
            return fine
        samples = {}
        for order in orders:
            j = bisect_left(clock, order["t_ms"])
            if (prefix in evaluation and len(order["ids"]) >= 2 and j < len(clock)
                    and clock[j] - order["t_ms"] <= 1100):
                samples[(timeline[j][1], order["player"], tuple(order["ids"]))] = clock[j]
        windows = {key[0] for key in samples}
        pools: dict[tuple, dict] = defaultdict(dict)
        snapshots: dict[tuple[int, int], dict] = defaultdict(dict)
        tracks: dict[tuple[int, int], dict] = defaultdict(dict)
        for row in _rows(archive, "entities", ENTITY_COLUMNS):
            w, ident, p = row[WINDOW], row["id"], row["ownerId"]
            time = times.get(w)
            if time is None or p not in (1, 2) or (ident not in relevant and w not in windows):
                continue
            deletion, creation, hp = row["sage:deletionTime"], row["sage:creationTime"], row["hp"]
            if hp is None or hp <= 0 or (deletion is not None and 0 < deletion <= time):
                continue
            if creation is not None and creation > time:
                continue
            point = spatial.position((row["worldX"], row["worldY"]))
            if point is None:
                continue
            if ident in relevant:
                tracks[ident, p][time] = point
                if w in windows:
                    snapshots[w, p][ident] = point
            if w in windows and _kind(row) == "military":
                pools[w, p][ident] = point
    def spread(points):
        return median(dist(a, b) for a, b in combinations(points, 2))

    for window, player, ids in sorted(samples, key=lambda key: (samples[key], key)):
        current = snapshots[window, player]
        pool = pools[window, player]
        if len(pool) >= len(ids) and all(i in current for i in ids):
            fine["cohesion"].append(spread([current[i] for i in ids]))
            sample = rng.sample(sorted(pool), len(ids))
            fine["random_cohesion"].append(spread([pool[i] for i in sample]))

    timestamps = {key: sorted(track) for key, track in tracks.items()}
    for order in orders:
        if order["action"] != "MOVE" or "military" not in order["classes"] or order["point"] is None:
            continue
        start, end = order["t_ms"], order["t_ms"] + 60_000
        if start < clock[0] or end > clock[-1]:
            continue
        arrived = 0
        for i in order["ids"]:
            key = i, order["player"]
            available = timestamps.get(key, [])
            left, right = bisect_left(available, start), bisect_right(available, end)
            if any(dist(order["point"], tracks[key][t]) <= 3 for t in available[left:right]):
                arrived += 1
        fine["destinations"] += 1
        fine["destinations_met"] += int(2 * arrived >= len(order["ids"]))
    return fine


def _evaluate(replay, commands, initial, truth, catalog=None, *, prefix=DEVELOPMENT, fine=None, table=None,
              evaluation=EVALUATION):
    options = tactical.Options()
    start = perf_counter()
    state = tactical.build(replay, commands, initial, catalog, reference_duel=set(truth["civs"]) == {1, 2},
                           threat_table=table)
    elapsed = perf_counter() - start
    decode, pairs = _decode(commands, truth["commands"])
    entities = _entity_checks(state, truth, commands, pairs, catalog)
    orders = state["orders"]
    damage = _damage(truth)
    reference = {key: tactical.cluster([r for r in damage if kind is None or r["victim"] == kind], 30_000, 20)
                 for key, (_, kind) in PRESSURE.items()}
    baseline = tactical.episode_clusters(orders, options, advance=True)
    metrics = {}
    for key, (kind, _) in PRESSURE.items():
        predictions = [e for e in state["events"] if e["type"] == kind]
        comparisons = dict(primary=predictions, advance=baseline)
        for delta in (-300_000, 300_000):
            comparisons[f"null_{delta // 1000:+d}s"] = [dict(e, start_ms=e["start_ms"] + delta,
                                                            end_ms=e["end_ms"] + delta) for e in predictions]
        metrics[key] = {name: dict(any_attacker=_matching(rows, reference[key]),
                                  same_attacker=_matching(rows, reference[key], same_attacker=True))
                        for name, rows in comparisons.items()}
    by_volume = tactical.cluster(
        [dict(o, start_ms=o["t_ms"], end_ms=o["t_ms"]) for o in orders], 30_000, 25, by_player=False)
    volume = sorted(by_volume, key=lambda g: (-len(g["rows"]), g["start_ms"]))[:5]
    variant = state["variants"].get(VARIANT_ID, {}).get("events", [])
    sensitivities = {}
    for radius, seconds, distance in product((5, 10, 15), (15, 30, 60), (15, 20, 30)):
        scenario = replace(options, radius=radius, gap_ms=seconds * 1000, distance=distance)
        sensitivities[f"r{radius}_gap{seconds}_dist{distance}"] = _matching(
            tactical.episode_clusters(orders, scenario), reference["T6"])
    ablations = {}
    for name, scenario in (("without_reuse", replace(options, reuse=False)),
                           ("without_hostile_target", replace(options, hostile_target=False)),
                           ("without_proximity", replace(options, proximity=False)),
                           ("military_only", replace(options, military_only=True))):
        inputs = orders
        if scenario.reuse != options.reuse or scenario.military_only != options.military_only:
            alternative = tactical.build(replay, commands, initial, catalog, options=scenario, include_context=False,
                                         reference_duel=set(truth["civs"]) == {1, 2}, threat_table=table)
            inputs = alternative["orders"]
        ablations[name] = _matching(tactical.episode_clusters(inputs, scenario), reference["T6"])
    return dict(state=state["state"], reason=state["reason"], decode=decode, entities=entities, metrics=metrics,
                replay_end_confirmed=replay["meta"].get("end_confirmed"),
                moments=dict(primary=_moment_hits(state["moments"], damage), order_volume=_moment_hits(volume, damage)),
                review=_review_checks(state, volume, damage, reference["T6"]),
                variant=dict(any_attacker=_matching(variant, reference["T6"]),
                             same_attacker=_matching(variant, reference["T6"], same_attacker=True)),
                fine=_fine_checks(fine, prefix, orders, evaluation=evaluation), seconds=elapsed, sensitivity=sensitivities,
                ablation=ablations, orders=len(orders), unknown=sum("unknown" in r["classes"] for r in orders),
                reference_counts=dict(hostile_damage=len(damage), damage_unknown_victim_class=sum(
                    r["victim"] is None for r in damage)), layouts=commands["layout_mismatch"])


def _fraction(n, total):
    return n / total if total else None


def _rates(rows) -> Rates:
    predicted, matched, covered, significant = (
        sum(r[k] for r in rows) for k in ("predicted", "matched", "covered", "significant")
    )
    p = _fraction(matched, predicted)
    r = _fraction(covered, significant)
    f1 = None
    if r is not None:
        f1 = 2 * p * r / (p + r) if p and r else 0.0
    return {"predicted": predicted, "matched": matched, "covered": covered, "significant": significant,
            "precision": p, "recall": r, "f1": f1}


def _check(counts, key, threshold):
    n, correct = counts[key + "_n"], counts[key + "_correct"]
    value = _fraction(correct, n)
    return {"n": n, "correct": correct, "value": value, "pass": None if value is None else value >= threshold}


def _and(values):
    if False in values:
        return False
    return None if not values or None in values else True


def _median(values):
    return median(values) if values else None


def _summarize_review(reports, minimum):
    reviews = [r["review"] for r in reports]

    class AnchorPrecision(TypedDict):
        predicted: int
        matched: int
        precision: float | None

    def precision(rows) -> AnchorPrecision:
        n, matched = (sum(row[k] for row in rows) for k in ("predicted", "matched"))
        return {"predicted": n, "matched": matched, "precision": _fraction(matched, n)}

    anchors = {key: precision([r[key] for r in reviews])
               for key in ("review", "review_all", "moments", "volume", "episode_start")}
    tiers = {key: precision([r["tiers"][key] for r in reviews]) for key in ("identified_target", "proximity_only")}
    hits, significant = (sum(r[key] for r in reviews) for key in ("covered", "significant"))
    recall = _fraction(hits, significant)
    review, moments, volume = (anchors[k]["precision"] for k in ("review", "moments", "volume"))
    all_points, starts = (anchors[k]["precision"] for k in ("review_all", "episode_start"))
    n1 = min(anchors[k]["predicted"] for k in ("review", "moments", "volume"))
    n2 = min(significant, anchors["review_all"]["predicted"], anchors["episode_start"]["predicted"])
    rv1, rv2 = None, None
    if n1 >= minimum and review is not None and moments is not None and volume is not None:
        rv1 = review >= REVIEW_PROTOCOL["rv1_precision"] and review > max(moments, volume)
    if n2 >= minimum and recall is not None and all_points is not None and starts is not None:
        rv2 = recall >= REVIEW_PROTOCOL["rv2_recall"] and all_points >= starts + REVIEW_PROTOCOL["rv2_precision_gain"]
    durations = [ms for r in reviews for ms in r["durations_ms"]]
    points = [r["points"] for r in reviews]
    return {
        "RV1": {"n": n1, "pass": rv1},
        "RV2": {"n": n2, "covered": hits, "significant": significant, "recall": recall, "pass": rv2},
        "review": dict(anchors=anchors, by_evidence_tier=tiers, points_per_match=_fraction(sum(points), len(points)),
                       absorbed=sum(r["absorbed"] for r in reviews),
                       moments_duration_ms=dict(median=_median(durations), maximum=max(durations, default=None))),
    }


def _summarize_variant(reports, primary, independent, minimum):
    metrics = {key: _rates([r["variant"][key] for r in reports]) for key in ("any_attacker", "same_attacker")}
    main = metrics["any_attacker"]
    n = min(main["predicted"], main["significant"], primary["predicted"])
    f1, primary_f1 = main["f1"], primary["f1"]
    difference = (f1 - primary_f1) if f1 is not None and primary_f1 is not None else None
    p, r = main["precision"], main["recall"]
    result = {"n": n, "metrics": metrics, "f1_above_primary": difference, "pass": None}
    if not independent:
        result["reason"] = "exposed_data"
    elif n >= minimum and p is not None and r is not None and f1 is not None and primary_f1 is not None:
        result["pass"] = (p >= VARIANT_PROTOCOL["precision"] and r >= VARIANT_PROTOCOL["recall"]
                          and f1 >= primary_f1 + VARIANT_PROTOCOL["f1_gain"])
    return result


def summarize(reports, *, aggregate=False, independent=False):
    minimum = 20 if aggregate else 1
    results = {}
    decode = defaultdict(Counter)
    counts = Counter()
    for report in reports:
        counts.update(report["entities"])
        for action, row in report["decode"].items():
            decode[action].update(row)
    t1 = {}
    for action, row in sorted(decode.items()):
        checks = {k: _check(row, k, threshold) for k, threshold in (
            ("ids_without_reuse", .999), ("coordinates", .999), ("targets", .999), ("selection_reuse", .99))
                  if row[k + "_n"]}
        t1[action] = {"checks": checks, "actual": row["actual"], "expected": row["expected"],
                      "unpaired": row["unpaired"], "id_agreement": _fraction(row["ids_correct"], row["ids_n"]),
                      "timestamp": _check(row, "timestamp", 1),
                      "pass": _and([v["pass"] for v in checks.values()])}
    results["T1"] = {"by_action": t1, "pass": _and([r["pass"] for r in t1.values()])}
    results["T2"] = dict(_check(counts, "owner", .99),
                         assigned=counts["assigned_owners"], eligible=counts["eligible_owners"])
    t3 = {k: _check(counts, k, t) for k, t in (
        ("villager", .95), ("military", .95), ("building", .99), ("military_recall", .50))}
    results["T3"] = {"checks": t3, "assigned": {k: counts["assigned_" + k] for k in ("villager", "military", "building")},
                     "pass": _and([v["pass"] for v in t3.values()])}
    for key, metric in (("T4", "family"), ("T5", "target")):
        n = counts[metric + "_eligible"]
        assigned = counts[metric + "_assigned"]
        results[key] = dict(_check(counts, metric, .95), eligible=n, assigned=assigned, coverage=_fraction(assigned, n))
    for key, (p_gate, r_gate, improvement) in {
        "T6": (.60, .60, .05), "T7": (.50, .50, 0), "T8": (.50, .60, 0),
    }.items():
        metrics = {name: {cut: _rates([r["metrics"][key][name][cut] for r in reports])
                          for cut in ("any_attacker", "same_attacker")}
                   for name in ("primary", "advance", "null_-300s", "null_+300s")}
        main, baseline = (metrics[name]["any_attacker"] for name in ("primary", "advance"))
        n = min(main["predicted"], main["significant"])
        main_f1, baseline_f1 = main["f1"], baseline["f1"]
        difference = (main_f1 - baseline_f1) if main_f1 is not None and baseline_f1 is not None else None
        p, r = main["precision"], main["recall"]
        passed = None
        if n >= minimum and p is not None and r is not None and difference is not None:
            above_baseline = difference >= improvement if improvement else difference > 0
            passed = p >= p_gate and r >= r_gate and above_baseline
        results[key] = {"n": n, "metrics": metrics, "f1_above_advance": difference, "pass": passed}
    for key, field, low, high in (("T9", "spatial_errors", 0, 10), ("T10", "time_errors", -45, 15)):
        errors = [x for report in reports for x in report["metrics"]["T6"]["primary"]["any_attacker"][field]]
        value = _median(errors)
        results[key] = {"n": len(errors), "median": value,
                        "pass": None if len(errors) < minimum or value is None else low <= value <= high}
    moments = {k: _rates([r["moments"][k] for r in reports]) for k in ("primary", "order_volume")}
    main, baseline = moments["primary"], moments["order_volume"]
    n = min(main["predicted"], main["significant"])
    p, r = main["precision"], main["recall"]
    base_p, base_r = baseline["precision"], baseline["recall"]
    passed = None
    if n >= minimum and p is not None and r is not None:
        if p < .80 or r < .40:
            passed = False
        elif base_p is not None and base_r is not None:
            passed = p > base_p and r > base_r
    results["T11"] = {"n": n, "metrics": moments, "pass": passed}
    cohesion = [v for r in reports for v in r["fine"]["cohesion"]]
    random = [v for r in reports for v in r["fine"]["random_cohesion"]]
    actual_median, random_median = _median(cohesion), _median(random)
    results["T12"] = {"n": len(cohesion), "median_tiles": actual_median, "random_median_tiles": random_median,
                      "pass": None if actual_median is None or random_median is None else
                      actual_median <= 8 and actual_median <= .5 * random_median}
    destination_n = sum(r["fine"]["destinations"] for r in reports)
    destinations_met = sum(r["fine"]["destinations_met"] for r in reports)
    results["T13"] = {"n": destination_n, "destinations_met": destinations_met,
                      "fraction": _fraction(destinations_met, destination_n), "pass": None}
    elapsed = [r["seconds"] for r in reports if r["state"] == "ok"]
    results["T14"] = {"n": len(elapsed), "max_seconds": max(elapsed, default=None),
                      "pass": None if not elapsed else all(v <= 10 for v in elapsed)}
    for scenario in ("sensitivity", "ablation"):
        keys = sorted({k for r in reports for k in r[scenario]})
        results[scenario] = {k: _rates([r[scenario][k] for r in reports]) for k in keys}
    orders, unknown = (sum(r[k] for r in reports) for k in ("orders", "unknown"))
    results["class_coverage"] = dict(orders=orders, unknown=unknown, unknown_fraction=_fraction(unknown, orders))
    review_minimum = REVIEW_PROTOCOL["min_aggregate_n"] if aggregate else 1
    results.update(_summarize_review(reports, review_minimum))
    results["variants"] = {VARIANT_ID: _summarize_variant(
        reports, results["T6"]["metrics"]["primary"]["any_attacker"], independent, minimum)}
    return results


def _inside(path, root):
    resolved = path.resolve()
    if not resolved.is_relative_to(root):
        raise ValueError("Una entrada sale de la carpeta SAGE.")
    return resolved


def _match_inputs(root, prefix, fine_ids):
    recordings = _inside(root / "aoe2rec", root)
    candidates = sorted(p for p in recordings.glob("*.aoe2record") if re.search(rf"(?<!\d){prefix}(?!\d)", p.stem))
    if len(candidates) != 1:
        raise ValueError(f"{prefix} requiere exactamente una grabación de SAGE.")
    coarse = _inside(root / "export60" / prefix / "export60_parquet.zip", root)
    fine = _inside(root / "export1s" / prefix / "export1s_parquet.zip", root) if prefix in fine_ids else None
    return _inside(candidates[0], root), coarse, fine


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sage", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--catalog", type=Path)
    parser.add_argument("--manifest", type=Path)
    args = parser.parse_args()
    try:
        manifest = _read_manifest(args.manifest)
        build = manifest["build"]
        development, evaluation = manifest["development"], manifest["evaluation"]
        root = args.sage.resolve()
        output = output_path(args.output)
        if output.exists():
            raise FileExistsError
        catalog, warning = select_catalog(build, args.catalog) if args.catalog else (None, None)
        if warning:
            print(warning, file=sys.stderr)
        table = threat.load_table()
        reports = {}
        for prefix in (*development, *evaluation):
            recording, coarse, fine = _match_inputs(root, prefix, manifest["fine"])
            replay = parse_replay(recording)
            # Las partidas fijadas del corpus SAGE están terminadas. El postgame puede faltar en la grabación.
            if not replay["meta"]["usable"]:
                parser.exit(1, f"{prefix} requiere una grabación utilizable.\n")
            if replay["meta"]["game_build"] not in (None, build):
                parser.exit(1, f"{prefix} no corresponde al build de referencia.\n")
            if replay["meta"]["game_build"] is None:
                replay["meta"]["game_build"] = build
            initial = initial_objects.read(recording)
            if initial["status"] != "ok":
                initial["positions"] = start_positions.read(recording)["positions"]
            commands = unit_commands.read(recording)
            truth = read_reference(coarse)
            reports[prefix] = _evaluate(replay, commands, initial, truth, catalog, prefix=prefix, fine=fine,
                                        table=table, evaluation=evaluation)
        result: tactical.Row = dict(schema=tactical.SCHEMA, algorithm_version=tactical.ALGORITHM_VERSION, build=build,
                      catalog_id=catalog.id if catalog is not None else None, random_seed=SEED,
                      manifest=manifest,
                      protocol=dict(
                          layout_counts_seen=[*development, *evaluation],
                          selection_reuse_and_composition_development=DEVELOPMENT,
                          fine=sorted(manifest["fine"]),
                          contact=dict(gap_ms=30_000, distance_tiles=20, significant_events=3,
                                       prediction_padding_ms=[10_000, 60_000],
                                       error_pairing="minimum_spatial_then_absolute_temporal_error",
                                       advance_eligibility="enemy_half_with_standard_episode_emission"),
                          decoding=dict(coordinate_tolerance_tiles=.001, alignment="action_player_timestamp"),
                          changes_after_first_run=["pairing_by_timestamp", "grouped_delete_and_back_to_work",
                                                   "waypoint_triplets", "special_flag_byte",
                                                   "empty_selection_slots"],
                          entity_reference="earliest_available_window_per_id",
                          moments=dict(match_distance_tiles=25, volume_baseline="five_windows_by_order_count"),
                          review=REVIEW_PROTOCOL, variants={VARIANT_ID: VARIANT_PROTOCOL},
                          arrival=dict(window_ms=60_000, tolerance_tiles=3, min_group_fraction=.5,
                                       unit_hits="any_fine_snapshot_in_window"),
                      ))
        for name, ids in (("development", development), ("evaluation", evaluation)):
            independent = name == "evaluation" and manifest["independent"]
            result[name] = dict(
                aggregate=summarize([reports[i] for i in ids], aggregate=True, independent=independent),
                matches={i: dict(state=reports[i]["state"], reason=reports[i]["reason"],
                               reference_counts=reports[i]["reference_counts"], layout_mismatch=reports[i]["layouts"],
                               replay_end_confirmed=reports[i]["replay_end_confirmed"],
                                 **summarize([reports[i]], independent=independent)) for i in ids})
        write_new(output, json.dumps(result, ensure_ascii=False, sort_keys=True, allow_nan=False, indent=2) + "\n")
        print(f"Validación escrita. Partidas de desarrollo {len(result['development']['matches'])}. "
              f"Partidas de evaluación {len(result['evaluation']['matches'])}.")
    except ImportError:
        parser.exit(1, "El entorno necesita PyArrow para leer los exports.\n")
    except Exception as error:
        parser.exit(1, f"No se pudo completar la validación ({type(error).__name__}).\n")


if __name__ == "__main__":
    main()
