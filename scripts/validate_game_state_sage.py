"""Evalúa H1–H10 con exports de SAGE de partidas terminadas, sin ajustar el algoritmo."""

import argparse
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from contextlib import contextmanager
from dataclasses import dataclass, field
from importlib.metadata import version
import json
from math import isfinite
from pathlib import Path
import platform
import re
from shutil import copyfileobj
from statistics import fmean, median
import sys
from tempfile import TemporaryFile
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
# `python -I` no añade la carpeta del script, donde están los módulos hermanos.
sys.path.insert(1, str(Path(__file__).resolve().parent))

from rtslab.analysis import game_state
from rtslab.events.parse import parse_replay
from rtslab.ingest import initial_objects, sync_samples
from rtslab.knowledge import catalog as knowledge, refdata

if __package__:
    from .spatial_report import output_path, write_new
    from .validate_spatial_sage import _private_data, _sha256, inside
else:
    from spatial_report import output_path, write_new
    from validate_spatial_sage import _private_data, _sha256, inside

DEVELOPMENT = "01328"
EVALUATION = ("00804", "01509", "01864", "01892", "02117", "02280", "02298", "02314", "02684")
FINE = {DEVELOPMENT, "01864", "02280"}
SAGE_BUILD = 175278
STEP_MS = 60_000
WINDOW = "sage:windowId"
CREATION = "sage:creationTime"
MODEL = "sage:modelType"
SOURCES = ["ordered", "baseline_no_queue", "simulated", "estimated"]
GATES = dict(H1=dict(aggregate=0.98, per_game=0.95), H2=dict(precision=0.95), H3=dict(precision=0.99),
             H4=dict(violations=0.005), H5=dict(violations=0.005), H6=dict(mae_ratio=0.9, better_games=6),
             H7=dict(median_s=10, within_s=20, fraction=0.8), H8=dict(median_s=5, within_s=15, fraction=0.8),
             H9=dict(precision=0.99, minimum_n=10),
             H10=dict(obj_median=1, res_median=2, within=5, fraction=0.9, max_gap_ms=1100))
Row = game_state.Row


@dataclass
class Reference:
    times: list[int]
    windows: list[int]
    unit_times: dict[int, dict[str, list[int]]] = field(default_factory=dict)
    entities: dict[int, Row] = field(default_factory=dict)
    first_built: dict[int, int] = field(default_factory=dict)
    functional_checks: dict[tuple[int, int], bool] = field(default_factory=dict)
    first_done: dict[tuple[int, int], int] = field(default_factory=dict)
    research_checks: dict[tuple[int, int, int], int] = field(default_factory=dict)
    stock: dict[tuple[int, int], float | None] = field(default_factory=dict)
    object_counts: Counter = field(default_factory=Counter)
    entity_windows: set[int] = field(default_factory=set)

    def adjacent(self, time):
        i = bisect_left(self.times, time)
        return [j for j in (i - 1, i) if 0 <= j < len(self.times)]


@contextmanager
def _member(archive, table):
    # Parquet necesita acceso aleatorio. Descomprimir a disco evita cargar el miembro entero en RAM.
    with archive.open(table + ".parquet") as source, TemporaryFile() as stream:
        copyfileobj(source, stream)
        stream.seek(0)
        yield stream


def _research_reference(archive, pq, ref, by_window, techs):
    targets = {(o["player"], o["id"]) for o in techs}
    if not targets:
        return
    checks = set()
    for tech in techs:
        t_ms = tech["implication"]["value"]
        if t_ms is not None:
            checks.update((ref.windows[i], tech["player"], tech["id"]) for i in ref.adjacent(t_ms))
    with _member(archive, "research-states") as stream:
        table = pq.read_table(stream, columns=[WINDOW, "playerId", "researchId", "state"],
                              filters=[("researchId", "in", sorted({t for _, t in targets})),
                                       ("playerId", "in", sorted({p for p, _ in targets}))])
        for batch in table.to_batches():
            for row in batch.to_pylist():
                key = row["playerId"], row["researchId"]
                w, status = row[WINDOW], row["state"]
                if key not in targets or w not in by_window or status is None:
                    continue
                if (w, *key) in checks:
                    ref.research_checks[w, *key] = status
                t_ms = by_window[w]
                if status == 3 and (key not in ref.first_done or t_ms < ref.first_done[key]):
                    ref.first_done[key] = t_ms


