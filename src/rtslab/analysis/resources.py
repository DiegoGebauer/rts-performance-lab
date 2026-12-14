"""Geometría de los recursos presentes al inicio de un mapa."""

from collections import defaultdict
from math import dist, floor

from ..ingest.initial_objects import INCOMPLETE_CATEGORIES
from . import spatial

DEPOSIT_LINK = {"gold": 3, "stone": 3, "berries": 3, "wood": 2}
CAMP_TILES = 6
CAMP_TYPES = {
    584: ("gold", "stone"),
    562: ("wood",),
    68: ("berries",),
    1734: ("berries",),
    1808: ("gold", "stone", "wood"),
    2556: tuple(DEPOSIT_LINK),
}


def territory(distances, players):
    """a y b corresponden a los dos números de jugador en orden ascendente."""
    if len(players) != 2:
        return "unknown"
    da, db = (distances.get(p) for p in players)
    if da is None or db is None or da + db == 0:
        return "unknown"
    ratio = da / (da + db)
    return "a" if ratio < spatial.HOME_RATIO else "b" if ratio > spatial.FORWARD_RATIO else "neutral"


def _point(obj):
    return obj["x"], obj["y"]


def _components(objects, link):
    """Enlace simple. Solo las nueve celdas vecinas pueden contener un enlace."""
    cells = [(floor(obj["x"] / link), floor(obj["y"] / link)) for obj in objects]
    grid: dict[tuple[int, int], dict[int, None]] = defaultdict(dict)
    for i, cell in enumerate(cells):
        grid[cell][i] = None
    for i, cell in enumerate(cells):
        if i not in grid[cell]:
            continue
        del grid[cell][i]
        component = [i]
        for current in component:
            x, y = cells[current]
            point = _point(objects[current])
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    bucket = grid.get((x + dx, y + dy))
                    if bucket:
                        neighbors = [j for j in bucket if dist(point, _point(objects[j])) <= link]
                        for j in neighbors:
                            del bucket[j]
                        component.extend(neighbors)
        yield [objects[j] for j in sorted(component)]


def deposit_distance(point, deposit):
    return min(dist(point, _point(obj)) for obj in deposit["members"])


def relationships(point, deposits, types=DEPOSIT_LINK, *, radius=None):
    found = []
    for deposit in deposits:
        if deposit["type"] in types:
            distance = deposit_distance(point, deposit)
            if radius is None or distance <= radius:
                found.append(dict(id=deposit["id"], type=deposit["type"], distance=distance,
                                  territory=deposit["territory"], evidence="estimated"))
    return sorted(found, key=lambda entry: (entry["distance"], entry["id"]))


def build(objects, bases, orders, *, players, category_source=None) -> dict:
    players = sorted(set(players))
    bases = {p: spatial.position(bases.get(p)) for p in players}
    reconstructed: list[dict] = [dict(obj, evidence="reconstructed")
                                  for obj in sorted(objects, key=lambda o: o["instance_id"]) if not obj.get("off_map")]
    deposits = []
    for kind, link in DEPOSIT_LINK.items():
        members = [obj for obj in reconstructed if obj["category"] == kind]
        for component in _components(members, link):
            count = len(component)
            deposit: dict = dict(id=f'{kind}:{component[0]["instance_id"]}', type=kind,
                           x=sum(obj["x"] for obj in component) / count,
                           y=sum(obj["y"] for obj in component) / count, count=count, members=component,
                           evidence="estimated")
            distances = {p: deposit_distance(base, deposit) if base is not None else None
                         for p, base in bases.items()}
            deposit.update(base_distances=distances, territory=territory(distances, players))
            deposits.append(deposit)
    for obj in reconstructed:
        if obj["category"] in ("gold", "stone"):
            distances = {p: spatial.distance(_point(obj), base) for p, base in bases.items()}
            obj.update(base_distances=distances, territory=territory(distances, players),
                       territory_evidence="estimated")

    camps = []
    for order in sorted(orders, key=spatial.chronology):
        building_id = order["id"]
        if order["kind"] != "building" or building_id not in CAMP_TYPES:
            continue
        point = spatial.position((order.get("x"), order.get("y")))
        nearby = None if point is None else relationships(point, deposits, CAMP_TYPES[building_id], radius=CAMP_TILES)
        camps.append({**{key: order[key] for key in ("player", "seq", "t_ms")}, "building_id": building_id,
                      "deposits": nearby, "evidence": "estimated"})
    result: dict = dict(players=players, objects=reconstructed, deposits=deposits, camps=camps,
                        incomplete_categories=list(INCOMPLETE_CATEGORIES),
                        thresholds=dict(deposit_link=dict(DEPOSIT_LINK), camp_tiles=CAMP_TILES))
    if category_source is not None and category_source != "builtin":
        # La clase de presa incluye fauna sin comida: en SAGE la precisión de "caza" baja a 0,88.
        result.update(incomplete_categories=[], unreliable_categories=["huntable"], category_source=category_source,
                      category_validation="not_independent")
    return result
