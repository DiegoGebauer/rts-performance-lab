"""Interpreta descripciones de civ mediante una gramática cerrada."""

from hashlib import sha256
import re
from typing import Literal, TypedDict

from rtslab.knowledge.availability import equivalent_units, resolve, unit_in_tree
from rtslab.knowledge.bonuses import AGE_SUFFIX, FORBIDDEN, SEPARATOR, TARGET_NAME, lines
from rtslab.knowledge.catalog import Catalog
from rtslab.knowledge.effects import (
    AGES, Attribute, Condition, Effect as ModelEffect, Number, Operation, Scope, Source, Targets,
)

CIV_EFFECTS_VERSION = 2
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
_SERIES = r"(?P<values>[0-9]+(?:/[+\-]?[0-9]+){0,3})"
_V2_PATTERNS = {
    "hp_flat": rf"{_TARGET} \+{_SERIES} HP",
    "bonus_dealt": rf"{_TARGET} deals? \+{_SERIES}% bonus damage",
    "bonus_received": rf"{_TARGET} receives? -{_SERIES}% bonus damage",
    "line_of_sight": rf"{_TARGET} \+{_SERIES} line of sight",
    "min_range": rf"{_TARGET} \+{_SERIES} minimum range",
    "cost_flat": rf"{_TARGET} costs? -{_SERIES} (?P<resource>food|wood|gold|stone)",
    "free_upgrade": rf"{_TARGET} upgrades? free",
    **{kind: pattern.replace(_PLUS, rf"\+{_SERIES}") for kind, pattern in _PATTERNS.items()},
}
_V2_PATTERNS["cost"] = rf"{_TARGET} costs? -{_SERIES}%(?: (?P<resource>food|wood|gold|stone))?"
_FREE_TAIL = re.compile(r" and upgrades? free$", re.I)
_CARRY_TAIL = re.compile(r", \+\d+ carry capacity$", re.I)
_NON_COMBAT = re.compile(r"\b(?:carry capacity|work rate|gather rate|housing space|population space)\b"
                         r"|\b(?:gather|work|repair)s? \+\d+% faster\b", re.I)
_CLASSES = {
    "Infantry": ({1}, set()),
    "Mounted Units": ({8}, set()),
    "Cavalry": ({8}, {15}),
    # La clase 38 es la de los skirmishers, que estos bonos no incluyen.
    "Foot Archers": ({15}, {8, 38}),
    "Cavalry Archers": ({28}, set()),
}
_V2_CLASSES = {**_CLASSES, "Skirmishers": ({38}, set()),
               "Siege Weapons": ({20}, set()), "Elephant Units": ({5}, set())}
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


def target_ids(civ: str, catalog: Catalog, text: str, units: list[int], *, expanded: bool = True) -> list[int]:
    resolved: set[int] = set()
    classes = _V2_CLASSES if expanded else _CLASSES
    for target in SEPARATOR.split(text):
        matches = set()
        if target in classes:
            required, excluded = classes[target]
            for unit in units:
                armor = {entry.get("Class") for entry in
                         (catalog.stat("unit", unit, "armours").value or ()) if isinstance(entry, dict)}
                if required <= armor and not excluded.intersection(armor):
                    matches.add(unit)
        elif target in _BUILDINGS:
            for unit in units:
                building = catalog.building(civ, "unit", unit)
                if building is not None and catalog.fact("building", building, "name").value in _BUILDINGS[target]:
                    matches.add(unit)
        elif target.endswith("-line"):
            base_ids = catalog.named_ids("unit", target[:-5])
            if expanded:
                base_ids = tuple(unit_in_tree(catalog, civ, ident) for ident in base_ids)
            roots = {unit for unit in base_ids if unit in units and catalog.line_root(civ, unit) == unit}
            if len(roots) == 1:
                root = next(iter(roots))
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
            elif expanded and ids and ids.issubset(equivalent_units(catalog, min(ids))):
                matches = ids
        if not matches:
            return []
        if expanded:
            matches.update(alias for unit in tuple(matches) for alias in equivalent_units(catalog, unit))
        resolved.update(matches)
    return sorted(resolved)


Reason = Literal["ambiguous_target", "unsupported_shape", "non_combat"]


