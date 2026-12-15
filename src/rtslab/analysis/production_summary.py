"""Resumen por unidad de las entradas y trabajos de Game State."""

from collections import defaultdict
from typing import Any

Row = dict[str, Any]


def _count(value: int | None, evidence: str) -> Row:
    return dict(value=value, evidence=evidence if value is not None else "unknown")


def summarize(state: Row) -> Row:
    """Conserva la unidad ordenada y cuenta cada trabajo una sola vez."""
    coverage = state["command_coverage"]
    available = coverage["status"] == "ok"
    special_gaps = bool(coverage["layout_mismatch"].get("SPECIAL"))
    participants = state["players"]
    commands: dict[int, set[int]] = defaultdict(set)
    unmatched: dict[int, set[int]] = defaultdict(set)
    ambiguous: set[int] = set()
    multiple_cancels_unverified: set[int] = set()
    ambiguous_entries = set()
    cancellations = []
    orders = {order["seq"]: order for order in state["orders"]}
    for row in state["cancellations"]:
        player, seq, status = (row[k] for k in ("player", "seq", "status"))
        item = row["item"]["value"]
        multiple_unverified = row.get("multiple_unverified", False)
        if multiple_unverified:
            multiple_cancels_unverified.add(player)
        order_seq = item["order_seq"] if item is not None else None
        commands[player].add(seq)
        if status == "no_pending_item":
            unmatched[player].add(seq)
        elif status == "ambiguous_slot" and item is not None:
            ambiguous.update((player, item["player"]))
            ambiguous_entries.add((seq, order_seq, row["building_instance_id"]))
        order = orders.get(order_seq)
        cancellations.append(dict(
            seq=seq, t_ms=row["t_ms"], player=player, status=status, order_seq=order_seq,
            unit_id=order["ordered_id"] if order is not None and order["kind"] == "unit" else None,
            evidence="observed", match_evidence=row["item"]["evidence"],
            multiple_unverified=multiple_unverified, slot_semantics=row["slot_semantics"],
        ))

    units: dict[int, dict[int, Row]] = {player: {} for player in participants}
    removals = []
    for order in orders.values():
        owner = order["attributed_player"]
        player, unit_id = owner["value"], order["ordered_id"]
        if order["kind"] != "unit" or player not in units or unit_id is None:
            continue
        amount = order["amount"]
        unit = units[player].setdefault(unit_id, dict(
            group=order["group"], ordered=0, ordered_evidence="observed", cancelled=0,
            cancelled_ambiguous=0, removed_with_building=0, unqueued=0, estimated_produced=0,
            amount_known=True, estimate_known=available and not special_gaps,
        ))
        jobs = order["jobs"]
        if type(amount) is int and amount >= 0:
            unit["ordered"] += amount
            unit["unqueued"] += amount - len(jobs)
        else:
            unit["amount_known"] = unit["estimate_known"] = False
        if owner["evidence"] == "reconstructed":
            unit["ordered_evidence"] = "reconstructed"
        cancelled = removed = 0
        for job in jobs:
            status = job["status"]
            if status == "cancelled":
                cancelled += 1
                key = (job["terminal_seq"], order["seq"], job["building_instance_id"])
                unit["cancelled_ambiguous"] += key in ambiguous_entries
            elif status == "producer_deleted":
                removed += 1
            elif status == "completed":
                if job["end_ms"] <= state["duration_ms"]:
                    unit["estimated_produced"] += job["units"]
            else:
                unit["estimate_known"] = False
        unit["cancelled"] += cancelled
        unit["removed_with_building"] += removed
        if cancelled + removed and available:
            removals.append(dict(seq=order["seq"], player=player, unit_id=unit_id,
                                 t_ms=order["t_ms"], amount=amount, removed=cancelled + removed))

    summaries = []
    estimates = []
    for player, by_id in units.items():
        rows = []
        for ident, unit in sorted(by_id.items()):
            amount_known = unit["amount_known"]
            net = unit["ordered"] - unit["cancelled"] - unit["removed_with_building"]
            rows.append(dict(
                unit_id=ident, group=unit["group"],
                ordered=_count(unit["ordered"] if amount_known else None, unit["ordered_evidence"]),
                cancelled=_count(unit["cancelled"] if available else None, "reconstructed"),
                cancelled_ambiguous=_count(unit["cancelled_ambiguous"] if available else None, "reconstructed"),
                removed_with_building=_count(unit["removed_with_building"] if available else None, "reconstructed"),
                net_ordered=_count(net if amount_known and available else None, "reconstructed"),
                unqueued=_count(unit["unqueued"] if amount_known else None, "reconstructed"),
            ))
            estimates.append(dict(player=player, unit_id=ident, estimated_produced=_count(
                unit["estimated_produced"] if unit["estimate_known"] and not unit["unqueued"] else None,
                "estimated",
            )))
        summaries.append(dict(
            player=player, units=rows,
            cancel_commands=_count(len(commands[player]) if available else None, "observed"),
            unmatched_cancellations=_count(len(unmatched[player]) if available else None, "reconstructed"),
            net_is_upper_bound=(bool(special_gaps or unmatched[player] or player in ambiguous
                                     or player in multiple_cancels_unverified) if available else None),
        ))
    return dict(unit_orders=dict(participants=summaries, cancellations=cancellations if available else None),
                unit_estimates=estimates, order_removals=removals if available else None)
