import json
import unittest

from rtslab.validation.si3_metrics import (cohen_kappa, finding_scores, krippendorff_alpha,
                                            strategy_scores, wilson)


def example(ref, pred):
    return dict(reference=ref, prediction=dict(status="classified" if pred else "ambiguous",
                                              labels=pred or ["a"]))


class MetricTests(unittest.TestCase):
    def test_wilson(self):
        for k, expected in [(8, (.490, .943)), (0, (0, .278)), (10, (.722, 1))]:
            result = wilson(k, 10)
            for v, target in zip(result["interval"], expected):
                self.assertAlmostEqual(v, target, delta=.001)
            self.assertTrue(result["small_sample"])
        self.assertFalse(wilson(0, 30)["small_sample"])
        self.assertEqual(wilson(0, 0), dict(value=None, interval=None, k=0, n=0,
                                             small_sample=True, not_computable="no_units"))

    def test_confusion_and_averages(self):
        units = [example(["a"], ["a"]), example(["a"], ["b"]), example(["a"], []),
                 example(["b"], ["b"]), example("no_decision", []), example("out_of_taxonomy", ["b"])]
        s = strategy_scores(units, "ab")
        a = s["per_label"]["a"]
        self.assertEqual(a["support"], 3)
        self.assertEqual(a["precision"]["value"], 1)
        self.assertEqual(a["recall"]["value"], 1/3)
        self.assertEqual(a["f1"]["value"], .5)
        self.assertEqual(a["missed_by_abstention"], {"ambiguous": 1})
        self.assertEqual(s["macro"]["f1"]["value"], .5)
        self.assertEqual(s["macro"]["precision"]["value"], 2/3)
        self.assertEqual(s["macro"]["recall"]["value"], 2/3)
        for key in ("precision", "recall", "f1"):
            self.assertEqual(s["micro"][key]["value"], .5)
        self.assertEqual(s["confusion"]["a"]["b"], 1)
        self.assertEqual(s["confusion"]["no_decision"]["ABSTAIN"], 1)
        self.assertEqual(s["confusion"]["ABSTAIN"]["no_decision"], 0)
        self.assertEqual(s["coverage"]["value"], 4/6)
        self.assertEqual(s["selective_precision"]["value"], .5)
        self.assertEqual(s["penalized_accuracy"]["value"], .5)

    def test_abstention_cannot_game_accuracy(self):
        def score(n):
            return strategy_scores([example(["a"], ["a"] if i < n else []) for i in range(5)], "a")
        empty = score(0)
        self.assertEqual(empty["coverage"]["value"], 0)
        self.assertIsNone(empty["selective_precision"]["value"])
        self.assertEqual(empty["penalized_accuracy"]["value"], 0)
        self.assertEqual(score(1)["warnings"], ["low_coverage"])
        self.assertLess(score(1)["penalized_accuracy"]["value"], score(4)["penalized_accuracy"]["value"])

    def test_mixed_and_findings(self):
        s = strategy_scores([example(["a", "b"], ["a"]), example(["a", "b"], [])], "ab")
        self.assertEqual(s["mixed"]["value"], 0)
        self.assertEqual(s["jaccard"]["value"], .25)
        m = finding_scores([dict(expected=["a", "b"], predicted=["a", "x"])], "ab")
        self.assertEqual(m["precision"]["value"], 1)
        self.assertEqual(m["recall"]["value"], .5)

    def test_agreement(self):
        # Po = 3/4, Pe = (3*2 + 1*2)/16.
        pairs = [("a", "a"), ("a", "a"), ("a", "b"), ("b", "b"), ("b", None)]
        self.assertEqual(cohen_kappa(pairs)["value"], .5)
        # Do = 2/5, De = 12/20. La unidad sin pareja no contribuye.
        self.assertAlmostEqual(krippendorff_alpha([["a", "a", "b"], ["b", "b", None], ["a"]])["value"], 1/3)
        for fn in (cohen_kappa, krippendorff_alpha):
            for rows, reason in [([("a", "a")], "expected_agreement_one"), ([(None, "a")], "no_pairs")]:
                self.assertEqual(fn(rows)["not_computable"], reason)
                self.assertIsNone(fn(rows)["value"])

    def test_empty(self):
        result = strategy_scores([], "a")
        self.assertIsNone(result["micro"]["f1"]["value"])
        json.dumps([result, finding_scores([], [])], allow_nan=False)
