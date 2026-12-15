"""Reconstrucción experimental por entradas de cola y restricciones retrospectivas."""

from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict, deque
from heapq import heappop, heappush
from math import isfinite

from ..knowledge import refdata
from ..metrics.metrics import MIN_IDLE_S, _split
from . import game_state as v1, production_modifiers as pm
from .game_state import Row, _ref, _transition, _unknown, _value

VERSION = 2
AGES = ("Dark Age", *refdata.AGE_TECHS)


def _event_rows(replay, commands):
    events = v1._event_rows(replay)
    warning = None
    if commands is None or commands.get("status") != "ok":
        warning = "queue_commands_unavailable"
    elif commands["actions"] != len(events):
        warning = "queue_action_count_mismatch"
    if warning or commands is None:
        return events, warning, {}
    by_seq = commands["by_seq"]
    for event in events:
        row = by_seq.get(event["seq"])
        if row is None or (row["action"] != event["action"] and event["action"] != "ERROR"):
            continue
        if row.get("layout_mismatch"):
            if event["action"] == "SPECIAL":
                # No reutilizar los IDs desplazados de mgz como evidencia del enlace.
                event["ids"] = []
            continue
        event["action"] = row["action"]
        if queue := row.get("queue"):
            event["p"] = dict(event["p"], **queue)
            event["ids"] = _ids(queue["building_ids"])
            event["player"] = row.get("player", event["player"])
        elif "object_ids" in row:
            event["ids"] = _ids(row["object_ids"])
        if cancel := row.get("cancel"):
            event["cancel"] = cancel
            event["player"] = cancel["player"]
            event["target"] = event["point"] = None
    return events, None, dict(sorted(commands["layout_mismatch"].items()))


def _ids(ids):
    return list(dict.fromkeys(i for i in ids if v1._instance(i)))


def _functional(event):
    return event["action"] in v1.FUNCTIONAL or "cancel" in event


def _producer_links(events, buildings, maximum, links, conflicts, producers):
    occupied = defaultdict(set)
    for ident, link in links.items():
        occupied[link["build_seq"]].add(ident)
    used = {ident for event in events if _functional(event) for ident in event["ids"]}
    anchors = sorted(i for i, link in links.items() if buildings[link["build_seq"]]["building_id"] not in v1.TC_FAMILY)
    sites = defaultdict(list)
    for seq, site in buildings.items():
        sites[site["player"]].append((seq, site["building_id"]))
    orders = [e for e in events if e["action"] in v1.PRODUCTION and e["player"] is not None]
    unresolved = {}
    while True:
        previous = len(links)
        for event in orders:
            families = producers.get(v1._order_type(event), set())
            explicit = event["p"].get("building_type")
            compatible = families
            if explicit is not None:
                compatible = {explicit}
                if any(v1.same_building_family(explicit, family) for family in families):
                    compatible.update(families)
            for ident in event["ids"]:
                if ident <= maximum or ident in links or ident in conflicts:
                    continue
                if not compatible:
                    unresolved.setdefault(ident, "producer_family_unavailable")
                    continue
                index = bisect_left(anchors, ident)
                before = links[anchors[index - 1]]["build_seq"] if index else -1
                after = links[anchors[index]]["build_seq"] if index < len(anchors) else float("inf")
                candidates = []
                for seq, kind in sites[event["player"]]:
                    if seq >= event["seq"]:
                        break
                    if not any(v1.same_building_family(kind, family) for family in compatible):
                        continue
                    if kind in v1.TC_FAMILY:
                        if occupied[seq] & used:
                            continue
                    elif occupied[seq] or not before < seq < after:
                        continue
                    candidates.append(seq)
                if len(candidates) != 1:
                    unresolved[ident] = "ambiguous_producer" if candidates else "no_producer_candidate"
                    continue
                seq = candidates[0]
                links[ident] = v1._link("L2", seq, event)
                occupied[seq].add(ident)
                if buildings[seq]["building_id"] not in v1.TC_FAMILY:
                    anchors.insert(index, ident)
                unresolved.pop(ident, None)
        if len(links) == previous:
            return unresolved


