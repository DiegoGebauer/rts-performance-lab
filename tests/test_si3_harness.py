import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts import si3_harness as h


class HarnessTests(unittest.TestCase):
    def test_cases_and_denominators(self):
        report = h.run()
        json.dumps(report, allow_nan=False)
        dev = report["splits"]["development"]
        units = dev["units"]
        self.assertEqual({tag for u in units for tag in u["tags"]},
                         {"continuity", "pivot", "hybrid", "interruption", "tech_switch",
                          "unconventional", "contradiction", "insufficient", "borderline"})
        self.assertTrue(all(u["reference_source"] == "constructed" for u in units))
        self.assertEqual(len({(u["case_id"], u["player"], u["level"]) for u in units}), 27)
        scores = dev["strategy"]
        self.assertEqual(scores["simple"]["n"], 13)
        self.assertEqual(scores["mixed"]["n"], 3)
        self.assertEqual(scores["correct_abstention"]["out_of_taxonomy"]["k"], 2)
        self.assertEqual(dev["coach"]["multiple"]["n_cases"], 9)
        self.assertEqual(dev["coach"]["multiple"]["recall"]["n"], 17)
        self.assertEqual(dev["coach"]["ratings"]["accuracy"]["incorrect"]["n"], 0)
        self.assertIn('| c07 | opening | ["opening.fast_castle"] | ["opening.fast_castle"] | ambiguous |',
                      h.markdown(report))
        self.assertIsNone(dev["baselines"]["always_abstain"]["selective_precision"]["value"])
        self.assertTrue(dev["baselines"]["always_abstain"]["warnings"])
        self.assertEqual(report["independence"], "not_guaranteed")
        for field in ("strategy_algorithm_version", "strategy_rules_version", "review_algorithm_version",
                      "review_rules_version", "taxonomy_version", "bench_version"):
            self.assertTrue(report[field])
        for key in ("strategy", "review"):
            self.assertRegex(report["thresholds_sha256"][key], "^[a-f0-9]{64}$")

    def test_independent_references_are_resolved_before_scoring(self):
        bank = h.read(h.BANK / "development/cases.json")
        case = bank["cases"][0]
        bank["cases"] = [case]
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "taxonomy.json").write_bytes((h.BANK / "taxonomy.json").read_bytes())
            dev = root / "development"
            dev.mkdir()
            (dev / "cases.json").write_text(h.encode(bank), encoding="utf8")
            versions = {k: bank[k] for k in h.annotations.VERSIONS}
            votes = [dict(**versions, case_id=case["case_id"], player=case["player"], level=level,
                          rater_id=rater, annotation_id=rater+level, labels="no_decision", blind=True,
                          timestamp="2026-01-01T00:00:00Z")
                     for level in h.annotations.LEVELS for rater in ("r1", "r2")]
            votes[0]["labels"] = ["opening.archers"]
            (dev / "annotations.json").write_text(h.encode(votes), encoding="utf8")
            with self.assertRaisesRegex(ValueError, "unresolved"):
                h.run(root)
            decision = dict(**versions, case_id=case["case_id"], player=case["player"], level="opening",
                            labels="no_decision", adjudicator="r3", reason="synthetic",
                            timestamp="2026-01-02T00:00:00Z")
            (dev / "adjudications.json").write_text(h.encode([decision]), encoding="utf8")
            result = h.run(root)["splits"]["development"]
            self.assertEqual(len(result["agreement"]["disagreements"]), 1)
            self.assertEqual([u["reference_source"] for u in result["units"]],
                             ["adjudicated", "consensus", "consensus"])
            self.assertEqual(result["strategy"]["penalized_accuracy"]["n"], 0)

    def test_reserved(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "taxonomy.json").write_bytes((h.BANK / "taxonomy.json").read_bytes())
            bank = h.read(h.BANK / "development/cases.json")
            for split in ("development", "reserved"):
                (root / split).mkdir()
                case = dict(bank["cases"][0], case_id=split, match_id=split, player=split, split=split)
                (root / split / "cases.json").write_text(h.encode(dict(bank, cases=[case])), encoding="utf8")
            default = h.run(root)
            self.assertFalse(default["final_evaluation"])
            self.assertNotIn("reserved", h.encode(default))
            final = h.run(root, final=True)
            self.assertTrue(final["final_evaluation"])
            self.assertEqual(final["splits"]["development"], default["splits"]["development"])
            self.assertEqual(len(final["splits"]["reserved"]["units"]), 3)
            out = root / "report"
            with patch.object(sys, "argv", ["si3_harness", "--final-evaluation", "--out", str(out)]), \
                    patch.object(h, "run", return_value=final) as run:
                h.main()
                run.assert_called_once_with(final=True)
            self.assertTrue(h.read(out / "si3_synthetic_report.json")["final_evaluation"])

    def test_command(self):
        cmd = [sys.executable, "-X", "utf8", "scripts/si3_harness.py"]
        first = subprocess.check_output(cmd, cwd=h.ROOT)
        raw, md = first.split(b"\n", 1)
        self.assertEqual(json.loads(raw), h.run())

        self.assertTrue(md.decode().startswith("# " + h.TITLE))
        self.assertEqual(md, (h.ROOT / "docs/si3_synthetic_report.md").read_bytes())
        for name in ("validation_harness", "annotation_protocol"):
            self.assertTrue((h.ROOT / f"docs/si3_{name}.md").read_text(encoding="utf8").startswith("# " + h.TITLE))
        with TemporaryDirectory() as tmp:
            subprocess.run([*cmd, "--out", tmp], cwd=h.ROOT, check=True)
            self.assertEqual((Path(tmp) / "si3_synthetic_report.json").read_bytes(), raw+b"\n")
            self.assertEqual((Path(tmp) / "si3_synthetic_report.md").read_bytes(), md)
