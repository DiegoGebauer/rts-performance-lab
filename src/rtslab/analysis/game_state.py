"""Reconstrucción experimental del estado a partir de comandos y tiempos nominales."""

from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from math import isfinite
from typing import Any

from ..events.parse import age_arrivals
from ..ingest.start_positions import TC_IDS
from ..knowledge import refdata

VERSION = 1
TC_FAMILY = TC_IDS | {621}
POSITION_TOLERANCE = 0.01
QUEUE = {"DE_QUEUE", "QUEUE", "MULTIQUEUE"}
PRODUCTION = QUEUE | {"RESEARCH"}
FUNCTIONAL = PRODUCTION | {"BUY", "SELL"}
UNIT_SELECTION = {"MOVE", "ORDER", "FOLLOW", "PATROL", "STANCE", "FORMATION", "STOP",
                  "ATTACK_GROUND", "BUILD", "WALL"}
EXCLUDED_SELECTION = FUNCTIONAL | {"GATHER_POINT", "DE_MULTI_GATHERPOINT", "TOWN_BELL",
                                    "UNGARRISON", "BACK_TO_WORK"}
GROUPS = ("villager", "military")
# Resultado de scripts/validate_game_state_sage.py (docs/game_state_engine.md). La referencia es otro build.
VALIDATION = dict(
    reference_build=175278, links_L1="validated", links_L2="validated", functional_use="validated",
    lower_bound_units="validated", lower_bound_villagers="validated", villager_estimate="validated",
    military_estimate="validated", ordered_as_upper_bound=dict(villager="validated", military="rejected"),
    construction_estimate="validated_two_games", technology_estimate="validated_two_games",
    queue_research_scenario="rejected", implied_by_successor="validated_two_games", sync="rejected")
Row = dict[str, Any]


def _value(value, evidence, reason=None, **details) -> Row:
    return dict(value=value, evidence=evidence, **({"reason": reason} if reason else {}), **details)


def _unknown(reason, **details) -> Row:
    return _value(None, "unknown", reason, **details)


def _instance(value):
    return type(value) is int and 0 <= value < 1_000_000


def _point(payload):
    point = (payload.get("x"), payload.get("y"))
    return list(point) if all(isinstance(v, (int, float)) and isfinite(v) for v in point) else None


def same_position(a, b):
    return a is not None and b is not None and all(abs(x - y) <= POSITION_TOLERANCE for x, y in zip(a, b))


def same_building_family(a, b):
    return a is not None and b is not None and (a == b or (a in TC_FAMILY and b in TC_FAMILY))


def _nominal(catalog, kind, ident):
    if catalog is None:
        return _unknown("catalog_unavailable")
    if ident is not None:
        fact = catalog.fact(kind, ident, "time_s")
        if isinstance(fact.value, (int, float)) and isfinite(fact.value) and fact.value >= 0:
            return _value(fact.value, "estimated")
        return _unknown("nominal_duration_unavailable", catalog_status=fact.status)
    return _unknown("missing_type_id")


def _catalog_rules(catalog):
    producers: dict[tuple[str, int], set[int]] = defaultdict(set)
    prerequisites: dict[int, set[int]] = defaultdict(set)
    if catalog is None:
        return producers, prerequisites
    for civ in catalog.data.get("rules", {}).values():
        for kind in ("unit", "tech"):
            for ident, row in civ.get(kind, {}).items():
                building = row.get("building")
                if building is not None:
                    producers[kind, int(ident)].add(building)
                if kind != "tech" or not (req := row.get("requires")):
                    continue
                prior = req["id"] if req["kind"] == "tech" else None
                if req["kind"] == "unit":
                    prior = catalog.data.get("upgrade_techs", {}).get(str(req["id"]), {}).get("id")
                if prior is not None and prior != int(ident):
                    prerequisites[int(ident)].add(prior)
    return producers, prerequisites


