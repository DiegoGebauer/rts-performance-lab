"""Actividad táctica experimental a partir de destinos y objetivos ordenados."""

from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, replace
from math import dist, hypot, isfinite
from typing import Any

from ..duel import is_confirmed_duel
from ..ingest.initial_objects import RESOURCE_CATEGORIES, town_centers
from ..knowledge import refdata
from . import exposure, game_state_v2, military, resources, spatial, tactical_review, threat
from .tactical_review import windows

SCHEMA = "tactical.experimental/1"
ALGORITHM_VERSION = 2
CONTACT_SIGNAL = "hostile_target/1"
ACTIONS = {"MOVE", "ORDER", "PATROL", "DE_ATTACK_MOVE", "ATTACK_GROUND"}
CONTACT = ("hostile_target", "near_enemy_building", "near_enemy_economy")
FORTIFICATIONS = spatial.FORTIFICATIONS
ECONOMY = set(resources.CAMP_TYPES) | {50}
LIMITATIONS = ("ordered_destinations_only", "entity_labels_reconstructed", "initial_resources_only")
# Resultado de la validación en SAGE build 175278 (docs/tactical_engine.md). "failed": no alcanzó el criterio de
# precisión fijado antes de evaluar. "not_validated": sin referencia que permita comprobarlo.
VALIDATION = dict.fromkeys((
    "forward_fortification", "fortification_exposure", "early_aggression", "defensive_response", "counter_activity",
    "reinforcement", "target_shift", "withdrawal", "multi_front",
), "not_validated") | dict.fromkeys(
    ("contact_candidate", "economic_pressure_candidate", "building_pressure_candidate"), "failed")
MOMENT_WEIGHTS = dict(hostile_target=3, economy=2, building=2, new_fortification=2, response=1, production_change=0.5)
Row = dict[str, Any]


@dataclass(frozen=True)
class Options:
    radius: float = 10
    gap_ms: int = 30_000
    distance: float = 20
    reuse: bool = True
    hostile_target: bool = True
    proximity: bool = True
    military_only: bool = False
    entity_rules: int = 1


FROZEN_VARIANTS = {
    CONTACT_SIGNAL: Options(radius=10, gap_ms=30_000, distance=20, reuse=True, hostile_target=True,
                            proximity=False, military_only=False),
}
PAIR_EVENT_TYPES = {"counter_activity", "target_shift", "multi_front"}


def _zone(point, player, bases, rivals):
    return spatial._geometry(point, bases.get(player), bases.get(rivals.get(player)))[2:]


def target_class(ident, player, rival, entities):
    entity = entities.get(ident)
    if entity is None:
        return "unknown"
    owner, kind = entity["owner"]["value"], entity["class"]["value"]
    if owner == rival:
        return "enemy_" + kind if kind in {"building", "villager", "military"} else "enemy_unknown"
    return "own" if owner == player else "gaia" if owner == 0 else "unknown"


def _inputs(rows, active):
    items = []
    for row in rows:
        if row["player"] not in active:
            continue
        base = {k: row[k] for k in ("player", "seq", "t_ms")}
        if row["action"] == "BUILD":
            items.append(dict(base, kind="building", id=row["building_id"], x=row["x"], y=row["y"]))
        elif row["action"] == "RESEARCH":
            items.append(dict(base, kind="tech", id=row["p"].get("technology_id")))
    return items


def _deposit_bounds(deposits):
    for deposit in deposits:
        xs, ys = ([obj[axis] for obj in deposit["members"]] for axis in ("x", "y"))
        yield min(xs), max(xs), min(ys), max(ys), deposit


def _nearest_deposit(point, candidates):
    x, y = point
    best, best_distance = None, float("inf")
    for left, right, bottom, top, deposit in candidates:
        if hypot(max(left - x, 0, x - right), max(bottom - y, 0, y - top)) > best_distance:
            continue
        distance = resources.deposit_distance(point, deposit)
        if distance < best_distance:
            best_distance = distance
            best = dict(id=deposit["id"], type=deposit["type"], distance=distance, evidence="estimated")
    return best


