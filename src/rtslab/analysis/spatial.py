"""Geometría experimental de órdenes BUILD en un duelo."""

from math import dist
from statistics import median

from ..ingest.start_positions import TC_IDS

ALGORITHM_VERSION = 2
HOME_RATIO = 0.4
FORWARD_RATIO = 0.6
NEAR_TILES = 10
MIN_BASE_ORDERS = 3
MAX_COORDINATE = 100_000  # cota de cordura, muy por encima de cualquier mapa

BASE_IDS = frozenset({70, 68, 562, 584, 1734, 1808, 2556})
ECONOMY_IDS = frozenset({68, 562, 584, 50, 71, 109, 621, 1734, 1889, 1808, 2556})
TOWER_IDS = frozenset({79, 234, 235, 236, 1665})
CASTLE_IDS = frozenset({82, 1251})
MILITARY_IDS = frozenset({12, 87, 101, 49})
FEUDAL = 101
CASTLE = 102
FORTIFICATIONS = {"tower", "castle"}
THREAT_ROLES = FORTIFICATIONS | {"military"}
ROLES = {building_id: role for role, ids in (
    ("economy", ECONOMY_IDS), ("tower", TOWER_IDS), ("castle", CASTLE_IDS),
    ("military", MILITARY_IDS), ("house", {70}),
) for building_id in ids}


def thresholds():
    return dict(home_ratio=HOME_RATIO, forward_ratio=FORWARD_RATIO,
                near_tiles=NEAR_TILES, min_base_orders=MIN_BASE_ORDERS)


def coordinate(value):
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if 0 <= value <= MAX_COORDINATE:  # descarta también NaN e infinito
            return float(value)
    return None


def position(value):
    if isinstance(value, (list, tuple)) and len(value) == 2:
        x, y = map(coordinate, value)
        if x is not None and y is not None:
            return (x, y)
    return None


def distance(a, b):
    return dist(a, b) if a is not None and b is not None else None


def chronology(row):
    return row["t_ms"], row["seq"]


def _geometry(point, own, rival):
    d_own, d_rival = distance(point, own), distance(point, rival)
    if d_own is None or d_rival is None or d_own == d_rival == 0:
        return d_own, d_rival, None, "unknown"
    ratio = d_own / (d_own + d_rival)
    zone = "home" if ratio < HOME_RATIO else "forward" if ratio > FORWARD_RATIO else "intermediate"
    return d_own, d_rival, ratio, zone


def _near(point, earlier, radius: int | None = NEAR_TILES):
    best = None
    if point is not None:
        for row in earlier:
            d = dist(point, (row["x"], row["y"]))
            if (radius is None or d <= radius) and (best is None or d < best["distance"]):
                best = dict(building_id=row["building_id"], t_ms=row["t_ms"], seq=row["seq"], distance=d)
    return best


def _summary(rows, bases_known, castle_click) -> dict:
    unique = [row for row in rows if row["repeat_of_seq"] is None]
    fortified = [row for row in unique if row["role"] in FORTIFICATIONS]
    window = [row for row in unique if castle_click is None or chronology(row) < castle_click]
    towers = [row for row in window if row["role"] == "tower"]
    forward = [row for row in window if row["zone"] == "forward"]
    forward_towers = [row for row in forward if row["role"] == "tower"]
    seqs = []
    if forward_towers and len(forward) >= 2:
        signal = "compatible"
        tower = forward_towers[0]
        support = next(row for row in forward if row is not tower)
        seqs = [row["seq"] for row in sorted((tower, support), key=chronology)]
    elif not bases_known or any(row["x"] is None or row["y"] is None for row in towers):
        signal = "unknown"
    else:
        signal = "not_observed"
    return dict(
        coverage=dict(build_orders=len(rows),
                      with_coordinates=sum(row["x"] is not None and row["y"] is not None for row in rows),
                      with_known_zone=sum(row["zone"] != "unknown" for row in rows)),
        forward_towers=sum(row["role"] == "tower" and row["label"] == "forward" for row in fortified),
        defensive_towers=sum(row["role"] == "tower" and row["label"] == "defensive" for row in fortified),
        forward_castles=sum(row["role"] == "castle" and row["label"] == "forward" for row in fortified),
        defensive_castles=sum(row["role"] == "castle" and row["label"] == "defensive" for row in fortified),
        forward_builds=sum(row["label"] == "forward" for row in unique),
        potential_pressure=sum(row["near_rival_economy"] is not None for row in fortified),
        tower_rush_signal=dict(status=signal, seqs=seqs),
    )


def _threat(point, row, deposits, own_camps, rival_camps):
    from .resources import relationships

    row.update(nearest_deposits=None, near_deposits=None, nearest_own_camp=None, nearest_rival_camp=None,
               range_tiles=None, range_status="unknown")
    if deposits is None or point is None or not (row["role"] in THREAT_ROLES or row["building_id"] in TC_IDS):
        return
    nearest = dict.fromkeys(("gold", "stone", "berries", "wood"))
    nearby = []
    for entry in relationships(point, deposits):
        if nearest[entry["type"]] is None:
            nearest[entry["type"]] = entry
        if entry["distance"] <= NEAR_TILES:
            nearby.append(entry)
    row.update(nearest_deposits=nearest, near_deposits=nearby,
               nearest_own_camp=_near(point, own_camps, radius=None),
               nearest_rival_camp=_near(point, rival_camps, radius=None))