def _event_rows(replay) -> list[Row]:
    return [dict(seq=e["seq"], t_ms=e["t_ms"], player=e["player"], action=e["action"],
                 ids=list(dict.fromkeys(i for i in e["p"].get("object_ids") or [] if _instance(i))),
                 target=e["p"].get("target_id") if _instance(e["p"].get("target_id")) else None,
                 point=_point(e["p"]), p=e["p"])
            for e in sorted(replay["events"], key=lambda e: (e["t_ms"], e["seq"]))]


def _ref(event):
    return dict(t_ms=event["t_ms"], seq=event["seq"], action=event["action"],
                player=event["player"], evidence="observed")


def _building_orders(events, catalog):
    buildings: dict[int, Row] = {}
    for event in events:
        if event["action"] != "BUILD":
            continue
        building_id = event["p"].get("building_id")
        nominal = _nominal(catalog, "building", building_id)
        n = max(1, len(event["ids"]))
        estimate = (_value(event["t_ms"] + nominal["value"] * 3000 / (n + 2), "estimated")
                    if nominal["value"] is not None else _unknown(nominal["reason"]))
        buildings[event["seq"]] = dict(seq=event["seq"], player=event["player"],
                                       building_id=building_id, point=event["point"], builders=n,
                                       ordered=_ref(event), nominal_time_s=nominal, estimated_finish_ms=estimate)
    return buildings


def _positional_links(events, buildings, maximum):
    """Descarta todos los extremos de un conflicto sin resolverlo por orden de llegada."""
    candidates: dict[int, dict[int, Row]] = defaultdict(dict)
    previous: list[Row] = []
    for event in events:
        target = event["target"]
        if target is not None and target > maximum and event["point"] is not None:
            site = next((b for b in reversed(previous) if same_position(b["point"], event["point"])), None)
            if site is not None:
                candidates[target].setdefault(site["seq"], event)
        if event["action"] == "BUILD":
            previous.append(buildings[event["seq"]])
    conflicts = {i: "different_build_orders" for i, matches in candidates.items() if len(matches) > 1}
    per_site: dict[int, list[int]] = defaultdict(list)
    for ident, matches in candidates.items():
        if ident not in conflicts:
            per_site[next(iter(matches))].append(ident)
    for seq, ids in per_site.items():
        if len(ids) > 1 and buildings[seq]["building_id"] not in TC_FAMILY:
            conflicts.update((ident, "multiple_instance_ids") for ident in ids)

    # El ID que se ve de un TC puede ser posterior a su cimentación.
    ordered = sorted((i, next(iter(rows))) for i, rows in candidates.items()
                     if i not in conflicts and buildings[next(iter(rows))]["building_id"] not in TC_FAMILY)
    for pairs, sign in ((ordered, 1), (reversed(ordered), -1)):
        frontier = float("-inf")
        for ident, seq in pairs:
            if seq * sign < frontier:
                conflicts[ident] = "instance_build_order_conflict"
            frontier = max(frontier, seq * sign)
    return {ident: _link("L1", seq, event)
            for ident, matches in candidates.items() if ident not in conflicts
            for seq, event in matches.items()}, conflicts


def _link(rule, seq, event):
    return dict(build_seq=seq, rule=rule, evidence="reconstructed", reference=_ref(event))


def _order_type(event):
    kind = "tech" if event["action"] == "RESEARCH" else "unit"
    return kind, event["p"].get("technology_id" if kind == "tech" else "unit_id")


