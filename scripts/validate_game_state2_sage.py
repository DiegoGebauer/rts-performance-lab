"""Valida H11–H26 sobre exports públicos de SAGE sin promover efectos candidatos."""

import argparse
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from dataclasses import replace
from difflib import SequenceMatcher
from importlib.metadata import version
import json
from math import isfinite
from pathlib import Path
import platform
from statistics import median
import sys
from time import perf_counter
from typing import TypedDict
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(1, str(Path(__file__).resolve().parent))

from rtslab.analysis import game_state as v1, game_state_v2 as v2, production_modifiers as pm
from rtslab.events.parse import parse_replay
from rtslab.ingest import initial_objects, queue_commands, sync_samples
from rtslab.knowledge import catalog as knowledge, refdata
from rtslab.metrics import metrics

if __package__:
    from . import validate_game_state_sage as p1, validate_idle_tc_sage as idle
else:
    import validate_game_state_sage as p1
    import validate_idle_tc_sage as idle

DEVELOPMENT, EVALUATION, FINE = p1.DEVELOPMENT, p1.EVALUATION, p1.FINE
WINDOW, CREATION, MODEL = p1.WINDOW, p1.CREATION, p1.MODEL
Row = v1.Row
THRESHOLDS = {
    "H11": dict(precision=0.95, recall=0.90), "H12": dict(precision=0.99),
    "H13": dict(precision=0.98, coverage="greater_than_v1"), "H14": dict(violation_rate=0.005, coverage="greater_than_v1"),
    "H15": dict(villager=0.90, military=1.0, better_games=6), "H16": dict(ratio=0.95, better_games=6),
    "H17": dict(ratio=0.90, better_games=6), "H18": dict(mae="less_than_without_pair_effect"),
    "H19": dict(violation_rate=0.005), "H20": dict(n=10, fraction=0.99, work_tolerance_s=0.6, finish_tolerance_s=1),
    "H21": dict(ratio=0.90, median="no_worse"), "H22": dict(precision=0.95),
    "H23": dict(precision=0.95, ratio=1.0), "H24": dict(median=5, tolerance=10, fraction=0.80),
    "H25": dict(fraction=0.90, tolerance=5, before_ms=1500, after_ms=500),
    "H26": dict(ratio=0.80, bias="smaller_absolute", evaluation_players=4),
}
GROUPS = v1.GROUPS
# La referencia informa el maestro por edad; los comandos, el base (Archery Range, Stable, Monastery).
AGE_VARIANTS = {10: 87, 86: 101, 30: 104}
SCENARIOS = ("v1", "v2", "duplicates", "without_modifiers", "without_cancellations", "without_id_order")
RATIO = p1._ratio


class _EngineInputs(TypedDict):
    commands: dict
    civs: dict[int, str]


def _parquet_rows(archive, pq, table, columns, *, filters=None):
    with p1._member(archive, table) as stream:
        if filters is not None:
            for batch in pq.read_table(stream, columns=columns, filters=filters).to_batches():
                yield from batch.to_pylist()
        else:
            for batch in pq.ParquetFile(stream).iter_batches(columns=columns):
                yield from batch.to_pylist()


def _queue(value):
    groups = []
    for row in value or ():
        unit, tech, amount = row.get("unitId"), row.get("techId"), row.get("unitCount")
        if unit is None or unit < 0:
            unit = row.get("refUnitId")
        if tech is not None and tech >= 0:
            groups.append(("tech", tech, 1))
        elif unit is not None and unit >= 0 and amount is not None and amount > 0:
            groups.append(("unit", unit, amount))
    return groups


def _unit(item):
    return 83 if item in refdata.villager_ids() or item == 293 else item


def _key(kind, item):
    return kind, _unit(item) if kind == "unit" else item


def _counts(groups):
    result = Counter()
    for kind, item, amount in groups:
        result[_key(kind, item)] += amount
    return result


def _read_extra(path, reference, *, fine=False) -> Row:
    import pyarrow.parquet as pq

    windows = dict(zip(reference.windows, reference.times))
    players, commands, queues, work, research_seen = defaultdict(dict), set(), defaultdict(dict), {}, set()
    with ZipFile(path) as archive:
        for row in _parquet_rows(archive, pq, "players", [WINDOW, "id", "civilization", "currentAge",
                                                         "population", "maxPop"]):
            if row["id"] is not None and row["id"] > 0 and row[WINDOW] in windows:
                players[row["id"]][row[WINDOW]] = row
        for row in _parquet_rows(archive, pq, "commands", [MODEL, "issuer", "worldTime", "objId", "unitIds"],
                                 filters=[(MODEL, "=", "cancelbuild")]):
            ids = [row["objId"], *(row["unitIds"] or [])]
            commands.update((row["issuer"], row["worldTime"], ident) for ident in ids if type(ident) is int)
        for row in _parquet_rows(archive, pq, "entities", [WINDOW, "id", "productionQueue", "currentProductionQueueAction"],
                                 filters=[("type", "=", 80), ("ownerId", ">", 0)]):
            window, ident = row[WINDOW], row["id"]
            if window not in windows or ident is None:
                continue
            groups = _queue(row["productionQueue"])
            if fine or groups:
                queues[ident][window] = groups
            seconds = (row["currentProductionQueueAction"] or {}).get("workDone")
            if groups and seconds is not None and isfinite(seconds) and seconds >= 0:
                work[ident, window] = seconds
        if fine:
            for row in _parquet_rows(archive, pq, "research-states", [WINDOW, "playerId", "researchId", "state"]):
                if row[WINDOW] in windows and row["state"] is not None:
                    research_seen.add((row["playerId"], row["researchId"]))
    return dict(players=players, cancelbuild=commands, queues=queues, work=work, research_seen=research_seen)


def _window(ref, t_ms):
    index = bisect_left(ref.times, t_ms)
    if 0 < index < len(ref.times) and ref.times[index] - ref.times[index - 1] <= 1100:
        return ref.windows[index]