def _signals(order, options):
    signals = []
    if options.hostile_target and order["target_class"].startswith("enemy_"):
        signals.append("hostile_target")
    if options.proximity:
        building = order["nearest_enemy_building"]
        if building is not None and building["distance"] <= options.radius:
            signals.append("near_enemy_building")
        economy = order["nearest_enemy_deposit"], order["nearest_enemy_economy_build"]
        if any(x is not None and x["distance"] <= options.radius for x in economy):
            signals.append("near_enemy_economy")
    if order["zone"] == "forward":
        signals.append("in_enemy_zone")
    return signals


def _orders(rows, base_rows, initial, deposits, builds, bases, rivals, entities, selections, options):
    sites: dict[int, list[Row]] = defaultdict(list)
    economy: dict[int, list[Row]] = defaultdict(list)
    for obj in initial:
        if obj["owner"] in rivals and obj["object_id"] in spatial.TC_IDS and obj["class_id"] == 80:
            sites[obj["owner"]].append(dict(x=obj["x"], y=obj["y"], building_id=obj["object_id"],
                                           t_ms=0, seq=None, entity_id=obj["instance_id"]))
    for player, base in base_rows.items():
        if not sites[player] and base["header"] is not None:
            x, y = base["header"]
            sites[player].append(dict(x=x, y=y, building_id=None, t_ms=0, seq=None))
    cursor = 0
    orders = []
    deposit_cache: dict[tuple, Row | None] = {}
    for row in rows:
        p, seq = row["player"], row["seq"]
        if row["action"] not in ACTIONS or p not in rivals or seq not in selections:
            continue
        while cursor < len(builds) and spatial.chronology(builds[cursor]) <= spatial.chronology(row):
            building = builds[cursor]
            if building["point"] is not None and building["repeat_of_seq"] is None:
                sites[building["player"]].append(building)
                if building["building_id"] in ECONOMY:
                    economy[building["player"]].append(building)
            cursor += 1
        group = selections[seq]
        ids = group["ids"]
        classes = sorted({entities[i]["class"]["value"] for i in ids})
        point = spatial.position((row.get("x"), row.get("y")))
        rival = rivals[p]
        ratio, zone = _zone(point, p, bases, rivals)
        deposit = None
        if point is not None:
            key = (rival, point)
            if key not in deposit_cache:
                deposit_cache[key] = _nearest_deposit(point, deposits[rival])
            deposit = deposit_cache[key]
        target = row.get("target_id")
        near = spatial._near(point, sites[rival], radius=None)
        if near and near["seq"] is None:
            near.update(initial_tc=True)
        order = dict(seq=seq, player=p, t_ms=row["t_ms"], action=row["action"], point=point,
                     waypoints=[pt for wp in row.get("waypoints", ()) if (pt := spatial.position(wp)) is not None],
                     group=group["group"], ids=ids, classes=classes, ids_source=row["ids_source"],
                     target_id=target if type(target) is int and target > 0 else None,
                     target_class=target_class(target, p, rival, entities), ratio=ratio, zone=zone,
                     nearest_enemy_building=near, nearest_enemy_deposit=deposit,
                     nearest_enemy_economy_build=spatial._near(point, economy[rival], radius=None),
                     evidence="reconstructed", geometry_evidence="estimated")
        order["signals"] = _signals(order, options)
        orders.append(order)
    return orders


def cluster(rows, gap_ms, distance, *, by_player=True) -> list[Row]:
    """Une al centroide elegible más cercano. Cada fila entra una sola vez."""
    active: dict[int | None, list[Row]] = defaultdict(list)
    result: list[Row] = []
    for row in rows:
        point = row["point"]
        if point is None:
            continue
        start, end = row["start_ms"], row["end_ms"]
        key = row["player"] if by_player else None
        recent = active[key] = [g for g in active[key] if start - g["end_ms"] <= gap_ms]
        closest: Row | None = None
        best = float("inf")
        for group in recent:
            delta = dist(point, group["point"])
            if delta < best and delta <= distance:
                closest, best = group, delta
        if closest is None:
            closest = dict(start_ms=start, end_ms=end, point=point, rows=[], player=key)
            recent.append(closest)
            result.append(closest)
        items = closest["rows"]
        count = len(items)
        closest["point"] = tuple((old * count + new) / (count + 1) for old, new in zip(closest["point"], point))
        closest["end_ms"] = max(closest["end_ms"], end)
        items.append(row)
    return result


