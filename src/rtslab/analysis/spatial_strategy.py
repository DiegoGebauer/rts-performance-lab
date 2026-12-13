"""Hipótesis espaciales experimentales y secuencias de órdenes relacionadas."""

from bisect import bisect_right
from collections import defaultdict
from math import dist, hypot

from . import exposure, resources, spatial, territory, threat

RESPONSE_MS = 180_000
HYPOTHESES = ("tower_rush", "defensive_towers", "forward_castle", "castle_drop",
              "gold_pressure", "stone_pressure", "exposed_expansion", "forward_military")


class _Hypothesis:
    def __init__(self):
        self.support: list[dict] = []
        self.against: list[dict] = []
        self.missing: set[str] = set()

    def add(self, code, *seqs):
        item = dict(code=code, seqs=list(seqs))
        if item not in self.support:
            self.support.append(item)

    def result(self):
        return dict(status="compatible" if self.support else "unknown" if self.missing else "not_observed",
                    evidence_for=self.support, evidence_against=self.against, missing=sorted(self.missing),
                    seqs=sorted({seq for item in self.support for seq in item["seqs"]}),
                    interpretation="hypothesis", evidence="estimated")


def _order_point(row):
    return spatial.position((row.get("x"), row.get("y")))


def _distance_to_order(row, point):
    start = _order_point(row)
    if start is None:
        return None
    end = spatial.position(row.get("end"))
    if end is None or end == start:
        return dist(start, point)
    dx, dy = end[0] - start[0], end[1] - start[1]
    f = ((point[0] - start[0]) * dx + (point[1] - start[1]) * dy) / (dx * dx + dy * dy)
    f = max(0, min(1, f))
    return dist((start[0] + dx * f, start[1] + dy * f), point)


def _near_area(area, point):
    if area["status"] != "ok" or point is None:
        return False
    h = area["half_side"] or 0
    x, y = area["point"]
    d = hypot(max(0, abs(point[0] - x) - h), max(0, abs(point[1] - y) - h))
    return area["min_range"] - spatial.NEAR_TILES <= d <= area["range"] + spatial.NEAR_TILES


def _timeline_item(kind, order, player, **details):
    return dict(kind=kind, t_ms=order["t_ms"], seq=order["seq"], player=player, evidence="estimated", **details)


def _area_checks(signal, check, hits, index, side, cause, site, economy, rival_base=None, *, check_base=False):
    seqs = [site["seq"]] if cause["seq"] == site["seq"] else [site["seq"], cause["seq"]]
    if check["status"] != "ok":
        signal.missing.add("range_or_site_position")
    if check_base:
        if rival_base is None:
            signal.missing.add("bases")
        elif threat.covers(check, rival_base):
            signal.add("rival_base_in_area", *seqs)
    if index.map is None:
        signal.missing.add("initial_resources")
    if any(exposure.reliability(index.map, kind) in {"incomplete", "unreliable"}
           for kind in ("gold", "stone", "berries", "wood")):
        signal.missing.add("resource_categories")
    if any(index.side(i) == side and index.groups[index.members[i][0]]["type"]
           in resources.DEPOSIT_LINK for i in hits or ()):
        signal.add("rival_side_deposit_in_area", *seqs)
    for row in economy:
        if _order_point(row) is None:
            signal.missing.add("rival_economy_position")
        elif threat.covers(check, _order_point(row)):
            signal.add("rival_economic_order_in_area", *seqs, row["seq"])


