"""Estadísticas nominales de unidades bajo un escenario explícito."""

from dataclasses import dataclass, replace
from math import isclose, prod
from typing import Protocol

from rtslab.knowledge.availability import equivalent_units, resolve, unit_in_tree
from rtslab.knowledge.catalog import Catalog
from rtslab.knowledge.effects import (
    AGES, CLASS_NAMES, VERIFICATION_TOLERANCE, Attribute, Effect, Number, Status, verification_status, weakest,
)

from .civ_effects import effects_v2, target_ids


@dataclass(frozen=True)
class Scenario:
    age: str | None
    techs: frozenset[int] | None
    team_bonuses: bool = True
    civ_bonuses: bool = True

    def __post_init__(self) -> None:
        if self.age is not None and self.age not in AGES:
            raise ValueError("invalid_scenario_age")
        if self.techs is not None:
            object.__setattr__(self, "techs", frozenset(self.techs))


@dataclass(frozen=True)
class StatValue:
    value: Number | None
    base: Number | None
    status: Status
    applied: tuple[str, ...] = ()
    unknown: tuple[str, ...] = ()
    class_id: int | None = None
    name: str | None = None
    # Efectos descritos que alcanzan a esta unidad pero dependen de un rival, no se aplican y podrían cambiar el valor.
    not_applied: tuple[str, ...] = ()


class TechEffects(Protocol):
    def effects_for(self, tech_id: int) -> list[Effect]:
        """Una lista vacía declara que la técnica carece de efectos relevantes."""
        ...


class UnitUnavailable(ValueError):
    """El catálogo carece de evidencia de que la unidad esté en este escenario."""


_SCALARS: tuple[Attribute, ...] = ("attack", "hp", "range", "min_range", "speed",
                                  "reload_time", "line_of_sight", "train_time")
_RESOURCES = ("food", "wood", "gold", "stone")


@dataclass(frozen=True)
class _Stat:
    attribute: Attribute
    base: Number | None
    class_id: int | None = None
    resource: str | None = None


def _number(value: object) -> Number | None:
    return value if type(value) in (int, float) and isinstance(value, (int, float)) else None


def _base_stats(catalog: Catalog, unit: int) -> dict[str, _Stat]:
    result = {key: _Stat(key, _number(catalog.stat("unit", unit, key).value))
              for key in _SCALARS if key != "train_time"}
    result["train_time"] = _Stat("train_time", _number(catalog.fact("unit", unit, "time_s").value))
    cost = catalog.fact("unit", unit, "cost").value
    for resource in _RESOURCES:
        result[f"cost.{resource}"] = _Stat("cost", _number(cost.get(resource, 0))
                                          if isinstance(cost, dict) and cost else None,
                                          resource=resource)
    channels: tuple[tuple[Attribute, str], ...] = (("attack", "attacks"), ("armor", "armours"))
    for kind, field in channels:
        entries = catalog.stat("unit", unit, field).value or ()
        amounts = {entry["Class"]: _number(entry.get("Amount")) for entry in entries
                   if isinstance(entry, dict) and type(entry.get("Class")) is int}
        if kind == "armor":
            for class_id, name in CLASS_NAMES.items():
                if amounts.get(class_id) is None:
                    amounts[class_id] = _number(catalog.stat("unit", unit, f"{name}_armor").value)
        for class_id, amount in sorted(amounts.items()):
            result[_class_key(kind, class_id)] = _Stat(kind, amount, class_id)
    return result


def _class_key(attribute: Attribute, class_id: int) -> str:
    return f"{attribute}.{CLASS_NAMES.get(class_id, f'class_{class_id}')}"


def _attack_class(stats: dict[str, _Stat]) -> int | None:
    """Vincula el ataque visible a una única clase principal si el catálogo lo permite."""
    base = stats["attack"].base
    matches = [stat.class_id for stat in stats.values()
               if stat.attribute == "attack" and stat.class_id in CLASS_NAMES and stat.base == base]
    return matches[0] if base is not None and len(matches) == 1 else None