def _entity_reference(archive, pq, ref, by_window, functional, detailed):
    checks = set()
    for row in functional:
        t_ms, ident = row["value"], row["instance_id"]
        index = bisect_left(ref.times, t_ms)
        if index < len(ref.windows):
            checks.add((ref.windows[index], ident))
    identity = [WINDOW, CREATION, "id", "masterId", "refMasterId", "ownerId", "type"]
    columns = identity + ([MODEL, "worldX", "worldY", "built"] if detailed else [])
    with _member(archive, "entities") as stream:
        parquet = pq.ParquetFile(stream)
        for batch in parquet.iter_batches(columns=columns):
            for row in batch.to_pylist():
                w, ident = row[WINDOW], row["id"]
                t_ms = by_window.get(w)
                if t_ms is None or ident is None:
                    continue
                previous = ref.entities.get(ident)
                if previous is None or (t_ms, w) < (previous["first_window_ms"], previous[WINDOW]):
                    ref.entities[ident] = dict(row, first_window_ms=t_ms)
                if not detailed:
                    continue
                ref.entity_windows.add(w)
                owner = row["ownerId"]
                if owner is not None and owner > 0 and (row["type"] in (70, 80) or row[MODEL] == "DoppleEntity"):
                    ref.object_counts[w, owner] += 1
                if row["built"] is not None and (w, ident) in checks:
                    ref.functional_checks[w, ident] = bool(row["built"])
                if row["type"] == 80 and row["built"]:
                    if ident not in ref.first_built or t_ms < ref.first_built[ident]:
                        ref.first_built[ident] = t_ms


def read_reference(path, initial_max, *, state=None, fine=False):
    """Indexa las primeras filas por ID y sólo conserva las verificaciones temporales pedidas."""
    import pyarrow.parquet as pq

    with ZipFile(path) as archive:
        with _member(archive, "world") as stream:
            world = pq.read_table(stream, columns=[WINDOW, "time"]).to_pylist()
        timeline = sorted((r["time"], r[WINDOW]) for r in world if r["time"] is not None and r[WINDOW] is not None)
        ref = Reference([t for t, _ in timeline], [w for _, w in timeline])
        by_window = {w: t for t, w in timeline}
        if not timeline or len(timeline) != len(by_window):
            raise ValueError("Ventanas de referencia ausentes o ambiguas.")
        resources = ("food", "wood", "stone", "gold")
        with _member(archive, "players") as stream:
            table = pq.read_table(stream, columns=[WINDOW, "id", *resources] if fine else ["id"])
            owners = {p for p in table["id"].to_pylist() if p is not None and p > 0}
            if fine:
                for row in table.to_pylist():
                    values = [row[k] for k in resources]
                    ref.stock[row[WINDOW], row["id"]] = (
                        sum(values) if all(v is not None and isfinite(v) for v in values) else None)
        checks = [b["corroborated_complete"] for b in state["buildings"]
                  if b["corroborated_complete"]["value"] is not None] if fine and state is not None else []
        _entity_reference(archive, pq, ref, by_window, checks, detailed=state is not None)
        if initial_max is not None:
            ref.unit_times = {p: {group: [] for group in game_state.GROUPS} for p in sorted(owners)}
            for ident, r in ref.entities.items():
                owner, creation = r["ownerId"], r[CREATION]
                if (r["type"] != 70 or ident <= initial_max or creation is None or creation <= 0
                        or owner is None or owner <= 0):
                    continue
                group = ("villager" if any(r[k] in refdata.villager_ids() for k in ("masterId", "refMasterId"))
                         else "military")
                ref.unit_times.setdefault(owner, {g: [] for g in game_state.GROUPS})[group].append(creation)
            for groups in ref.unit_times.values():
                for times in groups.values():
                    times.sort()
        if fine and state is not None:
            _research_reference(archive, pq, ref, by_window, state["technologies"])
    return ref