def analyze(orders, rows, sites, index, bases, players, t_ms, *, footprint=True, timeline=True) -> dict:
    players = sorted(set(players))
    if len(players) != 2:
        return dict(hypotheses={}, timeline=[], t_ms=t_ms, evidence="estimated")
    signals = {p: {name: _Hypothesis() for name in HYPOTHESES} for p in players}
    history = []
    ordered = sorted((r for r in orders if r["player"] in signals and r["t_ms"] <= t_ms), key=spatial.chronology)
    clicks: dict = {}
    for row in ordered:
        if row["kind"] == "tech" and row["id"] == spatial.CASTLE:
            clicks.setdefault(row["player"], spatial.chronology(row))
    active_sites = [s for s in sites if s["t_ms"] <= t_ms]
    ranged_sites = {s["seq"] for s in active_sites if s["nominal"]["status"] == "source" and s["point"] is not None}
    builds = sorted((r for r in rows if r["player"] in signals and r["t_ms"] <= t_ms
                     and r.get("repeat_of_seq") is None), key=spatial.chronology)
    by_seq = {r["seq"]: r for r in builds}
    by_player = {p: [r for r in builds if r["player"] == p] for p in players}
    economy = {p: [r for r in by_player[p] if territory.is_economy(r)] for p in players}
    rivals = dict(zip(players, reversed(players)))
    sides = dict(zip(players, ("a", "b")))
    responses = {p: [r for r in ordered if r["player"] == p and
                     (r["kind"] == "wall" or (r["kind"] == "unit" and r.get("military") is True)
                      or (r["kind"] == "building" and r["seq"] in by_seq
                          and (by_seq[r["seq"]]["role"] == "military" or territory.is_fortification(by_seq[r["seq"]]))))]
                 for p in players}
    response_times = {p: [spatial.chronology(r) for r in responses[p]] for p in players}
    bases_known = all(spatial.position(bases.get(p)) is not None for p in players)
    expansions: dict = defaultdict(list)
    for p in players:
        own = signals[p]
        if not bases_known:
            for name in HYPOTHESES:
                own[name].missing.add("bases")
        if index.map is None:
            for name in ("gold_pressure", "stone_pressure"):
                own[name].missing.add("initial_resources")
        for kind in ("gold", "stone"):
            if exposure.reliability(index.map, kind) in {"incomplete", "unreliable"}:
                own[f"{kind}_pressure"].missing.add("resource_category")
        before_castle = clicks.get(p, (t_ms, float("inf")))
        forward = [r for r in by_player[p] if r["zone"] == "forward"]
        if timeline and forward:
            first_forward = forward[0]
            history.append(_timeline_item("first_forward_order", first_forward, p))
            point = _order_point(first_forward)
            rival = rivals[p]
            if point is not None and first_forward["seq"] not in ranged_sites:
                _responses(history, responses[rival], response_times[rival], first_forward, first_forward, [point])
        units = [r for r in ordered if r["kind"] == "unit" and r["player"] == p
                 and spatial.chronology(r) < before_castle]
        military_unit = next((r for r in units if r.get("military") is True), None)
        for row in by_player[p]:
            if territory.is_expansion(row):
                expansions[p].append(row)
                if row["zone"] in ("forward", "intermediate"):
                    own["exposed_expansion"].add("expansion_outside_home", row["seq"])
                elif row["zone"] == "unknown":
                    own["exposed_expansion"].missing.add("expansion_position_or_zone")
            if row["role"] == "military" and spatial.chronology(row) < before_castle:
                if row["zone"] == "unknown":
                    own["forward_military"].missing.add("military_building_position_or_zone")
                if row["zone"] == "forward" and military_unit is not None:
                    own["forward_military"].add("forward_building_and_military_unit", row["seq"], military_unit["seq"])
                elif row["zone"] == "forward" and any(r.get("military") is None for r in units):
                    own["forward_military"].missing.add("unit_class")

    for site in active_sites:
        p, family = site["player"], site["family"]
        rival = rivals[p]
        own = signals[p]
        row = by_seq[site["seq"]]
        zone = row["zone"]
        first = spatial.chronology(site)
        before_castle = clicks.get(p, (t_ms, float("inf")))
        tower = family in threat.TOWERS
        forward_castle = family in threat.CASTLES and zone == "forward"
        if tower:
            if zone == "home" and row["near_own_economy"] is not None:
                own["defensive_towers"].add("home_tower_near_own_economy", site["seq"], row["near_own_economy"]["seq"])
            elif zone == "home" and row.get("near_initial_own_tc"):
                own["defensive_towers"].add("home_tower_near_initial_tc", site["seq"])
            elif zone == "unknown" or (zone == "home" and any(
                    spatial.chronology(r) < first and _order_point(r) is None for r in economy[p])):
                own["defensive_towers"].missing.add("tower_or_economy_position")
            if first < before_castle:
                if zone == "forward":
                    own["tower_rush"].add("forward_tower_before_castle", site["seq"])
                elif zone == "unknown":
                    own["tower_rush"].missing.add("tower_position_or_zone")
        if forward_castle:
            own["forward_castle"].add("forward_castle_order", site["seq"])
        elif family in threat.CASTLES and zone == "unknown":
            for name in ("forward_castle", "castle_drop"):
                own[name].missing.add("castle_position_or_zone")

        earlier_economy = [r for r in economy[rival] if spatial.chronology(r) < first]
        changes = [site, *(tech for tech in site["effects"] if first < spatial.chronology(tech)
                           and tech["t_ms"] <= t_ms)]
        change_times = [spatial.chronology(change) for change in changes]
        areas = [threat.area_at(site, change["t_ms"], "potential", seq=change["seq"], footprint=footprint)
                 for change in changes]
        previous_groups = set()
        for cause, area in zip(changes, areas):
            tick = spatial.chronology(cause)
            hits = index.covered(area)
            groups = index.group_hits(hits or ())
            if tower and tick < before_castle and zone != "forward":
                _area_checks(own["tower_rush"], area, hits, index, sides[rival], cause, site, earlier_economy)
            if forward_castle:
                _area_checks(own["castle_drop"], area, hits, index, sides[rival], cause, site,
                             [r for r in economy[rival] if spatial.chronology(r) < tick],
                             bases.get(rival), check_base=True)
            if family in threat.FORTIFICATIONS:
                for kind in ("gold", "stone"):
                    pressure = signals[rival][f"{kind}_pressure"]
                    if area["status"] != "ok":
                        pressure.missing.add("rival_range_or_site_position")
                    if any(index.side(i, members=True) == sides[rival]
                           and index.groups[index.members[i][0]]["type"] == kind for i in hits or ()):
                        seqs = [site["seq"]] if cause is site else [site["seq"], cause["seq"]]
                        pressure.add("own_side_initial_objects_in_rival_area", *seqs)
            if not timeline or area["status"] != "ok":
                continue
            if cause is site:
                history.append(_timeline_item("area_ordered", cause, p, site_seq=site["seq"],
                                              completion="unknown", levels=["nominal", "potential"]))
            new_groups = sorted(groups.keys() - previous_groups)
            affected = []
            for key in new_groups:
                group = index.groups[key]
                history.append(_timeline_item("initial_resource_enters_area", cause, p, site_seq=site["seq"],
                                              group=key, type=group["type"], side=group["territory"],
                                              reliability=exposure.reliability(index.map, group["type"])))
                if group["territory"] == sides[rival]:
                    affected.extend(index.members[i][1] for i in groups[key])
            previous_groups = set(groups)
            affected.extend(point for r in earlier_economy if (point := _order_point(r)) is not None
                            and threat.covers(area, point))
            if cause is site and threat.covers(area, bases.get(rival)):
                affected.append(bases[rival])
            if affected or cause is site:
                _responses(history, responses[rival], response_times[rival], cause, site, affected or [area["point"]])

        for target in [*economy[p], *economy[rival]]:
            tick = spatial.chronology(target)
            if tick <= first:
                continue
            area = areas[bisect_right(change_times, tick) - 1]
            point = _order_point(target)
            covers = threat.covers(area, point)
            if forward_castle and target["player"] == rival:
                if covers:
                    own["castle_drop"].add("rival_economic_order_in_area", site["seq"], target["seq"])
                elif covers is None:
                    own["castle_drop"].missing.add("rival_economy_position_or_range")
            if timeline and (covers or _near_area(area, point)):
                history.append(_timeline_item("new_economic_order_in_area" if covers else "new_economic_order_near_area",
                                              target, target["player"], site_seq=site["seq"]))
                if target["player"] == rival and point is not None:
                    _responses(history, responses[rival], response_times[rival], target, site, [point])
        for expansion in expansions[rival]:
            tick = spatial.chronology(expansion)
            if tick < first:
                continue
            area = areas[bisect_right(change_times, tick) - 1]
            covered = threat.covers(area, _order_point(expansion))
            signal = signals[rival]["exposed_expansion"]
            if covered:
                signal.add("expansion_order_in_rival_area", expansion["seq"], site["seq"])
            elif covered is None:
                signal.missing.add("rival_range_or_expansion_position")

    result = {}
    for p, by_name in signals.items():
        tower_rush = by_name["tower_rush"]
        if not any(item["code"] == "forward_tower_before_castle" for item in tower_rush.support):
            tower_rush.against.extend(by_name["defensive_towers"].support)
        result[p] = {name: signal.result() for name, signal in by_name.items()}
    return dict(hypotheses=result, timeline=sorted(history, key=spatial.chronology), t_ms=t_ms, evidence="estimated")


def _responses(history, orders, times, cause, site, affected):
    start = bisect_right(times, spatial.chronology(cause))
    end = bisect_right(times, (cause["t_ms"] + RESPONSE_MS, float("inf")))
    for row in orders[start:end]:
        distances = [d for point in affected if (d := _distance_to_order(row, point)) is not None]
        nearest = min(distances, default=None)
        if nearest is None or nearest <= spatial.NEAR_TILES:
            history.append(_timeline_item("subsequent_rival_order", row, row["player"], site_seq=site["seq"],
                                          after_seq=cause["seq"], distance=nearest, order_kind=row["kind"],
                                          delay_ms=row["t_ms"] - cause["t_ms"]))