def _parse_line(civ: str, scope: str, source: str, catalog: Catalog, units: list[int],
                *, expanded: bool) -> tuple[list[Effect], Reason | None]:
    if FORBIDDEN.search(source):
        return [], "unsupported_shape"
    phrase, ages, starting = source, AGES, False
    if suffix := AGE_SUFFIX.search(source):
        phrase = source[:suffix.start()]
        ages = tuple(f"{name.title()} Age" for name in suffix["ages"].split("/"))
        starting = suffix["mode"].lower() == "starting in"
        if ages != tuple(age for age in AGES if age in ages) or (starting and len(ages) != 1):
            return [], "unsupported_shape"
    free_tail = expanded and _FREE_TAIL.search(phrase)
    carry_tail = expanded and _CARRY_TAIL.search(phrase)
    if free_tail:
        phrase = phrase[:free_tail.start()]
    if carry_tail:
        phrase = phrase[:carry_tail.start()]
    for kind, pattern in (_V2_PATTERNS if expanded else _PATTERNS).items():
        if match := re.fullmatch(pattern, phrase, re.I):
            break
    else:
        return [], "non_combat" if not (free_tail or carry_tail) and _NON_COMBAT.search(phrase) else "unsupported_shape"
    parts = match.groupdict()
    if expanded:
        if ((free_tail and kind != "armor") or (carry_tail and kind not in ("hp", "hp_flat"))
                or any(not TARGET_NAME.fullmatch(part) for part in SEPARATOR.split(parts["target"]))):
            return [], "unsupported_shape"
    raw_values = parts.get("values", "0").split("/")
    negative = kind in ("cost", "cost_flat", "bonus_received")
    if expanded and any(part.startswith("+" if negative else "-") for part in raw_values):
        return [], "unsupported_shape"
    values = [abs(int(part)) for part in raw_values]
    if not expanded and len(values) > {"range": 2, "cost": 2}.get(kind, 3):
        return [], "unsupported_shape"
    if starting:
        ages = AGES[AGES.index(ages[0]):]
    if len(values) > 1 and (not suffix or len(values) != len(ages)):
        return [], "unsupported_shape"
    if negative:
        values = [-value for value in values]
    by_age = dict(zip(ages, values)) if len(values) > 1 else dict.fromkeys(ages, values[0])
    target, versus = parts["target"], parts.get("versus")
    if versus is not None and (not _VERSUS.fullmatch(versus) or _AGE_TEXT.search(versus)):
        return [], "unsupported_shape"
    if not (unit_ids := target_ids(civ, catalog, target, units, expanded=expanded)):
        return [], "ambiguous_target"
    if (kind == "free_upgrade" or free_tail) and not target.endswith("-line"):
        return [], "ambiguous_target"
    damage = (parts.get("damage") or "").lower()
    damages: list[Literal["melee", "pierce"] | None] = []
    if "melee" in damage:
        damages.append("melee")
    if "pierce" in damage:
        damages.append("pierce")
    resource = parts.get("resource")
    parsed = [
        Effect(civ=civ, scope=scope, kind=kind, damage=entry, values_by_age=dict(by_age),
               unit_ids=list(unit_ids), target_text=target, versus=versus, status="described",
               resource=resource.lower() if resource else None, source_text=source)
        for entry in damages or [None]
    ]
    if free_tail:
        parsed.append(Effect(**{**parsed[0], "kind": "free_upgrade", "damage": None,
                                "values_by_age": dict.fromkeys(ages, 0)}))
    return parsed, None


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
        parsed, _ = _parse_line(civ, scope, text, catalog, units, expanded=False)
        interpreted += bool(parsed)
        result.extend(parsed)
    return result, total, interpreted


def value_at(effect: Effect, age: str) -> int | None:
    return effect["values_by_age"].get(age)


_MODEL: dict[str, tuple[Attribute, Operation]] = {
    "armor": ("armor", "add"), "attack": ("attack", "add"), "hp": ("hp", "mul"),
    "hp_flat": ("hp", "add"), "range": ("range", "add"), "min_range": ("min_range", "add"),
    "line_of_sight": ("line_of_sight", "add"), "bonus_dealt": ("bonus_damage", "mul"),
    "bonus_received": ("bonus_damage", "mul"), "attack_speed": ("reload_time", "mul"),
    "move_speed": ("speed", "mul"), "train_speed": ("train_time", "mul"),
    "cost": ("cost", "mul"), "cost_flat": ("cost", "add"), "free_upgrade": ("cost", "set"),
}
_RECIPROCAL = {"attack_speed", "train_speed"}
_DAMAGE_CLASSES = {"pierce": 3, "melee": 4}


