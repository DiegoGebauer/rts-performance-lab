"""Registro experimental de efectos. El motor consume solo los verificados."""

from math import prod
from typing import Any

VERIFIED = "verified_reference"
CANDIDATE = "candidate"
BUILD = 175278
WEI_VERIFIED = (13, 14, 55, 202, 203, 278)
# El catálogo no clasifica tecnologías económicas. Se identifican por su nombre inglés.
OTHER_ECONOMY = {
    "Crop Rotation", "Two-Man Saw", "Gold Shaft Mining", "Stone Shaft Mining", "Wheelbarrow",
    "Hand Cart", "Gillnets", "Caravan", "Loom", "Guilds", "Banking", "Coinage",
}


def _effect(key, kind, value, status, source, **condition):
    return dict(id=key, type=kind, value=value, status=status, source=source, condition=condition)


def registry(catalog=None) -> list[dict[str, Any]]:
    """Incluye los candidatos del catálogo sin promover ni modificar ninguna entrada."""
    measured = {"build": BUILD, "match": "01328"}
    rows = [
        _effect("blackwood_pair", "units_per_entry", 2, VERIFIED,
                dict(measured, measurement="40 unidades, todas en parejas o múltiplos"), item_ids=[2579]),
        _effect("wei_economy", "free_unit_on_research", 1, VERIFIED,
                dict(measured, measurement="6/6 mejoras, 0 en el rival"), civ="Wei",
                tech_ids=list(WEI_VERIFIED), unit_id=83),
        _effect("elite_blackwood_pair", "units_per_entry", 2, CANDIDATE,
                dict(build=BUILD, measurement="sin medir"), item_ids=[2581]),
        _effect("conscription", "train_rate", 1.33, CANDIDATE,
                dict(build=BUILD, measurement="sin medir"), completed_tech=315, building_ids=[12, 87, 101, 82]),
    ]
    if catalog is None:
        return rows
    data = catalog.data
    for ident, tech in sorted(data.get("entities", {}).get("tech", {}).items()):
        if int(ident) not in WEI_VERIFIED and {tech.get("name"), tech.get("name_alt")} & OTHER_ECONOMY:
            rows.append(_effect(f"wei_economy_{ident}", "free_unit_on_research", 1, CANDIDATE,
                                dict(build=BUILD, measurement="sin medir"), civ="Wei",
                                tech_ids=[int(ident)], unit_id=83))
    for civ, modifiers in sorted(data.get("modifiers", {}).items()):
        for index, modifier in enumerate(modifiers):
            if (modifier["scope"] != "team" or modifier["kind"] != "work_rate_percent"
                    or modifier["target_resolution"] != "exact"):
                continue
            ids = sorted({target["id"] for target in modifier["targets"] if target["kind"] == "building"})
            if not ids:
                continue
            for kind in ("train_rate", "research_rate"):
                rows.append(_effect(f"team_{civ}_{index}_{kind}", kind, None, CANDIDATE,
                                    dict(build=data.get("build"), measurement="sin medir",
                                         catalog_id=catalog.id, description=modifier["source_text"]),
                                    team_civ=civ, building_ids=ids, ages=modifier["ages"],
                                    age_mode=modifier["age_mode"], percentages=modifier["values"]))
    return rows


def factor(effects, kind, *, item=None, building=None, civ=None, completed=(), team=(), age=None):
    """Evalúa un registro ya seleccionado y devuelve el factor con su procedencia."""
    values, applied = [], []
    for effect in effects:
        if effect["type"] != kind:
            continue
        condition = effect["condition"]
        if (("item_ids" in condition and item not in condition["item_ids"])
                or ("building_ids" in condition and building not in condition["building_ids"])
                or ("civ" in condition and (civ or "").casefold() != condition["civ"].casefold())
                or ("completed_tech" in condition and condition["completed_tech"] not in completed)
                or ("team_civ" in condition and condition["team_civ"].casefold() not in team)):
            continue
        value = effect["value"]
        if "percentages" in condition:
            ages = condition["ages"]
            index = 0
            if ages:
                order = ("Dark Age", "Feudal Age", "Castle Age", "Imperial Age")
                if condition["age_mode"] == "starting" and age in order and order.index(age) >= order.index(ages[0]):
                    index = 0
                elif age in ages:
                    index = ages.index(age)
                else:
                    continue
            value = 1 + condition["percentages"][index] / 100
        values.append(value)
        applied.append(effect["id"])
    return prod(values), applied


def free_units(effects, tech, civ):
    return [effect for effect in effects if effect["type"] == "free_unit_on_research"
            and (civ or "").casefold() == effect["condition"]["civ"].casefold()
            and tech in effect["condition"]["tech_ids"]]
