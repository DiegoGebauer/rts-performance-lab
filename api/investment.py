"""Proyección de órdenes y del resumen de inversión nominal para la API."""

from decimal import ROUND_HALF_UP, Decimal
from typing import TYPE_CHECKING, Any

from rtslab.analysis.investment import summarize

if TYPE_CHECKING:
    from rtslab.knowledge.catalog import Catalog

    from .schemas import StoredAnalysis

Row = dict[str, Any]
LABEL = "Nominal Investment — Estimated"


def order_rows(production: list[Row], research: list[Row], construction: list[Row],
               players: set[int]) -> list[Row]:
    rows = []
    for kind, id_field, fields, source in (
        ("unit", "unit_id", ("amount", "building_ids"), production),
        ("tech", "tech_id", (), research),
        ("building", "building_id", ("x", "y"), construction),
    ):
        for order in source:
            if order["player"] in players:
                rows.append(dict(kind=kind, id=order[id_field], **{
                    field: order[field] for field in ("player", "t_ms", "seq", *fields)
                }))
    return rows


def age_arrivals(analysis: "StoredAnalysis") -> dict[int, dict[str, int]]:
    arrivals: dict[int, dict[str, int]] = {}
    for entry in analysis.age_ups:
        seconds = entry.arrival_s.value
        if isinstance(seconds, (int, float)):
            # La representación decimal recupera los ms originales sin truncar un error binario.
            milliseconds = (Decimal(str(seconds)) * 1000).to_integral_value(rounding=ROUND_HALF_UP)
            arrivals.setdefault(entry.player, {})[entry.age] = int(milliseconds)
    return arrivals


def summarize_investment(analysis: "StoredAnalysis", orders: list[Row],
                         catalog: "Catalog | None", catalog_state: str) -> Row:
    if analysis.completeness.state != "complete":
        reason = "incomplete"
    elif not analysis.header.header_validated:
        reason = "header_unvalidated"
    elif not orders:
        reason = "no_orders"
    else:
        reason = None
    if reason is not None:
        return dict(status="unavailable", reason=reason, measure="nominal_base_ordered", evidence="estimated",
                    provenance=None, players={})

    civs = {player.number: value if isinstance(value := player.civ.value, str) else None
            for player in analysis.players}
    return summarize(orders, catalog, catalog_state, civs=civs, age_arrivals=age_arrivals(analysis))


def project_investment(report: Row) -> Row:
    participants = []
    for player, entry in report["players"].items():
        coverage = dict(entry["coverage"])
        coverage["unknown_ids"] = [dict(kind=kind, id=ident) for kind, ident in coverage["unknown_ids"]]
        views = entry["views"]
        if views is not None:
            views = {
                name: dict(view, timeline=_timeline_seconds(view["timeline"]),
                           timeline_by_category={category: _timeline_seconds(points)
                                                 for category, points in view["timeline_by_category"].items()})
                for name, view in views.items()
            }
        participants.append(dict(entry, player=player, coverage=coverage, views=views))
    result = {key: value for key, value in report.items() if key != "players"}
    if result["status"] == "ok":
        result["status"] = "ready"
    return dict(result, label=LABEL, participants=participants)


def _timeline_seconds(points: list[Row]) -> list[Row]:
    return [dict({key: value for key, value in point.items() if key != "t_ms"}, t_s=point["t_ms"] / 1000)
            for point in points]
