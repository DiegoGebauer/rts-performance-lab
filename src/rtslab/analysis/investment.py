"""Valoración estimada de la inversión nominal ordenada."""

from bisect import bisect_right
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from typing import TYPE_CHECKING, Any, TypedDict

if TYPE_CHECKING:
    from rtslab.knowledge.catalog import Catalog


RESOURCES = ("food", "wood", "gold", "stone")
KINDS = ("unit", "building", "tech")
AGES = ("Dark Age", "Feudal Age", "Castle Age", "Imperial Age")
SCENARIOS = ("amount_total", "amount_per_building")
CATEGORIES = (
    "economic_unit", "military_unit", "support_unit", "unclassified_unit",
    "building", "technology", "age_up",
)
ALGORITHM_VERSION = 1
CLASSIFICATION_VERSION = 1
ECONOMIC_UNITS = frozenset({"Villager", "Fishing Ship", "Trade Cart", "Trade Cog"})
SUPPORT_UNITS = frozenset({"Monk", "Missionary", "Transport Ship"})
AGE_UP_TECHS = frozenset({"Feudal Age", "Castle Age", "Imperial Age"})
AMOUNT_RULE_EVIDENCE = "sage_build_175278"

_REPORT_AGES = (*AGES, "undetermined")
_NOTES = (
    "Inversión nominal ordenada. El gasto efectivo queda fuera de la estimación.",
    "Se aplican costes base, sin bonificaciones de civilización ni de equipo ni descuentos.",
    "amount_per_building es un escenario de sensibilidad. Su valor como máximo queda sin demostrar "
    "y los dos escenarios carecen de garantía como intervalo.",
    "La regla amount = total tiene respaldo en el build 175278 y queda sin confirmar "
    "en otros builds y con amount > 1.",
    "Las cancelaciones, los rechazos y los reembolsos quedan fuera de lo observable en las órdenes.",
    "Por participante y tecnología se cobra la última orden. Por participante, edificio y posición "
    "se cobra la primera. Las unidades y los edificios sin posición completa se cuentan por orden. "
    "raw_orders conserva todas las órdenes.",
    "Sin llegadas observadas, todos los cargos se asignan a Dark Age y queda sin distinguir "
    "un inicio no estándar sin avances.",
)


class _KindCoverage(TypedDict):
    orders: int
    valued: int
    excluded: dict[str, int]