def _links(state, ref, rule):
    sites = {b["seq"]: b for b in state["buildings"]}
    maximum = state["initial_max_id"]["value"]
    created = {i for i, row in ref.entities.items() if maximum is not None and i > maximum and row["type"] == 80
               and row[CREATION] is not None and row[CREATION] > 0 and row[MODEL] == "BuildingEntity"}
    counts: Counter = Counter(total_buildings=len(created))
    for entity in state["entities"]:
        if entity["link"].get("rule") != rule:
            continue
        ident = entity["id"]
        actual = ref.entities.get(ident)
        site = sites[entity["link"]["build_seq"]]
        counts["attempted"] += 1
        if actual is None:
            counts["unverified"] += 1
            continue
        # La referencia usa maestros por edad (herrería, monasterio): la identidad la da la creación en el
        # instante exacto de la orden. El TC terminado es una entidad posterior, así que ahí vale la familia.
        if site["building_id"] in game_state.TC_FAMILY:
            created_by_order = any(game_state.same_building_family(site["building_id"], actual[k])
                                   for k in ("masterId", "refMasterId"))
        else:
            created_by_order = actual[CREATION] == site["ordered"]["t_ms"]
        match = (actual["type"] == 80 and created_by_order and actual["ownerId"] == site["player"]
                 and actual["worldX"] is not None and actual["worldY"] is not None
                 and game_state.same_position(site["point"], (actual["worldX"], actual["worldY"])))
        counts["n"] += 1
        counts["correct"] += int(match)
        counts["covered_buildings"] += int(match and ident in created)
    return counts


def _at_checkpoints(state, reference):
    points, final = [], []
    duration = state["duration_ms"]
    for player, truth_times in reference.unit_times.items():
        rows = [r for r in state["production"] if r["player"] == player]
        if not rows:
            continue
        index = 0
        for t_ms in sorted(set(range(0, duration + 1, STEP_MS)) | {duration}):
            while index + 1 < len(rows) and rows[index + 1]["t_ms"] <= t_ms:
                index += 1
            row = rows[index]
            truth = {group: bisect_right(times, t_ms) for group, times in truth_times.items()}
            point = dict(t_ms=t_ms, player=player, truth=truth, production=row)
            if t_ms % STEP_MS == 0:
                points.append(point)
            if t_ms == duration:
                final.append(point)
    return points, final


def _functional(state, ref):
    checks = []
    for building in state["buildings"]:
        use = building["corroborated_complete"]
        if use["value"] is None:
            continue
        i = bisect_left(ref.times, use["value"])
        checks.append(ref.functional_checks.get((ref.windows[i], use["instance_id"])) if i < len(ref.times) else None)
    return checks


def _construction(state, ref):
    pairs, missing = [], 0
    maximum = state["initial_max_id"]["value"]
    tc_orders = [b for b in state["buildings"] if b["building_id"] in game_state.TC_FAMILY]
    replacement: dict[int, int] = {}
    founded: dict[tuple[int, int], list[Row]] = defaultdict(list)
    for ident, row in ref.entities.items():
        t_ms = row[CREATION]
        if row["type"] != 80 or t_ms is None or (maximum is not None and ident <= maximum):
            continue
        point = row["worldX"], row["worldY"]
        if None in point:
            continue
        if ident in ref.first_built:
            founded[row["ownerId"], t_ms].append(dict(row, instance_id=ident, point=point))
        if row["masterId"] != 109 or t_ms <= 0:
            continue
        site = next((b for b in reversed(tc_orders) if b["ordered"]["t_ms"] <= t_ms and
                     b["player"] == row["ownerId"] and game_state.same_position(b["point"], point)), None)
        if site is not None:
            seq = site["seq"]
            previous = replacement.get(seq)
            if previous is None or t_ms < previous:
                replacement[seq] = t_ms
    for b in state["buildings"]:
        estimate = b["estimated_finish_ms"]["value"]
        if estimate is None:
            continue
        if b["building_id"] in game_state.TC_FAMILY:
            completed = replacement.get(b["seq"])
        else:
            candidates = [ref.first_built[r["instance_id"]] for r in founded[b["player"], b["ordered"]["t_ms"]]
                          if game_state.same_position(b["point"], r["point"])]
            completed = candidates[0] if len(candidates) == 1 else None
        if completed is None:
            missing += 1
            continue
        nominal = b["ordered"]["t_ms"] + b["nominal_time_s"]["value"] * 1000
        pairs.append(((estimate - completed) / 1000, (nominal - completed) / 1000))
    return pairs, missing


