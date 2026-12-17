"""Curación de estrategia. K1 aporta las reglas de disponibilidad y desbloqueo."""

from typing import NamedTuple


_LEGACY = "api/coach_rules.py"
_GLOSSARY = "research/competitive_glossary.md#english-first-terminología-del-producto-2026-12-10"


class Line(NamedTuple):
    names: tuple[str, ...]
    source: str = _LEGACY
    status: str = "curated"


class CounterOption(NamedTuple):
    id: str
    unit_ids: tuple[int, ...]
    source: str = _LEGACY
    status: str = "hypothesis"


class Matchup(NamedTuple):
    options: tuple[CounterOption, ...]
    source: str = _LEGACY
    status: str = "hypothesis"


class Upgrade(NamedTuple):
    name: str
    source: str = _GLOSSARY
    status: str = "hypothesis"


class LegacyTech(NamedTuple):
    tech_id: int
    context: str | None = None
    source: str = _LEGACY
    status: str = "legacy"


LINES = {
    "archer": Line(("Archer", "Crossbowman", "Arbalester")),
    "skirmisher": Line(("Skirmisher", "Elite Skirmisher", "Imperial Skirmisher")),
    "scout": Line(("Scout Cavalry", "Light Cavalry", "Hussar", "Winged Hussar")),
    "knight": Line(("Knight", "Cavalier", "Paladin")),
    "militia": Line(("Militia", "Man-at-Arms", "Long Swordsman", "Two-Handed Swordsman", "Champion")),
    "spear": Line(("Spearman", "Pikeman", "Halberdier")),
    "eagle": Line(("Eagle Scout", "Eagle Warrior", "Elite Eagle Warrior")),
    "camel": Line(("Camel Rider", "Heavy Camel Rider", "Imperial Camel Rider")),
    "cavalry_archer": Line(("Cavalry Archer", "Heavy Cavalry Archer")),
    "monk": Line(("Monk",)),
    "siege": Line(("Mangonel", "Onager", "Siege Onager", "Scorpion", "Heavy Scorpion",
                   "Battering Ram", "Capped Ram", "Siege Ram", "Trebuchet", "Bombard Cannon")),
    "tower": Line(("Watch Tower", "Guard Tower", "Keep")),
}
LINE_BY_NAME = {name: line for line, row in LINES.items() for name in row.names}

COUNTER_UNITS = {
    row.id: row for row in (
        CounterOption("skirmisher", (7,)),
        CounterOption("mangonel", (280,)),
        CounterOption("cavalry", (448, 38)),
        CounterOption("light_cavalry", (546,)),
        CounterOption("spear", (93,)),
        CounterOption("camel", (329,)),
        CounterOption("pikeman", (358,)),
        CounterOption("monk", (125,)),
        CounterOption("archer", (4,)),
        CounterOption("upgraded_militia", (75, 77)),
    )
}

COUNTERS = {
    line: Matchup(tuple(COUNTER_UNITS[option] for option in options))
    for line, options in {
        "archer": ("skirmisher", "mangonel", "cavalry"),
        "scout": ("spear", "camel"),
        "knight": ("pikeman", "camel", "monk"),
        "militia": ("archer",),
        "spear": ("archer", "upgraded_militia"),
        "eagle": ("upgraded_militia", "cavalry"),
        "camel": ("spear", "archer"),
        "cavalry_archer": ("skirmisher",),
        "monk": ("light_cavalry",),
        "siege": ("cavalry",),
    }.items()
}

# Hipótesis curada (status = "hypothesis"). Ampliar estos dos matchups requiere una revisión aparte.
PROGRESSION_FOCUS = {"knight": "spear", "archer": "skirmisher"}

LINE_UPGRADES = {
    line: tuple(Upgrade(name) for name in names)
    for line, names in {
        "archer": ("Fletching", "Bodkin Arrow", "Ballistics"),
        "skirmisher": ("Fletching", "Bodkin Arrow"),
        "cavalry_archer": ("Fletching", "Bodkin Arrow", "Thumb Ring"),
        "knight": ("Bloodlines", "Husbandry", "Scale Barding Armor", "Chain Barding Armor"),
        "scout": ("Bloodlines", "Scale Barding Armor"),
        "militia": ("Forging", "Scale Mail Armor", "Supplies", "Squires"),
        "spear": ("Scale Mail Armor", "Squires"),
        "eagle": ("Forging", "Squires"),
    }.items()
}

MILITARY_UPGRADES = frozenset({
    *(upgrade.name for upgrades in LINE_UPGRADES.values() for upgrade in upgrades),
    "Parthian Tactics", "Iron Casting", "Blast Furnace", "Bracer", "Chain Mail Armor",
    "Plate Mail Armor", "Padded Archer Armor", "Leather Archer Armor", "Ring Archer Armor",
    "Plate Barding Armor", "Gambesons", "Arson", "Chemistry", "Siege Engineers",
    "Conscription", "Murder Holes", "Heated Shot",
    *(name for line in LINES.values() for name in line.names[1:]),
})

# Líneas propias que ya responden a la rival aunque no figuren como opción de counter.
ALREADY_ANSWERS = {
    "archer": ("eagle",),
    "scout": ("knight",),
    "militia": ("knight", "cavalry_archer"),
}

LEGACY_TECHS = {
    "Loom": LegacyTech(22),
    "Wheelbarrow": LegacyTech(213, "villager_gathering"),
    "Hand Cart": LegacyTech(249, "villager_gathering"),
    "Double-Bit Axe": LegacyTech(202, "wood"),
    "Bow Saw": LegacyTech(203, "wood"),
    "Horse Collar": LegacyTech(14, "farm_food"),
    "Man-at-Arms": LegacyTech(222),
    "Long Swordsman": LegacyTech(207),
    "Pikeman": LegacyTech(197),
    "Light Cavalry": LegacyTech(254),
}
