import re

from rtslab.knowledge.catalog import Catalog
from rtslab.knowledge.names import resolve

from .engine_schemas import BuildingCategory, MapBuilding, MapData

_NAMES: dict[BuildingCategory, tuple[str, ...]] = {
    "town_center": ("Town Center",),
    "economic": ("Mill", "Lumber Camp", "Mining Camp", "Market", "Dock", "Harbor", "Fish Trap",
                 "Folwark", "Mule Cart", "Caravanserai", "Feitoria", "Pasture"),
    "military": ("Barracks", "Archery Range", "Stable", "Siege Workshop"),
    "fortification": ("Castle", "Tower", "Watch Tower", "Guard Tower", "Bombard Tower",
                      "Keep", "Outpost", "Donjon", "Krepost"),
    "farm": ("Farm",),
    "house": ("House",),
}
_CATEGORIES: dict[str, BuildingCategory] = {
    name.casefold(): category for category, names in _NAMES.items() for name in names
}
_SUFFIX = re.compile(r"\s*\([^()]+\)$")


def category_for(name: str | None) -> BuildingCategory:
    if name is None:
        return "unknown"
    base = _SUFFIX.sub("", name.strip()).casefold()
    if "gate" in base:
        return "gate"
    if base.endswith(" wall") or base == "wall":
        return "wall"
    return _CATEGORIES.get(base, "other")


def map_buildings(data: MapData, catalog: Catalog | None) -> list[MapBuilding]:
    ids = {row.building_id for row in [*(data.constructions or ()), *(data.fortifications or ())]
           if row.building_id is not None}
    buildings = []
    for ident in sorted(ids):
        name, source = resolve(catalog, "building", ident)
        assert source != "upgraded_unit"
        buildings.append(MapBuilding(building_id=ident, name=name, category=category_for(name), name_source=source))
    return buildings