def _matches_stat(effect: Effect, stat: _Stat, primary: int | None) -> bool | None:
    """None indica que no sabemos si es el canal de ataque que cambia."""
    if effect.attribute == "bonus_damage":
        return (stat.attribute == "attack" and stat.class_id is not None and stat.class_id not in CLASS_NAMES
                and (effect.versus_class is None or effect.versus_class == stat.class_id))
    if effect.attribute != stat.attribute:
        return False
    if stat.attribute == "armor":
        return effect.armor_class is None or stat.class_id == effect.armor_class
    if stat.attribute == "cost":
        return effect.resource is None or effect.resource == stat.resource
    if stat.attribute != "attack":
        return True
    if effect.attack_class is None:
        if stat.class_id is None:
            return True
        if stat.class_id not in CLASS_NAMES:
            return False
        return stat.class_id == primary if primary is not None else None
    if stat.class_id is not None:
        return stat.class_id == effect.attack_class
    if effect.attack_class not in CLASS_NAMES:
        return False
    return effect.attack_class == primary if primary is not None else None


def _matches_unit(catalog: Catalog, civ: str, unit: int, aliases: set[int], effect: Effect) -> bool | None:
    targets = effect.targets
    if targets.all_units or aliases.intersection(targets.unit_ids):
        return True
    root = catalog.line_root(civ, unit)
    if root is not None and set(equivalent_units(catalog, root)).intersection(targets.lines):
        return True
    armours = catalog.stat("unit", unit, "armours").value
    if targets.armor_classes and armours is not None:
        if any(entry.get("Class") in targets.armor_classes for entry in armours if isinstance(entry, dict)):
            return True
    if any(set(target_ids(civ, catalog, group, [unit])).intersection(aliases) for group in targets.groups):
        return True
    if (targets.armor_classes and armours is None) or (targets.lines and root is None):
        return None
    return False


def _age_value(effect: Effect, age: str | None) -> tuple[bool, Number | None]:
    condition = effect.condition
    allowed = [candidate for candidate in AGES
               if (condition.age_min is None or AGES.index(candidate) >= AGES.index(condition.age_min))
               and (condition.age_max is None or AGES.index(candidate) <= AGES.index(condition.age_max))
               and (not condition.ages or candidate in condition.ages)]
    if age is not None:
        return age in allowed, effect.values_by_age.get(age)
    if not allowed:
        return False, None
    if len(allowed) == len(AGES):
        values = {effect.values_by_age.get(candidate) for candidate in allowed}
        if len(values) == 1:
            return True, values.pop()
    return True, None


def _status(effect: Effect, build: int, value: Number) -> Status:
    sources = tuple(source for source in effect.sources if source.build == build)
    verified = verification_status(sources)
    if verified == "conflict":
        return "unknown"
    if effect.status == "verified":
        # Comprueba el valor aplicado, además del acuerdo entre fuentes.
        if any(source.value is not None
               and isclose(source.value, value, rel_tol=0, abs_tol=VERIFICATION_TOLERANCE)
               for source in sources):
            return verified
        return "unknown"
    return effect.status


def _evaluate(stat: _Stat, inputs: list[tuple[Effect, Number, Status]], missing: set[str]) -> StatValue:
    """Suma aditivos, multiplica factores y aplica al final un set explícito."""
    applied = tuple(effect.id for effect, _, _ in inputs)
    if stat.base is None:
        missing.add("base_unavailable")
    overrides = {value for effect, value, _ in inputs if effect.op == "set"}
    if len(overrides) > 1:
        missing.add("conflicting_set_effects")
    name = CLASS_NAMES.get(stat.class_id) if stat.class_id is not None else None
    if missing or stat.base is None:
        return StatValue(None, stat.base, "unknown", applied, tuple(sorted(missing)), stat.class_id, name)
    value = (stat.base + sum(value for effect, value, _ in inputs if effect.op == "add"))
    value *= prod(value for effect, value, _ in inputs if effect.op == "mul")
    if overrides:
        value = overrides.pop()
    status = weakest(["base", *(status for _, _, status in inputs)])
    return StatValue(value, stat.base, status, applied, class_id=stat.class_id, name=name)