def _reconcile_entities(events, initial, maximum, buildings, links, conflicts, unresolved, catalog, id_order_bound,
                        bounds_rule):
    entities, _, functional, deleted = v1._entities(
        events, initial, maximum, links, conflicts, unresolved, catalog, True)
    by_id = {e["id"]: e for e in entities}
    excluded = set(links)
    selected = defaultdict(dict)
    selected_villagers = defaultdict(dict)
    for event in events:
        if _functional(event):
            for ident in event["ids"]:
                if ident not in functional or event["seq"] < functional[ident]["seq"]:
                    functional[ident] = _ref(event)
                if "cancel" in event and by_id[ident]["role"]["evidence"] != "observed":
                    by_id[ident]["role"] = _value("building", "reconstructed")
        if event["action"] in v1.EXCLUDED_SELECTION or "cancel" in event:
            excluded.update(event["ids"])
        if event["player"] is not None and event["action"] in v1.UNIT_SELECTION:
            for ident in event["ids"]:
                selected[ident].setdefault(event["player"], event["t_ms"])
                if event["action"] in {"BUILD", "WALL"}:
                    selected_villagers[ident].setdefault(event["player"], event["t_ms"])

    if bounds_rule is not None:
        bounds = bounds_rule(events, maximum, buildings, links, excluded, selected, by_id, id_order_bound)
        return entities, bounds, functional, deleted

    bounds = defaultdict(lambda: defaultdict(list))
    anchors = sorted((ident, buildings[link["build_seq"]]["ordered"]["t_ms"]) for ident, link in links.items()
                     if buildings[link["build_seq"]]["building_id"] not in v1.TC_FAMILY)
    anchor_ids = [ident for ident, _ in anchors]
    earliest = [float("inf")] * (len(anchors) + 1)
    for index in range(len(anchors) - 1, -1, -1):
        earliest[index] = min(anchors[index][1], earliest[index + 1])
    if maximum is not None:
        for label, source in (("units", selected), ("villagers", selected_villagers)):
            for ident, selections in source.items():
                if ident <= maximum or ident in excluded:
                    continue
                bound = earliest[bisect_right(anchor_ids, ident)] if id_order_bound else float("inf")
                for player, time in selections.items():
                    bounds[player][label].append(min(time, bound))
                    if bound < time:
                        by_id[ident].setdefault("id_order_bounds", {}).setdefault(str(player), {})[label] = _value(
                            bound, "reconstructed", guaranteed=False, retrospective=True, first_selection_ms=time)
    return entities, bounds, functional, deleted


def _dynamic_finishes(events, buildings, links, duration):
    """Integra trabajo entre comandos; una orden encadenada se toma al instante de emisión."""
    sites, assignments, positions = {}, {}, {}

    def accrue(site, now):
        n = len(site["builders"])
        if n and "finish" not in site and site["remaining"] is not None:
            rate = (n + 2) / 3
            finish = site["last"] + site["remaining"] / rate
            if finish <= now:
                site["finish"] = finish
            else:
                site["remaining"] -= (now - site["last"]) * rate
        site["last"] = now

    for event in events:
        now, action, player = (event[k] for k in ("t_ms", "action", "player"))
        seq = event["seq"]
        point = tuple(event["point"]) if event["point"] is not None else None
        destination = None
        if action == "BUILD":
            time_s = buildings[seq]["nominal_time_s"]["value"]
            sites[seq] = dict(last=now, remaining=None if time_s is None else time_s * 1000, builders=set())
            destination = seq
            if point is not None:
                positions[player, point] = seq
        elif action == "REPAIR" and (link := links.get(event["target"])):
            destination = link["build_seq"]
        elif action == "ORDER" and point is not None:
            destination = positions.get((player, point))
        if destination not in sites:
            destination = None
        for ident in event["ids"]:
            old = assignments.pop(ident, None)
            if old is not None:
                accrue(sites[old], now)
                sites[old]["builders"].discard(ident)
            if destination is not None:
                site = sites[destination]
                accrue(site, now)
                if "finish" not in site:
                    site["builders"].add(ident)
                    assignments[ident] = destination
    for site in sites.values():
        accrue(site, duration)
    return {seq: site.get("finish") for seq, site in sites.items()}


def _construction(events, buildings, links, functional, deleted, transitions, maximum, dynamic, duration):
    # v1 aporta la identidad y las referencias temporales. Se vuelve a emitir la línea temporal con las ventanas.
    v1._building_timeline(buildings, links, functional, deleted, [], maximum)
    finishes = _dynamic_finishes(events, buildings, links, duration) if dynamic else {}
    for seq, row in buildings.items():
        ordered = row["ordered"]["t_ms"]
        use, deletion = row["corroborated_complete"], row["delete_ordered"]
        use_ms, delete_ms = use["value"], deletion["value"]
        estimate = row["estimated_finish_ms"]
        if dynamic and row["nominal_time_s"]["value"] is not None:
            end = finishes[seq]
            estimate = _value(end, "estimated") if end is not None else _unknown("builder_work_incomplete")
        value = estimate["value"]
        cancelled = (delete_ms is not None and (use_ms is None or deletion["seq"] < use["seq"])
                     and (value is not None and delete_ms < value
                          or dynamic and estimate.get("reason") == "builder_work_incomplete"))
        context = dict(player=row["player"], seq=seq, id=row["building_id"],
                       instance_ids=row["instance_ids"]["value"] or [])
        _transition(transitions, "building", "ordered", "observed", ordered, **context)
        row["finish_window"] = (_value([ordered, use_ms], "corroborated", upper_source="first_functional_use")
                                if use_ms is not None and not cancelled else _unknown("no_completion_upper_bound"))
        if cancelled:
            row["cancelled"] = _value(delete_ms, "reconstructed", instance_id=deletion["instance_id"],
                                      seq=deletion["seq"])
            row["estimated_finish_ms"] = _unknown("construction_cancelled")
            _transition(transitions, "building", "cancelled", "reconstructed", delete_ms, **context)
            continue
        if value is not None and use_ms is not None and value > use_ms:
            estimate = _value(use_ms, "estimated", "trimmed_to_functional_use", untrimmed_ms=value)
        row["estimated_finish_ms"] = estimate
        if estimate["value"] is not None and (delete_ms is None or estimate["value"] <= delete_ms):
            _transition(transitions, "building", "estimated_complete", "estimated", estimate["value"], **context)
        if use_ms is not None and (delete_ms is None or use["seq"] < deletion["seq"]):
            _transition(transitions, "building", "completion_upper_bound", "corroborated", use_ms, **context)
        if delete_ms is not None:
            _transition(transitions, "building", "delete_ordered", "observed", delete_ms, **context)