def _producer_links(events, buildings, maximum, links, conflicts, producers):
    occupied: dict[int, set[int]] = defaultdict(set)
    for ident, link in links.items():
        occupied[link["build_seq"]].add(ident)
    used = {ident for event in events if event["action"] in FUNCTIONAL for ident in event["ids"]}
    anchors = sorted(i for i, link in links.items() if buildings[link["build_seq"]]["building_id"] not in TC_FAMILY)
    unresolved: dict[int, str] = {}
    for event in events:
        if event["action"] not in PRODUCTION or event["player"] is None:
            continue
        families = producers.get(_order_type(event), ())
        for ident in event["ids"]:
            if ident <= maximum or ident in links or ident in conflicts:
                continue
            if not families:
                unresolved[ident] = "producer_family_unavailable"
                continue
            index = bisect_left(anchors, ident)
            before = links[anchors[index - 1]]["build_seq"] if index else -1
            after = links[anchors[index]]["build_seq"] if index < len(anchors) else float("inf")
            candidates = []
            for seq, b in buildings.items():
                if seq >= event["seq"] or b["player"] != event["player"]:
                    continue
                kind = b["building_id"]
                if not any(same_building_family(kind, family) for family in families):
                    continue
                if kind in TC_FAMILY:
                    if occupied[seq] & used:
                        continue
                elif occupied[seq] or not before < seq < after:
                    continue
                candidates.append(seq)
            if len(candidates) != 1:
                unresolved[ident] = "ambiguous_producer" if candidates else "no_producer_candidate"
                continue
            seq = candidates[0]
            links[ident] = _link("L2", seq, event)
            occupied[seq].add(ident)
            if buildings[seq]["building_id"] not in TC_FAMILY:
                anchors.insert(index, ident)
            unresolved.pop(ident, None)
    return unresolved


def _entities(events, initial_rows, maximum, links, conflicts, unresolved, catalog, enable_l2):
    referenced: dict[int, Row] = defaultdict(lambda: dict(first=None, last=None, selectors={}))
    unit_first: dict[int, dict[int, int]] = defaultdict(dict)
    villager_first: dict[int, dict[int, int]] = defaultdict(dict)
    excluded = set(links)
    functional, deleted = {}, {}
    for event in events:
        ref = _ref(event)
        ids, target, player, action = (event[k] for k in ("ids", "target", "player", "action"))
        for ident in dict.fromkeys(ids + ([target] if target is not None else [])):
            item = referenced[ident]
            item["first"] = item["first"] or ref
            item["last"] = ref
        for ident in ids:
            if player is not None:
                referenced[ident]["selectors"].setdefault(player, ref)
                if action in UNIT_SELECTION:
                    unit_first[ident].setdefault(player, event["t_ms"])
                    if action in {"BUILD", "WALL"}:
                        villager_first[ident].setdefault(player, event["t_ms"])
            if action in EXCLUDED_SELECTION:
                excluded.add(ident)
            if action in FUNCTIONAL:
                functional.setdefault(ident, ref)
            if action == "DELETE":
                deleted.setdefault(ident, ref)

    entities = []
    for ident in sorted(set(referenced) | set(initial_rows)):
        refs = referenced[ident]
        obj = initial_rows.get(ident)
        initial = _value(False, "reconstructed") if maximum is not None and ident > maximum else _unknown(
            "initial_objects_unavailable" if maximum is None else "absent_from_initial_registry")
        if obj is not None:
            initial = _value(True, "observed", t_ms=0, owner=obj.get("owner"),
                             type_id=obj.get("object_id"), point=_point(obj))
        role = _unknown("entity_role_unresolved")
        if obj is not None and obj.get("class_id") in (70, 80):
            role = _value("building" if obj["class_id"] == 80 else "unit", "observed")
        elif ident in links or ident in functional:
            role = _value("building", "reconstructed")
        elif ident in unit_first and ident not in excluded:
            role = _value("unit", "corroborated")
        if ident in conflicts:
            link = _unknown(conflicts[ident], status="conflict")
        elif ident in links:
            link = links[ident]
        else:
            reason = ("initial_objects_unavailable" if maximum is None else
                      "not_above_initial_max" if ident <= maximum else
                      unresolved.get(ident) or ("catalog_unavailable_for_L2" if enable_l2 and catalog is None
                                               else "no_link_evidence"))
            link = _unknown(reason)
        entities.append(dict(id=ident, initial=initial, role=role, link=link,
                             first_reference=refs["first"] or _unknown("no_command_reference"),
                             last_reference=refs["last"] or _unknown("no_command_reference"),
                             selectors=list(refs["selectors"].values())))
    bounds: dict[int, dict[str, list[int]]] = defaultdict(lambda: defaultdict(list))
    if maximum is not None:
        for label, source in (("units", unit_first), ("villagers", villager_first)):
            for ident, by_player in source.items():
                if ident > maximum and ident not in excluded:
                    for player, t_ms in by_player.items():
                        bounds[player][label].append(t_ms)
    return entities, bounds, functional, deleted


