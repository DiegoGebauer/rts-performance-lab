"""Hechos teóricos sobre un catálogo sintético."""

from dataclasses import asdict, replace
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from rtslab.analysis.combat_facts import combat_fact, compare_scenarios
from rtslab.analysis.declared_effects import DeclaredEffects
from rtslab.analysis.effective_stats import Scenario, UnitUnavailable, effective_stats
from rtslab.knowledge.catalog import catalog_bytes, sha256

from test_civ_effects import CASTLE, IMPERIAL, FEUDAL
from test_effective_stats import unit_catalog


class CombatFactsTests(unittest.TestCase):
    def setUp(self):
        self.catalog = unit_catalog()
        self.attacker = ("Aland", 1)
        self.defender = ("Aland", 2)
        self.scenario = Scenario(FEUDAL, frozenset())
        self.stats_d = self.catalog.data["stats"]["unit"]["2"]
        self.stats_d.update(hp=20, armours=[{"Class": 4, "Amount": 0}, {"Class": 66, "Amount": 0}])
        self.catalog.data["entities"]["unit"]["2"]["cost"] = {"food": 45, "gold": 9}

    def fact(self):
        return combat_fact(self.catalog, self.attacker, self.defender, self.scenario, self.scenario)

    def test_listed_zero_armor_and_bonus_class(self):
        fact = self.fact()
        self.assertEqual((fact.raw_damage, fact.damage, fact.hits_to_kill), (7, 7, 3))
        self.assertEqual([(channel.class_id, channel.name, channel.contribution) for channel in fact.attack_channels],
                         [(4, "melee", 4), (66, "class_66", 3)])
        self.assertEqual(fact.status, "described")
        self.assertEqual(fact.evidence, "estimated")
        self.assertFalse(fact.formula_verified_in_game)
        self.assertEqual((fact.reload_time.value, fact.reload_time.status), (2, "base"))
        self.assertEqual((fact.attacker_cost["food"].value, fact.attacker_cost["food"].status), (28, "base"))
        self.assertEqual((fact.defender_cost["gold"].value, fact.defender_cost["gold"].status), (9, "base"))
        self.assertEqual(fact.defender_cost_per_hit_taken, {"food": 15, "wood": 0, "gold": 3, "stone": 0})

    def test_absent_class_is_ignored_and_the_zero_armor_alternative_is_kept(self):
        self.stats_d["armours"] = [{"Class": 4, "Amount": 0}]
        fact = self.fact()
        self.assertEqual((fact.raw_damage, fact.damage, fact.damage_if_absent_zero), (4, 4, 7))
        channels = {channel.class_id: channel for channel in fact.attack_channels}
        self.assertEqual((channels[66].target_has_class, channels[66].contribution,
                          channels[66].contribution_if_absent_zero), (False, 0, 3))
        self.assertTrue(channels[4].target_has_class)
        self.assertEqual(asdict(fact.absent_class_rule), {
            "rule": "ignored_when_target_lacks_class", "status": "described", "verified_in_game": False})
        self.stats_d["armours"] = []
        empty = self.fact()
        self.assertEqual((empty.raw_damage, empty.damage, empty.damage_if_absent_zero), (0, 1, 7))

    def test_partial_armor_by_number_and_unrelated_class(self):
        self.stats_d["armours"] = [{"Class": 4, "Amount": 2}, {"Class": 66, "Amount": 1},
                                   {"Class": 777, "Amount": 99}]
        fact = self.fact()
        self.assertEqual((fact.raw_damage, fact.damage, fact.hits_to_kill), (4, 4, 5))
        self.assertEqual([channel.armor.value for channel in fact.attack_channels], [2, 1])

    def test_total_armor_and_damage_minimum(self):
        self.stats_d["armours"] = [{"Class": 4, "Amount": 8}, {"Class": 66, "Amount": 3}]
        fact = self.fact()
        self.assertEqual((fact.raw_damage, fact.damage, fact.hits_to_kill), (0, 1, 20))
        self.assertEqual(asdict(fact.minimum_damage_rule),
                         {"value": 1, "status": "described", "verified_in_game": False})
        self.stats_d["armours"][1]["Amount"] = 2.5
        self.assertEqual((self.fact().raw_damage, self.fact().damage), (0.5, 1))

    def test_unknown_hp_leaves_damage_known(self):
        del self.stats_d["hp"]
        fact = self.fact()
        self.assertEqual((fact.damage, fact.hits_to_kill, fact.status), (7, None, "unknown"))
        self.assertEqual(fact.defender_cost_per_hit_taken, {})

    def test_missing_armor_is_distinct_from_unknown_armor(self):
        for armours in (None, [{"Class": 66}]):
            with self.subTest(armours=armours):
                self.stats_d["armours"] = armours
                fact = self.fact()
                self.assertEqual((fact.damage, fact.hits_to_kill, fact.status), (None, None, "unknown"))

    def test_defender_cost_may_be_unknown_per_resource(self):
        self.catalog.data["entities"]["unit"]["2"]["cost"]["gold"] = None
        fact = self.fact()
        self.assertEqual(fact.defender_cost["gold"].status, "unknown")
        self.assertNotIn("gold", fact.defender_cost_per_hit_taken)
        self.assertEqual(fact.defender_cost_per_hit_taken["food"], 15)

    def test_rounds_ratio_before_ceiling(self):
        stats_a = self.catalog.data["stats"]["unit"]["1"]
        stats_a["attacks"] = [{"Class": 4, "Amount": 1.2}]
        self.stats_d["hp"] = 3.6000000000000005
        self.assertGreater(self.stats_d["hp"] / 1.2, 3)
        self.assertEqual(self.fact().hits_to_kill, 3)
        self.stats_d["hp"] = 3.60001
        self.assertEqual(self.fact().hits_to_kill, 4)

    def test_tech_scenarios_and_unavailable_provider(self):
        techs = replace(self.scenario, techs=frozenset({51}))
        unspecified = replace(self.scenario, techs=None)
        invalid = DeclaredEffects({}, "provider_unavailable:invalid_json")
        for scenario_a, scenario_d, provider, reason in (
            (self.scenario, unspecified, None, "techs_unspecified"),
            (unspecified, self.scenario, None, "techs_unspecified"),
            (techs, self.scenario, None, "tech_effects_unavailable:51"),
            (self.scenario, techs, invalid, "tech_effects_unavailable:51"),
        ):
            with self.subTest(scenario_a=scenario_a, scenario_d=scenario_d, provider=provider):
                fact = combat_fact(self.catalog, self.attacker, self.defender, scenario_a, scenario_d, provider)
                self.assertEqual((fact.damage, fact.hits_to_kill, fact.status), (None, None, "unknown"))
                self.assertIn(reason, fact.reasons)
                if provider:
                    self.assertIn(provider.reason, fact.reasons)

    def test_conditional_ids_propagate_with_matching_opponent(self):
        self.catalog.data["civ_texts"]["Aland"] = (
            "• Infantry +2 attack vs. Ranged Soldiers<br>• Copper Ranger receives -25% bonus damage")
        self.stats_d["attacks"] = [{"Class": 66, "Amount": 2}]
        attacker = effective_stats(self.catalog, *self.attacker, self.scenario)
        defender = effective_stats(self.catalog, *self.defender, self.scenario)
        outgoing = attacker["attack.melee"].not_applied
        incoming = defender["attack.class_66"].not_applied
        self.assertEqual((len(outgoing), len(incoming)), (1, 1))
        fact = self.fact()
        self.assertEqual(fact.conditional_effects_not_applied, tuple(sorted(outgoing + incoming)))
        self.assertEqual(fact.damage, 7)

    def test_unavailable_unit_is_raised(self):
        with self.assertRaises(UnitUnavailable):
            combat_fact(self.catalog, self.attacker, ("Aland", 8), self.scenario, self.scenario)

    def test_determinism_and_output_boundaries(self):
        first = self.fact()
        self.assertEqual(first.not_modeled, ("area_damage", "multiple_projectiles", "accuracy", "elevation",
                                            "charge", "garrison_or_formation", "healing", "conversion",
                                            "positions", "unit_ai"))
        body = json.dumps(asdict(first))
        self.assertEqual(body, json.dumps(asdict(self.fact())))
        self.assertIsNone(re.search(r'\b(?:wins|kills|damage dealt|casualties)\b', body, re.I))
        self.assertIsNone(re.search(r'"(?:combat_time|time_to_kill|dps|winner|kills|casualties|result|outcome)"\s*:',
                                    body, re.I))

    def test_comparison_deltas_are_alternative_minus_first(self):
        self.catalog.data["civ_texts"]["Aland"] = "• Copper Guard +1/3 attack in Castle/Imperial Age"
        castle, imperial = (replace(self.scenario, age=age) for age in (CASTLE, IMPERIAL))
        unknown = replace(castle, techs=None)
        facts = compare_scenarios(self.catalog, self.attacker, self.defender,
                                  [("castle", (castle, castle)), ("imperial", (imperial, imperial)),
                                   ("unspecified", (unknown, castle))])
        self.assertEqual([fact.scenario_label for fact in facts], ["castle", "imperial", "unspecified"])
        self.assertIsNone(facts[0].difference_from_first)
        self.assertEqual(facts[1].difference_from_first and asdict(facts[1].difference_from_first),
                         {"baseline": "castle", "damage": 2, "hits_to_kill": -1})
        self.assertEqual(facts[2].difference_from_first and asdict(facts[2].difference_from_first),
                         {"baseline": "castle", "damage": None, "hits_to_kill": None})
        self.assertEqual(compare_scenarios(self.catalog, self.attacker, self.defender, []), [])

    def test_script_uses_exact_names_continues_and_never_overwrites(self):
        catalog = self.catalog.data
        catalog.update(objects={}, modifiers={})
        catalog["entities"]["unit"]["1"]["name"] = "Militia"
        catalog["entities"]["unit"]["2"]["name"] = "Knight"
        catalog["entities"]["unit"]["3"]["name"] = "Archer"
        catalog["entities"]["unit"]["6"]["name"] = "Spearman"
        catalog["entities"]["unit"]["7"]["name"] = "Spearman"
        catalog["entities"]["tech"]["51"] = {"name": "Bloodlines"}
        for civ in ("Romans", "Italians", "Muisca", "Teutons"):
            catalog["civs"][civ] = {}
            catalog["rules"][civ] = catalog["rules"]["Aland"]
        catalog["rules"]["Aland"]["tech"] = {"51": {"age": CASTLE, "status": "available"}}
        script = Path(__file__).resolve().parents[1] / "scripts" / "ci1_matchups.py"
        with TemporaryDirectory() as folder:
            root = Path(folder)
            body = catalog_bytes(catalog)
            (root / "catalog.json").write_bytes(body)
            (root / "manifest.json").write_bytes(catalog_bytes({
                "build": 123, "schema": 4, "source": "synthetic", "commit": "abc", "catalog_sha256": sha256(body),
            }))
            output = root / "report.json"
            cmd = [sys.executable, str(script), str(root), str(output)]
            first = subprocess.run(cmd, capture_output=True, check=False)
            self.assertEqual(first.returncode, 0, first.stderr)
            original = output.read_bytes()
            report = json.loads(original)
            romans = report["matchups"]["romans"]
            self.assertEqual(romans[0]["reason"], "attacker:unit_name_ambiguous_in_civ")
            self.assertIn("attacker:unit_name_not_in_catalog", [row["reason"] for row in romans])
            generic = report["matchups"]["generic"][0]["scenarios"]
            self.assertEqual([row["status"] for row in generic], ["described", "unknown", "described", "unknown"])
            self.assertFalse(generic[0]["civ_bonuses"])
            self.assertNotIn(str(root), json.dumps(report, ensure_ascii=False))
            second = subprocess.run(cmd, capture_output=True, check=False)
            self.assertNotEqual(second.returncode, 0)
            self.assertEqual(output.read_bytes(), original)
            effects = root / "effects.json"
            effects.write_text(json.dumps([{
                "name": "Bloodlines", "attribute": "hp", "op": "add", "values": 5,
                "targets": {"unit_ids": [2]}, "source": {"family": "declared", "origin": "synthetic"},
            }]), encoding="utf8")
            with_effects = root / "report_with_effects.json"
            third = subprocess.run([*cmd[:-1], str(with_effects), "--effects", str(effects)],
                                   capture_output=True, check=False)
            self.assertEqual(third.returncode, 0, third.stderr)
            rows = json.loads(with_effects.read_bytes())["matchups"]["generic"][0]["scenarios"]
            self.assertEqual((rows[0]["defender_hp"]["value"], rows[1]["defender_hp"]["value"]), (20, 25))
            self.assertEqual(rows[1]["defender_techs"], [51])


if __name__ == "__main__":
    unittest.main()