def _group(unit):
    return None if unit is None else "villager" if unit in refdata.villager_ids() or unit in (83, 293) else "military"


def _orders(events, catalog, owners):
    orders = {}
    for event in events:
        if event["action"] not in v1.PRODUCTION:
            continue
        kind, item = v1._order_type(event)
        player = event["player"]
        evidence = "observed"
        if player is None:
            candidates = {owners.get(i) for i in event["ids"]}
            if len(candidates) == 1 and not candidates & {None, 0}:
                player = next(iter(candidates))
                evidence = "reconstructed"
        ordered_id = item
        if kind == "unit" and item == 293:
            item = 83
        time = v1._nominal(catalog, kind, item)
        amount = event["p"].get("amount", 1) if kind == "unit" else 1
        orders[event["seq"]] = dict(**_ref(event), kind=kind, id=item, amount=amount,
                                   group=_group(item) if kind == "unit" else None, ordered_id=ordered_id,
                                   building_ids=sorted(event["ids"]), building_type=event["p"].get("building_type"),
                                   attributed_player=_value(player, evidence) if player is not None else
                                   _unknown("order_player_unavailable"), nominal_time_s=time, jobs=[],
                                   baseline_finish_ms=_value(event["t_ms"] + time["value"] * 1000, "estimated")
                                   if time["value"] is not None else _unknown(time["reason"]))
    return orders


def _locate_slot(groups, slot) -> tuple[int, bool] | None:
    """Traduce el hueco del juego a un grupo simulado -> (posición, ambiguo).

    El juego separa aldeanos y aldeanas al azar, así que un tramo de n aldeanos ocupa entre 1 y n huecos.
    Se usa el número esperado, (n+1)/2; es ambiguo si las dos lecturas extremas señalan ítems distintos.
    """
    sizes = [end - start + 1 if key == ("unit", 83) else 1 for key, start, end in groups]
    if slot >= sum(sizes):
        return None

    def find(widths):
        total = 0.0
        for position, width in enumerate(widths):
            total += width
            if slot < total:
                return position
        return None

    merged, split = find([1] * len(groups)), find(sizes)
    expected = find([(n + 1) / 2 for n in sizes])
    return len(groups) - 1 if expected is None else expected, merged != split


def _group_cancel_slot(pending, slot) -> tuple[int, bool] | None:
    groups: list[tuple[tuple[str, int | None], int, int]] = []
    for index, job in enumerate(pending):
        key = job["kind"], job["id"]
        if not groups or groups[-1][0] != key:
            groups.append((key, index, index))
        else:
            groups[-1] = (key, groups[-1][1], index)
    located = _locate_slot(groups, slot)
    if located is None:
        return None
    position, ambiguous = located
    return groups[position][2], ambiguous


