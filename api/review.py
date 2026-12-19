"""Adapta el análisis guardado a las entradas de los motores de lectura."""

from collections import defaultdict
from typing import Callable, NamedTuple

from rtslab.analysis.age_estimate import AgeEstimate, NOMINAL_S, estimate_arrivals, usable
from rtslab.analysis.review import review
from rtslab.analysis.strategy import classify
from rtslab.knowledge.catalog import Catalog

from .engine_schemas import OrderRemoval
from .investment import age_arrivals, summarize_investment
from .schemas import BuildEvent, Identity, Metric, StoredAnalysis
from .views import AGES, Row


UNIT_ORDER_FINDINGS = {
    "finding.age_click_gap", "finding.age_followthrough", "finding.age_window", "finding.early_military_gap",
    "finding.line_upgrade_not_ordered", "finding.line_upgrade_on_time", "finding.line_upgrade_late",
    "finding.counter_upgrade_late", "finding.upgrade_denied",
}


class ComposedReview(NamedTuple):
    report: Row
    facts: Row
    strategy: Row
    investment: Row


def compose_review(analysis: StoredAnalysis, identity: Identity, orders: list[Row],
                   build_rows: list[BuildEvent], catalog: Catalog | None, catalog_state: str,
                   *, removals: list[OrderRemoval] | None = None,
                   transform: Callable[[StoredAnalysis], StoredAnalysis] | None = None) -> ComposedReview:
    """Compone la lectura Coach reutilizada por la API y las evaluaciones locales."""

    if transform is not None:
        analysis = transform(analysis)
    investment = summarize_investment(analysis, orders, catalog, catalog_state)
    clicks, observed, civs, duration_ms = age_inputs(analysis, build_rows)
    estimates = estimate_arrivals(clicks, observed, civs, duration_ms)
    strategy = build_strategy(analysis, orders, investment, catalog, catalog_state, estimates=estimates)
    adjusted = net_unit_orders(orders, removals) if removals is not None else None
    facts = build_facts(analysis, identity, adjusted if adjusted is not None else orders,
                        investment, strategy, catalog, catalog_state, build_rows=build_rows, estimates=estimates)
    if adjusted is not None:
        # SI-2 contrasta las órdenes emitidas que recibió S1, sin cancelaciones posteriores.
        facts["strategy_orders"] = orders
    report = review(facts)
    if adjusted is not None:
        mark_net_unit_orders(report, entries_removed=bool(removals))
    return ComposedReview(report, facts, strategy, investment)


def net_unit_orders(orders: list[Row], removals: list[OrderRemoval]) -> list[Row] | None:
    units = {row["seq"]: row for row in orders if row["kind"] == "unit"}
    by_seq = {}
    for removal in removals:
        row = units.get(removal.seq)
        if (row is None or removal.seq in by_seq
                or (row["player"], row["id"], row["t_ms"], row["amount"])
                != (removal.player, removal.unit_id, removal.t_ms, removal.amount)
                or not 0 < removal.removed <= removal.amount):
            return None
        by_seq[removal.seq] = removal.removed
    adjusted = []
    for row in orders:
        removed = by_seq.get(row["seq"]) if row["kind"] == "unit" else None
        if removed is None:
            adjusted.append(row)
        elif removed < row["amount"]:
            adjusted.append(dict(row, amount=row["amount"] - removed))
    return adjusted


def mark_net_unit_orders(report: Row, *, entries_removed: bool) -> None:
    report["limits"] = sorted([*report["limits"], "orders_net_of_reconstructed_cancellations"])
    if entries_removed:
        for finding in report["findings"]:
            source = finding["params"].get("finding_id", finding["id"])
            if source in UNIT_ORDER_FINDINGS and finding["evidence"] == "observed":
                finding["evidence"] = "reconstructed"


def _number(metric: Metric, evidence: str | None = None) -> int | float | None:
    value = metric.value
    if metric.evidence == "unknown" or (evidence is not None and metric.evidence != evidence):
        return None
    return value if isinstance(value, (int, float)) else None


def _text(metric: Metric) -> str | None:
    return metric.value if metric.evidence != "unknown" and isinstance(metric.value, str) else None


def _players(analysis: StoredAnalysis) -> list[Row]:
    # El formato guardado conserva el indicador de duelo, sin números de equipo.
    return [dict(player=player.number, civ=_text(player.civ), team=None) for player in analysis.players]