def _territorial_summary(rows, rival_side, bases_known, resources_known):
    forward = [row for row in rows if row["repeat_of_seq"] is None and row["zone"] == "forward"]
    cluster = None
    if bases_known and resources_known:
        points = [(row["x"], row["y"]) for row in forward]
        cluster = max((sum(dist(point, other) <= NEAR_TILES for other in points) for point in points), default=0)
    rival_deposits = {row["seq"]: {entry["type"] for entry in row["near_deposits"] or ()
                                  if entry["territory"] == rival_side} for row in rows}
    fortified = [row for row in rows if row["repeat_of_seq"] is None and row["role"] in FORTIFICATIONS]
    near_rival = {kind: [row["seq"] for row in fortified if kind in rival_deposits[row["seq"]]]
                  for kind in ("gold", "stone")}
    seqs = [row["seq"] for row in forward if row["role"] in THREAT_ROLES
            and (rival_deposits[row["seq"]] or row["near_rival_economy"] is not None)]
    status = ("compatible" if len(seqs) >= 2 else
              "not_observed" if bases_known and resources_known else "unknown")
    return dict(near_rival_resources=near_rival if bases_known and resources_known else None,
                forward_cluster=cluster,
                territorial_pressure=dict(status=status, seqs=seqs if status == "compatible" else [],
                                          interpretation="hypothesis", evidence="estimated"))


def analyze(orders, *, players, duel, town_centers=None, resources=None, catalog=None) -> dict:
    """Devuelve bases, filas BUILD y resumen por número de jugador."""
    rows: list[dict] = []
    result: dict = dict(algorithm_version=ALGORITHM_VERSION, thresholds=thresholds(), bases={},
                        rows=rows, summary={}, status="unavailable", reason="not_duel")
    players = sorted(set(players))
    if not duel or len(players) != 2:
        return result
    ordered = sorted((row for row in orders if row["kind"] in ("building", "tech")), key=chronology)
    if not any(row["kind"] == "building" for row in ordered):
        result["reason"] = "no_build_orders"
        return result

    clicks = {(row["player"], row["id"]): chronology(row) for row in ordered if row["kind"] == "tech"}
    base_rows = {p: [] for p in players}
    first_orders = {}
    for order in ordered:
        if order["kind"] != "building":
            continue
        player, building_id, t_ms, seq = (order[k] for k in ("player", "id", "t_ms", "seq"))
        x, y = coordinate(order.get("x")), coordinate(order.get("y"))
        repeat = None
        row = dict(player=player, t_ms=t_ms, seq=seq, building_id=building_id,
                   role=ROLES.get(building_id, "other"), x=x, y=y, used_for_base=False, evidence="estimated")
        if x is not None and y is not None:
            key = (player, building_id, x, y)
            if key in first_orders:
                repeat = first_orders[key]
            else:
                first_orders[key] = seq
                feudal = clicks.get((player, FEUDAL))
                if player in base_rows and building_id in BASE_IDS and (feudal is None or t_ms < feudal[0]):
                    base_rows[player].append(row)
        row["repeat_of_seq"] = repeat
        rows.append(row)

    header = {p: position((town_centers or {}).get(p)) for p in players}
    use_header = all(p is not None for p in header.values())
    bases = {}
    for p, candidates in base_rows.items():
        estimated = None
        if len(candidates) >= MIN_BASE_ORDERS:
            for row in candidates:
                row["used_for_base"] = True
            estimated = [median(row[axis] for row in candidates) for axis in ("x", "y")]
        bases[p] = dict(header=header[p], estimated=estimated, used=header[p] if use_header else estimated,
                        distance=distance(header[p], estimated))
    bases_known = all(base["used"] is not None for base in bases.values())
    result.update(status="ok", reason=None if bases_known else "base_unknown",
                  bases=dict(source="header" if use_header else "estimated_from_orders", players=bases))

    rivals = dict(zip(players, reversed(players)))
    economy = {p: [] for p in players}
    camps = {p: [] for p in players}
    camp_seqs = {camp["seq"] for camp in resources["camps"]} if resources is not None else set()
    deposits = resources["deposits"] if resources is not None else None
    by_player = {p: [] for p in players}
    for row in rows:
        p, rival = row["player"], rivals.get(row["player"])
        point = position((row["x"], row["y"]))
        d_own, d_rival, ratio, zone = _geometry(point, bases.get(p, {}).get("used"),
                                                bases.get(rival, {}).get("used"))
        near_own = _near(point, economy.get(p, ()))
        near_rival = _near(point, economy.get(rival, ()))
        label = zone if zone in ("home", "forward") else "indeterminate"
        if zone == "home" and row["role"] in FORTIFICATIONS and near_own is not None:
            label = "defensive"
        row.update(distance_own=d_own, distance_rival=d_rival, ratio=ratio, zone=zone,
                   label=label, near_own_economy=near_own, near_rival_economy=near_rival)
        _threat(point, row, deposits, camps.get(p, ()), camps.get(rival, ()))
        if catalog is not None and (row["role"] in FORTIFICATIONS or row["building_id"] in TC_IDS):
            base_range = catalog.stat("building", row["building_id"], "range")
            if base_range.status == "source":
                row.update(range_tiles=base_range.value, range_status="base_source", range_source=catalog.id)
        if p in by_player:
            by_player[p].append(row)
            if point is not None and row["role"] == "economy" and row["repeat_of_seq"] is None:
                economy[p].append(row)
            if point is not None and row["seq"] in camp_seqs and row["repeat_of_seq"] is None:
                camps[p].append(row)
    result["summary"] = {p: _summary(by_player[p], bases_known, clicks.get((p, CASTLE))) for p in players}
    for p, rival_side in zip(players, ("b", "a")):
        result["summary"][p].update(_territorial_summary(by_player[p], rival_side, bases_known,
                                                        deposits is not None))
    return result
