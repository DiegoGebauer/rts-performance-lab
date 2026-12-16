import hashlib
import json
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from api.repo import SQLiteRepository
from api.tests.coach_fixtures import DEMO_RED, PROFILE, install_catalog, save_fixture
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
            self.assertTrue(all("match_id" in row and "findings" in row and "invariants" in row
                                for row in left["matches"]))
            self.assertEqual(coach_eval.compare(left, left)["appeared"], [])
            changed = json.loads(json.dumps(left))
            changed["matches"][0]["findings"].append(
                {"id": "finding.synthetic", "verdict": "improvement", "evidence": "observed", "players": [2]})
            reverted = json.loads(json.dumps(left))
            reverted["matches"][0]["findings"].append(
                {"id": "finding.synthetic", "verdict": "improvement", "evidence": "observed", "players": [2]})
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
        baseline = {"meta": {"procedure_version": 1, "signature": "x", "catalog_id": "c"}, "matches": [
            {"match_id": "m", "me": 1, "arrivals_observed": 2,
             "findings": [{"id": "f", "verdict": "improvement", "players": [1]}]}]}
        same = coach_eval.compare(baseline, baseline)
        self.assertEqual(same["appeared"], [])
        self.assertEqual(same["disappeared"], [])
        changed = json.loads(json.dumps(baseline))
        changed["matches"][0]["findings"] = []
        result = coach_eval.compare(baseline, changed)
        self.assertEqual(result["disappeared"], [{"id": "f", "verdict": "improvement", "count": 1}])

    def test_invariants_and_clean_case(self):
        clean = {"findings": []}
        facts = {"me": 1, "orders": []}
        self.assertFalse(any(check(clean, facts) for check in coach_eval.INVARIANTS.values()))
        option = {"unit_id": 7, "age": "Castle Age"}
        finding = {"id": "finding.counter_option", "players": [1], "verdict": "improvement",
                   "params": {"age": "Feudal Age", "start_s": 600, "options": [option]}}
        report = {"findings": [finding]}
        self.assertTrue(coach_eval.INVARIANTS["counter_option_option_not_available"](report, facts))
        self.assertTrue(coach_eval.INVARIANTS["counter_option_prior_orders"](
            report, {"me": 1, "orders": [{"player": 1, "kind": "unit", "id": 7, "t_ms": 599000}]}))
        for key in ("estimated_arrival_as_observed", "improvement_on_estimated_arrival"):
            marker = {"id": "finding.test", "players": [1], "verdict": "improvement",
                      "evidence": "observed", "params": {"arrival_basis": "estimated"}}
            self.assertTrue(coach_eval.INVARIANTS[key]({"findings": [marker]}, facts))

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