def episode_clusters(orders, options, *, advance=False) -> list[Row]:
    rows = []
    for order in orders:
        signals = _signals(order, options)
        eligible = (order["ratio"] is not None and order["ratio"] > 0.5) if advance else bool(set(CONTACT) & set(signals))
        if eligible:
            rows.append(dict(order, signals=signals, start_ms=order["t_ms"], end_ms=order["t_ms"]))
    return [g for g in cluster(rows, options.gap_ms, options.distance)
            if len(g["rows"]) >= 2 or any("hostile_target" in o["signals"] for o in g["rows"])]


def _episode_rows(orders, options, bases, rivals, entities):
    by_group: dict[str, list[Row]] = defaultdict(list)
    for order in orders:
        if order["zone"] == "home":
            by_group[order["group"]].append(order)
    result = []
    for i, group in enumerate(episode_clusters(orders, options), 1):
        rows, p = group["rows"], group["player"]
        members = sorted({ident for o in rows for ident in o["ids"]})
        groups = sorted({o["group"] for o in rows})
        returns = [o for g in groups for o in by_group[g]
                   if spatial.chronology(rows[-1]) < spatial.chronology(o)
                   and o["t_ms"] - group["end_ms"] <= military.GROUP_GAP_MS]
        count = Counter(s for o in rows for s in o["signals"])
        contradicting = []
        if any(o["t_ms"] - group["end_ms"] <= 30_000 for o in returns):
            contradicting.append("ordered_destinations_back_home")
        if all(entities[j]["class"]["value"] == "unknown" for j in members):
            contradicting.append("all_selected_classes_unknown")
        if not count["hostile_target"]:
            contradicting.append("no_identified_hostile_target")
        targets = {o["target_id"]: o["target_class"] for o in rows if o["target_id"] is not None}
        ratio, zone = _zone(group["point"], p, bases, rivals)
        result.append(dict(group, id=f"ep-{i}", radius=max(dist(group["point"], o["point"]) for o in rows),
                           ratio=ratio, zone=zone, groups=groups, entities=members, units=[entities[j] for j in members],
                           targets=[dict(id=j, classification=targets[j]) for j in sorted(targets)],
                           signals=dict(sorted(count.items())), supporting=sorted(count), contradicting=contradicting,
                           evidence="estimated", returns=sorted(returns, key=spatial.chronology)))
    return result


def _event(kind, claim, base, *, target=None, supporting=(), contradicting=(), limitations=(), **extra):
    return dict(type=kind, claim=claim, evidence="reconstructed" if claim == "order_pattern"
                and "hostile_target" in supporting else "estimated", validation=VALIDATION[kind],
                player=base["player"], start_ms=base["start_ms"], end_ms=base["end_ms"], zone=base["zone"],
                point=base["point"], entities=base.get("entities", []), target=target,
                supporting=list(supporting), contradicting=list(contradicting),
                limitations=[*LIMITATIONS, *limitations], algorithm_version=ALGORITHM_VERSION, **extra)


def _episode_evidence(ep):
    return dict(episode=ep["id"], contradicting=ep["contradicting"], target=ep["targets"],
                order_seqs=[r["seq"] for r in ep["rows"]])