def _transition(transitions, kind, state, evidence, when, **context):
    transitions.append(dict(kind=kind, state=state, t_ms=when, evidence=evidence, **context))


def _building_timeline(buildings, links, functional, deleted, transitions, maximum):
    per_site: dict[int, list[int]] = defaultdict(list)
    for ident, link in links.items():
        per_site[link["build_seq"]].append(ident)
    for seq, b in buildings.items():
        ids = sorted(per_site[seq])
        contexts = dict(player=b["player"], seq=seq, id=b["building_id"])
        b["instance_ids"] = (_value(ids, "reconstructed") if ids else
                             _unknown("initial_objects_unavailable" if maximum is None else "no_instance_link"))
        ordered, estimate = b["ordered"]["t_ms"], b["estimated_finish_ms"]["value"]
        _transition(transitions, "building", "ordered", "observed", ordered, **contexts)
        observations = {}
        for action, rows in (("corroborated_complete", functional), ("delete_ordered", deleted)):
            matches = [(rows[i]["seq"], i) for i in ids if i in rows and rows[i]["seq"] > seq]
            if not matches:
                observations[action] = _unknown("no_linked_command" if ids else "no_instance_link")
                continue
            _, ident = min(matches)
            ref = rows[ident]
            evidence = "corroborated" if action == "corroborated_complete" else "observed"
            observations[action] = _value(ref["t_ms"], evidence, instance_id=ident, seq=ref["seq"])
        b.update(observations)
        terminal = [row["value"] for row in observations.values() if row["value"] is not None]
        if estimate is not None and (not terminal or estimate < min(terminal)):
            _transition(transitions, "building", "estimated_complete", "estimated", estimate, **contexts)
        for name, row in observations.items():
            if row["value"] is not None:
                _transition(transitions, "building", name, row["evidence"], row["value"], **contexts)


def _production_orders(events, catalog, initial_rows, buildings, links):
    orders: list[Row] = []
    known_owners = {i: obj.get("owner") for i, obj in initial_rows.items()}
    known_owners.update({i: buildings[link["build_seq"]]["player"] for i, link in links.items()})
    for event in events:
        if event["action"] not in PRODUCTION:
            continue
        kind, ident = _order_type(event)
        player = event["player"]
        evidence = "observed"
        if player is None:
            owners = {known_owners.get(i) for i in event["ids"]}
            if len(owners) == 1 and None not in owners and 0 not in owners:
                player = next(iter(owners))
                evidence = "reconstructed"
        amount = event["p"].get("amount", 1) if kind == "unit" else 1
        orders.append(dict(**_ref(event), kind=kind, id=ident, amount=amount, building_ids=sorted(event["ids"]),
                           attributed_player=_value(player, evidence) if player is not None else
                           _unknown("order_player_unavailable"), nominal_time_s=_nominal(catalog, kind, ident)))
    last = {(o["attributed_player"]["value"], o["id"]): o["seq"] for o in orders
            if o["kind"] == "tech" and o["attributed_player"]["value"] is not None and o["id"] is not None}
    return [o for o in orders if o["kind"] == "unit"
            or last.get((o["attributed_player"]["value"], o["id"]), o["seq"]) == o["seq"]]