def _integer(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _category(kind: str, name: str | None) -> str:
    if kind == "building":
        return "building"
    if kind == "tech":
        return "age_up" if name in AGE_UP_TECHS else "technology"
    if not name:
        return "unclassified_unit"
    if name in ECONOMIC_UNITS:
        return "economic_unit"
    if name in SUPPORT_UNITS:
        return "support_unit"
    return "military_unit"


def _building_count(order: Mapping) -> int:
    return len(set(order.get("building_ids") or []))


def _resources() -> dict[str, int]:
    return dict.fromkeys(RESOURCES, 0)


def value_order(order: Mapping, catalog: "Catalog | None", catalog_state: str, civ: str | None = None) -> dict:
    """Valora una orden con los costes base del catálogo en ambos escenarios."""
    kind = order.get("kind")
    if kind not in KINDS:
        raise ValueError(f"Tipo de orden no admitido: {kind!r}")

    result: dict[str, Any] = dict(
        status="no_catalog", reason=catalog_state, name=None, category=None,
        unit_cost=None, cost_status=None, quantity=None, quantity_per_building=None,
        total=None, total_per_building=None, availability="unknown", catalog_id=None,
        modifiers_applied=False, evidence="estimated",
    )
    if catalog is None:
        return result

    ident = order.get("id")
    name = catalog.fact(kind, ident, "name").value
    cost = catalog.fact(kind, ident, "cost")
    result.update(reason=None, name=name, category=_category(kind, name),
                  availability=catalog.available(civ, kind, ident), catalog_id=catalog.id)
    if cost.value is None:
        result["status"] = cost.status
        return result

    base = cost.value
    if (not isinstance(base, Mapping) or base.keys() != set(RESOURCES)
            or any(not _integer(value) or value < 0 for value in base.values())):
        result["status"] = "unknown_field"
        return result

    amount = order.get("amount", 1) if kind == "unit" else 1
    if not _integer(amount) or amount < 1:
        result["status"] = "invalid_amount"
        return result
    targets = max(1, _building_count(order)) if kind == "unit" else 1
    alternative = amount * targets
    result.update(
        status="priced", unit_cost={resource: base[resource] for resource in RESOURCES},
        cost_status=cost.status, quantity=amount, quantity_per_building=alternative,
        total={resource: base[resource] * amount for resource in RESOURCES},
        total_per_building={resource: base[resource] * alternative for resource in RESOURCES},
    )
    return result


def _order_key(order: Mapping) -> tuple[int, int]:
    for field in ("player", "t_ms", "seq"):
        if not _integer(order.get(field)):
            raise ValueError(f"La orden requiere un entero en {field}")
    if order["t_ms"] < 0:
        raise ValueError("La orden requiere t_ms >= 0")
    return order["t_ms"], order["seq"]


def _arrivals_by_time(arrivals: Mapping[str, int]) -> list[tuple[int, str]]:
    return sorted(((arrivals[age], age) for age in AGES[1:] if age in arrivals), key=lambda point: point[0])


def _age_at(arrivals: Sequence[tuple[int, str]], t_ms: int) -> str:
    for time, age in reversed(arrivals):
        if time <= t_ms:
            return age
    if arrivals and arrivals[0][1] != "Feudal Age":
        return "undetermined"
    return "Dark Age"


def _new_view() -> dict:
    return {
        "total": _resources(),
        "by_age": {age: _resources() for age in _REPORT_AGES},
        "by_category": {category: _resources() for category in CATEGORIES},
        "by_age_category": {
            age: {category: _resources() for category in CATEGORIES} for age in _REPORT_AGES
        },
        "timeline": [],
        "timeline_by_category": {category: [] for category in CATEGORIES},
    }


def _add_charge(view: dict, t_ms: int, age: str, category: str, total: Mapping[str, int]) -> None:
    for bucket in (view["total"], view["by_age"][age], view["by_category"][category],
                   view["by_age_category"][age][category]):
        for resource in RESOURCES:
            bucket[resource] += total[resource]
    _record_charge(view["timeline"], t_ms, view["total"])
    _record_charge(view["timeline_by_category"][category], t_ms, view["by_category"][category])


def _record_charge(timeline: list[dict], t_ms: int, cumulative: Mapping[str, int]) -> None:
    if not timeline or timeline[-1]["t_ms"] != t_ms:
        timeline.append({"t_ms": t_ms, **cumulative})
    else:
        timeline[-1].update(cumulative)


def _repeated_orders(orders: Sequence[Mapping]) -> dict[int, str]:
    repeated = {}
    last_tech = {}
    seen_buildings = set()
    for index, order in enumerate(orders):
        ident = order.get("id")
        if order["kind"] == "tech":
            if ident in last_tech:
                repeated[last_tech[ident]] = "tech"
            last_tech[ident] = index
        elif order["kind"] == "building":
            x, y = order.get("x"), order.get("y")
            if x is not None and y is not None:
                position = (ident, x, y)
                if position in seen_buildings:
                    repeated[index] = "building"
                seen_buildings.add(position)
    return repeated


def _coverage(orders: Sequence[Mapping], values: Sequence[Mapping], has_catalog: bool) -> dict:
    by_kind = {kind: _KindCoverage(orders=0, valued=0, excluded={}) for kind in KINDS}
    unknown_ids = set()
    not_listed = 0
    for order, value in zip(orders, values):
        kind = order["kind"]
        counts = by_kind[kind]
        counts["orders"] += 1
        status = value["status"]
        if status == "priced":
            counts["valued"] += 1
            not_listed += value["availability"] == "not_listed"
        else:
            excluded = counts["excluded"]
            excluded[status] = excluded.get(status, 0) + 1
            if status in ("unknown_id", "unknown_field", "conflict"):
                unknown_ids.add((kind, order.get("id")))
    valued = sum(counts["valued"] for counts in by_kind.values())
    return dict(
        by_kind=by_kind, ratio=valued / len(orders) if orders else None,
        partial=not has_catalog or valued < len(orders),
        unknown_ids=[list(pair) for pair in sorted(unknown_ids, key=lambda pair: (pair[0], pair[1] is None, pair[1]))],
        not_listed_valued=not_listed,
    )


def _views(orders: Sequence[Mapping], values: Sequence[Mapping], repeated: Mapping[int, str],
           arrivals: Mapping[str, int]) -> dict:
    views = {name: _new_view() for name in ("principal", "amount_per_building", "raw_orders")}
    age_points = _arrivals_by_time(arrivals)
    for index, (order, value) in enumerate(zip(orders, values)):
        if value["status"] != "priced":
            continue
        t_ms, category = order["t_ms"], value["category"]
        age = _age_at(age_points, t_ms)
        _add_charge(views["raw_orders"], t_ms, age, category, value["total"])
        if index not in repeated:
            _add_charge(views["principal"], t_ms, age, category, value["total"])
            _add_charge(views["amount_per_building"], t_ms, age, category, value["total_per_building"])
    return views


def _summarize_player(orders: Sequence[Mapping], catalog: "Catalog | None", catalog_state: str,
                      civ: str | None, arrivals: Mapping[str, int]) -> dict:
    values = [value_order(order, catalog, catalog_state, civ) for order in orders]
    repeated = _repeated_orders(orders)
    counts = Counter(repeated.values())
    return dict(
        civ=civ,
        orders=dict(
            raw=len(orders), deduplicated=len(orders) - len(repeated),
            repeated_tech=counts["tech"], repeated_building=counts["building"],
            multi_building_unit_orders=sum(order["kind"] == "unit" and _building_count(order) > 1
                                           for order in orders),
        ),
        coverage=_coverage(orders, values, catalog is not None),
        views=_views(orders, values, repeated, arrivals) if catalog is not None else None,
    )


def summarize(orders: Iterable[Mapping], catalog: "Catalog | None", catalog_state: str, *,
              civs: Mapping[int, str | None], age_arrivals: Mapping[int, Mapping[str, int]]) -> dict:
    """Agrega la inversión nominal y la cobertura de valoración por participante."""
    grouped = defaultdict(list)
    for order in sorted(orders, key=_order_key):
        grouped[order["player"]].append(order)
    return dict(
        status="ok" if catalog is not None else "no_catalog",
        reason=None if catalog is not None else catalog_state,
        measure="nominal_base_ordered",
        evidence="estimated",
        provenance=dict(
            algorithm_version=ALGORITHM_VERSION,
            catalog_id=catalog.id if catalog is not None else None,
            modifiers_applied=False, principal_scenario=SCENARIOS[0], alternative_scenario=SCENARIOS[1],
            amount_rule_evidence=AMOUNT_RULE_EVIDENCE, classification_version=CLASSIFICATION_VERSION,
            notes=list(_NOTES),
        ),
        players={
            player: _summarize_player(grouped[player], catalog, catalog_state,
                                      civs.get(player), age_arrivals.get(player, {}))
            for player in sorted(grouped.keys() | civs.keys())
        },
    )


def cumulative_at(timeline: Sequence[Mapping], t_ms: int) -> dict:
    """Devuelve el acumulado del último cargo hasta el instante indicado."""
    index = bisect_right(timeline, t_ms, key=lambda point: point["t_ms"]) - 1
    if index < 0:
        return _resources()
    return {resource: timeline[index][resource] for resource in RESOURCES}
