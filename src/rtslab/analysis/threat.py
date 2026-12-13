"""Escenarios de alcance a partir de órdenes emitidas."""

import json
from math import hypot, isfinite
from pathlib import Path

from . import spatial

FAMILIES = {ident: family for family, ids in {
    "tower": {79, 234, 235},
    "bombard_tower": {236},
    "castle": {82},
    "krepost": {1251},
    "town_center": {71, 109, 141, 142, 621},
}.items() for ident in ids}
TOWERS = {"tower", "bombard_tower"}
CASTLES = {"castle", "krepost"}
FORTIFICATIONS = TOWERS | CASTLES
LEVELS = ("nominal", "potential", "effective")


def load_table() -> dict:
    path = Path(__file__).resolve().parents[1] / "knowledge" / "overrides" / "range_effects.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _stat(catalog, ident, field):
    if catalog is None:
        return None
    fact = catalog.stat("building", ident, field)
    value = fact.value
    if fact.status == "source" and type(value) in (int, float) and isfinite(value) and value >= 0:
        return value
    return None


def build(orders, players, catalog=None, table=None, *, game_build=None, allow_cross_build=False) -> dict:
    """Prepara emplazamientos y sus efectos ordenados. La tabla es una entrada pura."""
    table = {} if table is None else table
    warnings = []
    catalog_build = catalog.data["build"] if catalog is not None else None
    cross_build = catalog is not None and catalog_build != game_build
    if catalog is not None and (catalog.schema != 4 or (cross_build and not allow_cross_build)):
        warnings.append(dict(code="catalog_schema_or_build_mismatch"))
        catalog = None
    same_effects = table.get(str(catalog_build), {}) if catalog is not None else {}
    footprint_data = table.get(str(game_build), table.get("188329", {})).get("footprints", {})
    effects = {}
    for effect in same_effects.get("effects", ()):
        ident = effect["id"]
        if catalog is not None and catalog.fact("tech", ident, "name").value == effect["name"]:
            effects[ident] = effect
        else:
            warnings.append(dict(code="effect_name_mismatch", tech_id=ident, expected=effect["name"]))
    active = set(players)
    ordered = sorted((row for row in orders if row["player"] in active), key=spatial.chronology)
    research = {p: {} for p in active}
    for row in ordered:
        if row["kind"] == "tech" and row["id"] in effects:
            research[row["player"]].setdefault(row["id"], row)

    sites: list[dict] = []
    seen: dict = {}
    for row in ordered:
        ident, player = row["id"], row["player"]
        family = FAMILIES.get(ident) if row["kind"] == "building" else None
        if family is None:
            continue
        point = spatial.position((row.get("x"), row.get("y")))
        key = player, family, point
        if point is not None and key in seen:
            seen[key]["repeat_seqs"].append(row["seq"])
            seen[key]["repetitions"] += 1
            continue
        far, near = (_stat(catalog, ident, field) for field in ("range", "min_range"))
        if near is None or far is None or far < near:
            far = near = None
        half_side = footprint_data.get("half_side", {}).get(family)
        modifiers = []
        for tech_id, tech in research[player].items():
            effect = effects[tech_id]
            if family in effect["families"]:
                modifiers.append(dict(id=tech_id, name=effect["name"], t_ms=tech["t_ms"], seq=tech["seq"],
                                      range_add=effect.get("range_add", 0), min_range=effect.get("min_range"),
                                      evidence="observed"))
        site = dict(seq=row["seq"], t_ms=row["t_ms"], player=player, building_id=ident, family=family,
                    point=point, repetitions=0, repeat_seqs=[], evidence="observed",
                    nominal=dict(range=far, min_range=near, status="source" if far is not None else "unknown",
                                 source=catalog.id if catalog is not None else None),
                    footprint=dict(half_side=half_side, status="estimated" if half_side is not None else "unknown",
                                   source=footprint_data.get("source") if half_side is not None else None),
                    effects=modifiers, effect_source=same_effects.get("source"),
                    garrison_dependent=family == "town_center")
        sites.append(site)
        if point is not None:
            seen[key] = site
    return dict(sites=sites, warnings=warnings, catalog_id=catalog.id if catalog is not None else None,
                catalog_build=catalog_build if catalog is not None else None, game_build=game_build,
                cross_build=cross_build and catalog is not None,
                potential_effects_status="listed" if same_effects else "unknown")


def area_at(site, t_ms, level, *, seq=None, footprint=False) -> dict:
    if level == "effective":
        return dict(status="unavailable", reason="game_state_unknown", level=level)
    if level not in LEVELS:
        raise ValueError(f"Nivel de alcance desconocido: {level}")
    instant = (t_ms, seq if seq is not None else float("inf"))
    if spatial.chronology(site) > instant:
        return dict(status="unavailable", reason="not_yet_ordered", level=level)
    nominal = site["nominal"]
    point = spatial.position(site["point"])
    if point is None or nominal["status"] != "source":
        return dict(status="unknown", reason="position_or_stats_unknown", level=level)
    reach, minimum = nominal["range"], nominal["min_range"]
    applied = []
    if level == "potential":
        for tech in site["effects"]:
            if spatial.chronology(tech) <= instant:
                reach += tech["range_add"]
                if tech["min_range"] is not None:
                    minimum = tech["min_range"]
                applied.append(tech)
    return dict(status="ok", level=level, point=point, range=reach, min_range=minimum,
                half_side=(site["footprint"]["half_side"] if footprint else None),
                footprint_source=site["footprint"]["source"] if footprint else None,
                evidence="estimated", source=nominal["source"], applied=applied,
                effect_source=site["effect_source"] if level == "potential" else None,
                garrison_dependent=site["garrison_dependent"])


def covers(area, point) -> bool | None:
    """Distancia euclidiana al punto de orden o al cuadrado de la huella."""
    point = spatial.position(point)
    if area["status"] != "ok" or point is None:
        return None
    x, y = area["point"]
    h = area["half_side"] or 0
    dx, dy = max(0, abs(point[0] - x) - h), max(0, abs(point[1] - y) - h)
    if max(dx, dy) > area["range"]:
        return False
    return area["min_range"] <= hypot(dx, dy) <= area["range"]


def contains(site, point, t_ms, level, *, seq=None, footprint=False) -> bool | None:
    return covers(area_at(site, t_ms, level, seq=seq, footprint=footprint), point)