def _window_changes(ref, data):
    """Reconoce finales por reinicio del trabajo y creación o estado 3 en la ventana."""
    births = defaultdict(list)
    for row in ref.entities.values():
        if row["type"] != 70 or row[CREATION] is None or row[CREATION] <= 0 or row["ownerId"] is None:
            continue
        item = row["refMasterId"] if row["refMasterId"] is not None and row["refMasterId"] >= 0 else row["masterId"]
        if item is None:
            continue
        if row["masterId"] in refdata.villager_ids():
            item = 83
        window = _window(ref, row[CREATION])
        if window is not None:
            births[row["ownerId"], _unit(item), window].append(row[CREATION])
    previous = {b: (a, ref.times[i]) for i, (a, b) in enumerate(zip(ref.windows, ref.windows[1:]))
                if ref.times[i + 1] - ref.times[i] <= 1100}
    candidates = defaultdict(list)
    changes: dict[tuple[int, int], Row] = {}
    for ident, samples in data["queues"].items():
        owner = ref.entities[ident]["ownerId"] if ident in ref.entities else None
        for window, after in samples.items():
            if window not in previous:
                continue
            prev, lo = previous[window]
            if prev not in samples:
                continue
            before = samples[prev]
            work = data["work"].get((ident, prev))
            next_work = data["work"].get((ident, window))
            reset = before and (not after or before[0][:2] != after[0][:2]
                                or (work is not None and next_work is not None and next_work < work))
            interval: Row = dict(owner=owner, before=before, after=after, work=work, lo=lo,
                                 complete=None, possible=None)
            changes[ident, window] = interval
            if reset:
                kind, item = _key(*before[0][:2])
                if kind == "tech":
                    time = ref.first_done.get((owner, item))
                    if time is not None and _window(ref, time) == window:
                        interval["complete"] = (kind, item, time, 1)
                else:
                    times = births.get((owner, item, window), ())
                    if times:
                        candidates[owner, item, window].append(interval)
                        interval["possible"] = (kind, item)
    for key, intervals in candidates.items():
        times = births[key]
        if len(intervals) == 1:
            interval = intervals[0]
            # Se conoce una finalización si las creaciones comparten instante y solo un productor reinicia.
            if len(set(times)) == 1:
                interval["complete"] = ("unit", key[1], times[0], len(times))
    return changes, births


def _group_losses(before, after, done, possible):
    """Brinda evidencia por grupo además de la variación neta por tipo de ítem."""
    old = [tuple(row[:2]) for row in before]
    new = [tuple(row[:2]) for row in after]
    same_order = old == new
    old_counts, new_counts = Counter(old), Counter(new)
    matched = {}
    for i, j, size in SequenceMatcher(None, old, new, autojunk=False).get_matching_blocks():
        matched.update((i + offset, j + offset) for offset in range(size))
    losses = Counter()
    for i, (kind, item, amount) in enumerate(before):
        key, raw = _key(kind, item), (kind, item)
        j = matched.get(i)
        if not same_order and (old_counts[raw] > 1 or new_counts[raw] > 1):
            continue
        if j is None and new_counts[raw] != 0:
            continue
        difference = amount - (after[j][2] if j is not None else 0)
        if i == 0 and key in (done, possible):
            difference -= 1
        if difference > 0:
            losses[i] = difference
    return losses


def _queue_checks(state, duplicates, ref, changes):
    adds = defaultdict(list)
    windows_with_adds = set()
    for order in state["orders"]:
        window = _window(ref, order["t_ms"])
        if window is not None and order["id"] is not None and type(order["amount"]) is int and order["amount"] > 0:
            for ident in order["building_ids"]:
                adds[ident, window, _key(order["kind"], order["id"])].append(order)
                windows_with_adds.add((ident, window))
    cancels = defaultdict(list)
    for row in state["cancellations"]:
        cancels[row["building_instance_id"], _window(ref, row["t_ms"])].append(row)
    cancelled_windows = set(cancels)
    precision, recall, count_admission = [], [], []
    for (ident, window), interval in changes.items():
        before, after, owner = interval["before"], interval["after"], interval["owner"]
        pre, post = _counts(before), _counts(after)
        completion = interval["complete"]
        # Las unidades de una pareja consumen una sola entrada.
        done = (completion[:2] if completion is not None else None)
        possibly_done = interval["possible"]
        certain_loss = Counter()
        maximum_loss = Counter()
        for key in pre.keys() | post.keys():
            delta = pre[key] - post[key]
            uncertain_front = possibly_done == key and done is None
            certain_loss[key] = max(0, delta - int(done == key or uncertain_front))
            maximum_loss[key] = max(0, delta - int(done == key)
                                    + sum(o["amount"] for o in adds.get((ident, window, key), ())))
        matched, matched_groups = Counter(), Counter()
        losses = _group_losses(before, after, done, possibly_done)
        pending = [[index, kind, item, n] for index, (kind, item, n) in enumerate(before)]
        remaining_completion = completion
        for cancel in sorted(cancels.pop((ident, window), []), key=lambda r: (r["t_ms"], r["seq"])):
            if remaining_completion is not None and remaining_completion[2] < cancel["t_ms"]:
                if pending and _key(*pending[0][1:3]) == done:
                    pending[0][3] -= 1
                    if not pending[0][3]:
                        pending.pop(0)
                remaining_completion = None
            slot = cancel["slot"]
            check = None
            if slot < len(pending):
                original, kind, item, _ = pending[slot]
                key = _key(kind, item)
                if losses[original] > matched_groups[original] or certain_loss[key] > matched[key]:
                    matched[key] += 1
                    matched_groups[original] += 1
                    pending[slot][3] -= 1
                    if not pending[slot][3]:
                        pending.pop(slot)
                    check = True
                elif maximum_loss[key] <= matched[key]:
                    check = False
            elif not before and (ident, window) not in windows_with_adds:
                check = False
            precision.append((cancel["player"], check))
        for group, n in losses.items():
            if group == 0:
                continue
            hits = min(n, matched_groups[group])
            recall.extend((owner, hit < hits) for hit in range(n))
        count_admission.append(((ident, window), (pre, post, done, possibly_done, matched)))
    precision.extend((row["player"], None) for rows in cancels.values() for row in rows)
    net = dict(count_admission)
    likely = {o["seq"] for o in duplicates["orders"] if "likely_rejected" in o}
    classifications = []
    for order in state["orders"]:
        if order["kind"] != "unit" or order["id"] is None or type(order["amount"]) is not int or order["amount"] <= 0:
            continue
        player = order["attributed_player"]["value"]
        window, key, targets = _window(ref, order["t_ms"]), _key("unit", order["id"]), order["building_ids"]
        enqueued = 0 if window is not None and targets else None
        for ident in targets:
            observed = net.get((ident, window))
            if len(adds.get((ident, window, key), ())) != 1 or observed is None or (ident, window) in cancelled_windows:
                enqueued = None
                break
            pre, post, done, possible, _ = observed
            if possible == key and done is None:
                enqueued = None
                break
            if enqueued is not None:
                enqueued += post[key] - pre[key] + int(done == key)
        amount = order["amount"]
        missing = amount - enqueued if enqueued is not None and 0 <= enqueued <= amount else None
        classifications.append((player, order["seq"] in likely, amount, missing))
    return precision, recall, classifications


