"""Cobertura condicional sobre objetos de recursos iniciales."""

from collections import Counter, defaultdict
from math import dist, floor

from . import resources, spatial, threat

FOOD = {"fish", "herdable", "huntable"}
TYPES = set(resources.DEPOSIT_LINK) | FOOD
GRID = 8


def reliability(resource_map, kind):
    if resource_map is None:
        return "unknown"
    if kind in resource_map.get("unreliable_categories", ()):
        return "unreliable"
    if kind in resource_map.get("incomplete_categories", ()):
        return "incomplete"
    return "classified"


class InitialResources:
    """Índice reutilizado al evaluar áreas en distintos instantes."""

    def __init__(self, resource_map, bases, players):
        self.map = resource_map
        self.groups: dict = {}
        self.members: dict = {}
        self.grid: dict = defaultdict(list)
        if resource_map is None:
            return
        groups = list(resource_map["deposits"])
        for obj in resource_map["objects"]:
            if obj["category"] in FOOD:
                point = spatial.position((obj["x"], obj["y"]))
                if point is None:
                    continue
                distances = {p: spatial.distance(point, bases.get(p)) for p in players}
                groups.append(dict(id=f'{obj["category"]}:{obj["instance_id"]}', type=obj["category"],
                                   members=[obj], base_distances=distances,
                                   territory=resources.territory(distances, players)))
        for group in groups:
            samples = []
            for obj in group["members"]:
                if obj.get("off_map"):
                    continue
                point = spatial.position((obj["x"], obj["y"]))
                if point is None:
                    continue
                ident = obj["instance_id"]
                samples.append((ident, point))
                self.members[ident] = (group["id"], point, obj.get("territory", group["territory"]))
                self.grid[floor(point[0] / GRID), floor(point[1] / GRID)].append((ident, point))
            if samples:
                self.groups[group["id"]] = dict(group, samples=samples,
                                                 reliability=reliability(resource_map, group["type"]))

    def covered(self, area):
        if self.map is None or area["status"] != "ok":
            return None
        x, y = area["point"]
        limit = area["range"] + (area["half_side"] or 0)
        left, right = floor((x - limit) / GRID), floor((x + limit) / GRID)
        top, bottom = floor((y - limit) / GRID), floor((y + limit) / GRID)
        if (right - left + 1) * (bottom - top + 1) > len(self.grid):
            cells = self.grid.values()
        else:
            cells = (self.grid.get((i, j), ()) for i in range(left, right + 1) for j in range(top, bottom + 1))
        return {ident for cell in cells for ident, point in cell if threat.covers(area, point)}

    def group_hits(self, ids):
        hits: dict = defaultdict(set)
        for ident in ids:
            hits[self.members[ident][0]].add(ident)
        return hits

    def side(self, ident, *, members=False):
        group, _, side = self.members[ident]
        return side if members else self.groups[group]["territory"]


def _member_distance(point, samples):
    if len(samples) == 1:
        return dist(point, samples[0][1])
    return min(dist(point, target) for _, target in samples)


def _site_result(site, area, index, hits, previous=None):
    if hits is None:
        return dict(seq=site["seq"], status="unknown", area=area, groups=None, evidence="estimated")
    counts = Counter(index.members[ident][0] for ident in hits)
    if previous is not None:
        rows = [row if row["within"] == (n := counts.get(row["id"], 0))
                else dict(row, within=n, proportion=n / row["total"]) for row in previous]
    else:
        rows = []
        point = area["point"]
        for key, group in index.groups.items():
            samples = group["samples"]
            total, n = len(samples), counts.get(key, 0)
            rows.append({"id": key, "type": group["type"], "side": group["territory"], "total": total,
                         "within": n, "proportion": n / total, "min_distance": _member_distance(point, samples),
                         "reliability": group["reliability"], "evidence": "estimated"})
    return dict(seq=site["seq"], status="ok", area=area, groups=rows, evidence="estimated")


