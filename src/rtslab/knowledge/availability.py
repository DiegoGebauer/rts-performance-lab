"""Disponibilidad del árbol y auditoría de sus enlaces, por civilización."""

from dataclasses import dataclass
from typing import Literal

from .catalog import Catalog, KINDS


AvailabilityState = Literal["available", "not_in_tree", "unknown"]
InconsistencyKind = Literal["tech_without_rule", "variant_upgrade_key",
                            "requirement_link_unavailable", "building_unavailable_for_available_item"]
INCONSISTENCY_KINDS = ("tech_without_rule", "variant_upgrade_key", "requirement_link_unavailable",
                       "building_unavailable_for_available_item")
_AVAILABLE = {"available", "requires_research"}


@dataclass(frozen=True)
class Availability:
    state: AvailabilityState
    via: str
    notes: tuple[str, ...] = ()


@dataclass(frozen=True)
class Inconsistency:
    kind: InconsistencyKind
    civ: str
    item_kind: str
    item_id: int
    item_name: str | None
    related_kind: str | None = None
    related_id: int | None = None
    related_name: str | None = None
    count: int = 1


def _listed(catalog: Catalog, civ: str, kind: str, ident: int) -> str:
    if str(ident) not in catalog.data["entities"].get(kind, {}):
        return "unknown"
    try:
        return catalog.available(civ, kind, ident)
    except KeyError:
        # Un fixture o catálogo parcial puede carecer de una lista de esa clase.
        return "unknown"


def _direct(catalog: Catalog, civ: str, kind: str, ident: int) -> Availability:
    listed = _listed(catalog, civ, kind, ident)
    status = catalog.tree_status(civ, kind, ident)
    if listed == "available":
        notes = ("tree_status:not_available",) if status == "not_available" else ()
        return Availability("available", "listed", notes)
    if status in _AVAILABLE:
        return Availability("available", "tree_status")
    if listed == "not_listed" or status == "not_available":
        return Availability("not_in_tree", "tree_status" if status == "not_available" else "listed",
                            ("not_listed",))
    return Availability("unknown", "no_tree_evidence")


def equivalent_units(catalog: Catalog, unit_id: int) -> tuple[int, ...]:
    """Identidades con nombre y tecnología de mejora explícitos e iguales."""
    tech_id = catalog.upgrade_tech(unit_id)
    name = catalog.fact("unit", unit_id, "name").value
    if tech_id is None or not name:
        return (unit_id,)
    return tuple(sorted({unit_id, *(other for other in catalog.named_ids("unit", name)
                                    if catalog.upgrade_tech(other) == tech_id)}))


def unit_in_tree(catalog: Catalog, civ: str, unit_id: int) -> int | None:
    """Prefiere el ID pedido y después la primera variante disponible."""
    if _direct(catalog, civ, "unit", unit_id).state == "available":
        return unit_id
    return next((other for other in equivalent_units(catalog, unit_id) if other != unit_id
                 and _direct(catalog, civ, "unit", other).state == "available"), None)


def resolve(catalog: Catalog, civ: str, kind: str, ident: int) -> Availability:
    """Combina las fuentes positivas sin interpretar requires como requisito duro."""
    result = _direct(catalog, civ, kind, ident)
    if kind == "unit" and result.state != "available":
        if (variant := unit_in_tree(catalog, civ, ident)) is not None:
            return Availability("available", "variant", (f"unit:{variant}",))
    if kind == "tech" and catalog.tree_status(civ, kind, ident) is None:
        for unit_id in sorted(map(int, catalog.data.get("upgrade_techs", {}))):
            if catalog.upgrade_tech(unit_id) == ident and unit_in_tree(catalog, civ, unit_id) is not None:
                return Availability("available", "unit_upgrade", (f"unit:{unit_id}",))
    return result


def unlock_age(catalog: Catalog, civ: str | None, kind: str, ident: int) -> str | None:
    """Consulta la edad del árbol, también para variantes y mejoras sin regla."""
    if civ is None:
        return None
    availability = resolve(catalog, civ, kind, ident)
    if availability.state != "available":
        return None
    if availability.via == "variant":
        unit = unit_in_tree(catalog, civ, ident)
        return catalog.age(civ, kind, unit) if unit is not None else None
    if availability.via == "unit_upgrade":
        ages = {age for target in map(int, catalog.data.get("upgrade_techs", {}))
                if catalog.upgrade_tech(target) == ident
                and (age := unlock_age(catalog, civ, "unit", target)) is not None}
        return next(iter(ages)) if len(ages) == 1 else None
    return catalog.age(civ, kind, ident)


def check_catalog(catalog: Catalog) -> list[Inconsistency]:
    """Cuenta filas originales del árbol aun cuando resolve pueda recuperarlas."""
    issues: list[Inconsistency] = []
    for civ, lists in catalog.data["civs"].items():
        def record(kind: InconsistencyKind, item_kind: str, item_id: int,
                   related_kind: str | None = None, related_id: int | None = None) -> None:
            related_name = (catalog.fact(related_kind, related_id, "name").value
                            if related_kind is not None and related_id is not None else None)
            issues.append(Inconsistency(kind, civ, item_kind, item_id,
                                        catalog.fact(item_kind, item_id, "name").value,
                                        related_kind, related_id, related_name))

        rules = catalog.data.get("rules", {}).get(civ, {})
        listed_techs = set(lists.get("tech", ()))
        for tech_id in listed_techs:
            if str(tech_id) not in rules.get("tech", {}):
                record("tech_without_rule", "tech", tech_id)
        for unit in catalog.data.get("upgrade_techs", {}):
            unit_id = int(unit)
            if (tech_id := catalog.upgrade_tech(unit_id)) in listed_techs and unit_id not in lists.get("unit", ()):
                record("variant_upgrade_key", "unit", unit_id, "tech", tech_id)
        for kind in KINDS:
            for ident, rule in rules.get(kind, {}).items():
                if rule.get("status") not in _AVAILABLE:
                    continue
                if requirement := rule.get("requires"):
                    linked_kind, linked_id = requirement["kind"], requirement["id"]
                    if catalog.tree_status(civ, linked_kind, linked_id) == "not_available":
                        record("requirement_link_unavailable", kind, int(ident), linked_kind, linked_id)
                if (building := rule.get("building")) is not None:
                    if catalog.tree_status(civ, "building", building) == "not_available":
                        record("building_unavailable_for_available_item", kind, int(ident), "building", building)
    return sorted(issues, key=lambda row: (row.kind, row.civ, row.item_kind, row.item_id,
                                          row.related_kind or "", row.related_id or 0))