def _episode_events(episodes, orders, builds, inputs, rivals, options, entities):
    events = []
    clicks = {}
    for row in inputs:
        if row["kind"] == "tech" and row["id"] == spatial.CASTLE:
            clicks.setdefault(row["player"], spatial.chronology(row))
    response_rows = sorted(orders +
                           [b for b in builds if b["role"] in FORTIFICATIONS and b["repeat_of_seq"] is None
                            and b["point"] is not None], key=spatial.chronology)
    responses = windows(response_rows)
    for i, ep in enumerate(episodes):
        p, rival = ep["player"], rivals[ep["player"]]
        signals, targets = ep["signals"], ep["targets"]
        kinds = {t["classification"] for t in targets}
        town_center = any(
            (b := order["nearest_enemy_building"]) is not None
            and (b.get("initial_tc") or b["building_id"] in spatial.TC_IDS)
            and "near_enemy_building" in order["signals"]
            for order in ep["rows"]
        ) or any(t["classification"] == "enemy_building" and t["id"] in entities
                 and entities[t["id"]].get("initial_type") in spatial.TC_IDS for t in targets)
        common = _episode_evidence(ep)

        events.append(_event("contact_candidate", "order_pattern", ep, supporting=ep["supporting"], **common))
        for kind, signal, target_kind in (("economic", "near_enemy_economy", "enemy_villager"),
                                          ("building", "near_enemy_building", "enemy_building")):
            support = ([signal] if signal in signals else []) + ([target_kind] if target_kind in kinds else [])
            if support:
                extras = dict(town_center=town_center) if kind == "building" else {}
                events.append(_event(f"{kind}_pressure_candidate", "order_pattern", ep,
                                     supporting=support, **common, **extras))

        def hypothesis(kind, support, **extra):
            events.append(_event(kind, "hypothesis", ep, supporting=[support],
                                 limitations=("heuristic_association",), **common, **extra))

        if p in clicks and spatial.chronology(ep["rows"][0]) < clicks[p]:
            hypothesis("early_aggression", "before_castle_research_order")
        if ep["returns"]:
            hypothesis("withdrawal", "same_group_home_destinations",
                       related_seqs=[r["seq"] for r in ep["returns"]])
        start, end = ep["start_ms"], ep["end_ms"]
        response = [r for r in responses(start, start + 90_000)
                    if r["player"] == rival and spatial.chronology(r) > spatial.chronology(ep["rows"][0])
                    and r["point"] is not None and dist(ep["point"], r["point"]) <= options.radius]
        if response:
            hypothesis("defensive_response", "nearby_rival_orders", related_player=rival,
                       related_seqs=[r["seq"] for r in response],
                       related_fortifications=[r["seq"] for r in response if "building_id" in r])
        seen: set[int] = set()
        seen_groups: set[str] = set()
        additions: set[int] = set()
        for row in ep["rows"]:
            current = set(row["ids"])
            if current & seen or row["group"] in seen_groups:
                additions.update(j for j in current - seen if entities[j]["class"]["value"] == "military")
            seen.update(current)
            seen_groups.add(row["group"])
        if additions:
            hypothesis("reinforcement", "new_military_ids_in_active_episode", added_entities=sorted(additions))
        for j in range(i + 1, len(episodes)):
            other = episodes[j]
            if other["start_ms"] > end + 120_000:
                break
            if other["player"] == rival:
                if other["ratio"] is not None and other["ratio"] > 0.5:
                    hypothesis("counter_activity", "rival_episode_in_attacker_half", related_episode=other["id"])
                continue
            separation = dist(ep["point"], other["point"])
            if separation > 20 and set(ep["groups"]).intersection(other["groups"]):
                hypothesis("target_shift", "same_group_distant_episodes", related_episode=other["id"])
            if separation > 30 and other["start_ms"] <= end:
                hypothesis("multi_front", "overlapping_distant_episodes", related_episode=other["id"])
    return events


def _deduplicate(events, moments):
    # Los pares multiplicaban el peso del centroide de los momentos del algoritmo 1.
    by_key: dict[tuple[str, str], Row] = {}
    remap = {}
    result = []
    for event in events:
        ident = event["id"]
        if event["type"] not in PAIR_EVENT_TYPES:
            result.append(event)
            remap[ident] = ident
            continue
        key = event["episode"], event["type"]
        if key not in by_key:
            merged = {k: v for k, v in event.items() if k != "related_episode"}
            merged["related_episodes"] = []
            by_key[key] = merged
            result.append(merged)
        merged = by_key[key]
        merged["related_episodes"].append(event["related_episode"])
        remap[ident] = merged["id"]
    for moment in moments:
        moment["events"] = list(dict.fromkeys(remap[ident] for ident in moment["events"]))
    return result


def _variant_report(name, options, episodes, baseline, version):
    events = []
    for ep in episodes:
        event = _event("contact_candidate", "order_pattern", ep, supporting=ep["supporting"],
                       id=f"{name}:{ep['id']}", **_episode_evidence(ep))
        event.update(validation="not_validated", algorithm_version=version)
        events.append(event)
    baseline_orders, variant_orders = (
        {order["seq"] for ep in items for order in ep["rows"]} for items in (baseline, episodes))
    return dict(status="frozen_unvalidated", options=asdict(options), events=events,
                comparison=dict(baseline=len(baseline_orders), variant=len(variant_orders),
                                shared_orders=len(baseline_orders & variant_orders),
                                baseline_only_orders=len(baseline_orders - variant_orders),
                                variant_only_orders=len(variant_orders - baseline_orders)))


