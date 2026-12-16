import json
import unittest
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from api.errors import ApiError
from api.main import create_app
from api.performance import PerformanceService, load_catalog
from api.repo import SQLiteRepository, Work
from api.review import compose_review
from api.settings import Settings
from api.tests.coach_fixtures import install_investment_catalog, save_investment_fixture
from api.tests.performance_fixtures import fixture_reports
from api.tests.test_history import analysis
from api.version import signature
from scripts import coach_eval


class PerformanceApiTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.catalog = self.root / "catalog"
        self.settings = Settings(data_dir=self.root, catalog_dir=self.catalog, engines=False, start_worker=False)

    def test_deduplication_outdated_identity_and_response_contract(self):
        app = create_app(self.settings)
        with TestClient(app) as client:
            repo = app.state.repo
            first = repo.save_match(Work("first", "a" * 64, signature(), 1), analysis())
            repo.save_match(Work("duplicate", "b" * 64, signature(), 1), analysis(owner=2))
            old = repo.save_match(Work("old", "c" * 64, "older-signature", 1), analysis(identifier=None))
            repo.save_match(Work("unidentified", "d" * 64, signature(), 1), analysis(owner=None, identifier=None))
            repo.remember_profile(first, signature(), 1)
            # Una entrada sin el hash de su participante elegido se queda fuera del agregado.
            with repo.connect() as db:
                db.execute("DELETE FROM participants WHERE match_id = ?", ("d" * 32,))
            response = client.get("/api/performance")
            response.raise_for_status()
            report = response.json()
            self.assertEqual(report["filters"], {"player": "p1", "mode": "ranked_1v1", "build": "188329", "map": "all"})
            overall = report["overall"]
            self.assertEqual((overall["games"], overall["wins"], overall["losses"], overall["unknown"]), (2, 2, 0, 0))
            self.assertEqual((overall["win_rate"], overall["high"]), (1.0, 1.0))
            self.assertEqual((report["coverage"]["library_games"], report["coverage"]["unidentified"],
                              report["coverage"]["outdated_analysis"]), (3, 1, 1))
            self.assertEqual(report["coverage"]["opening_unknown"], 2)
            self.assertIn("outdated_analyses", report["warnings"])
            self.assertEqual(client.get(f"/api/matches/{old}").status_code, 409)
            history, profile = repo.get_performance_history(signature())
            for private in [profile, first, old] + [entry.person for entry in history]:
                if private:
                    self.assertNotIn(private, response.text)
            self.assertEqual(set(report), {
                "filters", "options", "overall", "civs", "openings", "maps", "opponents", "civ_openings",
                "builds", "modes", "timeline", "ratings", "observations", "groups_examined", "habits", "rules", "coverage",
                "warnings", "thresholds", "versions",
            })
            self.assertEqual(client.get("/api/performance?map=never").json()["overall"]["games"], 0)

    def test_review_composition_catalog_per_request_and_cached_signals(self):
        install_investment_catalog(self.catalog)
        repo = SQLiteRepository(self.root / "web.sqlite3", catalog_dir=self.catalog)
        for case in ("strategySignals", "strategyFastCastle"):
            match_id = save_investment_fixture(repo, case).rsplit("/", 1)[1]
            repo.set_identity(match_id, signature(), 1)
            with repo.connect() as db:
                db.execute("UPDATE participants SET id_hash = ? WHERE match_id = ? AND number = 1",
                           ("e" * 64, match_id))
        service = PerformanceService(self.settings)
        with patch("api.performance.compose_review", wraps=compose_review) as compose, \
             patch("api.performance.load_catalog", wraps=load_catalog) as load:
            initial = service.report(repo, signature())
            self.assertEqual(load.call_count, 1)
            self.assertEqual(compose.call_count, 2)
            self.assertEqual(initial.coverage.reviewed, 2)
            self.assertEqual(initial.coverage.opening_observed, 2)
            self.assertEqual({row.key for row in initial.openings},
                             {"opening.scouts", "opening.archers", "opening.fast_castle"})
            self.assertTrue(all(call.args[1].me == 1 for call in compose.call_args_list))
            self.assertEqual(initial, service.report(repo, signature()))
            self.assertEqual(load.call_count, 2)
            self.assertEqual(compose.call_count, 2)
        with patch.object(repo, "get_report_data", side_effect=ApiError("outdated_analysis")):
            report = service.report(repo, signature())
        self.assertEqual(report.overall.unknown, 2)
        self.assertEqual(report.coverage.outdated_analysis, 2)
        # Como Match Review: las cancelaciones llegan a la composición e invalidan lo ya calculado.
        with patch("api.performance.compose_review", wraps=compose_review) as compose, \
             patch("api.performance.coach_removals", return_value=[]):
            service.report(repo, signature())
        self.assertEqual([call.kwargs["removals"] for call in compose.call_args_list], [[], []])
        with patch.object(repo, "get_report_data", side_effect=ApiError("analysis_failed")):
            broken = service.report(repo, signature())
        self.assertEqual((broken.overall.games, broken.coverage.reviewed, broken.coverage.outdated_analysis),
                         (2, 0, 0))

    def test_cli_excludes_game_if_any_recording_matches(self):
        repo = SQLiteRepository(self.root / "web.sqlite3")
        repo.save_match(Work("first", "a" * 64, signature(), 1), analysis())
        duplicate = repo.save_match(Work("duplicate", "b" * 64, signature(), 1), analysis(owner=2))
        repo.save_match(Work("other", "c" * 64, signature(), 1), analysis(identifier=None))
        excluded = self.root / "exclude.txt"
        excluded.write_text(duplicate + "\n", encoding="utf8")
        out = self.root / "out.json"
        self.assertEqual(coach_eval.main(["performance", "--store", str(self.root), "--catalog-dir",
                                         str(self.catalog), "--out", str(out), "--exclude-file", str(excluded)]), 0)
        report = json.loads(out.read_text(encoding="utf8"))
        self.assertEqual(report["coverage"]["library_games"], 1)
        self.assertEqual(report["overall"]["games"], 1)
        self.assertEqual(report, asdict(PerformanceService(self.settings).report(
            repo, signature(), excluded=frozenset({duplicate}))))

    def test_web_fixture_is_current_and_has_all_observation_kinds(self):
        path = Path(__file__).resolve().parents[2] / "web" / "e2e" / "performance-fixture.json"
        fixture = json.loads(path.read_text(encoding="utf8"))
        self.assertEqual(fixture, fixture_reports())
        report = fixture["reports"][""]
        self.assertEqual({row["kind"] for row in report["observations"]}, {"strength", "difficulty", "underused"})
        self.assertEqual(len(report["builds"]) - 1, 2)