def _as_model(row: Effect, catalog: Catalog) -> ModelEffect:
    kind = row["kind"]
    attribute, op = _MODEL[kind]
    values: dict[str, Number] = {}
    for age, value in row["values_by_age"].items():
        factor = 1 + value / 100
        # «+p% faster» aumenta acciones por unidad de tiempo. El intervalo
        # es el recíproco de la tasa, por lo que tiempo_nuevo = tiempo / (1 + p/100).
        values[age] = (1 / factor if kind in _RECIPROCAL else factor) if op == "mul" else value
    civ = row["civ"]
    scope: Scope = "team" if row["scope"] == "team" else "civ"
    source = row["source_text"]
    damage = row["damage"]
    token = sha256(repr((civ, scope, source, kind, damage)).encode("utf8")).hexdigest()
    ages = tuple(age for age in AGES if age in values)
    return ModelEffect(
        id=f"civ:{token[:24]}", origin_kind="team_bonus" if scope == "team" else "civ_bonus",
        origin=civ, attribute=attribute, op=op, values_by_age=values,
        targets=Targets(unit_ids=tuple(row["unit_ids"])),
        condition=Condition(age_min=ages[0], age_max=ages[-1], ages=ages, scope=scope,
                            versus_group=row["versus"], upgrade_only=kind == "free_upgrade"),
        status="described", sources=(Source("strings", "catalog.civ_text", catalog.data["build"]),), text=source,
        armor_class=_DAMAGE_CLASSES[damage] if damage else None, resource=row["resource"],
        direction="received" if kind == "bonus_received" else "dealt",
    )


class _Coverage(TypedDict):
    lines: int
    interpreted: int
    legacy_interpreted: int
    added: int
    reasons: dict[Reason, int]


def _scan(civ: str | None, catalog: Catalog) -> tuple[list[ModelEffect], _Coverage]:
    counts = _Coverage(lines=0, interpreted=0, legacy_interpreted=0, added=0,
                       reasons={"ambiguous_target": 0, "unsupported_shape": 0, "non_combat": 0})
    source = catalog.civ_text(civ)
    if civ is None or not source:
        return [], counts
    canonical = catalog._civ_names.get(civ)
    if isinstance(canonical, str):
        civ = canonical
    legacy_units = []
    units = []
    for ident in sorted(map(int, catalog.data["entities"]["unit"])):
        if catalog.tree_status(civ, "unit", ident) in _AVAILABLE:
            legacy_units.append(ident)
        if resolve(catalog, civ, "unit", ident).state == "available":
            units.append(ident)
    result: dict[str, ModelEffect] = {}
    for scope, text in lines(source):
        counts["lines"] += 1
        legacy, _ = _parse_line(civ, scope, text, catalog, legacy_units, expanded=False)
        parsed, reason = _parse_line(civ, scope, text, catalog, units, expanded=True)
        parsed = parsed or legacy
        counts["legacy_interpreted"] += int(bool(legacy))
        counts["interpreted"] += int(bool(parsed))
        counts["added"] += int(bool(parsed) and not legacy)
        if not parsed and reason:
            counts["reasons"][reason] += 1
        for row in parsed:
            effect = _as_model(row, catalog)
            result.setdefault(effect.id, effect)
    return list(result.values()), counts


def effects_v2(civ: str | None, catalog: Catalog) -> list[ModelEffect]:
    return _scan(civ, catalog)[0]


def effects_extended(civ: str | None, catalog: Catalog) -> tuple[list[Effect], int, int]:
    """Expone las viñetas que interpreta CI-1a en el formato de descripciones."""
    models, counts = _scan(civ, catalog)
    kinds = {(*pair, "received" if kind == "bonus_received" else "dealt"): kind
             for kind, pair in _MODEL.items()}
    rows: list[Effect] = []
    for model in models:
        kind = kinds[model.attribute, model.op, model.direction]
        phrase = AGE_SUFFIX.sub("", model.text)
        free_tail = _FREE_TAIL.search(phrase)
        phrase = _CARRY_TAIL.sub("", _FREE_TAIL.sub("", phrase))
        pattern = _V2_PATTERNS["armor" if kind == "free_upgrade" and free_tail else kind]
        match = re.fullmatch(pattern, phrase, re.I)
        assert match is not None  # El escaneo ya reconoció esta viñeta.
        # El texto conserva los enteros originales, incluso para tasas convertidas a intervalos.
        values = [int(raw) for raw in match.groupdict().get("values", "0").split("/")]
        sign = -1 if kind in ("cost", "cost_flat", "bonus_received") else 1
        values = [0] if kind == "free_upgrade" else [sign * abs(value) for value in values]
        ages = model.condition.ages
        by_age = dict(zip(ages, values)) if len(values) > 1 else dict.fromkeys(ages, values[0])
        damage = "melee" if model.armor_class == 4 else "pierce" if model.armor_class == 3 else None
        rows.append(Effect(civ=str(model.origin), scope=model.condition.scope, kind=kind, damage=damage,
                           values_by_age=by_age, unit_ids=list(model.targets.unit_ids), target_text=match["target"],
                           versus=model.condition.versus_group, status="described", source_text=model.text,
                           resource=model.resource))
    return rows, counts["lines"], counts["interpreted"]


def coverage(catalog: Catalog) -> dict[str, _Coverage]:
    """Cuenta viñetas por civ, incluida la cobertura nueva frente a CI-0."""
    return {civ: _scan(civ, catalog)[1] for civ in sorted(catalog.data["civs"])}