def _queue_orders(orders, arrivals):
    busy: dict[int, float | None] = {}
    queues: dict[int, list[Row]] = defaultdict(list)
    for order in orders:
        kind, ident, t_ms, ids = (order[k] for k in ("kind", "id", "t_ms", "building_ids"))
        duration = order["nominal_time_s"]["value"]
        player = order["attributed_player"]["value"]
        amount = order["amount"]
        age = refdata.tech(ident) if kind == "tech" else None
        arrived = arrivals.get((player, age))
        arrival = arrived if arrived is not None and arrived >= t_ms else None
        order["group"] = (None if kind == "tech" or ident is None else
                          "villager" if ident in refdata.villager_ids() else "military")
        order["baseline_finish_ms"] = (_value(t_ms + duration * 1000, "estimated") if duration is not None
                                       else _unknown(order["nominal_time_s"]["reason"]))
        jobs: list[Row] = []
        order["jobs"] = jobs
        if type(amount) is not int or amount < 0:
            order["queue_estimate"] = _unknown("invalid_order_amount")
            continue
        # La investigación tiene una sola instancia. Si el parser ofrece varias, no asigna cuál investiga.
        if not ids or (kind == "tech" and len(ids) != 1):
            order["queue_estimate"] = _unknown("production_building_unresolved")
            for i in ids:
                busy[i] = None
            continue
        if amount == 0:
            order["queue_estimate"] = _value(True, "estimated")
            continue
        for i in ids:
            busy.setdefault(i, t_ms)
        eligible = [(max(t_ms, free), i) for i in ids if (free := busy[i]) is not None]
        if duration is None or len(eligible) != len(ids):
            reason = order["nominal_time_s"]["reason"] if duration is None else "prior_queue_duration_unresolved"
            order["queue_estimate"] = _unknown(reason)
            for i in ids:
                busy[i] = arrival if len(ids) == 1 and arrival is not None else None
                queues[i].append(dict(kind=kind, id=ident, seq=order["seq"], player=player, ordered_ms=t_ms,
                                      start_ms=_unknown(reason), finish_ms=_unknown(reason),
                                      effective_finish_ms=_value(arrival, "corroborated") if arrival is not None
                                      else _unknown(reason), evidence="unknown", reason=reason))
            continue
        order["queue_estimate"] = _value(True, "estimated")
        for _ in range(amount):
            start, building = min(eligible)
            finish = start + duration * 1000
            effective = finish if arrival is None else arrival
            job = dict(kind=kind, id=ident, seq=order["seq"], player=player, building_instance_id=building,
                       ordered_ms=t_ms, start_ms=_value(start, "estimated"), finish_ms=_value(finish, "estimated"),
                       effective_finish_ms=_value(effective, "estimated" if arrival is None else "corroborated"),
                       evidence="estimated")
            jobs.append(job)
            queues[building].append(job)
            busy[building] = effective
            eligible.remove((start, building))
            eligible.append((max(t_ms, effective), building))
    return [dict(instance_id=i, jobs=queues[i]) for i in sorted(queues)]


