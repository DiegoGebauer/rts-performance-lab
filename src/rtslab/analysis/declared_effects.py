"""Proveedor local de efectos declarados para el build del catálogo.

El JSON contiene una lista de entradas (o un objeto con la clave effects).
values admite un número, una lista de uno o cuatro números en orden AGES,
o un mapa por edad. targets usa unit_ids y/o lines (IDs de raíz).
source admite un objeto o una lista, también bajo la clave sources. Cada
fuente tiene family y origin, y opcionalmente build (por defecto el del
catálogo) y value, el valor aportado por esa fuente para la verificación.
"""

from dataclasses import dataclass
from math import isclose, isfinite
from pathlib import Path
from typing import Literal, cast, get_args

from rtslab.knowledge.catalog import Catalog, read_json
from rtslab.knowledge.effects import (
    AGES, CLASS_NAMES, VERIFICATION_TOLERANCE, Attribute, Condition, Effect,
    Number, Operation, Source, Status, Targets, verification_status,
)


@dataclass(frozen=True)
class DeclaredEffects:
    _rows: dict[int, tuple[Effect, ...]]
    reason: str | None = None

    @property
    def tech_ids(self) -> frozenset[int]:
        return frozenset(self._rows)

    def effects_for(self, tech_id: int) -> list[Effect]:
        return list(self._rows.get(tech_id, ()))


def _object(value: object, field: str) -> dict:
    if not isinstance(value, dict):
        raise ValueError(f"{field}:expected_object")
    return value


def _string(value: object, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field}:expected_nonempty_string")
    return value


def _integer(value: object, field: str) -> int:
    if type(value) is not int:
        raise ValueError(f"{field}:expected_integer")
    return value


def _number(value: object, field: str) -> Number:
    if type(value) is not int and type(value) is not float:
        raise ValueError(f"{field}:expected_number")
    try:
        if isfinite(value):
            return value
    except OverflowError:
        pass
    raise ValueError(f"{field}:expected_finite_number")


def _values(raw: object) -> dict[str, Number]:
    if isinstance(raw, dict):
        if not raw or raw.keys() - set(AGES):
            raise ValueError("values:invalid_ages")
        return {age: _number(raw[age], "values") for age in AGES if age in raw}
    if isinstance(raw, list):
        if len(raw) == len(AGES):
            return dict(zip(AGES, (_number(value, "values") for value in raw)))
        if len(raw) != 1:
            raise ValueError("values:expected_one_or_four_values")
        raw = raw[0]
    return dict.fromkeys(AGES, _number(raw, "values"))


def _targets(raw: object) -> Targets:
    entry = _object(raw, "targets")
    ids, lines = entry.get("unit_ids", []), entry.get("lines", [])
    if entry.keys() - {"unit_ids", "lines"} or not isinstance(ids, list) or not isinstance(lines, list):
        raise ValueError("targets:expected_unit_ids_or_lines")
    if not ids and not lines:
        raise ValueError("targets:empty")
    return Targets(unit_ids=tuple(_integer(value, "targets.unit_ids") for value in ids),
                   lines=tuple(_integer(value, "targets.lines") for value in lines))


def _sources(raw: object, build: int) -> tuple[Source, ...]:
    entries = raw if isinstance(raw, list) else [raw]
    if not entries:
        raise ValueError("source:empty")
    sources = []
    for raw_entry in entries:
        entry = _object(raw_entry, "source")
        family = _string(entry.get("family"), "source.family")
        origin = _string(entry.get("origin"), "source.origin")
        source_build = _integer(entry.get("build", build), "source.build")
        measured = _number(entry["value"], "source.value") if "value" in entry else None
        # CI-1a tipa las familias propias, pero su verificador admite cualquier
        # etiqueta y exige una observación y una familia distinta.
        sources.append(Source(cast(Literal["dat", "strings", "observation"], family),
                              origin, source_build, measured))
    return tuple(sources)


