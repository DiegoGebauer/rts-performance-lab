"""Genera emparejamientos teóricos a partir de un catálogo local de esquema 4."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rtslab.analysis.combat_facts import combat_fact
from rtslab.analysis.declared_effects import DeclaredEffects, load_declared_effects
from rtslab.analysis.effective_stats import Scenario, UnitUnavailable
from rtslab.knowledge.availability import resolve, unit_in_tree
from rtslab.knowledge.catalog import Catalog, EXTENDED_SCHEMA, load_folder
from rtslab.knowledge.effects import AGES


_BLACKSMITH_AND_BLOODLINES = (
    "Forging", "Iron Casting", "Blast Furnace", "Scale Mail Armor", "Chain Mail Armor",
    "Plate Mail Armor", "Scale Barding Armor", "Chain Barding Armor", "Plate Barding Armor",
    "Bloodlines",
)
NamedUnit = tuple[str, str]


def _unit(catalog: Catalog, civ: str, name: str) -> int:
    ids = catalog.named_ids("unit", name)
    if not ids:
        raise UnitUnavailable("unit_name_not_in_catalog")
    available = {resolved for unit in ids if (resolved := unit_in_tree(catalog, civ, unit)) is not None}
    if len(available) > 1:
        raise UnitUnavailable("unit_name_ambiguous_in_civ")
    if not available:
        raise UnitUnavailable("unit_name_unavailable_in_civ")
    return available.pop()


def _line(catalog: Catalog, civ: str, name: str) -> list[str]:
    try:
        base = _unit(catalog, civ, name)
    except UnitUnavailable:
        return [name]
    root = catalog.line_root(civ, base) or base
    steps = (catalog.lines(civ) or {}).get(root, ())
    names = [catalog.fact("unit", unit, "name").value for _, unit in steps
             if unit_in_tree(catalog, civ, unit) is not None]
    return list(dict.fromkeys([name, *(item for item in names if isinstance(item, str))]))


def _techs(catalog: Catalog, civ: str, age: str, declared: frozenset[int]) -> frozenset[int]:
    return frozenset(tech for tech in declared if resolve(catalog, civ, "tech", tech).state == "available"
                     and ((earliest := catalog.age(civ, "tech", tech)) not in AGES
                          or AGES.index(earliest) <= AGES.index(age)))


def _shared_civ(catalog: Catalog, names: tuple[str, ...], declared: frozenset[int] = frozenset()) -> str:
    candidates = []
    for civ in sorted(catalog.data["civs"]):
        try:
            for name in names:
                _unit(catalog, civ, name)
        except UnitUnavailable:
            continue
        candidates.append(civ)
    return max(candidates, key=lambda civ: len(_techs(catalog, civ, AGES[-1], declared)), default="")


def _matchup(catalog: Catalog, attacker: NamedUnit, defender: NamedUnit,
             provider: DeclaredEffects | None, generic_ids: frozenset[int] | None = None) -> dict:
    row = {"attacker": dict(zip(("civ", "unit"), attacker)),
           "defender": dict(zip(("civ", "unit"), defender))}
    units = []
    for side, (civ, name) in (("attacker", attacker), ("defender", defender)):
        try:
            units.append((civ, _unit(catalog, civ, name)))
        except UnitUnavailable as error:
            return dict(row, status="unavailable", reason=f"{side}:{error}")
    unit_a, unit_d = units
    generic = generic_ids is not None
    declared = generic_ids if generic_ids is not None else provider.tech_ids if provider else frozenset()
    scenarios = []
    for age in AGES[-2:]:
        options: list[tuple[str, frozenset[int] | None, frozenset[int] | None]] = [
            ("no_techs", frozenset(), frozenset()),
        ]
        if declared:
            options.append(("declared_techs", _techs(catalog, unit_a[0], age, declared),
                            _techs(catalog, unit_d[0], age, declared)))
        elif generic or provider is not None:
            options.append(("declared_techs", None, None))
        for label, techs_a, techs_d in options:
            scenario_a = Scenario(age, techs_a, team_bonuses=not generic, civ_bonuses=not generic)
            scenario_d = Scenario(age, techs_d, team_bonuses=not generic, civ_bonuses=not generic)
            entry = dict(age=age, label=label,
                         attacker_techs=sorted(techs_a) if techs_a is not None else None,
                         defender_techs=sorted(techs_d) if techs_d is not None else None,
                         civ_bonuses=not generic, team_bonuses=not generic)
            try:
                fact = combat_fact(catalog, unit_a, unit_d, scenario_a, scenario_d, provider)
            except UnitUnavailable as error:
                scenarios.append(dict(entry, status="unavailable", reason=str(error)))
            else:
                scenarios.append(dict(entry, **asdict(fact)))
    return dict(row, scenarios=scenarios)


def _report(catalog: Catalog, provider: DeclaredEffects | None) -> dict:
    declared = provider.tech_ids if provider is not None else frozenset()
    generic_ids = frozenset(ids[0] for name in _BLACKSMITH_AND_BLOODLINES
                            if len(ids := catalog.named_ids("tech", name)) == 1 and ids[0] in declared)
    # Cada línea se enfrenta a las unidades de la civilización rival del caso y a las propias.
    roman_defenders = [("Romans", "Knight"), ("Romans", "Archer")]
    italian_defenders = [("Italians", "Knight"), ("Italians", "Archer")]
    roman_attackers = [*_line(catalog, "Romans", "Spearman"), "Scorpion"]
    italian_attackers = [*_line(catalog, "Italians", "Knight"), "Genoese Crossbowman"]
    # CI-1a documenta ambas unidades como ejemplos de armadura descrita por edad.
    muisca, teutons = ("Muisca", "Archer"), ("Teutons", "Knight")
    generic = _shared_civ(catalog, ("Militia", "Knight"), generic_ids)
    return {
        "build": catalog.data["build"],
        "catalog_schema": catalog.schema,
        "catalog_sha256": catalog.manifest["catalog_sha256"],
        "declared_effects_reason": provider.reason if provider is not None else "provider_unavailable:not_supplied",
        "matchups": {
            "romans": [_matchup(catalog, ("Romans", name), opponent, provider)
                       for name in roman_attackers for opponent in italian_defenders + roman_defenders],
            "italians": [_matchup(catalog, ("Italians", name), opponent, provider)
                         for name in italian_attackers for opponent in roman_defenders + italian_defenders],
            "muisca_teutons": [_matchup(catalog, muisca, teutons, provider),
                               _matchup(catalog, teutons, muisca, provider)],
            "generic": [_matchup(catalog, (generic, "Militia"), (generic, "Knight"), provider, generic_ids)],
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalog_folder", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--effects", type=Path)
    args = parser.parse_args(argv)
    try:
        catalog = load_folder(args.catalog_folder)
    except ValueError:
        parser.error("Carpeta de catálogo inválida.")
    if catalog.schema != EXTENDED_SCHEMA:
        parser.error("Se requiere un catálogo de esquema 4.")
    provider = load_declared_effects(catalog, args.effects) if args.effects is not None else None
    body = json.dumps(_report(catalog, provider), ensure_ascii=False, sort_keys=True,
                      indent=2, allow_nan=False) + "\n"
    try:
        with args.output.open("x", encoding="utf8", newline="\n") as stream:
            stream.write(body)
    except FileExistsError:
        parser.error("El archivo de salida ya existe.")
    except OSError:
        parser.error("No se pudo escribir el archivo de salida.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