class _Queues:
    def __init__(self, orders, arrivals, buildings, owners, effects, civs, duplicate_rule, *, cancellations,
                 cancel_slots="group"):
        if cancel_slots not in ("group", "unit"):
            raise ValueError(f"Semántica de hueco de cancelación inválida: {cancel_slots!r}")
        self.orders = orders
        self.arrivals = arrivals
        self.buildings = buildings
        self.owners = owners
        self.effects = effects
        self.civs = civs
        self.duplicate_rule = duplicate_rule
        self.cancellations_enabled = cancellations
        self.cancel_slots = cancel_slots
        self.pending = defaultdict(deque)
        self.jobs = defaultdict(list)
        self.deleted = {}
        self.first_order = {}
        self.layout_gaps = defaultdict(list)
        self.heap = []
        self.research = {}
        self.finished_techs = defaultdict(set)
        self.cancelled = []
        self.free = []
        self.applied = Counter()
        self.previous = {}
        self.tc_first = {}

    def _start(self, building, now):
        pending = self.pending[building]
        if not pending:
            return
        job: Row = pending[0]
        order = self.orders[job["seq"]]
        job["start_ms"] = _value(now, "estimated")
        nominal = order["nominal_time_s"]
        player = job["player"]
        name = refdata.tech(job["id"]) if job["kind"] == "tech" else None
        arrival = self.arrivals.get((player, name))
        if arrival is not None and arrival < order["t_ms"]:
            arrival = None
        rate, applied = pm.factor(
            self.effects, "train_rate" if job["kind"] == "unit" else "research_rate",
            building=self.buildings.get(building), item=job["id"], civ=self.civs.get(player),
            completed=self.finished_techs[player])
        job["modifiers"].extend(applied)
        self.applied.update(applied)
        if nominal["value"] is None:
            job["finish_ms"] = _unknown(nominal["reason"])
            job["evidence"] = "unknown"
            return
        duration = nominal["value"] * 1000 / rate
        if arrival is not None:
            start = max(now, arrival - duration)
            if start > now:
                job["ready_ms"] = now
                job["start_ms"] = _value(start, "estimated", "aligned_to_age_arrival")
        else:
            start = now
        finish = start + duration
        job["finish_ms"] = _value(finish, "estimated")
        heappush(self.heap, (max(now, arrival) if arrival is not None else finish, building, job["entry"]))

    def _complete(self, building, time, *, age_arrival=False):
        job = self.pending[building].popleft()
        job["status"] = "completed"
        job["effective_finish_ms"] = _value(time, "corroborated" if age_arrival else "estimated")
        if age_arrival and job["finish_ms"]["value"] is not None and job["finish_ms"]["value"] > time:
            job["evidence"] = "unknown"
            job["reason"] = "nominal_queue_conflicts_with_age_arrival"
        job["end_ms"] = time
        player, item = job["player"], job["id"]
        if job["kind"] == "tech":
            self.research.pop((player, item), None)
            if item not in self.finished_techs[player]:
                self.finished_techs[player].add(item)
                for effect in pm.free_units(self.effects, item, self.civs.get(player)):
                    unit = effect["condition"]["unit_id"]
                    self.free.append(dict(t_ms=time, player=player, unit_id=unit, group=_group(unit),
                                          amount=effect["value"], tech_id=item, effect=effect["id"],
                                          evidence="estimated"))
                    self.applied[effect["id"]] += 1
        self._start(building, time)

    def _advance(self, now):
        while self.heap and self.heap[0][0] <= now:
            time, building, entry = heappop(self.heap)
            if self.pending[building] and self.pending[building][0]["entry"] == entry:
                job = self.pending[building][0]
                age = refdata.tech(job["id"]) if job["kind"] == "tech" else None
                self._complete(building, time, age_arrival=self.arrivals.get((job["player"], age)) == time)

    def _enqueue(self, order):
        ids, amount, item, kind = (order[k] for k in ("building_ids", "amount", "id", "kind"))
        now, player = order["t_ms"], order["attributed_player"]["value"]
        order["units_per_entry"], applied = pm.factor(
            self.effects, "units_per_entry", item=item, civ=self.civs.get(player)) if kind == "unit" else (1, [])
        if kind == "unit" and order["group"] == "villager":
            for building in ids:
                self.tc_first.setdefault(building, (player, now))
        for building in ids:
            self.first_order.setdefault(building, now)
        if kind == "unit":
            identity = (player, tuple(ids), order["ordered_id"])
            previous = self.previous.get(identity)
            self.previous[identity] = now
            if (self.duplicate_rule and player is not None and ids and item is not None
                    and previous is not None and now - previous < 500):
                order["likely_rejected"] = _value(True, "estimated", "repeated_order_under_500_ms")
                order["queue_estimate"] = _value(False, "estimated", "likely_rejected")
                return
        elif item is not None and player is not None and (
                item in self.finished_techs[player] or (player, item) in self.research):
            order["queue_estimate"] = _value(False, "estimated", "research_already_pending_or_complete")
            return
        reason = None
        if type(amount) is not int or amount < 0:
            reason = "invalid_order_amount"
        elif not ids or (kind == "tech" and len(ids) != 1) or any(i in self.deleted for i in ids):
            reason = "production_building_unresolved"
        if reason:
            order["queue_estimate"] = _unknown(reason)
            for building in ids:
                self.layout_gaps[building].append(now)
            return
        order["queue_estimate"] = _value(True, "estimated")
        if amount:
            self.applied.update(applied)
        for index in range(amount):
            building = min(ids, key=lambda ident: (len(self.pending[ident]), ident))
            pending = self.pending[building]
            job = dict(seq=order["seq"], entry=(order["seq"], index), building_instance_id=building,
                       player=player, ordered_ms=now, kind=kind, id=item, units=order["units_per_entry"],
                       start_ms=_unknown("prior_queue_duration_unresolved"),
                       finish_ms=_unknown("prior_queue_duration_unresolved"),
                       effective_finish_ms=_unknown("prior_queue_duration_unresolved"),
                       status="pending", evidence="estimated", modifiers=list(applied))
            order["jobs"].append(job)
            self.jobs[building].append(job)
            if kind == "tech" and player is not None and item is not None:
                self.research[player, item] = job
            pending.append(job)
            if len(pending) == 1:
                self._start(building, now)

    def _remove(self, job, time, status, *, seq=None):
        job.update(status=status, end_ms=time, terminal_seq=seq, effective_finish_ms=_unknown(status))
        if job["kind"] == "tech":
            self.research.pop((job["player"], job["id"]), None)

    def _cancel(self, event, building, cancel):
        now, slot = event["t_ms"], cancel["slot"]
        row: Row = dict(**_ref(event), building_instance_id=building, slot=slot, slot_semantics=self.cancel_slots)
        if self.cancel_slots == "unit" and cancel.get("extend"):
            row["multiple_unverified"] = True
        self.cancelled.append(row)
        if building is None:
            row.update(status="no_pending_item", item=_unknown("production_building_unresolved"))
            return
        pending = self.pending[building]
        if self.cancel_slots == "unit":
            located = (slot, False) if slot < len(pending) else None
        else:
            located = _group_cancel_slot(pending, slot)
        if located is None:
            row.update(status="no_pending_item", item=_unknown("no_pending_item"))
            return
        index, ambiguous = located
        job = pending[index]
        del pending[index]
        self._remove(job, now, "cancelled", seq=event["seq"])
        row.update(status="ambiguous_slot" if ambiguous else "matched",
                   item=_value(dict(kind=job["kind"], id=job["id"], order_seq=job["seq"],
                                   units=job["units"], group=_group(job["id"]) if job["kind"] == "unit" else None,
                                   player=job["player"]), "reconstructed", "ambiguous_slot" if ambiguous else None))
        if index == 0:
            self._start(building, now)

    def _age(self, player, name, now):
        self._advance(now)
        tech = refdata.tech_id(name)
        job = self.research.get((player, tech))
        if job is None:
            return
        building = job["building_instance_id"]
        pending = self.pending[building]
        if pending[0] is not job:
            # Si la cola simulada impediría una llegada corroborada, se desconoce qué pedidos previos entraron.
            while pending[0] is not job:
                self._remove(pending.popleft(), now, "superseded_by_age_arrival")
            self._start(building, now)
        self._complete(building, now, age_arrival=True)

    def run(self, events):
        ages = deque(sorted((time, player, name) for (player, name), time in self.arrivals.items()
                            if name in refdata.AGE_TECHS))
        for event in events:
            now, seq = event["t_ms"], event["seq"]
            while ages and ages[0][0] <= now:
                time, player, name = ages.popleft()
                self._age(player, name, time)
            self._advance(now)
            if seq in self.orders:
                self._enqueue(self.orders[seq])
            elif self.cancellations_enabled and (cancel := event.get("cancel")):
                for building in event["ids"] or [None]:
                    self._cancel(event, building, cancel)
            elif self.cancellations_enabled and event["action"] == "DELETE":
                for building in event["ids"]:
                    self.deleted.setdefault(building, now)
                    while self.pending[building]:
                        self._remove(self.pending[building].popleft(), now, "producer_deleted", seq=seq)
        while ages:
            time, player, name = ages.popleft()
            self._age(player, name, time)
        self._advance(float("inf"))
        for order in self.orders.values():
            if any(job["status"] == "pending" or job["status"] == "superseded_by_age_arrival"
                   for job in order["jobs"]):
                order["queue_estimate"] = _unknown("incomplete_queue_estimates")