def _fortifications(inputs, builds, players, catalog, table, build_id, resource_map, bases, rivals):
    range_catalog = catalog if catalog is not None and catalog.schema >= 4 else None
    sites = threat.build(inputs, players, range_catalog, table, game_build=build_id)["sites"]
    index = exposure.InitialResources(resource_map, bases, players)
    by_seq = {b["seq"]: b for b in builds}
    events, areas = [], []
    known_sites = {s["seq"] for s in sites}
    for row in builds:
        ident = row["building_id"]
        if (row["role"] in FORTIFICATIONS and row["seq"] not in known_sites
                and row["repeat_of_seq"] is None and row["point"] is not None):
            reach, minimum = (threat._stat(range_catalog, ident, k) for k in ("range", "min_range"))
            sourced = reach is not None and minimum is not None and reach >= minimum
            sites.append(dict(seq=row["seq"], t_ms=row["t_ms"], point=row["point"], building_id=ident,
                              family=row["role"], garrison_dependent=False,
                              nominal=dict(status="source" if sourced else "unknown",
                                           range=reach if sourced else None, min_range=minimum if sourced else None,
                                           source=range_catalog.id if range_catalog is not None else None)))
        if row["role"] in FORTIFICATIONS and row["label"] == "forward" and row["repeat_of_seq"] is None:
            base = dict(player=row["player"], start_ms=row["t_ms"], end_ms=row["t_ms"],
                        zone=row["zone"], point=row["point"])
            events.append(_event("forward_fortification", "geometric", base,
                                 target=dict(build_seq=row["seq"], building_id=row["building_id"]),
                                 supporting=["spatial_forward_build_order"], limitations=["ordered_site_only"]))
    nominal = (table or {}).get(str(build_id), {}).get("nominal", {})
    for site in sorted(sites, key=spatial.chronology):
        row = by_seq[site["seq"]]
        if row["point"] is None:
            continue
        p, now = row["player"], row["t_ms"]
        base = dict(player=p, start_ms=now, end_ms=now, zone=row["zone"], point=row["point"])
        target = dict(build_seq=row["seq"], building_id=row["building_id"])
        fortified = site["family"] in threat.FORTIFICATIONS
        if site["nominal"]["range"] is None:
            stat = nominal.get(str(site["building_id"]), {})
            reach, minimum = stat.get("range"), stat.get("min_range")
            if (all(type(n) in (float, int) and isfinite(n) for n in (reach, minimum))
                    and 0 <= minimum <= reach and stat.get("source")):
                site = dict(site, nominal=dict(stat, status="source"))
        area = threat.area_at(site, now, "nominal", footprint=False)
        if area["status"] != "ok":
            continue
        areas.append(dict(area, player=p, t_ms=now, seq=row["seq"], building_id=row["building_id"]))
        if not fortified:
            continue
        hits = index.group_hits(index.covered(area) or ())
        rival_side = "b" if p == players[0] else "a"
        for ident, members in sorted(hits.items()):
            deposit = index.groups[ident]
            if deposit["territory"] != rival_side or deposit["type"] not in resources.DEPOSIT_LINK:
                continue
            point = (deposit["x"], deposit["y"])
            events.append(_event("fortification_exposure", "geometric", dict(base, point=point,
                                 zone=_zone(point, p, bases, rivals)[1]),
                                 target=dict(target, deposit=ident, resource_type=deposit["type"]),
                                 supporting=["initial_deposit_in_nominal_range"],
                                 limitations=["ordered_site_only", "nominal_range_only"],
                                 covered_members=sorted(members)))
    return events, areas