def _age_truth(ref, data):
    ages = {}
    for player, rows in data["players"].items():
        windows = [w for w in ref.windows if w in rows and rows[w]["currentAge"] is not None]
        if not windows:
            continue
        initial = rows[windows[0]]["currentAge"]
        by_window = dict(zip(ref.windows, ref.times))
        for w in windows:
            current = rows[w]["currentAge"]
            for index, age in enumerate(idle.AGES[1:], 1):
                if current >= initial + index:
                    ages.setdefault((player, age), by_window[w])
    return ages


def _idle(replay, state, ref, data, ages) -> list[Row]:
    prod, research, _ = metrics.orders(replay)
    end = state["duration_ms"]
    times = {w: t for w, t in zip(ref.windows, ref.times) if t <= end}
    if len(times) < 2:
        return []
    # truth_idle define la misma ventana por edificio que usa el Idle TC del producto.
    first = {}
    for order in sorted(prod, key=lambda row: (row["t_ms"], row["seq"])):
        if order["category"] == "villager":
            for ident in order["building_ids"]:
                first.setdefault((order["player"], ident), order["t_ms"])
    present = {i: {w: len(q) for w, q in data["queues"].get(i, {}).items()} for _, i in first}
    truth = idle.truth_idle(present, first, times, ages)
    ages_input = []
    for (p, age), time in sorted(ages.items()):
        clicks = [o["t_ms"] for o in research if o["player"] == p and o["tech"] == age and o["t_ms"] <= time]
        ages_input.append(dict(player=p, age=age, arrival_ms=time, order_ms=max(clicks, default=None),
                               effective_start_ms=time - refdata.TC_SECONDS[age] * 1000))
    baseline = {(r["player"], r["age"]): r["idle_s"]
                for r in idle.primary(metrics.idle_tc(prod, research, ages_input, end, 1.0)[0])}
    trial = {(r["player"], r["age"]): r for r in v2.tc_idle(state)}
    comparison = []
    for player in sorted({p for p, _ in first}):
        if any(not (present[i].keys() & times.keys()) for p, i in first if p == player):
            continue
        if any((player, age) not in baseline or (player, age) not in trial for age in idle.AGES):
            continue
        for age in idle.AGES:
            key = player, age
            actual = truth.get(player, {}).get(age, 0.0)
            comparison.append(dict(player=player, age=age, truth=actual, baseline=baseline[key],
                                   estimate=trial[key]["idle_s"]["value"], unknown=trial[key]["unknown_s"]["value"]))
    return comparison