def analyze(sites, rows, index, players, t_ms, level, *, footprint=True, detail=True, _nominal=None) -> dict:
    if level == "effective":
        return dict(status="unavailable", level=level, t_ms=t_ms, reason="game_state_unknown",
                    sites=None, players=None, military_distances=None)
    rows = [row for row in rows if row["t_ms"] <= t_ms and row.get("repeat_of_seq") is None]
    prepared = [(site, threat.area_at(site, t_ms, level, footprint=footprint))
                for site in sites if site["t_ms"] <= t_ms]
    covered = [(site, area, index.covered(area)) for site, area in prepared]
    by_player = {}
    for player, side in zip(players, ("a", "b")):
        rivals = [(site, area, hits) for site, area, hits in covered if site["player"] != player]
        missing = any(area["status"] != "ok" for _, area, _ in rivals)
        overlaps = Counter(ident for _, _, hits in rivals for ident in hits or ())
        groups_hit = index.group_hits(overlaps)
        deposits, alternatives = [], {}
        for kind in resources.DEPOSIT_LINK:
            own = [group for group in index.groups.values() if group["territory"] == side and group["type"] == kind]
            options = [] if missing else [group for group in own if group["id"] not in groups_hit]
            quality = reliability(index.map, kind)
            alternatives[kind] = dict(count=len(options) if own and not missing else None,
                                      deposits=[dict(id=g["id"], base_distance=g["base_distances"].get(player))
                                                for g in options], reliability=quality, evidence="estimated")
            for group in own:
                hits = groups_hit.get(group["id"])
                if hits:
                    deposits.append(dict(id=group["id"], type=kind, reliability=quality,
                                         coverage=[dict(instance_id=i, areas=overlaps[i]) for i in sorted(hits)],
                                         evidence="estimated"))
        expansions = []
        for row in rows:
            ident = row["building_id"]
            if row["player"] != player or (ident not in resources.CAMP_TYPES
                                           and threat.FAMILIES.get(ident) != "town_center"):
                continue
            results = [(site["seq"], threat.covers(area, (row["x"], row["y"]))) for site, area, _ in rivals]
            seqs = [seq for seq, hit in results if hit]
            unknown = spatial.position((row["x"], row["y"])) is None or any(hit is None for _, hit in results)
            categories = resources.CAMP_TYPES.get(ident, tuple(sorted(TYPES)))
            expansions.append(dict(seq=row["seq"], areas=seqs,
                                   status="covered" if seqs else "unknown" if unknown else "outside",
                                   reliability={kind: reliability(index.map, kind) for kind in categories},
                                   evidence="estimated"))
        by_player[player] = dict(deposits=deposits if index.map is not None else None, alternatives=alternatives,
                                 expansions=expansions, coverage_partial=missing, evidence="estimated")
    distances = None
    if _nominal is not None:
        distances = _nominal["military_distances"]
    elif detail and index.map is not None:
        military = [(row["seq"], (row["x"], row["y"])) for row in rows
                    if row["role"] == "military" and row["x"] is not None and row["y"] is not None]
        distances = [
            dict(id=key, reliability=group["reliability"], evidence="estimated",
                 orders=[{"seq": seq, "distance": _member_distance(point, group["samples"])}
                         for seq, point in military])
            for key, group in index.groups.items() if group["type"] in resources.DEPOSIT_LINK
        ]
    previous = {row["seq"]: row["groups"] for row in _nominal["sites"]} if _nominal is not None else {}
    return dict(status="unknown" if index.map is None else "ok", level=level, t_ms=t_ms, evidence="estimated",
                incomplete_categories=None if index.map is None else index.map.get("incomplete_categories", []),
                unreliable_categories=None if index.map is None else index.map.get("unreliable_categories", []),
                sites=[_site_result(site, area, index, hits, previous.get(site["seq"]))
                       for site, area, hits in covered] if detail else None,
                players=by_player, military_distances=distances)


def analyze_levels(sites, rows, index, players, t_ms, *, footprint=True) -> dict:
    # Las distancias a los objetos iniciales son las mismas en ambos niveles.
    nominal = analyze(sites, rows, index, players, t_ms, "nominal", footprint=footprint)
    potential = analyze(sites, rows, index, players, t_ms, "potential", footprint=footprint, _nominal=nominal)
    return dict(nominal=nominal, potential=potential)


def compare(site, positions, index, t_ms, level="potential", *, footprint=True) -> dict:
    if len(positions) != 2:
        raise ValueError("La comparación requiere dos posiciones.")
    options = []
    for point in positions:
        area = threat.area_at(dict(site, point=point), t_ms, level, footprint=footprint)
        hits = index.covered(area)
        counts = Counter((index.groups[index.members[i][0]]["type"], index.side(i, members=True)) for i in hits or ())
        options.append(dict(point=spatial.position(point), status="ok" if hits is not None else "unknown",
                            coverage=[dict(type=kind, side=side, count=count, reliability=reliability(index.map, kind))
                                      for (kind, side), count in sorted(counts.items())] if hits is not None else None,
                            area=area, evidence="estimated"))
    return dict(interpretation="hypothetical_positions", options=options, evidence="estimated")
