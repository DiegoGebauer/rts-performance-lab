from copy import deepcopy
import unittest

from rtslab.validation import si3_annotations as a
from scripts.si3_harness import BANK, build, package_for, read
from tests.test_strategy import tech, unit

VERSIONS = dict(bench_version="synthetic-1", taxonomy_version="si3-1")
KEY = dict(case_id="c01", player="p01", level="opening")
TAX = read(BANK / "taxonomy.json")["labels"]
VOTE = dict(**KEY, **VERSIONS, annotation_id="v1", rater_id="r1", labels="no_decision",
            blind=True, timestamp="2026-01-01T00:00:00Z")
OTHER = dict(VOTE, annotation_id="v2", rater_id="r2", labels=["opening.archers"])
DECISION = dict(**KEY, **VERSIONS, adjudicator="r3", reason="range", labels=["opening.archers"],
                timestamp="2026-01-02T00:00:00Z")


class AnnotationTests(unittest.TestCase):
    def test_blind(self):
        case = read(BANK / "development/cases.json")["cases"][0]
        facts = build(case)
        facts["orders"].append(unit("Knight", 600, 5, 2))
        package = package_for(case, facts, "opening", VERSIONS)
        a.assert_blind(package)
        self.assertEqual(package["t_ms"], 1200000)
        self.assertEqual([o["t_ms"] for o in package["orders"]], [640000, 650000, 1200000])
        for field in ("prediction", "winner", "result", "resignation", "reference", "labels", "rater_id"):
            with self.assertRaises(ValueError):
                a.assert_blind(dict(package, **{field: 1}))
        for field in ("map", "civ", "catalog"):
            for text in ("winner=synthetic; reference=opening.archers", "map;resign", "x" * 49):
                with self.assertRaises(ValueError):
                    a.assert_blind(dict(package, **{field: text}))
        for change in (dict(player="p02"), dict(t_ms=1200001), dict(kind="resign"),
                       dict(reference=[]), dict(id={"winner": 1})):
            bad = deepcopy(package)
            bad["orders"][0].update(change)
            with self.assertRaises(ValueError):
                a.assert_blind(bad)

    def test_cutoff_is_frozen_in_the_bank(self):
        # Una orden de Castle tardía movía T en la versión anterior y el paquete incorporaba órdenes nuevas.
        case = read(BANK / "development/cases.json")["cases"][0]
        original = package_for(case, build(case), "opening", VERSIONS)
        facts = build(case)
        facts["orders"].append(tech("Castle Age", 1150))
        facts["orders"].append(unit("Archer", 960, 4))
        late = package_for(case, facts, "opening", VERSIONS)
        self.assertEqual(late["t_ms"], original["t_ms"])
        self.assertEqual([o["t_ms"] for o in late["orders"]], [640000, 650000, 960000, 1150000, 1200000])
        self.assertTrue(all(o["t_ms"] <= late["t_ms"] for o in late["orders"]))

    def test_consensus_and_adjudication(self):
        votes = [VOTE, OTHER]
        before, refs = a.resolve(votes, [], TAX, VERSIONS)
        self.assertFalse(refs)
        self.assertEqual(before["disagreements"], [KEY])
        self.assertEqual(before["no_decision"], {"r1": 1, "r2": 0})
        self.assertEqual(before["kappa"]["value"], 0)
        after, refs = a.resolve(votes, [DECISION], TAX, VERSIONS)
        self.assertEqual(before, after)
        self.assertEqual(refs[tuple(KEY.values())]["reference_source"], "adjudicated")
        _, refs = a.resolve([VOTE, dict(OTHER, labels="no_decision")], [], TAX, VERSIONS)
        self.assertEqual(refs[tuple(KEY.values())]["reference_source"], "consensus")
        self.assertFalse(a.resolve([VOTE], [], TAX, VERSIONS)[1])
        for bad in (dict(DECISION, adjudicator="r1"), dict(DECISION, timestamp=VOTE["timestamp"])):
            with self.assertRaises(ValueError):
                a.resolve(votes, [bad], TAX, VERSIONS)

    def test_invalid_sources(self):
        with self.assertRaises(ValueError):
            a.validate_reference(["opening.archers"], TAX["opening"], "engine")
        for update in (dict(reference_source="engine"), dict(adjudication=DECISION), dict(blind=False),
                       dict(labels=[]), dict(labels=["plan.boom"]), dict(bench_version="other")):
            with self.assertRaises(ValueError):
                a.resolve([dict(VOTE, **update)], [], TAX, VERSIONS)

    def test_split(self):
        dev = dict(case_id="c1", match_id="m1", player="p1", split="development")
        reserved = dict(case_id="c2", match_id="m2", player="p2", split="reserved")
        a.check_split([dev, reserved])
        for field in ("match_id", "player"):
            with self.assertRaises(ValueError):
                a.check_split([dev, dict(reserved, **{field: dev[field]})])

    def test_utility(self):
        values: dict = dict.fromkeys(a.DIMENSIONS, 3)
        row = dict(**VERSIONS, case_id="c1", player="p1", finding_id="f", rater_id="r1",
                   timestamp=VOTE["timestamp"], accuracy="debatable", utility=dict(values, practice="not_assessable"))
        s = a.coach_ratings([row, dict(row, utility=None, rater_id="r2")], VERSIONS)
        self.assertEqual(s["accuracy"]["debatable"]["n"], 2)
        self.assertEqual(s["utility"]["practice"]["distribution"]["1"]["n"], 0)
        self.assertEqual(s["utility"]["strategy"]["distribution"]["3"]["n"], 1)
        for update in (dict(accuracy="good"), dict(utility=dict(values, practice=5))):
            with self.assertRaises(ValueError):
                a.coach_ratings([dict(row, **update)], VERSIONS)