def _candidate_observations(effects, catalog, ref, data, changes, births, civs, ages, fine):
    results = {e["id"]: [] for e in effects}
    times = dict(zip(ref.windows, ref.times))
    completed = defaultdict(dict)
    for (player, tech), time in ref.first_done.items():
        completed[player][tech] = time
    for (ident, window), work in data["work"].items():
        building = ref.entities.get(ident)
        if building is None:
            continue
        player, time = building["ownerId"], times[window]
        queue = data["queues"][ident][window]
        if not queue:
            continue
        kind, raw_item, _ = queue[0]
        item = _key(kind, raw_item)[1]
        building_ids = (building["masterId"], building["refMasterId"])
        age = next((age for age in reversed(idle.AGES[1:]) if ages.get((player, age), float("inf")) <= time),
                   idle.AGES[0])
        techs = {t for t, end in completed[player].items() if end <= time}
        time_s = v1._nominal(catalog, kind, item)["value"]
        if time_s is None:
            continue
        for effect in effects:
            effect_type, condition = effect["type"], effect["condition"]
            factor = 1.0
            if effect_type in {"train_rate", "research_rate"}:
                if effect_type != ("train_rate" if kind == "unit" else "research_rate"):
                    continue
                team = {civs[player].casefold()} if player in civs else set()  # Todas las partidas fijadas son 1v1.
                factor, applied = pm.factor(
                    [effect], effect_type, item=item, civ=civs.get(player), team=team, age=age,
                    completed=techs, building=next((b for b in building_ids if b in condition["building_ids"]), None))
                if not applied:
                    continue
            elif effect_type == "units_per_entry":
                if kind != "unit" or item not in condition["item_ids"]:
                    continue
            elif effect_type == "free_unit_on_research":
                if (kind != "tech" or item not in condition["tech_ids"]
                        or (civs.get(player) or "").casefold() != condition["civ"].casefold()):
                    continue
            else:
                continue  # No hay candidatos de construcción en el registro inicial.
            results[effect["id"]].append(dict(player=player, fine=fine, work=work,
                                              baseline=time_s, modified=time_s / factor))
    finished_villagers = Counter((r["owner"], window) for (_, window), r in changes.items()
                                 if (done := r["complete"]) and done[:2] == ("unit", 83))
    for (ident, window), sample in changes.items():
        done, work = sample["complete"], sample["work"]
        if done is None or work is None:
            continue
        kind, item, finished, quantity = done
        player = sample["owner"]
        building = ref.entities.get(ident)
        if building is None:
            continue
        building_ids = (building["masterId"], building["refMasterId"])
        age = next((g for g in reversed(idle.AGES[1:]) if ages.get((player, g), float("inf")) <= sample["lo"]),
                   idle.AGES[0])
        techs = {t for t, end in completed[player].items() if end <= sample["lo"]}
        time_s = v1._nominal(catalog, kind, item)["value"]
        if time_s is None:
            continue
        duration = work + (finished - sample["lo"]) / 1000
        for effect in effects:
            effect_type, condition = effect["type"], effect["condition"]
            factor, yield_observed, yield_baseline, yield_modified = 1.0, None, None, None
            if effect_type in {"train_rate", "research_rate"}:
                if effect_type != ("train_rate" if kind == "unit" else "research_rate"):
                    continue
                team = {civs[player].casefold()} if player in civs else set()
                factor, applied = pm.factor(
                    [effect], effect_type, item=item, civ=civs.get(player), team=team, age=age,
                    completed=techs, building=next((b for b in building_ids if b in condition["building_ids"]), None))
                if not applied:
                    continue
            elif effect_type == "units_per_entry":
                if kind != "unit" or item not in condition["item_ids"]:
                    continue
                yield_observed, yield_baseline, yield_modified = quantity, 1, effect["value"]
            elif effect_type == "free_unit_on_research":
                if (kind != "tech" or item not in condition["tech_ids"]
                        or (civs.get(player) or "").casefold() != condition["civ"].casefold()):
                    continue
                # La producción ordinaria de un TC puede explicar el aldeano y oculta el efecto gratuito.
                if not finished_villagers[player, window]:
                    yield_observed = len(births.get((player, condition["unit_id"], window), ()))
                    yield_baseline, yield_modified = 0, effect["value"]
            else:
                continue
            results[effect["id"]].append(dict(player=player, fine=True, duration=duration,
                                              baseline=time_s, modified=time_s / factor, yield_observed=yield_observed,
                                              yield_baseline=yield_baseline, yield_modified=yield_modified))
    return results


def _capacity(state, ref, data):
    samples = {p: [row for row in state["production"] if row["player"] == p] for p in state["players"]}
    errors = []
    for player, rows in data["players"].items():
        series = samples.get(player, [])
        at = 0
        for window, time in zip(ref.windows, ref.times):
            if time > state["duration_ms"]:
                break
            actual = rows.get(window)
            if actual is None or actual["population"] is None or actual["maxPop"] is None or not series:
                continue
            while at + 1 < len(series) and series[at + 1]["t_ms"] <= time:
                at += 1
            estimate = series[at]["population_capacity"]["value"]
            errors.append((player, None if estimate is None else estimate - actual["population"] - actual["maxPop"]))
    return errors


