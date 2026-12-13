"""Tres lecturas geométricas de las órdenes de un duelo."""

from math import dist

from . import resources, spatial, threat

WALL_IDS = ({63, 64, 67, 72, 78, 80, 81, 85, 88, 90, 91, 92, 95, 117, 119, 155, 370,
             487, 488, 490, 491, 788, 1192} | set(range(659, 675)) | set(range(789, 805))
            | set(range(1379, 1395)) | set(range(1579, 1595)))


def is_economy(row):
    return row["role"] == "economy" or threat.FAMILIES.get(row["building_id"]) == "town_center"


def is_expansion(row):
    ident = row["building_id"]
    return ident in resources.CAMP_TYPES or threat.FAMILIES.get(ident) == "town_center"


def is_fortification(row):
    ident = row["building_id"]
    return (threat.FAMILIES.get(ident) in threat.FORTIFICATIONS or ident in WALL_IDS
            or row["role"] in spatial.FORTIFICATIONS | {"wall"})


def _comparable(d_own, d_rival):
    if d_own is None or d_rival is None:
        return "unknown"
    return "home" if d_own < d_rival else "forward" if d_rival < d_own else "neutral"


def analyze(rows, players, t_ms, *, pressure=None) -> dict:
    selected = [row for row in rows if row["t_ms"] <= t_ms and row["player"] in players]
    unique = [row for row in selected if row.get("repeat_of_seq") is None]
    situated = [row for row in unique if spatial.position((row["x"], row["y"])) is not None]
    positions = {row["seq"]: (row["x"], row["y"]) for row in situated}
    candidates = {p: [(row["seq"], positions[row["seq"]]) for row in situated
                      if row["player"] == p and row["role"] != "wall"] for p in players}
    zones = []
    for row in selected:
        p, seq = row["player"], row["seq"]
        original = row.get("repeat_of_seq")
        point = spatial.position((row["x"], row["y"]))
        own, rival = None, None
        if point is not None:
            own = min((dist(point, b) for s, b in candidates[p] if s not in (seq, original)), default=None)
            rival = min((dist(point, b) for q in players if p != q for _, b in candidates[q]), default=None)
        a = "neutral" if row["zone"] == "intermediate" else row["zone"]
        b = _comparable(own, rival)
        zones.append(dict(seq=seq, player=p, ratio_a=row["ratio"], zone_a=a, zone_b=b,
                          distance_b_own=own, distance_b_rival=rival,
                          disagreement=(a != b) if "unknown" not in (a, b) else None, evidence="estimated"))
    groups = {}
    for p in players:
        military = [row for row in situated if row["player"] == p
                    and (row["role"] == "military" or is_fortification(row))]
        components = resources._components(military, spatial.NEAR_TILES)
        groups[p] = [dict(seqs=[row["seq"] for row in component],
                          forward_seqs=[row["seq"] for row in component if row["zone"] == "forward"],
                          evidence="estimated") for component in components]
    return dict(
        t_ms=t_ms, zones=zones, evidence="estimated",
        disagreements=[row["seq"] for row in zones if row["disagreement"]],
        comparable=sum(row["disagreement"] is not None for row in zones),
        concentrations={p: [g for g in groups[p] if len(g["seqs"]) >= 2 and g["forward_seqs"]] for p in players},
        components=groups,
        neutral_expansions=[row["seq"] for row in unique if is_expansion(row) and row["zone"] == "intermediate"],
        economic_defenses=[row["seq"] for row in unique if is_fortification(row)
                           and row["zone"] == "home" and (row["near_own_economy"] is not None
                                                          or row.get("near_initial_own_tc"))],
        resource_pressure=pressure,
    )