def _technology_timeline(orders, arrivals, prerequisites, transitions):
    techs: dict[tuple[int | None, int | None], Row] = {}
    for o in orders:
        if o["kind"] != "tech":
            continue
        player, tech = o["attributed_player"]["value"], o["id"]
        job = o["jobs"][0] if o["jobs"] else None
        tech_row = dict(player=player, id=tech, order_seq=o["seq"], order_ms=o["t_ms"],
                        # La cola acumula pedidos rechazados y retrasa la investigación (H8 falló): se
                        # publica orden + duración; la cola queda como escenario no validado.
                        estimated_finish_ms=o["baseline_finish_ms"],
                        queue_scenario_finish_ms=job["finish_ms"] if job else o["queue_estimate"], evidence="observed")
        # Sin jugador o tipo no hay clave con la que agrupar una tecnología.
        if player is not None and tech is not None:
            techs[player, tech] = tech_row
    for (player, age), t_ms in arrivals.items():
        if age not in refdata.AGE_TECHS:
            continue
        tech = refdata.tech_id(age)
        row = techs.setdefault((player, tech), dict(player=player, id=tech, order_seq=None, order_ms=None,
                                                   estimated_finish_ms=_unknown("no_research_order"),
                                                   queue_scenario_finish_ms=_unknown("no_research_order"),
                                                   evidence="corroborated"))
        row["arrival_ms"] = _value(t_ms, "corroborated", source="age_chat")
    for (player, ident), successor in list(techs.items()):
        order_t = successor["order_ms"]
        if order_t is None:
            continue
        for prior in sorted(prerequisites.get(ident, ())):
            prereq = techs.get((player, prior))
            if prereq is None or prereq["order_seq"] is None or prereq["order_seq"] >= successor["order_seq"]:
                continue
            old = prereq.get("implication")
            if old is None or successor["order_seq"] < old["successor_seq"]:
                prereq["implication"] = _value(order_t, "reconstructed",
                                               successor_id=ident, successor_seq=successor["order_seq"])
    for _, row in sorted(techs.items()):
        context = {k: row[k] for k in ("player", "id")}
        row.setdefault("arrival_ms", _unknown("no_age_arrival_evidence"))
        row.setdefault("implication", _unknown("no_successor_evidence"))
        estimate = row["estimated_finish_ms"]["value"]
        arrived = row["arrival_ms"]["value"]
        if row["order_ms"] is not None:
            _transition(transitions, "technology", "ordered", "observed", row["order_ms"], **context)
        if arrived is not None:
            _transition(transitions, "technology", "corroborated_complete", "corroborated", arrived, **context)
        elif estimate is not None:
            _transition(transitions, "technology", "estimated_complete", "estimated", estimate, **context)
        implied = row["implication"]["value"]
        if implied is not None:
            _transition(transitions, "technology", "implied_by_successor", "reconstructed", implied,
                        successor_id=row["implication"]["successor_id"], **context)
    return [row for _, row in sorted(techs.items())]


def _production_timeline(orders, bounds, players, maximum, catalog):
    changes: dict[int, dict[float, Counter]] = {p: defaultdict(Counter) for p in players}
    for order in orders:
        player = order["attributed_player"]["value"]
        if player not in changes:
            continue
        time, group, amount = order["t_ms"], order["group"], order["amount"]
        order_counts = changes[player][time]
        if order["queue_estimate"]["value"] is None:
            order_counts[group if group is not None else order["kind"], "unknown_orders"] += 1
        if group is None:
            if order["kind"] == "unit" and amount != 0:
                order_counts["unit", "unknown_type"] += 1
            continue
        if type(amount) is not int or amount < 0:
            order_counts[group, "unknown_amount"] += 1
            continue
        order_counts[group, "ordered"] += amount
        for job in order["jobs"]:
            changes[player][job["finish_ms"]["value"]][group, "simulated"] += 1
        baseline = order["baseline_finish_ms"]["value"]
        if baseline is None and amount:
            order_counts[group, "baseline_unknown"] += 1
        elif baseline is not None:
            changes[player][baseline][group, "baseline"] += amount
    for player, by_kind in bounds.items():
        if player in changes:
            for kind, times in by_kind.items():
                for time in times:
                    changes[player][time][kind, "lower"] += 1
    for player, timeline in changes.items():
        total: Counter = Counter()
        timeline[0]
        for time in sorted(timeline):
            total.update(timeline[time])
            yield dict(t_ms=time, player=player, **_production_snapshot(total, maximum, catalog))


