"""Asigna órdenes observadas a pasos del árbol de la civilización."""

from bisect import bisect_right
from collections import defaultdict
from typing import TYPE_CHECKING

from rtslab.knowledge.names import resolve

if TYPE_CHECKING:
    from rtslab.knowledge.catalog import Catalog

PROGRESSION_ALGORITHM_VERSION = 2


def _activity(order):
    return order["t_ms"], order["seq"]


def _segments(unit_orders, research, duration_s):
    if not research:
        return []
    times = sorted(research)
    counts = [0] * (len(times) + 1)
    for order in unit_orders:
        counts[bisect_right(times, _activity(order))] += order["amount"]
    return [
        dict(from_s=start, to_s=end, after_tech_id=tech_id, after_tech=name, units_ordered=count)
        for start, end, (tech_id, name), count in zip(
            [0.0, *(t / 1000 for t, _ in times)],
            [*(t / 1000 for t, _ in times), duration_s],
            [(None, None), *(research[t] for t in times)], counts,
        )
    ]


def _lines(catalog, civ, tree, orders, duration_s):
    lines = []
    variants = defaultdict(list)
    for root, path in sorted(tree.items()):
        name = resolve(catalog, "unit", root).name
        tech_ids = frozenset(catalog.upgrade_tech(unit_id) for _, unit_id in path) - {None}
        variants[name or root, tech_ids].append((root, path))

    for group in variants.values():
        root = group[0][0]
        units = dict.fromkeys(unit_id for base, path in group for unit_id in (base, *(i for _, i in path)))
        unit_orders = [order for unit_id in units for order in orders["unit", unit_id]]
        steps = []
        activity = [_activity(order) for order in unit_orders]
        research = {}
        seen_techs = set()
        for position, unit_id in sorted({step for _, path in group for step in path}):
            tech_id = catalog.upgrade_tech(unit_id)
            if tech_id is None or tech_id in seen_techs:
                continue
            seen_techs.add(tech_id)
            tech_orders = orders["tech", tech_id]
            tech = resolve(catalog, "tech", tech_id).name or f"tech_{tech_id}"
            activity.extend(map(_activity, tech_orders))
            research.update((_activity(order), (tech_id, tech)) for order in tech_orders)
            steps.append(dict(
                position=position, unit_id=unit_id, unit=resolve(catalog, "unit", unit_id).name,
                tech_id=tech_id, tech=tech, age=catalog.age(civ, "unit", unit_id),
                ordered_s=[order["t_ms"] / 1000 for order in tech_orders],
                evidence="observed" if tech_orders else "unknown",
            ))
        if activity:
            lines.append((min(activity), dict(
                root_unit_id=root, name=resolve(catalog, "unit", root).name, evidence="reconstructed",
                units_ordered=sum(order["amount"] for order in unit_orders),
                ordered_units=list(dict.fromkeys(
                    resolve(catalog, "unit", unit_id).name or f"unit_{unit_id}"
                    for unit_id in units if orders["unit", unit_id]
                )),
                steps=steps, segments=_segments(unit_orders, research, duration_s),
                variant_breakdown="not_estimated",
            )))
    return [line for _, line in sorted(lines, key=lambda entry: (entry[0], entry[1]["root_unit_id"]))]


def summarize(orders, catalog: "Catalog", civs, duration_s=None):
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
            lines=[] if tree is None else _lines(catalog, civ, tree, grouped[player], duration_s),
        ))
    return participants