def _effect(catalog: Catalog, row: dict, index: int) -> tuple[int, Effect]:
    if ("tech_id" in row) == ("name" in row):
        raise ValueError("tech:expected_id_or_name")
    if "tech_id" in row:
        tech_id = _integer(row["tech_id"], "tech_id")
    else:
        ids = catalog.named_ids("tech", _string(row["name"], "name"))
        if len(ids) != 1:
            raise ValueError("name:ambiguous" if ids else "name:not_in_catalog")
        tech_id = ids[0]

    attribute, op = row.get("attribute"), row.get("op")
    if attribute not in get_args(Attribute):
        raise ValueError("attribute:unknown")
    if op not in get_args(Operation):
        raise ValueError("op:unknown")
    attack = _integer(row["attack_class"], "attack_class") if "attack_class" in row else None
    armor = _integer(row["armor_class"], "armor_class") if "armor_class" in row else None
    if attack is not None and attribute not in ("attack", "bonus_damage"):
        raise ValueError("attack_class:incompatible_attribute")
    if armor is not None and attribute != "armor":
        raise ValueError("armor_class:incompatible_attribute")
    if attribute == "bonus_damage" and attack is not None:
        if attack in CLASS_NAMES:
            raise ValueError("attack_class:expected_bonus_class")
        # Un bonus explícito por clase es un canal de ataque. versus_class
        # se reserva en CI-1a para efectos que dependen del rival.
        attribute = "attack"
    resource = row.get("resource")
    if resource is not None and (attribute != "cost" or resource not in ("food", "wood", "gold", "stone")):
        raise ValueError("resource:invalid")
    if "source" in row and "sources" in row:
        raise ValueError("source:expected_source_or_sources")
    build = catalog.data["build"]
    sources = _sources(row.get("source", row.get("sources")), build)
    values = _values(row.get("values"))
    requested = row.get("status", "described")
    if requested not in ("unknown", "described", "base", "verified"):
        raise ValueError("status:unknown")
    current_sources = tuple(source for source in sources if source.build == build)
    verification = verification_status(current_sources)
    status: Status = "described"
    if requested == "unknown" or verification == "conflict":
        status = "unknown"
    elif verification == "verified":
        matches = [any(source.value is not None and isclose(source.value, value, rel_tol=0,
                                                            abs_tol=VERIFICATION_TOLERANCE)
                       for source in current_sources) for value in values.values()]
        if all(matches):
            status = "verified"
        elif not any(matches):
            status = "unknown"
    return tech_id, Effect(
        id=f"declared:{tech_id}:{index}", origin_kind="tech", origin=tech_id,
        attribute=cast(Attribute, attribute), op=cast(Operation, op), values_by_age=values,
        targets=_targets(row.get("targets")), condition=Condition(ages=tuple(values)),
        status=status, sources=sources, armor_class=armor, attack_class=attack, resource=resource,
    )


def load_declared_effects(catalog: Catalog, path: Path) -> DeclaredEffects:
    """Carga el archivo completo o devuelve un proveedor vacío con un motivo."""
    try:
        raw = read_json(path)
    except FileNotFoundError:
        return DeclaredEffects({}, "provider_unavailable:file_not_found")
    except OSError:
        return DeclaredEffects({}, "provider_unavailable:cannot_read")
    except (ValueError, RecursionError):
        return DeclaredEffects({}, "provider_unavailable:invalid_json")

    entries = raw.get("effects") if isinstance(raw, dict) else raw
    if not isinstance(entries, list):
        return DeclaredEffects({}, "provider_unavailable:expected_effects_list")
    rows: dict[int, list[Effect]] = {}
    for index, entry in enumerate(entries, start=1):
        try:
            tech_id, effect = _effect(catalog, _object(entry, "effect"), index)
        except ValueError as error:
            return DeclaredEffects({}, f"provider_unavailable:entry_{index}:{error}")
        rows.setdefault(tech_id, []).append(effect)
    return DeclaredEffects({tech_id: tuple(effects) for tech_id, effects in rows.items()})
