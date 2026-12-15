"""Adapta el análisis guardado a las entradas de los motores de lectura."""

from collections import defaultdict

from rtslab.analysis.strategy import classify
from rtslab.knowledge.catalog import Catalog

from .investment import age_arrivals
from .schemas import BuildEvent, Identity, Metric, StoredAnalysis
from .views import AGES, Row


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


def build_strategy(analysis: StoredAnalysis, orders: list[Row], investment: Row,
                   catalog: Catalog | None, catalog_state: str) -> Row:
    return classify(
        orders, catalog if catalog_state == "ok" else None, catalog_state,
        players=_players(analysis), age_arrivals=age_arrivals(analysis),
        map_name=_text(analysis.header.map),
        usable=analysis.completeness.state == "complete" and analysis.header.header_validated,
        investment=investment,
        duration_s=_number(analysis.header.duration_s),
    )


def build_facts(analysis: StoredAnalysis, identity: Identity, orders: list[Row], investment: Row,
                strategy: Row, catalog: Catalog | None, catalog_state: str,
                *, build_rows: list[BuildEvent]) -> Row:
    ages: dict[int, dict[str, Row]] = defaultdict(dict)
    for entry in analysis.age_ups:
        ages[entry.player][entry.age] = dict(click_s=_number(entry.order_s, "observed"),
                                           arrival_s=_number(entry.arrival_s, "observed"))
    # El build order también guarda clics sin una llegada registrada.
    for row in build_rows:
        if row.kind == "age" and row.evidence == "observed" and row.what in AGES:
            ages[row.player].setdefault(row.what, dict(click_s=row.t_s, arrival_s=None))

    idle_tc: dict[int, dict[str, Row]] = defaultdict(dict)
    for entry in analysis.idle_tc:
        idle_tc[entry.player][entry.age] = dict(idle_s=_number(entry.idle_s, "estimated"),
                                               comparable=entry.comparable, issues=entry.issues,
                                               n_tcs=_number(entry.n_tcs))

    return dict(
        players=_players(analysis), me=identity.me if identity.state in ("manual", "profile") else None,
        duel_confirmed=analysis.header.duel_confirmed, map_name=_text(analysis.header.map),
        complete=analysis.completeness.state == "complete" and analysis.header.header_validated,
        duration_s=_number(analysis.header.duration_s), ages=dict(ages), orders=orders,
        idle_tc=dict(idle_tc), investment=investment, strategy=strategy, catalog=catalog,
        catalog_state=catalog_state,
    )