def _technologies(orders, arrivals, prerequisites, transitions):
    """Orden más duración (H8b de la fase 1); la cola simulada queda como escenario."""
    rows = v1._technology_timeline(orders, arrivals, prerequisites, transitions)
    by_seq = {o["seq"]: o for o in orders}
    for row in rows:
        order = by_seq.get(row["order_seq"])
        job = next(iter(order["jobs"]), None) if order else None
        row["status"] = job["status"] if job else "completed" if order is None else "unassigned"
        if job and job["status"] in {"cancelled", "producer_deleted"}:
            # El hueco se asigna sobre una cola simulada: no basta para negar la finalización.
            row["possible_cancellation"] = _value(job["end_ms"], "reconstructed", reason=job["status"])
    return rows


def _capacity(catalog):
    values = {**dict.fromkeys((70, 463, 464, 465, *v1.TC_FAMILY), 5), 82: 20}
    if catalog is not None:
        for ident, building in catalog.data.get("entities", {}).get("building", {}).items():
            if any((building.get(key) or "").strip().casefold() == "house" for key in ("name", "name_alt")):
                values[int(ident)] = 5
        for ident, building in catalog.data.get("objects", {}).items():
            if building.get("category") == "building" and (building.get("name") or "").strip().casefold() == "house":
                values[int(ident)] = 5
    return values


def _capacity_changes(catalog, initial, initial_known, buildings, deleted, changes):
    capacity = _capacity(catalog)
    if not initial_known:
        return
    for ident, obj in initial.items():
        slots = capacity.get(obj.get("object_id")) if obj.get("class_id") == 80 else None
        player = obj.get("owner")
        if slots is None or player not in changes:
            continue
        changes[player][0]["capacity"] += slots
        if ref := deleted.get(ident):
            changes[player][ref["t_ms"]]["capacity"] -= slots
    for building in buildings.values():
        slots, player = capacity.get(building["building_id"]), building["player"]
        if slots is None or player not in changes or "cancelled" in building:
            continue
        finish, end = building["estimated_finish_ms"]["value"], building["delete_ordered"]["value"]
        if finish is None:
            changes[player][building["ordered"]["t_ms"]]["unknown_capacity"] += 1
            if end is not None:
                changes[player][end]["unknown_capacity"] -= 1
        elif end is None or finish < end:
            changes[player][finish]["capacity"] += slots
            if end is not None:
                changes[player][end]["capacity"] -= slots