def _technology(state, ref):
    pairs, missing, successors = [], 0, []
    for row in state["technologies"]:
        key = row["player"], row["id"]
        nominal, baseline = row["queue_scenario_finish_ms"]["value"], row["estimated_finish_ms"]["value"]
        if nominal is not None and baseline is not None:
            completed = ref.first_done.get(key)
            if completed is None:
                missing += 1
            else:
                pairs.append(((nominal - completed) / 1000, (baseline - completed) / 1000))
        t_ms = row["implication"]["value"]
        if t_ms is None:
            continue
        i = bisect_left(ref.times, t_ms)
        exact = i < len(ref.times) and ref.times[i] == t_ms
        before = ref.research_checks.get((ref.windows[i - 1], *key)) if i > 0 else None
        after = ref.research_checks.get((ref.windows[i], *key)) if i < len(ref.times) else None
        # Si la finalización cae dentro de la ventana que contiene la orden, no se conoce el orden exacto.
        if exact and after is not None:
            successors.append(after == 3)
        elif before == 3:
            successors.append(True)
        elif after is not None and after != 3:
            successors.append(False)
        else:
            successors.append(None)
    return (pairs, missing), successors


def _order_timing(data):
    """H8b: orden + duración nominal como estimación, sin cola."""
    gates = GATES["H8"]
    errors = [b for rows, _ in data for _, b in rows]
    scores = _stats(errors, gates["within_s"])
    passed = (scores["median_abs"] <= gates["median_s"] and scores["within_threshold"] >= gates["fraction"]
              if errors else None)
    return dict(n=len(errors), estimated=scores, **{"pass": passed})


