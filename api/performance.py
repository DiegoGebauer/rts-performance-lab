"""Proyección longitudinal del historial y de la composición de Match Review."""

from rtslab.analysis.player_performance import (Filters, Game, OpeningBasis, PerformanceReport, ReviewSignals,
                                                Verdict, aggregate)
from rtslab.knowledge.catalog import Catalog, load as load_catalog

from .catalogs import name_build
from .engine_views import coach_removals
from .errors import ApiError
from .history import HistoryGame
from .investment import age_arrivals
from .repo import Repository
from .review import compose_review
from .schemas import Metric
from .settings import Settings


def _text(metric: Metric) -> str | None:
    return str(metric.value) if metric.evidence != "unknown" and isinstance(metric.value, (str, int)) else None


class PerformanceService:
    def __init__(self, config: Settings):
        self.config = config
        self.cache: dict[tuple, ReviewSignals] = {}

    def report(self, repo: Repository, signature: str, filters: Filters = Filters(), *,
               excluded: frozenset[str] = frozenset()) -> PerformanceReport:
        history, profile = repo.get_performance_history(signature, excluded)
        sources = {entry.game.files[0].match_id: entry.game for entry in history}
        games = []
        for entry in history:
            game = entry.game
            rating = game.rating.value if game.rating.evidence != "unknown" else None
            games.append(Game(
                key=game.files[0].match_id, person=entry.person, name=entry.name, played_at=game.played_at,
                mode=_text(game.mode), map=_text(game.map), build=_text(game.build), civ=_text(game.my_civ),
                opponent_civ=_text(game.opponent_civs[0]) if game.opponent_civs else None,
                rating=rating if isinstance(rating, (int, float)) and not isinstance(rating, bool) else None,
                result=game.result,
            ))
        catalogs: dict[int, tuple[Catalog | None, str]] = {}
        return aggregate(games, filters, profile=profile, review_game=lambda game: self._review(
            repo, signature, sources[game.key], catalogs))

    def _review(self, repo: Repository, signature: str, game: HistoryGame,
                catalogs: dict[int, tuple[Catalog | None, str]]) -> ReviewSignals:
        me = game.me
        if me is None:
            return ReviewSignals()
        files = sorted(game.files, key=lambda file: (file.analysis != "current", file.player != me))
        outdated = False
        for file in files:
            try:
                data = repo.get_report_data(file.match_id, signature)
            except ApiError as error:
                # Una partida ilegible no invalida el resto del historial.
                outdated = outdated or error.detail.code == "outdated_analysis"
                continue
            if data is None:
                continue
            analysis, identity, build_rows, orders = data
            build = name_build(analysis)
            catalog, state = None, "no_build"
            if build is not None:
                if build not in catalogs:
                    catalogs[build] = load_catalog(build, self.config.catalog_dir)
                catalog, state = catalogs[build]
            # Misma corrección por cancelaciones que Match Review; puede llegar después que el análisis.
            removals = coach_removals(repo, file.match_id, analysis, self.config)
            key = (file.match_id, signature, me, catalog.id if catalog is not None else None,
                   None if removals is None else tuple((item.seq, item.removed) for item in removals))
            if key not in self.cache:
                # La perspectiva de Historial también incluye la del grabador sin un perfil configurado.
                perspective = identity.model_copy(update={"me": me, "state": "manual"})
                composed = compose_review(analysis, perspective, [row.model_dump() for row in orders],
                                          build_rows, catalog, state, removals=removals)
                opening = next((item["opening"] for item in composed.strategy["participants"]
                                if item["player"] == me), None)
                labels = ()
                basis: OpeningBasis = "unknown"
                if opening and opening["status"] in ("classified", "mixed"):
                    labels = tuple(label["id"] for label in opening["labels"])
                    if labels:
                        basis = ("observed_arrival" if "Feudal Age" in age_arrivals(analysis).get(me, {})
                                 else "estimated_arrival")
                report = composed.report
                flags: set[tuple[str, Verdict]] = set()
                for item in report["findings"]:
                    verdict = item["verdict"]
                    if verdict in ("improvement", "strength") and me in item["players"]:
                        flags.add((item["id"], verdict))
                self.cache[key] = ReviewSignals(labels, basis, frozenset(flags), report["state"] == "ready")
            return self.cache[key]
        return ReviewSignals(outdated=outdated)