def _production(orders, sim, bounds, maximum, catalog, calibration, changes, id_order_bound, capacity_reason,
                reliability_horizon):
    for order in orders.values():
        player = order["attributed_player"]["value"]
        if player not in changes:
            continue
        group, amount, time = (order[k] for k in ("group", "amount", "t_ms"))
        counters = changes[player][time]
        if order["queue_estimate"]["evidence"] == "unknown":
            counters[group or order["kind"], "unknown_orders"] += 1
        if group is None:
            if order["kind"] == "unit" and amount != 0:
                counters["unit", "unknown_type"] += 1
            continue
        if type(amount) is not int or amount < 0:
            counters[group, "unknown_amount"] += 1
            continue
        counters[group, "ordered"] += amount
        counters[group, "ordered_max"] += amount * order["units_per_entry"]
        baseline = order["baseline_finish_ms"]["value"]
        if baseline is None and amount:
            counters[group, "baseline_unknown"] += 1
        elif baseline is not None:
            changes[player][baseline][group, "baseline"] += amount
        for job in order["jobs"]:
            if job["status"] == "completed":
                changes[player][job["effective_finish_ms"]["value"]][group, "simulated"] += job["units"]
            elif job["status"] in {"cancelled", "producer_deleted"}:
                changes[player][job["end_ms"]][group, "ordered_max"] -= job["units"]
    for free in sim.free:
        if free["player"] in changes:
            counts = changes[free["player"]][free["t_ms"]]
            for metric in ("simulated", "ordered_max"):
                counts[free["group"], metric] += free["amount"]
    for player, by_kind in bounds.items():
        if player in changes:
            for kind, times in by_kind.items():
                for time in times:
                    changes[player][time][kind, "lower"] += 1
    if reliability_horizon is not None:
        for cancellation in sim.cancelled:
            player = cancellation["player"]
            if cancellation["status"] == "no_pending_item" and player in changes:
                changes[player][cancellation["t_ms"]]["unmatched_cancellations"] += 1
    for player, timeline in changes.items():
        total: Counter = Counter()
        timeline[0]
        for time in sorted(timeline):
            total.update(timeline[time])
            snapshot = v1._production_snapshot(total, maximum, catalog)
            deductions = total["mule_carts", "lower"]
            if deductions and maximum is not None:
                snapshot["lower_bound_units"]["value"] = max(total["villagers", "lower"],
                                                              total["units", "lower"] - deductions)
            if reliability_horizon is not None:
                snapshot["reliability"] = dict(horizon=reliability_horizon(time),
                                               unknown_orders=snapshot["unknown_orders"]["value"],
                                               unmatched_cancellations=total["unmatched_cancellations"])
            for label in ("lower_bound_units", "lower_bound_villagers"):
                snapshot[label]["retrospective"] = True
                snapshot[label]["uses_id_order"] = id_order_bound
            for group, row in snapshot["groups"].items():
                upper = total[group, "ordered_max"]
                ordered = row["ordered"]
                row["ordered_max"] = (_value(upper, "estimated", "orders_adjusted_for_entries_and_cancellations")
                                      if ordered["value"] is not None else _unknown(ordered["reason"]))
                lower = row["lower_bound"]["value"] if group == "villager" else (0 if maximum is not None else None)
                simulated = row["simulated"]
                if lower is not None and ordered["value"] is not None and lower > upper:
                    row["estimated"] = _value(lower, "estimated", "lower_bound_exceeds_ordered_max", status="conflict")
                elif lower is not None and simulated["value"] is not None:
                    row["estimated"] = _value(max(lower, min(simulated["value"], upper)), "estimated")
                if calibration is not None and group in calibration:
                    alpha = calibration[group]
                    row["calibrated"] = (_value(lower + alpha * (simulated["value"] - lower), "estimated",
                                                 alpha=alpha, lower_source="reconstructed" if group == "villager"
                                                 else "nonnegative_count")
                                         if lower is not None and simulated["value"] is not None
                                         else _unknown("calibration_inputs_unavailable", alpha=alpha))
            slots = total["capacity"]
            snapshot["population_capacity"] = (_unknown(capacity_reason) if capacity_reason else
                _unknown("incomplete_capacity_estimates", estimated_known_slots=min(200, slots),
                         unresolved_buildings=total["unknown_capacity"]) if total["unknown_capacity"] and slots < 200
                else _value(min(200, slots), "estimated"))
            yield dict(t_ms=time, player=player, **snapshot)


def _periods(jobs, start, end, unknown_orders):
    periods = []
    at = start

    def append(lo, hi, kind, evidence):
        if lo < hi:
            if periods and periods[-1]["kind"] == kind and periods[-1]["end_ms"] == lo:
                periods[-1]["end_ms"] = hi
            else:
                periods.append(dict(start_ms=lo, end_ms=hi, kind=kind, evidence=evidence))

    unknown_from = min(unknown_orders, default=end)
    for job in jobs:
        start_ms = job["start_ms"]["value"]
        if start_ms is None:
            if job["status"] == "pending":
                unknown_from = min(unknown_from, job["ordered_ms"])
            continue
        stop = job.get("end_ms", end)
        ready = job.get("ready_ms", start_ms)
        if ready >= end or stop <= at:
            continue
        append(at, min(ready, unknown_from, end), "empty_queue", "estimated")
        at = max(at, min(ready, unknown_from, end))
        if start_ms > ready:
            waiting = min(start_ms, stop, unknown_from, end)
            append(at, waiting, "unknown", "unknown")
            at = max(at, waiting)
        if at >= unknown_from:
            break
        kind = ("unknown" if job["evidence"] == "unknown" or job["status"] in
                {"superseded_by_age_arrival", "pending"} else "research" if job["kind"] == "tech" else "production")
        append(at, min(stop, unknown_from, end), kind, "unknown" if kind == "unknown" else "estimated")
        at = max(at, min(stop, unknown_from, end))
    append(at, min(unknown_from, end), "empty_queue", "estimated")
    append(max(at, unknown_from), end, "unknown", "unknown")
    return periods


