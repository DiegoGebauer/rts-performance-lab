"""Proyección al leer de las órdenes tecnológicas por línea."""

from rtslab.analysis.progression import PROGRESSION_ALGORITHM_VERSION, summarize

from .schemas import Progression


def build_progression(analysis, orders, catalog, investment) -> Progression:
    # La inversión ya verificó la cabecera, el cierre, las órdenes y la build.
    status, reason = investment["status"], investment["reason"]
    if status == "ok" and catalog.schema < 3:
        status, reason = "no_catalog", "invalid"
    if status != "ok":
        return Progression(status=status, reason=reason, algorithm_version=PROGRESSION_ALGORITHM_VERSION,
                           catalog_id=None, participants=[])

    civs = {player.number: value if isinstance(value := player.civ.value, str) else None
            for player in analysis.players}
    return Progression(status="ready", reason=None, algorithm_version=PROGRESSION_ALGORITHM_VERSION,
                       catalog_id=catalog.id,
                       participants=summarize(orders, catalog, civs, analysis.header.duration_s.value))
