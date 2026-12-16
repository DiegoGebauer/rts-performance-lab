"""Hechos nominales de un golpe bajo la fórmula descrita de CI-1b."""

from dataclasses import dataclass, replace
from math import ceil
from typing import Literal

from rtslab.knowledge.availability import unit_in_tree
from rtslab.knowledge.catalog import Catalog
from rtslab.knowledge.effects import CLASS_NAMES, Number, Status, weakest

from .declared_effects import DeclaredEffects
from .effective_stats import Scenario, StatValue, TechEffects, effective_stats


Unit = tuple[str, int]
LabeledScenario = tuple[str, tuple[Scenario, Scenario]]
NOT_MODELED = (
    "area_damage", "multiple_projectiles", "accuracy", "elevation", "charge",
    "garrison_or_formation", "healing", "conversion", "positions", "unit_ai",
)


@dataclass(frozen=True)
class MinimumDamageRule:
    value: int = 1
    status: Literal["described"] = "described"
    verified_in_game: Literal[False] = False


@dataclass(frozen=True)
class AbsentClassRule:
    """Qué ocurre con un ataque de una clase que el defensor no lista.

    Los datos listan con valor 0 las clases a las que pertenece una unidad, por lo
    que una clase ausente se interpreta como «no aplica». No está verificado en el
    juego (experimento E4); `damage_if_absent_zero` da la alternativa de armadura 0.
    """
    rule: Literal["ignored_when_target_lacks_class"] = "ignored_when_target_lacks_class"
    status: Literal["described"] = "described"
    verified_in_game: Literal[False] = False


@dataclass(frozen=True)
class AttackChannel:
    class_id: int
    name: str
    attack: StatValue
    armor: StatValue
    contribution: Number | None
    target_has_class: bool | None = None
    contribution_if_absent_zero: Number | None = None


@dataclass(frozen=True)
class ScenarioDifference:
    baseline: str
    damage: Number | None
    hits_to_kill: int | None


@dataclass(frozen=True)
class CombatFact:
    attack_channels: tuple[AttackChannel, ...]
    raw_damage: Number | None
    damage: Number | None
    defender_hp: StatValue
    hits_to_kill: int | None
    reload_time: StatValue
    attacker_cost: dict[str, StatValue]
    defender_cost: dict[str, StatValue]
    defender_cost_per_hit_taken: dict[str, float]
    status: Status
    reasons: tuple[str, ...]
    conditional_effects_not_applied: tuple[str, ...]
    evidence: Literal["estimated"] = "estimated"
    formula_status: Literal["described"] = "described"
    formula_verified_in_game: Literal[False] = False
    minimum_damage_rule: MinimumDamageRule = MinimumDamageRule()
    absent_class_rule: AbsentClassRule = AbsentClassRule()
    damage_if_absent_zero: Number | None = None
    not_modeled: tuple[str, ...] = NOT_MODELED
    scenario_label: str | None = None
    difference_from_first: ScenarioDifference | None = None


def _effective(catalog: Catalog, unit: Unit, scenario: Scenario,
               provider: TechEffects | None) -> dict[str, StatValue]:
    stats = effective_stats(catalog, *unit, scenario, provider)
    if isinstance(provider, DeclaredEffects) and scenario.techs is not None:
        missing = scenario.techs - provider.tech_ids
        if missing:
            reasons = {f"tech_effects_unavailable:{tech}" for tech in missing}
            if provider.reason is not None:
                reasons.add(provider.reason)
            return {key: replace(stat, value=None, status="unknown",
                                 unknown=tuple(sorted(reasons.union(stat.unknown))))
                    for key, stat in stats.items()}
    return stats


def _by_class(stats: dict[str, StatValue], prefix: str) -> dict[int, StatValue]:
    return {stat.class_id: stat for key, stat in stats.items()
            if key.startswith(prefix) and stat.class_id is not None}


def _cost(stats: dict[str, StatValue]) -> dict[str, StatValue]:
    return {key.removeprefix("cost."): stat for key, stat in stats.items() if key.startswith("cost.")}


def _matching_armor(armors: dict[int, StatValue], class_id: int,
                    listed_classes: set[int] | None) -> StatValue:
    stat = armors.get(class_id)
    if stat is not None and (stat.unknown != ("base_unavailable",) or stat.applied or stat.not_applied):
        return stat
    # CI-1a añade canales para las clases 3 y 4 aun cuando falten en la
    # lista. Una lista explícita permite distinguir ausencia y dato faltante.
    if listed_classes is not None and class_id not in listed_classes:
        return StatValue(0, None, "described", class_id=class_id, name=CLASS_NAMES.get(class_id))
    return stat if stat is not None else StatValue(None, None, "unknown", unknown=("base_unavailable",),
                                                   class_id=class_id)


