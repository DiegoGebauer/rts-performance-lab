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

    def test_coherence_from_real_strategy_and_facts(self):
        from api.review import compose_review

        path = self.match("strategyComparable", me=1)
        analysis, identity, build, saved = self.repo.get_report_data(path.rsplit("/", 1)[1], signature())
        orders = [row.model_dump() for row in saved]
        scout = next(row for row in orders if row["player"] == 1 and row["kind"] == "unit")
        orders.extend(dict(scout, t_ms=t, seq=len(saved) + i, amount=4)
                      for i, t in enumerate((1300000, 1600000), 1))
        knowledge, state = catalog.load(BUILD, self.catalog_dir)
        report = compose_review(analysis, identity, orders, build, knowledge, state).report
        opening, = [item for item in report["findings"] if item["id"] == "finding.coherence_opening"]
        self.assertEqual(opening["params"]["follow"]["outcome"], "continued")
        self.assertEqual(opening["params"]["hypothesis"]["known_at_s"], 1200)

        arrival = next(x.arrival_s for x in analysis.age_ups if x.player == 1 and x.age == "Castle Age")
        arrival.evidence = "estimated"
        report = compose_review(analysis, identity, orders, build, knowledge, state).report
        self.assertIn("hypothesis_window_unstable", report["limits"])
        self.assertFalse(report["coherence"])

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
        self.assertEqual(response["contract_version"], "10")
        report = response["review"]
        self.assertEqual((report["review_algorithm_version"], report["review_rules_version"]), (12, 11))
        self.assertNotIn("headline", report)
        self.assertTrue({"strengths", "improvements", "strategic", "practice", "checks", "matchups"} <= report.keys())
        self.assertTrue(all({"verdict", "theme"} <= item.keys() for item in report["findings"]))
        self.assertIn("strategy", response)
        self.assertEqual(response["progression"]["status"], "ready")
        self.assertEqual(self.client.get("/api/version").json()["contract"], "10")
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


class CoherenceContractTests(TestCase):
    def test_coherence_window_invariant(self):
        from api.schemas import Review
        from scripts.coach_eval import _checks_incoherent
        from tests.test_strategy_coherence import ARCHERS, LAST, scenario, unit

        facts = scenario([*ARCHERS, unit("Knight", 1300, 6), unit("Villager", 1700), LAST])
        report = Review.model_validate(review(facts)).model_dump()
        self.assertFalse(_checks_incoherent(report, facts))
        for check in report["checks"]:
            if check["id"] == "finding.coherence_transition":
                self.assertEqual(check["status"], "flagged")
                check["status"] = "clear"
        self.assertTrue(_checks_incoherent(report, facts))

    def test_legacy_review_and_selection_parity(self):
        import json

        from api.schemas import Review
        from .coach_fixtures import write_web_fixtures

        old = Path(__file__).resolve().parents[2] / "web/e2e/coach-fixtures.json"
        baseline = json.loads(old.read_text(encoding="utf8"))
        with TemporaryDirectory() as folder:
            path = Path(folder) / "current.json"
            write_web_fixtures(path)
            current = json.loads(path.read_text(encoding="utf8"))
        for case, entry in current.items():
            if case == "messageIds":
                continue
            with self.subTest(case=case):
                previous = baseline[case]["review"].copy()
                previous.pop("coherence", None)
                self.assertEqual(Review.model_validate(previous).coherence, [])
                report = entry["review"]
                for key in ("improvements", "strengths", "practice", "strategic"):
                    self.assertEqual(report[key], previous[key])
                for key in ("findings", "checks"):
                    self.assertEqual([row for row in report[key] if not row["id"].startswith("finding.coherence_")],
                                     previous[key])
