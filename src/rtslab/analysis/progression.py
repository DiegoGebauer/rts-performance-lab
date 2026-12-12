"""Asigna órdenes observadas a pasos del árbol de la civilización."""

from collections import defaultdict
from typing import TYPE_CHECKING

from rtslab.knowledge import refdata

if TYPE_CHECKING:
    from rtslab.knowledge.catalog import Catalog

PROGRESSION_ALGORITHM_VERSION = 1


def _activity(order):
    return order["t_ms"], order["seq"]


def _lines(catalog, civ, tree, orders):
    lines = []
    for root, path in tree.items():
        units = (root, *(unit_id for _, unit_id in path))
        unit_orders = [order for unit_id in units for order in orders["unit", unit_id]]
        steps = []
        activity = [_activity(order) for order in unit_orders]
        for position, unit_id in path:
            tech_id = catalog.upgrade_tech(unit_id)
            if tech_id is None:
                continue
            tech_orders = orders["tech", tech_id]
            activity.extend(map(_activity, tech_orders))
            steps.append(dict(
                position=position, unit_id=unit_id, unit=catalog.fact("unit", unit_id, "name").value,
                tech_id=tech_id, tech=refdata.tech(tech_id), age=catalog.age(civ, "unit", unit_id),
                ordered_s=[order["t_ms"] / 1000 for order in tech_orders],
                evidence="observed" if tech_orders else "unknown",
            ))
        if activity:
            lines.append((min(activity), dict(
                root_unit_id=root, name=catalog.fact("unit", root, "name").value, evidence="reconstructed",
                units_ordered=sum(order["amount"] for order in unit_orders),
                ordered_units=list(dict.fromkeys(refdata.obj(unit_id) for unit_id in units if orders["unit", unit_id])),
                steps=steps,
            )))
    return [line for _, line in sorted(lines, key=lambda entry: (entry[0], entry[1]["root_unit_id"]))]


def summarize(orders, catalog: "Catalog", civs):
    """Devuelve la progresión reconstruida por participante, con tiempos de las órdenes observadas."""
    grouped = defaultdict(lambda: defaultdict(list))
    for order in sorted(orders, key=_activity):
        if order["kind"] in ("unit", "tech") and order["id"] is not None:
            grouped[order["player"]][order["kind"], order["id"]].append(order)

    participants = []
    for player, civ in sorted(civs.items()):
        tree = catalog.lines(civ)
        participants.append(dict(
            player=player, civ=civ, status="ready" if tree is not None else "unknown_civ",
            lines=[] if tree is None else _lines(catalog, civ, tree, grouped[player]),
        ))
    return participants
