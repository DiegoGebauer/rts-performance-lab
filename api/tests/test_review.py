"""Paridad de los informes de lectura y compatibilidad del formato guardado."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient
from rtslab.analysis.investment import summarize
from rtslab.analysis.review import review
from rtslab.analysis.strategy import classify
from rtslab.knowledge import catalog

from api.main import create_app
from api.settings import Settings
from api.version import signature, versions

from .coach_fixtures import BUILD, ORIGIN, install_catalog, install_investment_catalog, save_fixture, save_investment_fixture


class ReviewRoutesTests(TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.catalog_dir = root / "catalog"
        install_investment_catalog(self.catalog_dir)
        app = create_app(Settings(data_dir=root / "web", catalog_dir=self.catalog_dir, start_worker=False))
        self.client = self.enterContext(TestClient(app))
        self.repo = app.state.repo

    def match(self, case, *, me=None):
        path = save_investment_fixture(self.repo, case)
        if me is not None:
            self.client.put(path + "/identity", json={"player": me}, headers=ORIGIN).raise_for_status()
        return path

    def test_http_reports_match_both_engines(self):
        path = self.match("strategySignals", me=2)
        analysis, _, _, saved_orders = self.repo.get_report_data(path.rsplit("/", 1)[1], signature())
        orders = [order.model_dump() for order in saved_orders]
        knowledge, state = catalog.load(BUILD, self.catalog_dir)
        players = [dict(player=n, civ="Demo Civ", team=None) for n in (1, 2)]
        arrivals = {1: {"Feudal Age": 600000, "Castle Age": 1400000}, 2: {"Feudal Age": 645000}}
        investment = summarize(orders, knowledge, state, civs={1: "Demo Civ", 2: "Demo Civ"},
                               age_arrivals=arrivals)
        # El rival pulsa Castle sin mensaje de llegada: cota inferior = clic + 160 s / 1,02.
        lo = 740000 + int(160000 / 1.02)
        strategy = classify(orders, knowledge, state, players=players, age_arrivals=arrivals,
                            map_name="Arabia", usable=True, investment=investment, duration_s=2400,
                            estimated_arrivals={2: {"Castle Age": lo}})
        expected = review(dict(
            players=players, me=2, duel_confirmed=True, map_name="Arabia", duration_s=2400,
            ages={1: {"Feudal Age": dict(click_s=470, arrival_s=600),
                      "Castle Age": dict(click_s=1240, arrival_s=1400)},
                  2: {"Feudal Age": dict(click_s=515, arrival_s=645),
                      "Castle Age": dict(click_s=740, arrival_s=None,
                                         arrival_est_s=dict(lo=lo / 1000, hi=990.0))}},
            orders=orders, idle_tc={}, investment=investment, strategy=strategy,
            catalog=knowledge, catalog_state=state,
        ))
        self.assertEqual(analysis.idle_tc, [])
        report = self.client.get(path).raise_for_status().json()
        self.assertEqual(report["review"], expected)
        self.assertEqual(report["strategy"], dict(strategy, experimental=True))
        left, right = report["strategy"]["participants"]
        self.assertEqual(left["opening"]["status"], "mixed")
        self.assertEqual(right["opening"]["status"], "ambiguous")
        self.assertEqual(right["transition"]["status"], "insufficient_signals")
        self.assertEqual(left["plan"]["window"]["to_s"], 2400)
        self.assertIs(left["signals"]["transition_window_truncated"], False)
        self.assertEqual({item["supports"] for item in right["opening"]["evidence"]}, {"for", "against"})

    def test_fixture_contexts(self):
        comparable = self.client.get(self.match("strategyComparable", me=2)).raise_for_status().json()
        self.assertEqual(comparable["identity"]["me"], 2)
        self.assertIn("finding.age_click_gap", {item["id"] for item in comparable["review"]["findings"]})
        different = self.client.get(self.match("strategyFastCastle", me=2)).raise_for_status().json()
        self.assertEqual([p["opening"]["labels"][0]["id"] for p in different["strategy"]["participants"]],
                         ["opening.fast_castle", "opening.scouts"])
        self.assertNotIn("finding.age_click_gap", {item["id"] for item in different["review"]["findings"]})

        team = self.client.get(self.match("investTeam")).raise_for_status().json()
        self.assertIsNone(team["identity"]["me"])
        for section in ("strengths", "improvements", "strategic", "practice"):
            self.assertEqual(team["review"][section], [])
        self.assertFalse(any(item["type"] == "difference" for item in team["review"]["findings"]))
        self.assertEqual(len(team["strategy"]["participants"]), 8)
        self.assertIsNotNone(team["strategy"]["catalog_id"])
        self.assertNotEqual(team["strategy"]["participants"][0]["opening"]["status"], "unsupported")

        with patch("api.main.load_catalog", return_value=(None, "not_imported")):
            absent = self.client.get(self.match("investNoCatalog", me=2)).raise_for_status().json()
        self.assertEqual(absent["review"]["state"], "limited")
        self.assertIn("catalog_unavailable", absent["review"]["limits"])
        self.assertNotIn("finding.line_upgrade_not_ordered", {item["id"] for item in absent["review"]["findings"]})
        partial = self.client.get(self.match("investPartial", me=2)).raise_for_status().json()
        self.assertIn("investment_partial_coverage", partial["strategy"]["limits"])

    def test_castle_window_serializes_tree_options(self):
        with TemporaryDirectory() as directory:
            install_investment_catalog(Path(directory), age_window=True)
            knowledge, state = catalog.load(BUILD, Path(directory))
        path = self.match("strategyFastCastle", me=1)
        with patch("api.main.load_catalog", return_value=(knowledge, state)):
            report = self.client.get(path).raise_for_status().json()["review"]
            self.assertEqual(report, self.client.get(path).raise_for_status().json()["review"])
        window, = [item for item in report["findings"]
                   if item["id"] == "finding.age_window" and item["params"]["age"] == "Castle Age"]
        self.assertEqual(window["verdict"], "improvement")
        self.assertEqual(window["params"]["tree_options"], [
            dict(unit_id=38, unit_name="Knight", age="Castle Age", required_tech_name=None, civ_effects=[]),
        ])
        self.assertNotIn("combat_advantage_not_quantified", report["limits"])

    def test_contract_eight_reads_existing_signature_without_rewriting(self):
        path = self.match("strategyComparable")
        match_id = path.rsplit("/", 1)[1]
        info = versions()
        old_signature = f"{info.result_schema}/{info.parser}/c1/idle-tc-{info.idle_tc_version}/inv-1/3"
        self.assertEqual(signature(), old_signature)
        with self.repo.connect() as db:
            stored = db.execute("SELECT result_json FROM matches WHERE match_id = ? AND signature = ?",
                                (match_id, old_signature)).fetchone()[0]
        self.assertIn('"contract_version":"3"', stored)
        self.assertNotIn('"review"', stored)
        self.assertNotIn('"strategy"', stored)
        self.assertNotIn('"progression"', stored)
        response = self.client.get(path).raise_for_status().json()
        self.assertEqual(response["contract_version"], "9")
        report = response["review"]
        self.assertEqual((report["review_algorithm_version"], report["review_rules_version"]), (11, 10))
        self.assertNotIn("headline", report)
        self.assertTrue({"strengths", "improvements", "strategic", "practice", "checks", "matchups"} <= report.keys())
        self.assertTrue(all({"verdict", "theme"} <= item.keys() for item in report["findings"]))
        self.assertIn("strategy", response)
        self.assertEqual(response["progression"]["status"], "ready")
        self.assertEqual(self.client.get("/api/version").json()["contract"], "9")
        with self.repo.connect() as db:
            self.assertEqual(db.execute("SELECT result_json FROM matches WHERE match_id = ?",
                                        (match_id,)).fetchone()[0], stored)
            self.assertEqual(db.execute("SELECT count(*) FROM jobs").fetchone()[0], 0)

        for old in ("1", "2"):
            legacy_id = old * 32
            with self.repo.connect() as db:
                db.execute("INSERT INTO matches (match_id, sha, signature, result_json) VALUES (?, ?, ?, ?)",
                           (legacy_id, old * 64, old_signature, '{"contract_version":"' + old + '"}'))
            response = self.client.get(f"/api/matches/{legacy_id}")
            self.assertEqual((response.status_code, response.json()["error"]["code"]), (409, "outdated_analysis"))

    def test_timing_and_coverage_are_serialized_for_the_selected_player(self):
        with TemporaryDirectory() as directory:
            install_catalog(Path(directory), timed_counter=True)
            knowledge, state = catalog.load(BUILD, Path(directory))
        path = save_fixture(self.repo, "timedCounter")
        self.client.put(path + "/identity", json={"player": 1}, headers=ORIGIN).raise_for_status()
        with patch("api.main.load_catalog", return_value=(knowledge, state)):
            report = self.client.get(path).raise_for_status().json()["review"]
        matchup, = report["matchups"]
        self.assertEqual(matchup, dict(opposing_line="archer", status="late", threat_s=750,
                                       ready_s=750, response_s=1010, age_basis="observed", prior_units=0))
        finding, = [row for row in report["findings"] if row["id"] == "finding.counter_late"]
        self.assertEqual(finding["params"]["instead"]["units"], [{"name": "Villager", "amount": 4}])
        self.assertIn(dict(id=finding["id"], verdict="improvement", status="flagged"), report["checks"])
        self.assertIn(dict(id="finding.counter_upgrade_late", verdict="context", status="no_opportunity"),
                      report["checks"])
