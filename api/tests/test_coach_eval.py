import hashlib
import json
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from rtslab.analysis.age_estimate import IDLE_BOUND_EXCEEDED_ISSUE, IDLE_ESTIMATED_BOUNDARY_ISSUE
from rtslab.analysis.review_rules import CHECK_VERDICTS
from rtslab.knowledge.catalog import Catalog
from rtslab.metrics.metrics import compute

from api.adapter import adapt
from api.repo import SQLiteRepository
from api.tests.coach_fixtures import (BUILD, DEMO_RED, PROFILE, install_catalog, save_fixture,
                                      save_investment_fixture)
from api.tests.fixtures import DEMO_BLUE
from api.version import signature
from scripts import coach_eval


class CoachEvalTests(unittest.TestCase):
    def _store(self, root: Path):
        catalog_dir = root / "catalog"
        install_catalog(catalog_dir)
        store = root / "store"
        store.mkdir()
        repo = SQLiteRepository(store / "web.sqlite3", catalog_dir=catalog_dir)
        repo.set_profile(str(PROFILE))
        ids = [save_fixture(repo, case).rsplit("/", 1)[-1]
               for case in ("victory", "fastCastle", "missingCounter")]
        return store, catalog_dir, ids

    @staticmethod
    def _digest(path: Path) -> str:
        return hashlib.sha256(path.read_bytes()).hexdigest()

    def test_run_is_deterministic_read_only_and_private_on_stdout(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            store, catalog, ids = self._store(root)
            db = store / "web.sqlite3"
            before = self._digest(db)
            first, second = root / "one.json", root / "two.json"
            output = StringIO()
            with redirect_stdout(output):
                left = coach_eval.run_eval(store, catalog, "baseline", first)
                right = coach_eval.run_eval(store, catalog, "baseline", second)
            self.assertEqual(self._digest(db), before)
            self.assertEqual({k: v for k, v in left["meta"].items() if k != "created"},
                             {k: v for k, v in right["meta"].items() if k != "created"})
            self.assertEqual([{k: v for k, v in item.items()} for item in left["matches"]], right["matches"])
            self.assertTrue(all(key in left["meta"] for key in (
                "procedure_version", "label", "created", "git_commit", "review_algorithm_version",
                "review_rules_version", "strategy_algorithm_version", "strategy_rules_version",
                "idle_tc_version", "signature", "catalog_id", "matches", "excluded", "hidden_arrivals")))
            self.assertEqual(len(ids), left["meta"]["matches"])
            self.assertEqual(left["meta"]["procedure_version"], 3)
            for row in left["matches"]:
                self.assertTrue({"match_id", "findings", "invariants", "checks", "matchups"} <= row.keys())
                self.assertTrue(all({"t_s", "params"} <= item.keys() for item in row["findings"]
                                    if item["verdict"] in ("strength", "improvement")))
            self.assertTrue(coach_eval._summary(left)["checks"])
            self.assertEqual(coach_eval.compare(left, left)["appeared"], [])
            changed = json.loads(json.dumps(left))
            changed["matches"][0]["findings"].append(
                {"id": "finding.synthetic", "verdict": "improvement", "evidence": "observed", "players": [1]})
            reverted = json.loads(json.dumps(left))
            reverted["matches"][0]["findings"].append(
                {"id": "finding.synthetic", "verdict": "improvement", "evidence": "observed", "players": [1]})
            changed["matches"][0]["findings"].pop()
            disappeared = coach_eval.compare(reverted, changed)["disappeared"]
            self.assertEqual(disappeared, [{"id": "finding.synthetic", "verdict": "improvement", "count": 1}])
            self.assertNotIn(DEMO_BLUE, output.getvalue())
            self.assertNotIn(DEMO_RED, output.getvalue())
            self.assertNotIn(str(PROFILE), output.getvalue())

    def test_exclude_hide_arrivals_and_preserve_clicks(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            store, catalog, ids = self._store(root)
            excluded = root / "exclude.txt"
            excluded.write_text(ids[0] + "\n", encoding="utf8")
            hidden = coach_eval.run_eval(store, catalog, "hidden", root / "hidden.json",
                                         excluded, hide_arrivals=True)
            self.assertEqual(hidden["meta"]["excluded"], 1)
            self.assertEqual(hidden["meta"]["matches"], 2)
            self.assertTrue(all(item["arrivals_observed"] == 0 for item in hidden["matches"]))
            repo = SQLiteRepository(store / "web.sqlite3", catalog_dir=catalog)
            match = repo.get_report_data(ids[1], signature())
            if match is None:
                self.fail("La partida sintética debe estar guardada con su firma.")
            analysis, identity, build_rows, investment_orders = match
            orders = [item.model_dump() for item in investment_orders]
            from api.catalogs import name_build
            build, state = name_build(analysis), "no_build"
            loaded = None
            if build is not None:
                from rtslab.knowledge.catalog import load
                loaded, state = load(build, catalog)
            composed = coach_eval.compose_review(analysis, identity, orders, build_rows, loaded, state,
                                                  transform=coach_eval._transform)
            self.assertTrue(any(value.get("click_s") is not None for ages in composed.facts["ages"].values()
                                for value in ages.values()))

    def test_compare_self_and_disappearance(self):
        baseline = {"meta": {"procedure_version": 2, "signature": "x", "catalog_id": "c"}, "matches": [
            {"match_id": "m", "me": 1, "arrivals_observed": 2,
             "findings": [{"id": "f", "verdict": "improvement", "players": [1]}]}]}
        same = coach_eval.compare(baseline, baseline)
        self.assertEqual(same["appeared"], [])
        self.assertEqual(same["disappeared"], [])
        changed = json.loads(json.dumps(baseline))
        changed["meta"]["procedure_version"] = 3
        changed["matches"][0]["findings"] = []
        result = coach_eval.compare(baseline, changed)
        self.assertEqual(result["disappeared"], [{"id": "f", "verdict": "improvement", "count": 1}])
        self.assertIn("procedure_version", result["warnings"])

    def test_age_estimates_and_agreement_on_synthetic_store(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            catalog_dir, store = root / "catalog", root / "store"
            install_catalog(catalog_dir)
            store.mkdir()
            repo = SQLiteRepository(store / "web.sqlite3", catalog_dir=catalog_dir)
            for case in ("strategyComparable", "strategySignals"):
                save_investment_fixture(repo, case)
            ages = coach_eval.age_estimates(store)
            # La partida con un clic sin llegada no entra en el error y sí en los clics huérfanos.
            self.assertEqual((ages["matches"], ages["overall"]["n"]), (1, 4))
            self.assertEqual(ages["overall"]["lower_bound_violations"], 0)
            self.assertEqual(ages["overall"]["coverage"], 1)
            self.assertEqual(ages["orphan_clicks"], {"bounded": 1})
            self.assertIsNone(ages["temporal_split"]["test_coverage"])
            json.dumps(ages)
            observed = coach_eval.run_eval(store, catalog_dir, "observed", root / "observed.json")
            hidden = coach_eval.run_eval(store, catalog_dir, "hidden", root / "hidden.json", hide_arrivals=True)
            self.assertTrue(all(not item["invariants"] for item in observed["matches"] + hidden["matches"]))
            result = coach_eval.compare(observed, hidden, agreement=True)["agreement"]
            self.assertEqual(result["note"], "Acuerdo con la versión observada, no exactitud.")
            self.assertEqual(set(result["strategy"]), set(coach_eval.LEVELS))
            with self.assertRaises(ValueError):
                coach_eval.compare(observed, observed, agreement=True)

    def test_physical_bound_and_threat_invariants(self):
        bound = coach_eval.INVARIANTS["idle_exceeds_physical_bound"]
        facts = {"players": [{"player": 1, "civ": "Demo Civ"}], "duration_s": 2000,
                 "ages": {1: {"Feudal Age": {"click_s": 470, "arrival_s": 600}}},
                 "idle_tc": {1: {"Dark Age": {"idle_s": 500, "n_tcs": 1}}}}
        self.assertTrue(bound({}, facts))
        facts["idle_tc"][1]["Dark Age"]["idle_s"] = 400
        self.assertFalse(bound({}, facts))
        # Una edad no alcanzada no obliga a descontar su investigación.
        unreached = dict(facts, duration_s=150, ages={1: {"Feudal Age": {"click_s": 100, "arrival_s": None}}},
                         idle_tc={1: {"Dark Age": {"idle_s": 125, "n_tcs": 1}}})
        self.assertFalse(bound({}, unreached))
        ready = coach_eval.INVARIANTS["counter_ready"]
        finding = {"id": "finding.counter_option", "verdict": "improvement",
                   "params": {"threat_s": 750, "ready_s": 750, "options": [{"available_from_s": 800}]}}
        self.assertTrue(ready({"findings": [finding]}, {}))
        finding["params"]["ready_s"] = 800
        self.assertFalse(ready({"findings": [finding]}, {}))

    def test_age_speed_table_is_compared_with_catalog_text(self):
        def catalog(malay):
            texts = {"Malay": f"• Advancing to the next Age is +{malay}% faster<br>",
                     "Persians": "• Town Centers have 2x HP; work +5/10/15/20% faster in "
                                 "Dark/Feudal/Castle/Imperial Age<br>"}
            return Catalog(dict(build=7, civs={name: {} for name in texts}, civ_texts=texts),
                           dict(source="synthetic", commit="abc", schema=4, catalog_sha256="a" * 64), {})

        self.assertTrue(coach_eval._age_speeds_match(catalog(66)))
        self.assertFalse(coach_eval._age_speeds_match(catalog(50)))

    def test_adapter_marks_estimated_and_withheld_idle_rows(self):
        meta = dict(header_validated=True, mode="ranked_1v1", owner=None, winner=None, resigned=[],
                    map_status="ok", map_name="Demo Map", save_version=68.9, game_build=BUILD, duration_ms=600_000)
        players = [dict(number=n, name=f"Demo {n}", civ="Demo Civ") for n in (1, 2)]
        events = [dict(seq=1, t_ms=0, player=1, action="DE_QUEUE", p=dict(unit_id=83, amount=2, object_ids=[1])),
                  dict(seq=2, t_ms=0, player=2, action="DE_QUEUE", p=dict(unit_id=83, amount=1, object_ids=[2])),
                  dict(seq=3, t_ms=100_000, player=1, action="RESEARCH",
                       p=dict(technology_id=101, object_ids=[1])),
                  # El avance del segundo jugador no ocupa su TC conocido: la estimación supera la cota.
                  dict(seq=4, t_ms=10_000, player=2, action="RESEARCH", p=dict(technology_id=101))]
        replay = dict(meta=meta, players=players, events=sorted(events, key=lambda row: row["t_ms"]), chat=[])
        tables, _ = compute(replay)
        analysis = adapt(replay, "complete", tables).analysis
        rows = {(row.player, row.age): row for row in analysis.idle_tc}
        for key in ((1, "Dark Age"), (1, "Feudal Age")):
            self.assertIn(IDLE_ESTIMATED_BOUNDARY_ISSUE, rows[key].issues)
            self.assertFalse(rows[key].comparable)
            self.assertEqual(rows[key].idle_s.evidence, "estimated")
        self.assertEqual(rows[1, "Castle Age"].idle_s.evidence, "unknown")
        self.assertIn(IDLE_BOUND_EXCEEDED_ISSUE, rows[2, "Dark Age"].issues)
        self.assertIsNone(rows[2, "Dark Age"].idle_s.value)

    def test_invariants_and_clean_case(self):
        checks = [dict(id=id_, verdict=verdict, status="clear")
                  for id_, verdicts in CHECK_VERDICTS.items() for verdict in verdicts]
        clean = {"findings": [], "checks": checks}
        facts = {"me": 1, "orders": []}
        self.assertFalse(any(check(clean, facts) for check in coach_eval.INVARIANTS.values()))
        finding = {"id": "finding.counter_option", "players": [1], "verdict": "improvement",
                   "params": {"prior_orders": [{"unit_id": 7}]}}
        report = {"findings": [finding]}
        self.assertTrue(coach_eval.INVARIANTS["checks_incoherent"](dict(report, checks=checks), facts))
        self.assertTrue(coach_eval.INVARIANTS["counter_option_prior_orders"](report, facts))
        for key in ("estimated_arrival_as_observed", "improvement_on_estimated_arrival"):
            marker = {"id": "finding.test", "players": [1], "verdict": "improvement",
                      "evidence": "observed", "params": {"arrival_basis": "estimated"}}
            self.assertTrue(coach_eval.INVARIANTS[key]({"findings": [marker]}, facts))

    def test_late_finding_invariants(self):
        for rule, name, delay, quantity in (
            ("counter_late", "counter_late_below_threshold", 180, 0),
            ("line_upgrade_late", "line_upgrade_late_below_threshold", 300, 6),
            ("line_upgrade_late", "line_upgrade_late_below_threshold", 301, 5),
        ):
            check = coach_eval.INVARIANTS[name]
            item = {"id": f"finding.{rule}", "params": {"delay_s": delay, "units_meanwhile": quantity}}
            self.assertTrue(check({"findings": [item]}, {}))
            item["params"] = {"delay_s": delay + 1, "units_meanwhile": 6}
            self.assertFalse(check({"findings": [item]}, {}))

    def test_run_report_stdout_contains_only_aggregates(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            store, catalog, _ = self._store(root)
            path = root / "run.json"
            run_output = StringIO()
            with redirect_stdout(run_output):
                coach_eval.main(["run", "--store", str(store), "--catalog-dir", str(catalog),
                                 "--label", "test", "--out", str(path)])
            report_output = StringIO()
            with redirect_stdout(report_output):
                coach_eval.main(["report", "--run", str(path)])
            for output in (run_output.getvalue(), report_output.getvalue()):
                self.assertNotIn(DEMO_BLUE, output)
                self.assertNotIn(DEMO_RED, output)
                self.assertNotIn(str(PROFILE), output)


if __name__ == "__main__":
    unittest.main()