def age_inputs(analysis: StoredAnalysis, build_rows: list[BuildEvent]) -> tuple[
    dict[tuple[int, str], list[int]], dict[tuple[int, str], int], dict[int, str | None], int | None,
]:
    clicks: dict[tuple[int, str], list[int]] = defaultdict(list)
    for row in build_rows:
        if row.kind == "age" and row.evidence == "observed" and row.what in NOMINAL_S:
            clicks[row.player, row.what].append(round(row.t_s * 1000))
    observed = {(player, age): time for player, ages in age_arrivals(analysis).items() for age, time in ages.items()}
    civs = {player.number: _text(player.civ) for player in analysis.players}
    duration = _number(analysis.header.duration_s)
    return dict(clicks), observed, civs, round(duration * 1000) if duration is not None else None


def build_strategy(analysis: StoredAnalysis, orders: list[Row], investment: Row,
                   catalog: Catalog | None, catalog_state: str, *,
                   build_rows: list[BuildEvent] | None = None, estimates: list[AgeEstimate] | None = None) -> Row:
    clicks, observed, civs, duration = age_inputs(analysis, build_rows or [])
    if estimates is None:
        estimates = estimate_arrivals(clicks, observed, civs, duration)
    return classify(
        orders, catalog if catalog_state == "ok" else None, catalog_state,
        players=_players(analysis), age_arrivals=age_arrivals(analysis),
        map_name=_text(analysis.header.map),
        usable=analysis.completeness.state == "complete" and analysis.header.header_validated,
        investment=investment,
        duration_s=_number(analysis.header.duration_s),
        estimated_arrivals=usable(estimates),
    )


def build_facts(analysis: StoredAnalysis, identity: Identity, orders: list[Row], investment: Row,
                strategy: Row, catalog: Catalog | None, catalog_state: str,
                *, build_rows: list[BuildEvent], estimates: list[AgeEstimate] | None = None) -> Row:
    if estimates is None:
        estimates = estimate_arrivals(*age_inputs(analysis, build_rows))
    ages: dict[int, dict[str, Row]] = defaultdict(dict)
    for entry in analysis.age_ups:
        ages[entry.player][entry.age] = dict(click_s=_number(entry.order_s, "observed"),
                                           arrival_s=_number(entry.arrival_s, "observed"))
        # S1 recibe toda llegada numérica. SI-2 debe distinguir una descartada de una ausente.
        if isinstance(entry.arrival_s.value, (int, float)) and entry.arrival_s.evidence != "observed":
            ages[entry.player][entry.age]["unverified_arrival"] = True
    # El build order también guarda clics sin una llegada registrada.
    age_clicks_s: dict[int, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    for row in build_rows:
        if row.kind == "age" and row.evidence == "observed" and row.what in NOMINAL_S:
            age_clicks_s[row.player][row.what].append(row.t_s)
            ages[row.player].setdefault(row.what, dict(click_s=row.t_s, arrival_s=None))
    for estimate in estimates:
        if estimate.status == "bounded":
            age = ages[estimate.player][estimate.age]
            age["arrival_est_s"] = dict(lo=estimate.lo_ms / 1000, hi=estimate.hi_ms / 1000)

    idle_tc: dict[int, dict[str, Row]] = defaultdict(dict)
    for entry in analysis.idle_tc:
        idle_tc[entry.player][entry.age] = dict(idle_s=_number(entry.idle_s, "estimated"),
                                               comparable=entry.comparable, issues=entry.issues,
                                               n_tcs=_number(entry.n_tcs),
                                               n_tcs_identified=_number(entry.n_tcs_identified),
                                               tc_equivalent=_number(entry.tc_equivalent))

    return dict(
        players=_players(analysis), me=identity.me if identity.state in ("manual", "profile") else None,
        duel_confirmed=analysis.header.duel_confirmed, map_name=_text(analysis.header.map),
        complete=analysis.completeness.state == "complete" and analysis.header.header_validated,
        duration_s=_number(analysis.header.duration_s), ages=dict(ages), orders=orders,
        age_clicks_s={player: dict(ages) for player, ages in age_clicks_s.items()},
        idle_tc=dict(idle_tc), investment=investment, strategy=strategy, catalog=catalog,
        catalog_state=catalog_state,
    )
