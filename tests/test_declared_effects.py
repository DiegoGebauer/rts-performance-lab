"""Validación de declaraciones locales usando archivos JSON sintéticos."""

from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from rtslab.analysis.combat_facts import combat_fact
from rtslab.analysis.declared_effects import load_declared_effects
from rtslab.analysis.effective_stats import Scenario, effective_stats

from test_civ_effects import CASTLE, IMPERIAL
from test_effective_stats import unit_catalog


class DeclaredEffectsTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "effects.json"
        self.catalog = unit_catalog()
        self.catalog.data["entities"]["tech"]["51"] = {"name": "Synthetic Reinforcement"}
        self.scenario = Scenario(CASTLE, frozenset({51}))
        self.row = {
            "name": "Synthetic Reinforcement", "attribute": "hp", "op": "add", "values": [5],
            "targets": {"unit_ids": [1]}, "source": {"family": "declared", "origin": "synthetic"},
        }

    def load(self, data):
        self.path.write_text(json.dumps(data), encoding="utf8")
        return load_declared_effects(self.catalog, self.path)

    def test_valid_single_source_defaults_to_described(self):
        provider = self.load({"effects": [self.row]})
        self.assertIsNone(provider.reason)
        self.assertEqual(provider.tech_ids, frozenset({51}))
        effect, = provider.effects_for(51)
        self.assertEqual(effect.status, "described")
        self.assertEqual(effect.sources[0].family, "declared")
        hp = effective_stats(self.catalog, "Aland", 1, self.scenario, provider)["hp"]
        self.assertEqual((hp.value, hp.status), (25, "described"))
        claimed = self.load([dict(self.row, status="verified",
                                 source={"family": "observation", "origin": "synthetic", "value": 5})])
        self.assertEqual(claimed.effects_for(51)[0].status, "described")

    def test_tech_id_multiple_ages_line_and_class(self):
        provider = self.load([{
            "tech_id": 51, "attribute": "armor", "op": "add", "armor_class": 4,
            "values": {CASTLE: 2, IMPERIAL: 3}, "targets": {"lines": [1]}, "source": self.row["source"],
        }])
        effect, = provider.effects_for(51)
        self.assertEqual((effect.armor_class, effect.targets.lines), (4, (1,)))
        for age, amount in ((CASTLE, 4), (IMPERIAL, 5)):
            stats = effective_stats(self.catalog, "Aland", 1, replace(self.scenario, age=age), provider)
            self.assertEqual(stats["armor.melee"].value, amount)

    def test_two_independent_sources_verify_the_value_in_the_catalog_build(self):
        source = [{"family": "observation", "origin": "synthetic control", "value": 5},
                  {"family": "declared", "origin": "synthetic independent source", "value": 5}]
        for other, expected in ((source[1], "verified"),
                                (dict(source[1], family="observation"), "described"),
                                (dict(source[1], build=456), "described"),
                                (dict(source[1], value=7), "unknown")):
            with self.subTest(other=other):
                provider = self.load([dict(self.row, source=[source[0], other])])
                effect, = provider.effects_for(51)
                self.assertEqual(effect.status, expected)
                hp = effective_stats(self.catalog, "Aland", 1, self.scenario, provider)["hp"]
                if expected == "unknown":
                    self.assertIsNone(hp.value)
                    self.assertEqual(hp.unknown, (f"effect_value_unverified:{effect.id}",))
                else:
                    self.assertEqual(hp.value, 25)
                    self.assertEqual(hp.status, "base" if expected == "verified" else expected)

    def test_empty_and_absent_file_leave_requested_tech_unknown(self):
        absent = load_declared_effects(self.catalog, self.path)
        self.assertEqual(absent.reason, "provider_unavailable:file_not_found")
        empty = self.load([])
        self.assertIsNone(empty.reason)
        self.assertEqual(empty.effects_for(51), [])
        for provider in (absent, empty):
            with self.subTest(provider=provider):
                fact = combat_fact(self.catalog, ("Aland", 1), ("Aland", 1), self.scenario,
                                   replace(self.scenario, techs=frozenset()), provider)
                self.assertEqual(fact.status, "unknown")
                self.assertIn("tech_effects_unavailable:51", fact.reasons)

    def test_invalid_json_and_invalid_entries_are_atomic(self):
        self.path.write_text("[", encoding="utf8")
        self.assertEqual(load_declared_effects(self.catalog, self.path).reason, "provider_unavailable:invalid_json")
        for updates, reason in (
            ({"attribute": "mystery"}, "attribute:unknown"),
            ({"op": "divide"}, "op:unknown"),
            ({"targets": {}}, "targets:empty"),
            ({"targets": {"lines": ["1"]}}, "targets.lines:expected_integer"),
            ({"values": ["5"]}, "values:expected_number"),
            ({"values": True}, "values:expected_number"),
            ({"values": float("inf")}, "values:expected_finite_number"),
            ({"armor_class": 4.5}, "armor_class:expected_integer"),
            ({"attack_class": False}, "attack_class:expected_integer"),
            ({"status": "guessed"}, "status:unknown"),
            ({"source": {"family": 1}}, "source.family:expected_nonempty_string"),
            ({"name": "Absent"}, "name:not_in_catalog"),
        ):
            with self.subTest(updates=updates):
                provider = self.load([self.row, dict(self.row, **updates)])
                self.assertEqual(provider.reason, f"provider_unavailable:entry_2:{reason}")
                self.assertFalse(provider.tech_ids)


if __name__ == "__main__":
    unittest.main()