def _sync(sync):
    status = sync[2] if sync is not None and len(sync) == 3 else "experimental_signal"
    result: Row = v1._sync_rows(sync[:2] if sync is not None else None)
    result["total_res_status"] = status
    for sample in result["samples"]:
        for player in sample["players"].values():
            player["total_res"].update(status=status, signal="total_resource_stock")
    return result


def _build(replay, catalog, initial, sync=None, *, commands=None, civs=None, duplicate_rule=False,
           id_order_bound=True, modifiers=True, dynamic_builders=False, calibration=None, cancellations=True,
           exclude_effects=(), arrivals_override=None, bounds_rule=None, reliability_horizon=None,
           cancel_slots="group") -> Row:
    if calibration is not None and any(group not in v1.GROUPS or type(alpha) not in (int, float)
                                       or not isfinite(alpha) for group, alpha in calibration.items()):
        raise ValueError("Calibración inválida.")
    if calibration is not None:
        calibration = {group: calibration[group] for group in v1.GROUPS if group in calibration}
    events, command_warning, mismatches = _event_rows(replay, commands)
    initial_known = initial is not None and initial.get("status") == "ok"
    nomad = initial_known and initial is not None and initial.get("start") == "nomad"
    objects = initial["objects"] if initial is not None and initial_known else ()
    initial_rows: dict[int, Row] = {o["instance_id"]: o for o in objects if v1._instance(o["instance_id"])}
    maximum = max(initial_rows, default=None)
    duration = replay["meta"].get("duration_ms", max((e["t_ms"] for e in events), default=0))
    players = sorted({p["number"] for p in replay["players"]})
    civs = {p: civs[p] for p in players if civs is not None and p in civs}
    buildings = v1._building_orders(events, catalog)
    producers, prerequisites = v1._catalog_rules(catalog)
    links: dict[int, Row]
    conflicts: dict[int, str]
    links, conflicts = v1._positional_links(events, buildings, maximum) if maximum is not None else ({}, {})
    unresolved = (_producer_links(events, buildings, maximum, links, conflicts, producers)
                  if maximum is not None else {})
    entities, bounds, functional, deleted = _reconcile_entities(
        events, initial_rows, maximum, buildings, links, conflicts, unresolved, catalog, id_order_bound, bounds_rule)
    transitions: list[Row] = []
    _construction(events, buildings, links, functional, deleted, transitions, maximum, dynamic_builders, duration)
    owners: dict[int, int | None] = {i: entry.get("owner") for i, entry in initial_rows.items()}
    types: dict[int, int | None] = {i: entry["object_id"] for i, entry in initial_rows.items() if entry["class_id"] == 80}
    for ident, link in links.items():
        building = buildings[link["build_seq"]]
        owners[ident], types[ident] = building["player"], building["building_id"]
    orders = _orders(events, catalog, owners)
    for order in orders.values():
        if order["building_type"] is not None:
            for ident in order["building_ids"]:
                types.setdefault(ident, order["building_type"])
        player = order["attributed_player"]["value"]
        if player is not None:
            for ident in order["building_ids"]:
                owners.setdefault(ident, player)
    arrivals = v1.age_arrivals(replay.get("chat", [])) if arrivals_override is None else arrivals_override
    effects = [effect for effect in pm.registry(catalog) if effect["status"] == pm.VERIFIED
               and effect["id"] not in exclude_effects] if modifiers else []
    sim = _Queues(orders, arrivals, types, owners, effects, civs, duplicate_rule, cancellations=cancellations,
                  cancel_slots=cancel_slots)
    sim.run(events)
    technologies = _technologies(list(orders.values()), arrivals, prerequisites, transitions)
    queues = []
    cancel_targets = {r["building_instance_id"] for r in sim.cancelled if r["building_instance_id"] is not None}
    for ident in sorted(sim.first_order.keys() | cancel_targets):
        first = sim.first_order.get(ident)
        tc_player, tc_start = sim.tc_first.get(ident, (None, None))
        if tc_start is not None:
            start = 0 if tc_start < 10_000 and not nomad else tc_start
        else:
            start = first if first is not None else functional[ident]["t_ms"]
        end = min(sim.deleted.get(ident, duration), duration)
        periods = _periods(sim.jobs[ident], start, end, sim.layout_gaps[ident])
        queues.append(dict(instance_id=ident, building_type=types.get(ident), player=owners.get(ident),
                           first_villager_order_ms=tc_start, tc_player=tc_player,
                           start_ms=start, end_ms=end, jobs=sim.jobs[ident], periods=periods))
    changes = {p: defaultdict(Counter) for p in players}
    capacity_reason = "initial_tc_unavailable" if nomad else None if initial_known else "initial_objects_unavailable"
    _capacity_changes(catalog, initial_rows, capacity_reason is None, buildings, deleted, changes)
    unknowns = dict(population_alive=_unknown("no_verified_losses"),
                    population_capacity=_unknown("capacity_is_per_player"),
                    population_blocked=_unknown("no_verified_population_or_capacity"),
                    resources={k: _unknown("no_verified_resource_stocks") for k in ("food", "wood", "stone", "gold")})
    warnings = (["initial_objects_unavailable"] if maximum is None else
                ["initial_objects_unverified_save"] if (initial or {}).get("validation") != "sage_67_2" else [])
    if command_warning:
        warnings.append(command_warning)
    if mismatches:
        warnings.append("queue_layout_mismatch")
    build_id = replay["meta"].get("game_build")
    if sim.applied and build_id is not None and build_id != pm.BUILD:
        warnings.append("production_modifiers_verified_on_other_build")
    return dict(
        warnings=warnings, duration_ms=duration, players=players, unknowns=unknowns,
        algorithm=dict(version=VERSION, catalog_id=catalog.id if catalog is not None else None,
                       validation=dict(reference_build=pm.BUILD, status="experimental"),
                       rules=dict(L1=True, L2=True, queue="fifo_shortest_by_entry_count", duplicate_rule=duplicate_rule,
                                  id_order_bound=id_order_bound, modifiers=modifiers, cancellations=cancellations,
                                  cancel_slots=cancel_slots,
                                  dynamic_builders=dynamic_builders, calibration=calibration,
                                  retrospective=True, chained_builder_orders="treated_as_immediate",
                                  excluded_effects=list(exclude_effects), external_age_arrivals=arrivals_override is not None)),
        catalog=_value(catalog.id, "observed") if catalog is not None else _unknown("catalog_unavailable"),
        game_build=_value(build_id, "observed") if build_id is not None else _unknown("game_build_unavailable"),
        initial_max_id=_value(maximum, "reconstructed") if maximum is not None else _unknown("initial_objects_unavailable"),
        civs={str(p): _value(civ, "observed", source="external") for p, civ in sorted(civs.items())},
        command_coverage=dict(status=command_warning or "ok", actions=len(events), layout_mismatch=mismatches),
        modifier_applications=[dict(effect=effect, n=sim.applied[effect["id"]]) for effect in effects
                               if sim.applied[effect["id"]]],
        entities=entities, buildings=list(buildings.values()), orders=list(orders.values()),
        queues=queues, technologies=technologies, cancellations=sim.cancelled, free_units=sim.free,
        production=list(_production(orders, sim, bounds, maximum, catalog, calibration, changes,
                                    id_order_bound, capacity_reason, reliability_horizon)),
        transitions=sorted(transitions, key=lambda row: row["t_ms"]), sync=_sync(sync),
        age_arrivals={str(p): {age: arrivals[p, age] for age in AGES if (p, age) in arrivals} for p in players})