def combat_fact(catalog: Catalog, attacker: Unit, defender: Unit, scenario_a: Scenario,
                scenario_d: Scenario, tech_effects: TechEffects | None = None) -> CombatFact:
    """Suma contribuciones por ID de clase y aplica un mínimo nominal de 1.

    Se redondea el cociente HP/daño a seis decimales antes del techo para
    evitar un golpe extra por el ruido de representación en coma flotante.
    """
    stats_a = _effective(catalog, attacker, scenario_a, tech_effects)
    stats_d = _effective(catalog, defender, scenario_d, tech_effects)
    attacks = _by_class(stats_a, "attack.")
    armors = _by_class(stats_d, "armor.")
    unit_d = unit_in_tree(catalog, *defender)
    entries = catalog.stat("unit", unit_d, "armours").value
    listed_classes = {entry["Class"] for entry in entries
                      if isinstance(entry, dict) and type(entry.get("Class")) is int} if entries is not None else None
    channels = []
    for class_id, attack in sorted(attacks.items()):
        armor = _matching_armor(armors, class_id, listed_classes)
        has_class = None if listed_classes is None else class_id in listed_classes
        net = (max(0, attack.value - armor.value)
               if attack.value is not None and armor.value is not None else None)
        # Una clase que el defensor no lista no aporta daño; la alternativa de armadura 0 se conserva aparte.
        contribution = 0 if has_class is False and attack.value is not None else net
        alternative = (max(0, attack.value) if has_class is False and attack.value is not None else net)
        channels.append(AttackChannel(class_id, CLASS_NAMES.get(class_id, f"class_{class_id}"),
                                      attack, armor, contribution, has_class, alternative))

    contributions = [channel.contribution for channel in channels if channel.contribution is not None]
    raw_damage = sum(contributions) if channels and len(contributions) == len(channels) else None
    minimum = MinimumDamageRule()
    damage = max(minimum.value, raw_damage) if raw_damage is not None else None
    alternatives = [channel.contribution_if_absent_zero for channel in channels
                    if channel.contribution_if_absent_zero is not None]
    alternative_raw = sum(alternatives) if channels and len(alternatives) == len(channels) else None
    damage_if_zero = max(minimum.value, alternative_raw) if alternative_raw is not None else None
    hp = stats_d["hp"]
    hits = ceil(round(hp.value / damage, 6)) if hp.value is not None and damage is not None else None

    cost_a, cost_d = _cost(stats_a), _cost(stats_d)
    cost_per_hit = ({resource: stat.value / hits for resource, stat in cost_d.items() if stat.value is not None}
                    if hits is not None and hits > 0 else {})
    reload = stats_a["reload_time"]
    inputs = [hp, reload, *cost_a.values(), *cost_d.values()]
    for channel in channels:
        inputs.extend((channel.attack, channel.armor))
    reasons = {reason for stat in inputs for reason in stat.unknown}
    if not channels:
        reasons.add("attack_classes_unavailable")
    pending = {effect_id for stats in (stats_a, stats_d) for stat in stats.values()
               for effect_id in stat.not_applied}
    status = weakest(["described", minimum.status, *(stat.status for stat in inputs)])
    return CombatFact(tuple(channels), raw_damage, damage, hp, hits, reload, cost_a, cost_d,
                      cost_per_hit, status if channels else "unknown", tuple(sorted(reasons)),
                      tuple(sorted(pending)), minimum_damage_rule=minimum, damage_if_absent_zero=damage_if_zero)


def compare_scenarios(catalog: Catalog, attacker: Unit, defender: Unit,
                      scenarios: list[LabeledScenario]) -> list[CombatFact]:
    """Devuelve un hecho por (etiqueta, (escenario atacante, escenario defensor)).

    La diferencia de cada alternativa se calcula restando el primer hecho.
    """
    facts = [replace(combat_fact(catalog, attacker, defender, *pair), scenario_label=label)
             for label, pair in scenarios]
    if not facts:
        return facts
    baseline = facts[0]
    for index, fact in enumerate(facts[1:], start=1):
        delta_damage = (fact.damage - baseline.damage
                        if fact.damage is not None and baseline.damage is not None else None)
        delta_hits = (fact.hits_to_kill - baseline.hits_to_kill
                      if fact.hits_to_kill is not None and baseline.hits_to_kill is not None else None)
        facts[index] = replace(fact, difference_from_first=ScenarioDifference(
            scenarios[0][0], delta_damage, delta_hits))
    return facts