def _production_context(replay, rows, initial, catalog, requests):
    by_seq = {}
    for row in rows:
        action = row["action"]
        if action == "DE_QUEUE":
            by_seq[row["seq"]] = dict(action=action, player=row["player"], queue=row["queue"])
        elif action in {"SPECIAL", "UNGARRISON"}:
            raw = dict(action=action, object_ids=row["ids"])
            if action == "SPECIAL" and row["order_id"] == 4:
                raw["cancel"] = dict(building_ids=row["ids"], slot=row["slot"], player=row["player"])
            by_seq[row["seq"]] = raw
    commands = dict(status="ok", actions=len(replay["events"]), by_seq=by_seq, layout_mismatch={})
    # La simulación recibe los campos validados, incluso cuando mgz marcó ERROR.
    valid = {r["seq"]: r for r in rows}
    events = []
    for e in replay["events"]:
        row = valid.get(e["seq"])
        if row is None:
            events.append(dict(e, action="ERROR", p={}))
            continue
        payload = dict(e["p"], object_ids=row["ids"])
        for k in ("x", "y", "building_id", "target_id"):
            if k in row:
                payload[k] = row[k]
        events.append(dict(e, p=payload, action=row["action"], player=row["player"]))
    civs = {p["number"]: p["civ"] for p in replay["players"] if p.get("civ") is not None}
    state = game_state_v2.build(dict(replay, events=events), catalog, initial, commands=commands, civs=civs)
    orders = {o["seq"]: o for o in state["orders"]}
    previous = {}
    result = []
    for row in requests:
        order = orders.get(row["seq"])
        line, p = row["line"], row["player"]
        if order is None or line is None:
            continue
        if p in previous and previous[p] != line:
            result.append(dict(t_ms=row["t_ms"], seq=row["seq"], player=p, type="requested_line_change",
                               unit_id=order["ordered_id"], line=line, evidence="estimated"))
        previous[p] = line
    cancels = {row["seq"]: row for row in state["cancellations"] if row["status"] == "matched"}
    for seq, row in sorted(cancels.items()):
        item = row["item"]["value"]
        result.append(dict(t_ms=row["t_ms"], seq=seq, player=row["player"], type="queue_removal",
                           unit_id=item["id"] if item["kind"] == "unit" else None, evidence="estimated"))
    return sorted(result, key=spatial.chronology)


def _moments(events, context, activities, bases, players) -> list[Row]:
    nearby_context, nearby_activity = windows(context), windows(activities)
    results = []
    for i, group in enumerate(cluster(events, 30_000, 25, by_player=False), 1):
        rows = group["rows"]
        types = {r["type"] for r in rows}
        participants = sorted({r["player"] for r in rows})
        signals = set()
        if any("hostile_target" in e["supporting"] for e in rows):
            signals.add("hostile_target")
        for event, signal in (("economic_pressure_candidate", "economy"), ("building_pressure_candidate", "building"),
                              ("defensive_response", "response")):
            if event in types:
                signals.add(signal)
        margin = group["start_ms"] - 30_000, group["end_ms"] + 30_000
        context_rows = [row for row in nearby_context(*margin) if row["player"] in participants]
        if context_rows or any(row["player"] in participants for row in nearby_activity(*margin)):
            signals.add("production_change")
        if (types & {"forward_fortification", "fortification_exposure"}
                or any(r.get("related_fortifications") for r in rows)):
            signals.add("new_fortification")
        point = group["point"]
        zone = resources.territory({p: spatial.distance(point, bases[p]) for p in players}, players)
        results.append(dict(id=f"moment-{i}", start_ms=group["start_ms"], end_ms=group["end_ms"], point=point,
                            players=participants, zone=zone, events=[r["id"] for r in rows],
                            signals=sorted(signals), score=sum(MOMENT_WEIGHTS[s] for s in sorted(signals)),
                            production_context=context_rows, evidence="estimated"))
    chosen: list[Row] = []
    while results and len(chosen) < 5:
        def rank(moment):
            overlap = any(m["zone"] == moment["zone"] and abs(m["start_ms"] - moment["start_ms"]) < 120_000
                          for m in chosen)
            return moment["score"] * (0.5 if overlap else 1)

        best = max(results, key=rank)
        chosen.append(dict(best, ranking_score=rank(best)))
        results.remove(best)
    return chosen