def effective_stats(catalog: Catalog, civ: str, unit_id: int, scenario: Scenario,
                    tech_effects: TechEffects | None = None) -> dict[str, StatValue]:
    """Devuelve escalares y canales por clase, por ejemplo armor.pierce y attack.class_8.

    La cobertura de descripciones se consulta en civ_effects.coverage. Un
    resultado base expresa que ningún efecto modelado cambió ese valor.
    """
    availability = resolve(catalog, civ, "unit", unit_id)
    unit = unit_in_tree(catalog, civ, unit_id)
    if availability.state != "available" or unit is None:
        raise UnitUnavailable(f"unit:{unit_id}:{availability.state}")
    earliest = catalog.age(civ, "unit", unit)
    if scenario.age is not None and earliest in AGES and AGES.index(scenario.age) < AGES.index(earliest):
        raise UnitUnavailable(f"unit:{unit_id}:before_available_age")

    stats = _base_stats(catalog, unit)
    primary = _attack_class(stats)
    aliases = set(equivalent_units(catalog, unit))
    missing: set[str] = set()
    selected: list[Effect] = []
    if scenario.civ_bonuses or scenario.team_bonuses:
        selected.extend(effects_v2(civ, catalog))
    if scenario.techs is None:
        # El proveedor todavía no declara qué atributos podrían cambiar bajo
        # cualquier combinación de técnicas. Todos los campos son candidatos.
        missing.add("techs_unspecified")
    else:
        for tech in sorted(scenario.techs):
            if tech_effects is None:
                missing.add(f"tech_effects_unavailable:{tech}")
            else:
                selected.extend(tech_effects.effects_for(tech))

    result: dict[str, StatValue] = {}
    order = {"add": 0, "mul": 1, "set": 2}
    seen: dict[str, Effect] = {}
    for effect in selected:
        if effect.id in seen and effect != seen[effect.id]:
            raise ValueError(f"conflicting_effect_id:{effect.id}")
        seen[effect.id] = effect
    candidates: list[tuple[Effect, bool | None, Number | None]] = []
    conditional: list[Effect] = []
    for effect in sorted(seen.values(), key=lambda effect: (order[effect.op], effect.id)):
        condition = effect.condition
        if effect.origin_kind == "team_bonus" or condition.scope == "team":
            if not scenario.team_bonuses:
                continue
        elif effect.origin_kind == "civ_bonus" and not scenario.civ_bonuses:
            continue
        if condition.upgrade_only:
            continue
        if (condition.versus_group is not None or condition.versus_class is not None
                or (effect.attribute != "bonus_damage" and effect.versus_class is not None)
                or effect.direction == "received"):
            # Depende del rival: no se aplica a un valor general, pero se declara para no presentarlo como completo.
            applies_age, _ = _age_value(effect, scenario.age)
            if applies_age and _matches_unit(catalog, civ, unit, aliases, effect) is not False:
                conditional.append(effect)
            continue
        if (condition.requires_tech is not None and scenario.techs is not None
                and condition.requires_tech not in scenario.techs):
            continue
        applies_age, value = _age_value(effect, scenario.age)
        matches = _matches_unit(catalog, civ, unit, aliases, effect)
        if matches is not False and applies_age:
            candidates.append((effect, matches, value))
            if effect.attribute == "armor" and effect.armor_class is not None:
                key = _class_key("armor", effect.armor_class)
                stats.setdefault(key, _Stat("armor", None, effect.armor_class))
            attack_class = effect.attack_class if effect.attribute == "attack" else (
                effect.versus_class if effect.attribute == "bonus_damage" else None)
            if attack_class is not None:
                stats.setdefault(_class_key("attack", attack_class), _Stat("attack", None, attack_class))

    for key, stat in stats.items():
        unknown = missing.copy()
        inputs = []
        for effect, target, value in candidates:
            match = _matches_stat(effect, stat, primary)
            if match is False:
                continue
            if target is None:
                unknown.add(f"effect_target_unresolved:{effect.id}")
            elif match is None:
                unknown.add(f"attack_class_unresolved:{effect.id}")
            elif value is None:
                unknown.add(f"effect_age_value_unavailable:{effect.id}")
            elif effect.condition.requires_tech is None or scenario.techs is not None:
                status = _status(effect, catalog.data["build"], value)
                if status == "unknown":
                    unknown.add(f"effect_value_unverified:{effect.id}")
                else:
                    inputs.append((effect, value, status))
        result[key] = _evaluate(stat, inputs, unknown)
        pending = tuple(sorted(effect.id for effect in conditional if _matches_stat(effect, stat, primary) is not False))
        if pending:
            result[key] = replace(result[key], not_applied=pending)
    return result