def _production_snapshot(total, maximum, catalog):
    duration_reason = "catalog_unavailable" if catalog is None else "incomplete_queue_estimates"
    bounds = {kind: _value(total[kind, "lower"], "reconstructed", guaranteed=False) if maximum is not None
              else _unknown("initial_objects_unavailable", guaranteed=False) for kind in ("units", "villagers")}
    unknown_type = total["unit", "unknown_type"]
    result = dict(lower_bound_units=bounds["units"], lower_bound_villagers=bounds["villagers"],
                  unknown_research_orders=_value(total["tech", "unknown_orders"], "reconstructed"),
                  unknown_unit_type_orders=_value(unknown_type, "reconstructed"),
                  unknown_orders=_value(sum(total[k, "unknown_orders"] for k in (*GROUPS, "unit", "tech")),
                                        "reconstructed"),
                  groups={})
    for group in GROUPS:
        ordered, simulated, unknown = (total[group, label] for label in ("ordered", "simulated", "unknown_orders"))
        lower = bounds["villagers"]["value"] if group == "villager" else 0
        incomplete = ("unit_type_unavailable" if unknown_type else
                      "invalid_order_amount" if total[group, "unknown_amount"] else None)
        missing_time = duration_reason if unknown or catalog is None else None
        simulated_value = (_unknown(incomplete or missing_time) if incomplete or missing_time else
                           _value(simulated, "estimated"))
        baseline = (_unknown(incomplete or "catalog_unavailable") if incomplete or catalog is None else
                    _unknown("incomplete_nominal_estimates") if total[group, "baseline_unknown"]
                    else _value(total[group, "baseline"], "estimated"))
        if lower is not None and lower > ordered and incomplete is None:
            estimate = _value(lower, "estimated", "lower_bound_exceeds_ordered", status="conflict")
        elif missing_time or incomplete:
            estimate = _unknown(incomplete or missing_time)
        elif lower is None:
            estimate = _unknown("initial_objects_unavailable")
        else:
            estimate = _value(max(lower, min(simulated, ordered)), "estimated")
        result["groups"][group] = dict(
            ordered=_unknown(incomplete) if incomplete else _value(ordered, "observed"),
            simulated=simulated_value, estimated=estimate, baseline_no_queue=baseline,
            unknown_orders=_value(unknown, "reconstructed"),
            lower_bound=bounds["villagers"] if group == "villager" else
            _unknown("trained_unit_type_unresolved", guaranteed=False))
    return result


def _sync_rows(sync):
    if sync is None:
        return dict(samples=[], status="experimental_signal", **_unknown("sync_not_requested"))
    samples, reason = sync
    rows = [dict(t_ms=t, players={str(p): {k: _value(v[k], "observed") if v.get(k) is not None
                                          else _unknown("sync_field_unavailable")
                                          for k in ("total_res", "obj_count")}
                                for p, v in sorted(players.items())},
                 status="experimental_signal", evidence="observed")
            for t, players in sorted(samples, key=lambda pair: pair[0])]
    return dict(samples=rows, status="experimental_signal", evidence="observed") if rows else dict(
        samples=[], status="experimental_signal", **_unknown(
            reason if reason in {"sync_read_error", "no_sync_samples"} else "no_sync_samples"))