def _stocks(state: Row, ref):
    checks = []
    for sample in state["sync"]["samples"]:
        time = sample["t_ms"]
        if not 0 <= time <= state["duration_ms"]:
            continue
        lo, hi = bisect_left(ref.times, time - 1500), bisect_right(ref.times, time + 500)
        third = min(2, 3 * time // max(1, state["duration_ms"])) + 1
        for player, signals in sample["players"].items():
            values = [ref.stock.get((w, int(player))) for w in ref.windows[lo:hi]]
            values = [v for v in values if v is not None]
            observed = signals["total_res"]["value"]
            checks.append((int(player), third, min(values) - 5 <= observed <= max(values) + 5
                           if values and observed is not None else None))
    return checks


def _checkpoints(states, reference):
    paired = {}
    for scenario, state in states.items():
        points, _ = p1._at_checkpoints(state, reference)
        for point in points:
            key = point["player"], point["t_ms"]
            paired.setdefault(key, dict(player=key[0], t_ms=key[1], truth=point["truth"], scenarios={}))
            paired[key]["scenarios"][scenario] = point["production"]
    return list(paired.values())


def _links(state: Row, ref, player=None):
    if player is not None:
        seqs = {r["seq"] for r in state["buildings"] if r["player"] == player}
        state = dict(state, entities=[e for e in state["entities"] if e["link"].get("build_seq") in seqs])
    a, b = p1._links(state, ref, "L1"), p1._links(state, ref, "L2")
    total = a["total_buildings"]
    if player is not None:
        maximum = state["initial_max_id"]["value"]
        total = sum(row["ownerId"] == player and maximum is not None and ident > maximum and row["type"] == 80
                    and row[CREATION] is not None and row[CREATION] > 0 and row[MODEL] == "BuildingEntity"
                    for ident, row in ref.entities.items())
    return Counter({**(a + b), "total_buildings": total})


def _construction(baseline, dynamic, ref):
    measured = []
    v1_buildings = {b["seq"]: b for b in baseline["buildings"] if b["estimated_finish_ms"]["value"] is not None}
    unknown = Counter()
    for player in baseline["players"]:
        sites = [b for b in dynamic["buildings"] if b["seq"] in v1_buildings and b["player"] == player]
        common = [b for b in sites if b["estimated_finish_ms"]["value"] is not None]
        unknown[player] = len(sites) - len(common)
        old, missed = p1._construction(dict(baseline, buildings=[v1_buildings[b["seq"]] for b in common]), ref)
        new, _ = p1._construction(dict(dynamic, buildings=common), ref)
        unknown[player] += missed
        measured.extend((player, a[0], b[0]) for a, b in zip(old, new))
    return measured, unknown


def _research(baseline, state, ref, data):
    future = defaultdict(list)
    for order in state["orders"]:
        if order["kind"] == "tech":
            future[order["attributed_player"]["value"], order["id"]].append(order["seq"])
    reorders = {(t["player"], t["id"], t["order_seq"]) for t in state["technologies"]
                if t["order_seq"] is not None and any(seq > t["order_seq"] for seq in future[t["player"], t["id"]])}
    cancelled: list[tuple[int, bool | None]] = []
    for row in state["technologies"]:
        key = row["player"], row["id"]
        if row.get("status") != "cancelled" or (*key, row["order_seq"]) in reorders:
            continue
        success = key not in ref.first_done if key in data["research_seen"] else None
        cancelled.append((row["player"], success))
    old = {}
    for tech in baseline["technologies"]:
        arrived = tech["arrival_ms"]["value"]
        old[tech["player"], tech["id"]] = arrived if arrived is not None else tech["estimated_finish_ms"]["value"]
    errors = []
    unknown = Counter()
    for key, truth in ref.first_done.items():
        if key not in future or key not in old:
            continue
        eligible = [t for t in state["technologies"] if (t["player"], t["id"]) == key
                    and t["order_ms"] is not None and t["order_ms"] <= truth
                    and t["estimated_finish_ms"]["value"] is not None]
        previous = old[key]
        if eligible and previous is not None:
            arrived = eligible[-1]["arrival_ms"]["value"]
            estimate = arrived if arrived is not None else eligible[-1]["estimated_finish_ms"]["value"]
            errors.append((key[0], (previous - truth) / 1000, (estimate - truth) / 1000))
        else:
            unknown[key[0]] += 1
    return cancelled, errors, unknown


def _build_checks(state, ref, data):
    producer, cancelled = [], []
    for order in state["orders"]:
        building = order["building_type"]
        if building is None:
            continue
        for ident in order["building_ids"]:
            entity = ref.entities.get(ident)
            truth = (entity["masterId"], entity["refMasterId"]) if entity is not None else (None, None)
            check = (entity is not None and entity["type"] == 80 and any(
                v1.same_building_family(building, AGE_VARIANTS.get(actual or 0, actual)) for actual in truth)) if any(
                         actual is not None and actual >= 0 for actual in truth) else None
            producer.append((order["attributed_player"]["value"], check))
    for site in state["buildings"]:
        row = site.get("cancelled")
        if row is not None:
            key = site["player"], row["value"], row["instance_id"]
            cancelled.append((site["player"], key in data["cancelbuild"]))
    return producer, cancelled


def _evaluate(root, prefix, catalog, candidates):
    recording, coarse_path, fine_path = p1._inputs(root, prefix)
    replay = parse_replay(recording)
    if not replay["meta"]["usable"] or replay["meta"]["game_build"] not in (None, p1.SAGE_BUILD):
        raise ValueError(f"{prefix} requiere una grabación utilizable del build de referencia.")
    initial = initial_objects.read(recording)
    sync = sync_samples.read(recording)
    commands = queue_commands.read(recording)
    start = perf_counter()
    baseline = v1.build(replay, catalog, initial, sync)
    seconds_v1 = perf_counter() - start
    maximum = baseline["initial_max_id"]["value"]
    coarse = p1.read_reference(coarse_path, maximum, state=baseline, fine=True)
    coarse_data = _read_extra(coarse_path, coarse)
    civs = {player: refdata.civ(rows[min(rows, key=lambda w: w)]["civilization"])
            for player, rows in coarse_data["players"].items() if rows}
    options: _EngineInputs = {"commands": commands, "civs": {p: name for p, name in civs.items() if name is not None}}
    start = perf_counter()
    state = v2.build(replay, catalog, initial, sync, **options)
    seconds_v2 = perf_counter() - start
    duplicate = v2.build(replay, catalog, initial, sync, duplicate_rule=True, **options)
    scenarios = {
        "v1": baseline, "v2": state, "duplicates": duplicate,
        "without_modifiers": v2.build(replay, catalog, initial, sync, modifiers=False, **options),
        "without_cancellations": v2._build(replay, catalog, initial, sync, cancellations=False, **options),
        "without_id_order": v2.build(replay, catalog, initial, sync, id_order_bound=False, **options),
    }
    blackwood = any(o["id"] == 2579 for o in state["orders"] if o["kind"] == "unit")
    if blackwood:
        scenarios["without_blackwood"] = v2._build(replay, catalog, initial, sync,
                                                    exclude_effects=("blackwood_pair",), **options)
    raw: Row = dict(prefix=prefix, players=state["players"], fine=fine_path is not None, blackwood=blackwood,
               points=_checkpoints(scenarios, coarse), capacity=_capacity(state, coarse, coarse_data),
               timings=dict(v1=seconds_v1, v2=seconds_v2), layout=state["command_coverage"],
               cancellation_precision=[], cancellation_recall=[], duplicate_checks=[], construction=[],
               research_cancel=[], research_finish=[], construction_unknown={}, research_unknown={}, stocks=[], idle=[],
               candidates={e["id"]: [] for e in candidates})
    fine = None
    reference = coarse
    if fine_path is not None:
        research_union = dict(state, technologies=state["technologies"] + baseline["technologies"])
        fine = p1.read_reference(fine_path, maximum, state=research_union, fine=True)
        fine_data = _read_extra(fine_path, fine, fine=True)
        reference = replace(fine, entities=coarse.entities | fine.entities)
        changes, births = _window_changes(reference, fine_data)
        raw["cancellation_precision"], raw["cancellation_recall"], raw["duplicate_checks"] = _queue_checks(
            state, duplicate, fine, changes)
        dynamic = v2.build(replay, catalog, initial, sync, dynamic_builders=True, **options)
        raw["construction"], raw["construction_unknown"] = _construction(baseline, dynamic, fine)
        raw["research_cancel"], raw["research_finish"], raw["research_unknown"] = _research(baseline, state, fine, fine_data)
        raw["stocks"] = _stocks(state, fine)
        ages = _age_truth(fine, fine_data)
        raw["candidates"] = _candidate_observations(candidates, catalog, reference, fine_data, changes, births, civs, ages, True)
        end = max((t for t in fine.times if t <= state["duration_ms"]), default=0)
        replay_window = dict(replay, meta=dict(replay["meta"], duration_ms=end),
                             events=[e for e in replay["events"] if e["t_ms"] <= end])
        if end > 0:
            # El mismo horizonte corta ambos modelos. La lectura completa conserva la alineación por seq.
            idle_state = v2._build(dict(replay, meta=dict(replay["meta"], duration_ms=end)), catalog, initial, sync,
                                   arrivals_override=ages, **options)
            raw["idle"] = _idle(replay_window, idle_state, fine, fine_data, ages)
    else:
        ages = _age_truth(coarse, coarse_data)
        raw["candidates"] = _candidate_observations(candidates, catalog, coarse, coarse_data, {}, {}, civs, ages, False)
    raw["producer_checks"], raw["construction_cancel"] = _build_checks(state, reference, coarse_data)
    raw["links"] = {str(p): {"v1": _links(baseline, reference, p), "v2": _links(state, reference, p)}
                    for p in state["players"]}
    raw["links"]["all"] = {"v1": _links(baseline, reference), "v2": _links(state, reference)}
    details = dict(duration_ms=state["duration_ms"], game_build=replay["meta"]["game_build"],
                   end_confirmed=replay["meta"]["end_confirmed"], fine_reference=fine is not None,
                   inputs=dict(recording_sha256=p1._sha256(recording), export60_sha256=p1._sha256(coarse_path),
                               export1s_sha256=p1._sha256(fine_path) if fine_path is not None else None))
    return raw, details



def _numbers(raw, key, player=None):
    return [row[1:] for match in raw for row in match[key] if player is None or row[0] == player]


def _points(raw, player):
    return [p for match in raw for p in match["points"] if player is None or p["player"] == player]


def _value_at(point, scenario, group, key):
    return point["scenarios"].get(scenario, {}).get("groups", {}).get(group, {}).get(key, {}).get("value")


def _calibration_terms(point, scenario, group):
    sim = _value_at(point, scenario, group, "simulated")
    row = point["scenarios"].get(scenario, {})
    lower = (row.get("lower_bound_villagers", {}).get("value") if group == "villager" else
             0 if row.get("lower_bound_units", {}).get("value") is not None else None)
    return (lower, sim - lower) if lower is not None and sim is not None else None


def fit_alpha(points, scenario, group):
    """Mínimos cuadrados sin intercepto adicional, sobre el tramo simulado por encima de la cota."""
    data = [(terms[1], point["truth"][group] - terms[0])
            for point in points if (terms := _calibration_terms(point, scenario, group)) is not None]
    denominator = sum(x * x for x, _ in data)
    return dict(n=len(data), alpha=sum(x * y for x, y in data) / denominator if denominator else None)


def _error_pairs(points, group, baseline, scenario, alpha=None):
    paired = []
    for point in points:
        before = _value_at(point, baseline, group, "estimated")
        if alpha is None:
            after = _value_at(point, scenario, group, "estimated")
        else:
            terms = _calibration_terms(point, scenario, group)
            after = terms[0] + alpha * terms[1] if terms is not None else None
        if before is not None and after is not None:
            truth = point["truth"][group]
            paired.append((before - truth, after - truth))
    return paired


def _paired(data, ratio, *, median_gate=False, strict=False) -> Row:
    before, after = (p1._stats([row[i] for row in data]) for i in range(2))
    decision = None
    if data:
        decision = after["mae"] < before["mae"] * ratio if strict else after["mae"] <= before["mae"] * ratio
        if median_gate:
            decision = decision and after["median_abs"] <= before["median_abs"]
    return dict(n=len(data), baseline=before, estimate=after, **{"pass": decision})


def _check(decisions, threshold):
    return p1._precision([row[0] for row in decisions], threshold)


def _paired_production(raw, player, baseline, scenario, ratios, *, coefficients=None, strict=False,
                       count="villager", evaluation=False, required=6, groups=GROUPS):
    points = _points(raw, player)
    alphas = {group: coefficients[group]["alpha"] if coefficients is not None else None for group in groups}

    def errors(points, group):
        if coefficients is not None and alphas[group] is None:
            return []
        return _error_pairs(points, group, baseline, scenario, alphas[group])

    metrics_by_group = {}
    for group in groups:
        metrics_by_group[group] = result = _paired(errors(points, group), ratios[group], strict=strict)
        result["unknown"] = len(points) - result["n"]
    comparisons = {}
    for match in raw:
        test_points = _points([match], player)
        comparisons[match["prefix"]] = _paired([pair for g in groups if count in (g, "total")
                                                for pair in errors(test_points, g)], 1, strict=True)["pass"]
    decision = p1._all(row["pass"] for row in metrics_by_group.values())
    better = sum(x is True for x in comparisons.values())
    compared = sum(x is not None for x in comparisons.values())
    if evaluation:
        decision = p1._all((decision, better >= required if compared == len(raw) else None))
    if strict:
        decision = p1._all((decision, p1._all(comparisons.values())))
    return dict(n=sum(r["n"] for r in metrics_by_group.values()), groups=metrics_by_group, better_games=better,
                compared_games=compared, improvement_by_game=comparisons, scenario=scenario, baseline=baseline,
                **{"pass": decision})


def _bounds(points, *, upper=False) -> Row:
    outputs: dict[str, Row] = {}
    for group in GROUPS if upper else ("units", "villagers"):
        old, new, truth = [], [], []
        for point in points:
            base = point["scenarios"].get("v1", {})
            state = point["scenarios"].get("v2", {})
            if upper:
                value = state.get("groups", {}).get(group, {}).get("ordered_max", {}).get("value")
                actual = point["truth"][group]
                if value is not None:
                    new.append(value)
                    truth.append(actual)
            else:
                key = "lower_bound_" + group
                value = state.get(key, {}).get("value")
                previous = base.get(key, {}).get("value")
                actual = point["truth"]["villager"] if group == "villagers" else sum(point["truth"].values())
                if value is not None and previous is not None:
                    new.append(value)
                    old.append(previous)
                    truth.append(actual)
        violations = sum(v < a if upper else v > a for v, a in zip(new, truth))
        rate = RATIO(violations, len(truth))
        coverage = [v / a for v, a in zip(new, truth) if a > 0]
        previous_coverage = [v / a for v, a in zip(old, truth) if a > 0]
        comparison = median(coverage) if coverage else None
        previous_comparison = median(previous_coverage) if previous_coverage else None
        decision = rate <= 0.005 if rate is not None else None
        if not upper:
            decision = p1._all((decision, comparison > previous_comparison if comparison is not None
                                 and previous_comparison is not None else None))
        outputs[group] = dict(n=len(truth), unknown=len(points) - len(truth), violations=violations, violation_rate=rate,
                              median_bound_over_truth=comparison, v1_median_bound_over_truth=previous_comparison,
                              **{"pass": decision})
    return dict(n=sum(r["n"] for r in outputs.values()), groups=outputs,
                **{"pass": p1._all(r["pass"] for r in outputs.values())})


def _duplicates(raw, player):
    checks = _numbers(raw, "duplicate_checks", player)
    unknown = sum(amount for _, amount, missing in checks if missing is None)
    measured = [(predicted, amount, missing) for predicted, amount, missing in checks if missing is not None]
    hit = sum(missing for predicted, _, missing in measured if predicted)
    flagged = sum(amount for predicted, amount, _ in measured if predicted)
    rejected = sum(missing for _, _, missing in measured)
    n = sum(amount for _, amount, _ in measured)
    return dict(n=n, orders=len(measured), unknown=unknown, unknown_fraction=RATIO(unknown, n + unknown),
                unknown_orders=len(checks) - len(measured), rejected_units=rejected, flagged_units=flagged,
                true_positives=hit, precision=RATIO(hit, flagged), recall=RATIO(hit, rejected))


def _candidates(raw, player) -> Row:
    results: dict[str, Row] = {}
    for effect in sorted({key for match in raw for key in match["candidates"]}):
        rows = [r for match in raw for r in match["candidates"][effect] if player is None or r["player"] == player]
        work = [r for r in rows if "work" in r]
        finish = [r for r in rows if "duration" in r]
        yields = [r for r in finish if r["yield_observed"] is not None]
        scores = {}
        for scenario in ("baseline", "modified"):
            work_ok = sum(r["work"] <= r[scenario] + 0.6 for r in work)
            differences = [r[scenario] - r["duration"] for r in finish]
            yields_ok = sum(r["yield_observed"] == r[f"yield_{scenario}"] for r in yields)
            scores[scenario] = dict(work_n=len(work), work_within=RATIO(work_ok, len(work)),
                                    completion_s=p1._stats(differences, 1), yield_n=len(yields),
                                    yield_exact=RATIO(yields_ok, len(yields)))
        modified = scores["modified"]
        decision = modified["work_within"] >= 0.99 if len(work) >= 10 else None
        if any(r["fine"] for r in work):
            completion = modified["completion_s"]["within_threshold"]
            decision = p1._all((decision, completion >= 0.99 if completion is not None else None))
        results[effect] = dict(n=len(work), **scores, **{"pass": decision})
    return dict(n=sum(r["n"] for r in results.values()), effects=results,
                **{"pass": p1._all(r["pass"] for r in results.values())})


def _idle_result(raw, player, *, full_evaluation=False):
    by_age, totals, unknown = defaultdict(list), [], 0.0
    for match in raw:
        by_player = defaultdict(list)
        for row in match["idle"]:
            if player is None or row["player"] == player:
                entry = row["baseline"] - row["truth"], row["estimate"] - row["truth"]
                by_age[row["age"]].append(entry)
                by_player[row["player"]].append(entry)
                unknown += row["unknown"]
        for rows in by_player.values():
            totals.append((sum(a for a, _ in rows), sum(b for _, b in rows)))

    def compare(rows):
        result = _paired(rows, 0.8)
        if rows:
            result["pass"] = result["pass"] and abs(result["estimate"]["bias"]) < abs(result["baseline"]["bias"])
        return result

    result = compare(totals)
    result["by_age"] = {age: compare(by_age[age]) for age in idle.AGES}
    result["unknown_tc_seconds"] = unknown
    if full_evaluation and len(totals) != 4:
        result["pass"] = None
    return result


def _summarize(raw, fits, *, chosen="v2", player=None, evaluation=False) -> dict[str, Row]:
    def checks(key, threshold):
        return _check(_numbers(raw, key, player), threshold)

    points = _points(raw, player)
    precision = checks("cancellation_precision", 0.95)
    recall = checks("cancellation_recall", 0.90)
    h11 = dict(n=precision["n"], precision=precision, recall=recall, **{"pass": p1._all((precision["pass"], recall["pass"]))})
    link_scores = {scenario: p1._link_result(sum(
        (m["links"].get("all" if player is None else str(player), {}).get(scenario, Counter()) for m in raw),
        Counter()), 0.98) for scenario in ("v1", "v2")}
    old_coverage, coverage = (link_scores[name]["coverage"] for name in ("v1", "v2"))
    h13 = dict(n=link_scores["v2"]["n"], **link_scores,
               **{"pass": p1._all((link_scores["v2"]["pass"], coverage > old_coverage
                                  if old_coverage is not None and coverage is not None else None))})
    h15 = _paired_production(raw, player, "v1", "v2", dict(villager=0.9, military=1.0), evaluation=evaluation)
    h16 = _paired_production(raw, player, "v2", "duplicates", dict.fromkeys(GROUPS, 0.95), count="total",
                             evaluation=evaluation)
    h17 = _paired_production(raw, player, chosen, chosen, dict.fromkeys(GROUPS, 0.9), coefficients=fits[chosen],
                             count="total", evaluation=evaluation)
    h18 = _paired_production([m for m in raw if m["blackwood"]], player, "without_blackwood", "v2",
                             {"military": 1.0}, count="military", strict=True, groups=("military",))
    h21 = _paired(_numbers(raw, "construction", player), 0.9, median_gate=True)
    h21["unknown"] = sum(sum(n for p, n in match["construction_unknown"].items() if player is None or p == player)
                         for match in raw)
    tech_cancel = checks("research_cancel", 0.95)
    tech_finish = _paired(_numbers(raw, "research_finish", player), 1)
    tech_finish["unknown"] = sum(sum(n for p, n in match["research_unknown"].items() if player is None or p == player)
                                for match in raw)
    h23 = dict(n=tech_cancel["n"], cancelled=tech_cancel, completion=tech_finish,
               **{"pass": p1._all((tech_cancel["pass"], tech_finish["pass"]))})
    capacities = _numbers(raw, "capacity", player)
    h24 = p1._stats([error for (error,) in capacities if error is not None], 10)
    h24["unknown"] = len(capacities) - h24["n"]
    h24["pass"] = h24["median_abs"] <= 5 and h24["within_threshold"] >= 0.80 if h24["n"] else None
    stocks = _numbers(raw, "stocks", player)
    thirds: dict[str, Row] = {str(i): p1._precision([check for third, check in stocks if third == i], 0.9)
                             for i in range(1, 4)}
    h25 = dict(n=sum(t["n"] for t in thirds.values()), thirds=thirds,
               **{"pass": p1._all(t["pass"] for t in thirds.values())})
    return {
        "H11": h11, "H12": checks("producer_checks", 0.99), "H13": h13, "H14": _bounds(points),
        "H15": h15, "H16": h16, "H17": h17, "H18": h18, "H19": _bounds(points, upper=True),
        "H20": _candidates(raw, player), "H21": h21, "H22": checks("construction_cancel", 0.95),
        "H23": h23, "H24": h24, "H25": h25, "H26": _idle_result(raw, player, full_evaluation=evaluation),
    }


def _extras(raw):
    points = _points(raw, None)
    unknown = {}
    for scenario in SCENARIOS:
        unknown[scenario] = {}
        for group in GROUPS:
            missing = sum(_value_at(point, scenario, group, "estimated") is None for point in points)
            unknown[scenario][group] = dict(n=len(points), unknown=missing, fraction=RATIO(missing, len(points)))
    return dict(duplicate_rule_against_admission=_duplicates(raw, None), unknown_production=unknown,
                ablation={scenario: _paired_production(raw, None, "v2", scenario, dict.fromkeys(GROUPS, 1))
                          for scenario in SCENARIOS if scenario.startswith("without_")},
                compute_seconds={scenario: dict(total=sum(r["timings"][scenario] for r in raw), n=len(raw))
                                 for scenario in ("v1", "v2")})


def _partition(raw, metadata, fits, chosen, evaluation=False):
    return dict(
        aggregate=_summarize(raw, fits, chosen=chosen, evaluation=evaluation),
        matches={m["prefix"]: dict(**metadata[m["prefix"]], command_coverage=m["layout"],
                                   hypotheses=_summarize([m], fits, chosen=chosen), diagnostics=_extras([m]),
                                   players={str(p): dict(hypotheses=_summarize([m], fits, chosen=chosen, player=p),
                                                         duplicate_rule_against_admission=_duplicates([m], p))
                                            for p in m["players"]})
                 for m in raw},
        diagnostics=_extras(raw))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sage", type=Path)
    parser.add_argument("catalog", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        root = args.sage.resolve()
        if p1._private_data(root):
            raise ValueError("La carpeta SAGE apunta a datos privados.")
        output = p1.output_path(args.output)
        catalog = knowledge.load_folder(args.catalog)
        candidates = [effect for effect in pm.registry(catalog) if effect["status"] == pm.CANDIDATE]
        development, metadata = _evaluate(root, DEVELOPMENT, catalog, candidates)
        fits = {scenario: {g: fit_alpha(development["points"], scenario, g) for g in GROUPS}
                for scenario in ("v2", "duplicates")}
        evaluation, details = [], {DEVELOPMENT: metadata}
        for prefix in EVALUATION:
            match, details[prefix] = _evaluate(root, prefix, catalog, candidates)
            evaluation.append(match)
        duplicate_gate = _paired_production(evaluation, None, "v2", "duplicates", dict.fromkeys(GROUPS, 0.95),
                                            count="total", evaluation=True)
        chosen = "duplicates" if duplicate_gate["pass"] is True else "v2"
        result = dict(
            versions=dict(python=platform.python_version(), pyarrow=version("pyarrow"), mgz=version("mgz"),
                          refdata=refdata.dataset_id(), algorithms=[v1.VERSION, v2.VERSION], catalog=catalog.id,
                          sage_game_build=p1.SAGE_BUILD, catalog_build=catalog.data["build"],
                          catalog_build_matches=catalog.data["build"] == p1.SAGE_BUILD, idle_tc=metrics.IDLE_TC_VERSION),
            protocol=dict(dataset="Siewart/sage", snapshot="may2026", fine_revision="4a5f43317d1afec1e49a0c6950cf10b09abc0f58",
                          sample="Arabia 1v1, ELO 2100–2300", checkpoints_ms=p1.STEP_MS, fine=sorted(FINE),
                          prior_exposure=dict(cancellation_lists=["01864", "02280"], known_violations=["02684"]),
                          h11="queue_loss_with_admission_bounds_and_reference_completions",
                          h16="admission_measured_in_unambiguous_windows",
                          h20="reference_queue_work_and_identifiable_finishes", h26="fine_reference_age_arrivals",
                          calibration_training=DEVELOPMENT, calibration_baseline=chosen, unknown="reported_and_excluded"),
            thresholds=THRESHOLDS, modifiers=pm.registry(catalog), calibration=fits,
            development=_partition([development], details, fits, chosen),
            evaluation=_partition(evaluation, details, fits, chosen, evaluation=True))
        p1.write_new(output, json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2) + "\n")
    except OSError:
        parser.exit(1, "No se pudo leer una entrada de SAGE o crear una salida nueva.\n")
    except (ValueError, KeyError):
        parser.exit(1, "No se pudo validar el esquema de entrada o la ruta de salida.\n")


if __name__ == "__main__":
    main()