def build(replay, catalog, initial, sync=None, *, commands=None, civs=None, duplicate_rule=False,
          id_order_bound=True, modifiers=True, dynamic_builders=False, calibration=None) -> Row:
    """Simula las entradas FIFO y reconcilia el resultado con la evidencia disponible.

    SYNC admite un tercer elemento con el estado de validación de total_res.
    Las órdenes encadenadas de constructores se procesan en el instante de emisión.
    """
    return _build(replay, catalog, initial, sync, commands=commands, civs=civs, duplicate_rule=duplicate_rule,
                  id_order_bound=id_order_bound, modifiers=modifiers, dynamic_builders=dynamic_builders,
                  calibration=calibration)


def state_at(state, t_ms) -> Row:
    """Consulta el estado al final del instante; incluye estimaciones y observaciones retrospectivas."""
    view = v1.state_at(state, t_ms)
    for player in view["players"].values():
        player["population_capacity"] = player["production"]["population_capacity"]
    return view


def tc_idle(state) -> list[Row]:
    """TC-segundos por edad, medidos desde la ventana de Idle TC v2."""
    totals = defaultdict(Counter)
    for queue in state["queues"]:
        player, first = queue["tc_player"], queue["first_villager_order_ms"]
        if player is None or first is None:
            continue
        bounds = state["age_arrivals"].get(str(player), {})
        for period in queue["periods"]:
            start, end, kind = period["start_ms"], period["end_ms"], period["kind"]
            for age, ms in _split(start, end, bounds):
                totals[player][age, kind] += ms / 1000
                if kind == "empty_queue" and end - start >= MIN_IDLE_S * 1000:
                    totals[player][age, "idle"] += ms / 1000
        totals[player]
    return [dict(player=player, age=age, evidence="estimated", status="experimental",
                 production_s=_value(round(totals[player][age, "production"], 3), "estimated"),
                 research_s=_value(round(totals[player][age, "research"], 3), "estimated"),
                 empty_queue_s=_value(round(totals[player][age, "empty_queue"], 3), "estimated"),
                 unknown_s=_value(round(totals[player][age, "unknown"], 3), "reconstructed"),
                 idle_s=_value(round(totals[player][age, "idle"], 3), "estimated"),
                 potentially_blocked_s=_unknown("population_blocking_unobservable"))
            for player in sorted(totals) for age in AGES]