def build(replay, catalog, initial, sync=None, *, enable_l2=True) -> Row:
    """Calcula las transiciones una vez. L2 se puede desactivar para medirla por separado (H2)."""
    events = _event_rows(replay)
    objects = initial["objects"] if initial is not None and initial.get("status") == "ok" else ()
    initial_rows = {o["instance_id"]: o for o in objects if _instance(o["instance_id"])}
    maximum = max(initial_rows, default=None)
    players = sorted({p["number"] for p in replay["players"]})
    buildings = _building_orders(events, catalog)
    producers, prerequisites = _catalog_rules(catalog)
    links, conflicts = _positional_links(events, buildings, maximum) if maximum is not None else ({}, {})
    unresolved = (_producer_links(events, buildings, maximum, links, conflicts, producers)
                  if enable_l2 and maximum is not None and catalog is not None else {})
    entities, bounds, functional, deleted = _entities(
        events, initial_rows, maximum, links, conflicts, unresolved, catalog, enable_l2)
    transitions: list[Row] = []
    _building_timeline(buildings, links, functional, deleted, transitions, maximum)
    orders = _production_orders(events, catalog, initial_rows, buildings, links)
    arrivals = age_arrivals(replay.get("chat", []))
    queues = _queue_orders(orders, arrivals)
    technologies = _technology_timeline(orders, arrivals, prerequisites, transitions)
    unknowns = dict(population_alive=_unknown("no_verified_losses"),
                    population_capacity=_unknown("no_verified_population_capacity"),
                    population_blocked=_unknown("no_verified_population_or_capacity"),
                    resources={k: _unknown("no_verified_resource_stocks") for k in ("food", "wood", "stone", "gold")})
    warnings = (["initial_objects_unavailable"] if maximum is None else
                ["initial_objects_unverified_save"] if (initial or {}).get("validation") != "sage_67_2" else [])
    return dict(
        warnings=warnings,
        algorithm=dict(version=VERSION, catalog_id=catalog.id if catalog is not None else None,
                       validation=VALIDATION,
                       rules=dict(L1=True, L2=enable_l2, position_tolerance=POSITION_TOLERANCE,
                                  construction="nominal*3/(builders+2)", queue="fifo_nominal_earliest_free",
                                  technology="order_plus_nominal", sync="experimental_signal")),
        catalog=_value(catalog.id, "observed") if catalog is not None else _unknown("catalog_unavailable"),
        game_build=_value(replay["meta"]["game_build"], "observed") if replay["meta"].get("game_build") is not None
        else _unknown("game_build_unavailable"),
        duration_ms=replay["meta"].get("duration_ms", max((e["t_ms"] for e in events), default=0)),
        players=players, initial_max_id=_value(maximum, "reconstructed") if maximum is not None
        else _unknown("initial_objects_unavailable"),
        entities=entities, buildings=list(buildings.values()), orders=orders, queues=queues, technologies=technologies,
        production=list(_production_timeline(orders, bounds, players, maximum, catalog)),
        transitions=sorted(transitions, key=lambda row: row["t_ms"]), sync=_sync_rows(sync), unknowns=unknowns)


def state_at(state, t_ms) -> Row:
    """Estado al final del instante indicado, usando evidencia de la partida completa."""
    t_ms = max(0, min(t_ms, state["duration_ms"]))
    players: dict[str, Row] = {str(p): dict(buildings=[], technologies=[], production=None)
                               for p in state["players"]}
    buildings, techs, implications = {}, {}, {}
    for row in state["transitions"]:
        if row["t_ms"] > t_ms:
            break
        if row["kind"] == "building":
            old = buildings.get(row["seq"])
            if old is None or old["state"] != "delete_ordered":
                buildings[row["seq"]] = row
        elif row["state"] == "implied_by_successor":
            implications[row["player"], row["id"]] = row
        else:
            key = row["player"], row["id"]
            old = techs.get(key)
            if old is None or old["state"] != "corroborated_complete":
                techs[key] = row
    for rows, label in ((buildings, "buildings"), (techs, "technologies")):
        for key, row in rows.items():
            player = str(row["player"])
            if player in players:
                players[player][label].append(dict(row, implication=implications[key]) if
                                              label == "technologies" and key in implications else row)
    for p in state["players"]:
        series = [row for row in state["production"] if row["player"] == p]
        index = bisect_right(series, t_ms, key=lambda row: row["t_ms"]) - 1
        players[str(p)]["production"] = series[index]
    unassigned = [o for o in state["orders"] if o["t_ms"] <= t_ms and o["attributed_player"]["value"] is None]
    return dict(t_ms=t_ms, players=players, unknowns=state["unknowns"],
                unassigned_orders=_value(len(unassigned), "reconstructed"))
