"""CI-0 interpreta descripciones de civ mediante una gramática cerrada."""

import re
from typing import Literal, TypedDict

from rtslab.knowledge.bonuses import AGE_SUFFIX, FORBIDDEN, SEPARATOR, lines
from rtslab.knowledge.catalog import Catalog

from .investment import AGES


CIV_EFFECTS_VERSION = 1
COMBAT_KINDS = frozenset({"armor", "attack", "hp", "range", "attack_speed", "move_speed"})
_PLUS = r"\+(?P<values>[0-9]+(?:/\+?[0-9]+){0,2})"
_TARGET = r"(?P<target>.+?)"
_PATTERNS = {
    "armor": rf"{_TARGET} {_PLUS} (?P<damage>melee and pierce|melee|pierce) armor",
    "attack": rf"{_TARGET} {_PLUS} attack(?: vs\. (?P<versus>.+))?",
    "hp": rf"{_TARGET} {_PLUS}% HP",
    "range": rf"{_TARGET} {_PLUS} range",
    "attack_speed": rf"{_TARGET} attacks? {_PLUS}% faster",
    "move_speed": rf"{_TARGET} moves? {_PLUS}% faster",
    "train_speed": rf"{_TARGET} trains? {_PLUS}% faster",
    "cost": rf"{_TARGET} costs? -(?P<values>[0-9]+(?:/-?[0-9]+)?)%"
            r"(?: (?P<resource>food|wood|gold|stone))?",
}
_CLASSES = {
    "Infantry": ({1}, set()),
    "Mounted Units": ({8}, set()),
    "Cavalry": ({8}, {15}),
    # La clase 38 es la de los skirmishers, que estos bonos no incluyen.
    "Foot Archers": ({15}, {8, 38}),
    "Cavalry Archers": ({28}, set()),
}
_BUILDINGS = {name + " Units": {name} for name in
              ("Archery Range", "Stable", "Barracks", "Siege Workshop")}
_BUILDINGS["Military Units"] = set().union(*_BUILDINGS.values(), {"Castle"})
_AVAILABLE = {"available", "requires_research"}
_AGE_TEXT = re.compile(r"\b(?:starting in|in (?:Dark|Feudal|Castle|Imperial)\b|in [\w/]+ Age\b)", re.I)
_VERSUS = re.compile(r"[\w][\w .,'’&/-]*")


class Effect(TypedDict):
    civ: str
    scope: str
    kind: str
    damage: Literal["melee", "pierce"] | None
    values_by_age: dict[str, int]
    unit_ids: list[int]
    target_text: str
    versus: str | None
    status: Literal["described"]
    source_text: str
    resource: str | None


def _targets(civ: str, catalog: Catalog, text: str, units: list[int]) -> list[int]:
    resolved: set[int] = set()
    for target in SEPARATOR.split(text):
        matches = set()
        if target in _CLASSES:
            required, excluded = _CLASSES[target]
            for unit in units:
                armor = {entry.get("Class") for entry in (catalog.stat("unit", unit, "armours").value or ())}
                if required <= armor and not excluded.intersection(armor):
                    matches.add(unit)
        elif target in _BUILDINGS:
            for unit in units:
                building = catalog.building(civ, "unit", unit)
                if building is not None and catalog.fact("building", building, "name").value in _BUILDINGS[target]:
                    matches.add(unit)
        elif target.endswith("-line"):
            roots = [unit for unit in catalog.named_ids("unit", target[:-5])
                     if unit in units and catalog.line_root(civ, unit) == unit]
            if len(roots) == 1:
                root = roots[0]
                matches = {root, *(unit for _, unit in (catalog.lines(civ) or {}).get(root, ()))}
        else:
            ids = set(catalog.named_ids("unit", target)).intersection(units)
            if not ids and target.endswith("s"):
                singulars = [target[:-1]]
                if target.endswith(" Warriors"):
                    singulars.append(target.removesuffix(" Warriors"))
                ids = {ident for name in singulars for ident in catalog.named_ids("unit", name) if ident in units}
            if len(ids) == 1:
                matches = ids
        if not matches:
            return []
        resolved.update(matches)
    return sorted(resolved)


def _parse(civ: str, scope: str, source: str, catalog: Catalog, units: list[int]) -> list[Effect]:
    if FORBIDDEN.search(source):
        return []
    phrase, ages, starting = source, AGES, False
    if suffix := AGE_SUFFIX.search(source):
        phrase = source[:suffix.start()]
        ages = tuple(f"{name.title()} Age" for name in suffix["ages"].split("/"))
        starting = suffix["mode"].lower() == "starting in"
        if ages != tuple(age for age in AGES if age in ages) or (starting and len(ages) != 1):
            return []
    for kind, pattern in _PATTERNS.items():
        if match := re.fullmatch(pattern, phrase, re.I):
            break
    else:
        return []
    parts = match.groupdict()
    values = [abs(int(part)) for part in parts["values"].split("/")]
    if len(values) > {"range": 2, "cost": 2}.get(kind, 3):
        return []
    if starting:
        ages = AGES[AGES.index(ages[0]):]
    if len(values) > 1 and (not suffix or len(values) != len(ages)):
        return []
    if kind == "cost":
        values = [-value for value in values]
    by_age = dict(zip(ages, values)) if len(values) > 1 else dict.fromkeys(ages, values[0])
    target, versus = parts["target"], parts.get("versus")
    if versus is not None and (not _VERSUS.fullmatch(versus) or _AGE_TEXT.search(versus)):
        return []
    if not (unit_ids := _targets(civ, catalog, target, units)):
        return []
    damage = (parts.get("damage") or "").lower()
    damages: list[Literal["melee", "pierce"] | None] = []
    if "melee" in damage:
        damages.append("melee")
    if "pierce" in damage:
        damages.append("pierce")
    resource = parts.get("resource")
    return [
        Effect(civ=civ, scope=scope, kind=kind, damage=entry, values_by_age=dict(by_age),
               unit_ids=list(unit_ids), target_text=target, versus=versus, status="described",
               resource=resource.lower() if resource else None, source_text=source)
        for entry in damages or [None]
    ]


def effects(civ: str | None, catalog: Catalog) -> tuple[list[Effect], int, int]:
    """Devuelve efectos, viñetas de civ y equipo totales, y viñetas interpretadas."""
    source = catalog.civ_text(civ)
    if civ is None or not source:
        return [], 0, 0
    units = [int(ident) for ident in catalog.data["entities"]["unit"]
             if catalog.tree_status(civ, "unit", int(ident)) in _AVAILABLE]
    result: list[Effect] = []
    total = interpreted = 0
    for scope, text in lines(source):
        total += 1
        parsed = _parse(civ, scope, text, catalog, units)
        interpreted += bool(parsed)
        result.extend(parsed)
    return result, total, interpreted


def value_at(effect: Effect, age: str) -> int | None:
    return effect["values_by_age"].get(age)