def build(replay: Row, commands: Row, initial: Row | None, catalog=None, *, options=None, until=None, reference_duel=False,
          threat_table=None, include_context=True) -> dict:
    """Contrato puro. reference_duel se reserva a una fuente independiente de participantes."""
    options = options or Options()
    version = 3 if options.entity_rules == 2 else ALGORITHM_VERSION
    meta = replay["meta"]
    build_id = meta.get("game_build")
    if catalog is not None and (build_id is None or catalog.data.get("build") != build_id):
        catalog = None
    players = sorted({p["number"] for p in replay["players"]})
    duration = meta.get("duration_ms", max((e["t_ms"] for e in replay["events"]), default=0))
    if until is not None:
        duration = min(duration, until)
    validation = dict(status="not_validated_for_this_configuration", reference_build=175278,
                      evaluated_configuration="tactical/2 + hostile_target/1")
    result: Row = dict(schema=SCHEMA, algorithm_version=version, state="unsupported", reason="not_duel",
                       options=asdict(options), duration_ms=duration, orders=[], episodes=[], events=[], moments=[],
                       review_options=asdict(tactical_review.OPTIONS), review_moments=[], variants={}, unit_names={},
                       contact=dict(signal=CONTACT_SIGNAL, event_ids=[], validation=dict(validation, precision=0.92, recall=0.88)),
                       review=dict(config="review/1", episodes="primary", suggestions=5, claim="review_suggestion",
                                   validation=dict(validation, evaluated_configuration="tactical/2 + review/1",
                                                   top5_damage_precision=0.89)),
                       players=[dict(number=p["number"], civilization=p.get("civ"))
                                for p in sorted(replay["players"], key=lambda p: p["number"])],
                       game_build=build_id, catalog_id=catalog.id if catalog is not None else None)
    if len(players) != 2 or not (reference_duel or is_confirmed_duel(meta.get("mode"), len(players))):
        return result
    result["reason"] = "command_stream_unavailable"
    if commands.get("status") != "ok" or commands["actions"] != len(replay["events"]):
        return result
    all_events, all_commands = replay["events"], commands
    if until is not None:
        events = [e for e in replay["events"] if e["t_ms"] <= until]
        selected = {e["seq"] for e in events}
        commands = dict(commands, actions=len(events), by_seq={k: v for k, v in commands["by_seq"].items() if k in selected},
                        layout_mismatch=dict(sorted(Counter(
                            r["action"] for r in commands.get("unrecognized", ()) if r["seq"] in selected).items())))
        replay = dict(replay, events=events, meta=dict(meta, duration_ms=duration),
                      chat=[(t, d) for t, d in replay.get("chat", ()) if t <= until])
    initial = initial or {}
    objects = initial.get("objects", []) if initial.get("status") == "ok" else []
    # La exclusión de DELETE consulta MOVE en toda la partida aunque la vista tenga un corte.
    entity_events, entity_commands = ((all_events, all_commands) if options.entity_rules == 2 else
                                      (replay["events"], commands))
    inferred = military.infer(entity_events, entity_commands, objects, catalog, players=replay["players"],
                              reuse=options.reuse, rules=options.entity_rules, until=until)
    rows, entities = inferred["rows"], inferred["entities"]
    if not rows and any(not r.get("layout_mismatch") for r in commands["by_seq"].values()):
        return result
    for obj in objects:
        entities[obj["instance_id"]]["initial_type"] = obj["object_id"]
    rivals = dict(zip(players, reversed(players)))
    rows = [r for r in rows if r["player"] in rivals]
    inputs = _inputs(rows, rivals)
    nomad = initial.get("start") == "nomad"
    centers = town_centers(objects) if nomad else town_centers(objects) or initial.get("positions", {})
    geometry: Row = spatial.analyze(inputs, players=players, duel=True, town_centers=centers)
    base_data: Row = geometry["bases"]
    base_rows: dict[int, Row] = base_data.get("players", {})
    if geometry["reason"] == "no_build_orders" and all(spatial.position(centers.get(p)) is not None for p in players):
        base_rows = {p: dict(header=centers[p], used=centers[p]) for p in players}
        base_data = dict(source="header", players=base_rows)
    elif geometry["reason"] == "no_build_orders" and nomad:
        base_rows = {p: dict(header=None, estimated=None, used=None) for p in players}
        base_data = dict(source="unknown", players=base_rows)
    bases = {p: spatial.position(base_rows.get(p, {}).get("used")) for p in players}
    result["reason"] = "base_unknown"
    if not nomad and any(base is None for base in bases.values()):
        return result
    resource_map = resources.build(objects, centers if nomad else bases, inputs, players=players,
                                   category_source=initial.get("category_source")) if objects else None
    deposits = (resource_map or {}).get("deposits", [])
    enemy_deposits = {p: list(_deposit_bounds(d for d in deposits if d["territory"] == side))
                      for p, side in zip(players, ("a", "b"))}
    buildings = [dict(row, point=spatial.position((row["x"], row["y"]))) for row in geometry["rows"]]
    grouped = military.groups(rows, entities, military_only=options.military_only)
    orders = _orders(rows, base_rows, objects, enemy_deposits, buildings, bases, rivals, entities,
                     grouped["by_seq"], options)
    episodes = _episode_rows(orders, options, bases, rivals, entities)
    events = _episode_events(episodes, orders, buildings, inputs, rivals, options, entities)
    fort_events, areas = _fortifications(inputs, buildings, players, catalog, threat_table, build_id,
                                         resource_map, bases, rivals)
    events.extend(fort_events)
    events.sort(key=lambda e: (e["start_ms"], e["end_ms"], e["player"], e["type"]))
    for i, event in enumerate(events, 1):
        event.update(id=f"event-{i}", algorithm_version=version)
    context = (_production_context(replay, rows, initial, catalog, inferred["requests"])
               if catalog is not None and include_context else [])
    # Puntúa cambios de lo pedido y órdenes de quitar de la cola aun sin simulación.
    activity = [r for r in rows if r["action"] == "SPECIAL" and r.get("order_id") == 4]
    previous = {}
    for request in inferred["requests"]:
        p = request["player"]
        line = request["line"]
        if line is not None:
            if p in previous and previous[p] != line:
                activity.append(request)
            previous[p] = line
    activity.sort(key=spatial.chronology)
    moments = _moments(events, context, activity, bases, players)
    events = _deduplicate(events, moments)
    review = tactical_review.build(episodes, events, context, activity, LIMITATIONS)
    variants = {}
    for name, frozen in FROZEN_VARIANTS.items():
        variant = replace(frozen, entity_rules=options.entity_rules)
        variant_orders, variant_entities = orders, entities
        if (variant.reuse, variant.military_only) != (options.reuse, options.military_only):
            source = military.infer(entity_events, entity_commands, objects, catalog, players=replay["players"],
                                    reuse=variant.reuse, rules=variant.entity_rules, until=until)
            variant_rows = [r for r in source["rows"] if r["player"] in rivals]
            variant_entities = source["entities"]
            variant_groups = military.groups(variant_rows, variant_entities, military_only=variant.military_only)
            variant_orders = _orders(variant_rows, base_rows, objects, enemy_deposits, buildings, bases, rivals,
                                     variant_entities, variant_groups["by_seq"], variant)
        variant_episodes = _episode_rows(variant_orders, variant, bases, rivals, variant_entities)
        variants[name] = _variant_report(name, variant, variant_episodes, episodes, version)
    result["contact"]["event_ids"] = [event["id"] for event in variants[CONTACT_SIGNAL]["events"]]
    if build_id == 175278 and options == Options() and until is None and include_context:
        for name in ("contact", "review"):
            result[name]["validation"]["status"] = "independent_sample"
    families = {entity["family"]["value"] for entity in entities.values() if entity["family"]["value"] is not None}
    result.update(state="ok", reason=None, bases=base_data, map_size=initial.get("map_size"),
                  header_validated=meta.get("header_validated"), initial_validation=initial.get("validation"),
                  buildings=buildings, ranges=areas, entities=entities, groups=grouped["groups"], orders=orders,
                  episodes=[dict({k: v for k, v in ep.items() if k not in {"rows", "returns"}},
                                 order_seqs=[r["seq"] for r in ep["rows"]]) for ep in episodes],
                  events=events, moments=moments, review_moments=review, variants=variants,
                  unit_names={ident: refdata.obj(ident) for ident in sorted(families)},
                  resources=None if resource_map is None else [
                      {k: o[k] for k in ("x", "y", "category", "evidence")} for o in resource_map["objects"]
                      if o["category"] in RESOURCE_CATEGORIES],
                  coverage=dict(reused_selections=sum(r["ids_source"] == "reused" for r in rows),
                                unrecovered_selections=sum(r["ids_source"] == "unknown" for r in rows),
                                orders_with_unknown_class=sum("unknown" in o["classes"] for o in orders),
                                unknown_entities=sum(e["class"]["value"] == "unknown" for e in entities.values()
                                                     if e["first_selection"] is not None),
                                military_orders=len(orders), layout_mismatch=commands["layout_mismatch"]))
    return result