def _sync_errors(state, ref):
    errors: dict[tuple[str, int], list[float]] = defaultdict(list)
    skipped: Counter = Counter()
    for row in state["sync"]["samples"]:
        t_ms = row["t_ms"]
        third = min(2, 3 * t_ms // (state["duration_ms"] + 1))
        index = min(ref.adjacent(t_ms), key=lambda j: abs(ref.times[j] - t_ms))
        w = ref.windows[index]
        for p, values in row["players"].items():
            key = w, int(p)
            if abs(t_ms - ref.times[index]) > GATES["H10"]["max_gap_ms"] or key not in ref.stock:
                skipped[third] += 1
                continue
            for signal, expected in (("total_res", ref.stock[key]),
                                     ("obj_count", ref.object_counts[key] if w in ref.entity_windows else None)):
                observed = values[signal]["value"]
                if observed is not None and expected is not None:
                    errors[signal, third].append(observed - expected)
    return errors, skipped


def _ratio(numerator, denominator):
    return numerator / denominator if denominator else None


def _all(results):
    values = list(results)
    if False in values:
        return False
    return True if values and all(value is True for value in values) else None


def _stats(errors, within=None) -> Row:
    absolute = [abs(x) for x in errors]
    return dict(n=len(errors), mae=fmean(absolute) if absolute else None,
                bias=fmean(errors) if errors else None, median_abs=median(absolute) if absolute else None,
                within_threshold=_ratio(sum(x <= within for x in absolute), len(errors)) if within is not None else None)


def _precision(checks, threshold, *, minimum_n=1):
    n = sum(x is not None for x in checks)
    correct = sum(x is True for x in checks)
    precision = _ratio(correct, n)
    return dict(n=n, attempted=len(checks), unverified=len(checks) - n, correct=correct, precision=precision,
                reason="sin evidencia suficiente" if n < minimum_n else None,
                **{"pass": precision >= threshold if precision is not None and n >= minimum_n else None})


def _link_result(counts, threshold):
    precision = _ratio(counts["correct"], counts["n"])
    return dict(n=counts["n"], attempted=counts["attempted"], unverified=counts["unverified"],
                precision=precision, correct=counts["correct"], created_buildings=counts["total_buildings"],
                covered_buildings=counts["covered_buildings"],
                coverage=_ratio(counts["covered_buildings"], counts["total_buildings"]),
                **{"pass": precision >= threshold if precision is not None else None})


def _bound(points, key, group=None):
    ratios, n, violations = [], 0, 0
    for point in points:
        row, truth = point["production"], point["truth"]
        actual = truth[group] if group is not None else sum(truth.values())
        val = (row["groups"][group][key] if key == "ordered" else row[key])["value"]
        if val is None:
            continue
        n += 1
        violations += val < actual if key == "ordered" else val > actual
        if actual > 0:
            ratios.append(val / actual)
    rate = _ratio(violations, n)
    gate = "H5" if key == "ordered" else "H4"
    return dict(n=n, unknown=len(points) - n, violations=violations, violation_rate=rate, ratio_n=len(ratios),
                median_bound_over_truth=median(ratios) if ratios else None,
                **{"pass": rate <= GATES[gate]["violations"] if rate is not None else None})


def _point_errors(point, group):
    counts = point["production"]["groups"][group]
    return {name: counts[name]["value"] - point["truth"][group] if counts[name]["value"] is not None else None
            for name in SOURCES}


def _production_error(points, group) -> Row:
    errors = [_point_errors(point, group) for point in points]
    paired = [row for row in errors if all(row[name] is not None for name in SOURCES if name != "simulated")]
    scores = {name: _stats([r[name] for r in errors if r[name] is not None]) for name in SOURCES}
    paired_scores = {name: _stats([r[name] for r in paired if r[name] is not None]) for name in SOURCES}
    return dict(n=len(paired), n_points=len(points), all_points=scores, comparable=paired_scores)


def _h6(raw, aggregate):
    groups = {}
    points = [p for run in raw for p in run["points"]]
    final = [p for run in raw for p in run["final"]]
    for group in game_state.GROUPS:
        result = _production_error(points, group)
        paired = result["comparable"]
        best = min(SOURCES[:2], key=lambda source: paired[source]["mae"]) if result["n"] else None
        score = paired["estimated"]["mae"]
        best_score = paired[best]["mae"] if best else None
        ratio_pass = score <= GATES["H6"]["mae_ratio"] * best_score if best_score is not None else None
        improved, comparable_games = 0, 0
        for run in raw:
            comparison = _production_error(run["points"], group)
            if comparison["n"]:
                comparable_games += 1
                errors = comparison["comparable"]
                improved += errors["estimated"]["mae"] < min(errors[b]["mae"] for b in SOURCES[:2])
        game_pass = (True if improved >= GATES["H6"]["better_games"] else
                     False if improved + len(EVALUATION) - comparable_games < GATES["H6"]["better_games"] else None)
        segments: dict[int, list[Row]] = defaultdict(list)
        for point in points:
            segments[point["t_ms"] // 600_000].append(point)
        result.update(best_baseline=best, mae_ratio=_ratio(score, best_score) if score is not None else None,
                      games_better=improved, games_comparable=comparable_games,
                      final_error=_production_error(final, group),
                      by_10_min={str(i * 10): _production_error(rows, group) for i, rows in sorted(segments.items())},
                      **{"pass": _all([ratio_pass, game_pass]) if aggregate else ratio_pass})
        if len(raw) == 1:
            result["final_signed_by_player"] = {
                str(p["player"]): dict(truth=p["truth"][group], **_point_errors(p, group)) for p in final}
        groups[group] = result
    return dict(n=sum(g["n"] for g in groups.values()), groups=groups,
                **{"pass": _all(g["pass"] for g in groups.values())})


def _timing(data, hypothesis):
    gates = GATES[hypothesis]
    pairs = [pair for rows, _ in data for pair in rows]
    n = len(pairs)
    scores = _stats([a for a, _ in pairs], gates["within_s"])
    baseline = _stats([b for _, b in pairs], gates["within_s"])
    passed = (scores["median_abs"] <= gates["median_s"] and scores["within_threshold"] >= gates["fraction"]
              and (hypothesis != "H8" or scores["mae"] < baseline["mae"])) if n else None
    return dict(n=n, unverified=sum(missing for _, missing in data), estimated=scores,
                baseline_order_plus_nominal=baseline, **{"pass": passed})


def _sync_result(raw):
    gate = GATES["H10"]
    signals: dict[str, Row] = {}
    for field, threshold in (("obj_count", gate["obj_median"]), ("total_res", gate["res_median"])):
        thirds = {}
        for i in range(3):
            errors = [e for run in raw for e in run["sync"].get((field, i), [])]
            stats = _stats(errors, gate["within"])
            stats["unmatched_player_samples"] = sum(run["sync_skipped"][i] for run in raw)
            stats["pass"] = (stats["median_abs"] <= threshold and stats["within_threshold"] >= gate["fraction"]
                             if errors else None)
            thirds[str(i + 1)] = stats
        signals[field] = dict(n=sum(s["n"] for s in thirds.values()), thirds=thirds,
                              **{"pass": _all(s["pass"] for s in thirds.values())})
    return dict(n=sum(s["n"] for s in signals.values()), signals=signals,
                **{"pass": _all(s["pass"] for s in signals.values())})


def _summarize(raw, *, evaluation=False):
    points = [p for run in raw for p in run["points"]]
    h1 = _link_result(sum((r["l1"] for r in raw), Counter()), GATES["H1"]["aggregate" if evaluation else "per_game"])
    if evaluation:
        h1["pass"] = _all([h1["pass"], *(_link_result(r["l1"], GATES["H1"]["per_game"])["pass"] for r in raw)])
    h3 = _precision([c for r in raw for c in r["functional"]], GATES["H3"]["precision"])
    fine_runs = [r for r in raw if r["fine"]]
    if evaluation:
        h3["pass"] = _all([h3["pass"], *(_precision(r["functional"], GATES["H3"]["precision"])["pass"]
                                        for r in fine_runs)])
    h4 = {key: _bound(points, key, group) for key, group in
          (("lower_bound_units", None), ("lower_bound_villagers", "villager"))}
    h5 = {group: _bound(points, "ordered", group) for group in game_state.GROUPS}
    h9 = GATES["H9"]
    h10 = _sync_result(fine_runs)
    if evaluation:
        h10["pass"] = _all([h10["pass"], *(_sync_result([r])["pass"] for r in fine_runs)])
    return dict(H1=h1, H2=_link_result(sum((r["l2"] for r in raw), Counter()), GATES["H2"]["precision"]),
                H3=h3, H4=dict(n=len(points), bounds=h4, **{"pass": _all(r["pass"] for r in h4.values())}),
                H5=dict(n=len(points), groups=h5, **{"pass": _all(r["pass"] for r in h5.values())}),
                H6=_h6(raw, evaluation), H7=_timing([r["construction"] for r in fine_runs], "H7"),
                H8=_timing([r["technology"] for r in fine_runs], "H8"),
                H8b=_order_timing([r["technology"] for r in fine_runs]),
                H9=_precision([c for r in fine_runs for c in r["successors"]], h9["precision"], minimum_n=int(h9["minimum_n"])),
                H10=h10)


def _inputs(sage, prefix):
    recordings = inside(sage / "aoe2rec", sage)
    matches = sorted(p for p in recordings.glob("*.aoe2record")
                     if re.search(rf"(?<!\d){prefix}(?!\d)", p.stem))
    if len(matches) != 1:
        raise ValueError(f"{prefix} requiere exactamente una grabación de SAGE.")
    coarse = inside(sage / "export60" / prefix / "export60_parquet.zip", sage)
    fine = inside(sage / "export1s" / prefix / "export1s_parquet.zip", sage) if prefix in FINE else None
    return inside(matches[0], sage), coarse, fine


def _evaluate(sage, prefix, catalog):
    recording, coarse_path, fine_path = _inputs(sage, prefix)
    replay = parse_replay(recording)
    # La verdad la da la referencia: un final sin confirmar (02280) se registra, no se descarta.
    if not replay["meta"]["usable"]:
        raise ValueError(f"{prefix} requiere una grabación utilizable.")
    build = replay["meta"]["game_build"]
    if build is not None and build != SAGE_BUILD:
        raise ValueError(f"{prefix} tiene un build distinto del fijado para el experimento.")
    initial = initial_objects.read(recording)
    state = game_state.build(replay, catalog, initial, sync_samples.read(recording))
    l2_state = state  # L2 activa por defecto desde que superó H2.
    maximum = state["initial_max_id"]["value"]
    coarse = read_reference(coarse_path, maximum, state=state)
    fine = read_reference(fine_path, maximum, state=state, fine=True) if fine_path is not None else None
    points, final = _at_checkpoints(state, coarse)
    construction, technology = ([], 0), ([], 0)
    functional, successors = [], []
    signals, skipped = {}, Counter()
    link_ref = coarse
    if fine is not None:
        construction = _construction(state, fine)
        technology, successors = _technology(state, fine)
        functional = _functional(state, fine)
        signals, skipped = _sync_errors(state, fine)
        link_ref = Reference(fine.times, fine.windows, entities=coarse.entities | fine.entities)
    raw = dict(points=points, final=final, l1=_links(state, link_ref, "L1"),
               l2=_links(l2_state, link_ref, "L2"), fine=fine is not None,
               functional=functional, successors=successors, construction=construction, technology=technology,
               sync=signals, sync_skipped=skipped)
    details = dict(game_build=build, duration_ms=state["duration_ms"], end_confirmed=replay["meta"]["end_confirmed"], initial_max_id=state["initial_max_id"],
                   players=len(state["players"]), fine_reference=fine is not None,
                   link_conflicts=sum(e["link"].get("status") == "conflict" for e in state["entities"]),
                   sync_samples=len(state["sync"]["samples"]), sync_reason=state["sync"].get("reason"),
                   inputs=dict(recording_sha256=_sha256(recording), export60_sha256=_sha256(coarse_path),
                               export1s_sha256=_sha256(fine_path) if fine_path is not None else None))
    return raw, details


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sage", type=Path)
    parser.add_argument("catalog", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        sage = args.sage.resolve()
        if _private_data(sage):
            raise ValueError("La carpeta SAGE apunta a datos privados.")
        output = output_path(args.output)
        catalog = knowledge.load_folder(args.catalog)
        raw, matches = {}, {}
        for prefix in (DEVELOPMENT, *EVALUATION):
            run, details = _evaluate(sage, prefix, catalog)
            raw[prefix] = run
            matches[prefix] = dict(**details, hypotheses=_summarize([run]))
        result = dict(
            versions=dict(python=platform.python_version(), pyarrow=version("pyarrow"), mgz=version("mgz"),
                          refdata=refdata.dataset_id(), algorithm=game_state.VERSION, catalog=catalog.id,
                          sage_game_build=SAGE_BUILD, catalog_build=catalog.data["build"],
                          # Sin catálogo de SAGE: las duraciones son las nominales de otro build.
                          catalog_build_matches=catalog.data["build"] == SAGE_BUILD),
            thresholds=GATES, checkpoint_ms=STEP_MS,
            protocol=dict(link_precision="compared_on_visible_reference_ids", production_truth="export60",
                          technology_and_sync_truth="export1s", L2="enabled_only_for_H2",
                          unknown="excluded_from_gates_and_reported", H9="bracket_exact_or_decisive",
                          H7="unique_reference_foundation_by_time_owner_family_and_position_or_TC_109",
                          H8="nominal_queue_compared_before_age_chat_override"),
            development=dict(matches={DEVELOPMENT: matches[DEVELOPMENT]}, aggregate=_summarize([raw[DEVELOPMENT]])),
            evaluation=dict(matches={p: matches[p] for p in EVALUATION},
                            aggregate=_summarize([raw[p] for p in EVALUATION], evaluation=True)))
        write_new(output, json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2) + "\n")
    except OSError:
        parser.exit(1, "No se pudo leer una entrada de SAGE o crear la salida. Comprueba que la salida no exista.\n")
    except (ValueError, KeyError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
