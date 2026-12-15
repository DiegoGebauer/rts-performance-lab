"""Cálculos nominales con un catálogo y un proveedor sintéticos."""

from dataclasses import replace
import unittest

from rtslab.analysis.effective_stats import Scenario, UnitUnavailable, effective_stats
from rtslab.knowledge.catalog import Catalog
from rtslab.knowledge.effects import AGES, Condition, Effect, Source, Targets

from test_civ_effects import CASTLE, DARK, FEUDAL, effect_catalog


class Provider:
    def __init__(self, rows: dict[int, list[Effect]]):
        self.rows = rows

    def effects_for(self, tech_id: int) -> list[Effect]:
        return self.rows.get(tech_id, [])


def unit_catalog(text: str = "") -> Catalog:
    catalog = effect_catalog(text)
    catalog.data["entities"]["unit"]["1"].update(
        cost={"food": 28, "wood": 0, "gold": 13, "stone": 0}, time_s=14)
    catalog.data["stats"]["unit"]["1"].update(
        hp=20, attack=4, reload_time=2, speed=1, range=1, min_range=0, line_of_sight=4,
        armours=[{"Class": 1, "Amount": 0}, {"Class": 4, "Amount": 2}, {"Class": 3, "Amount": 1}],
        attacks=[{"Class": 4, "Amount": 4}, {"Class": 66, "Amount": 3}])
    return catalog


class EffectiveStatsTests(unittest.TestCase):
    def test_base_scalars_and_class_ids(self):
        stats = effective_stats(unit_catalog(), "Aland", 1, Scenario(FEUDAL, frozenset()))
        for key, value in (("hp", 20), ("cost.food", 28), ("cost.wood", 0), ("train_time", 14),
                           ("armor.melee", 2), ("armor.pierce", 1), ("attack.melee", 4)):
            self.assertEqual((stats[key].value, stats[key].status), (value, "base"))
        self.assertEqual((stats["attack.class_66"].class_id, stats["attack.class_66"].name), (66, None))
        self.assertEqual((stats["armor.class_1"].class_id, stats["armor.class_1"].name), (1, None))

    def test_age_add_mul_and_relative_attack_rate(self):
        catalog = unit_catalog("• Copper Guard +2/4 HP in Feudal/Castle Age<br>"
                               "• Copper Guards +50% HP<br>• Copper Guard attacks +25% faster starting in Feudal Age<br>"
                               "• Copper Guard +10 attack vs. Copper Riders")
        scenario = Scenario(FEUDAL, frozenset())
        stats = effective_stats(catalog, "Aland", 1, scenario)
        self.assertEqual((stats["hp"].value, stats["hp"].base, stats["hp"].status), (33, 20, "described"))
        self.assertEqual(len(stats["hp"].applied), 2)
        self.assertEqual(stats["reload_time"].value, 1.6)
        self.assertEqual(stats["attack"].value, 4)
        self.assertEqual(stats["attack.melee"].value, 4)
        self.assertEqual(effective_stats(catalog, "Aland", 1, replace(scenario, age=CASTLE))["hp"].value, 36)
        unknown = effective_stats(catalog, "Aland", 1, replace(scenario, age=None))
        self.assertEqual((unknown["hp"].value, unknown["hp"].status), (None, "unknown"))
        self.assertTrue(unknown["hp"].unknown[0].startswith("effect_age_value_unavailable:"))
        self.assertEqual(stats, effective_stats(catalog, "Aland", 1, scenario))

    def test_unspecified_and_unavailable_technology_effects(self):
        catalog = unit_catalog()
        for techs, reason in ((None, "techs_unspecified"), (frozenset({51}), "tech_effects_unavailable:51")):
            hp = effective_stats(catalog, "Aland", 1, Scenario(FEUDAL, techs))["hp"]
            self.assertEqual((hp.value, hp.base, hp.status, hp.unknown), (None, 20, "unknown", (reason,)))

    def test_provider_set_and_weakest_status(self):
        add = Effect("provider.hybrid", "tech", 51, "hp", "add", dict.fromkeys(AGES, 5),
                     Targets(unit_ids=(1,)), Condition(), "verified",
                     (Source("dat", "extract", 123, 5), Source("observation", "control", 123, 5)))
        mul = replace(add, id="provider.multiply", op="mul", values_by_age=dict.fromkeys(AGES, 2),
                      status="described", sources=(Source("strings", "description", 123),))
        set_cost = replace(mul, id="provider.free", attribute="cost", op="set", resource="gold",
                           values_by_age=dict.fromkeys(AGES, 0))
        catalog = unit_catalog()
        scenario = Scenario(FEUDAL, frozenset({51}))
        verified = effective_stats(catalog, "Aland", 1, scenario, Provider({51: [add]}))
        self.assertEqual((verified["hp"].value, verified["hp"].status), (25, "base"))
        stats = effective_stats(catalog, "Aland", 1, scenario, Provider({51: [mul, set_cost, add]}))
        self.assertEqual((stats["hp"].value, stats["hp"].status), (50, "described"))
        self.assertEqual(stats["hp"].applied, ("provider.hybrid", "provider.multiply"))
        self.assertEqual(stats["cost.gold"].value, 0)
        self.assertEqual(stats["cost.food"].value, 28)
        conflict = replace(add, sources=(Source("dat", "extract", 123, 5),
                                         Source("observation", "control", 123, 6)))
        stats = effective_stats(catalog, "Aland", 1, scenario, Provider({51: [conflict]}))
        self.assertEqual(stats["hp"].status, "unknown")

    def test_bonus_damage_updates_only_existing_non_primary_attack_channels(self):
        catalog = unit_catalog("• Infantry deal +50% bonus damage<br>• Infantry receive -25% bonus damage")
        stats = effective_stats(catalog, "Aland", 1, Scenario(FEUDAL, frozenset()))
        self.assertEqual(stats["attack.class_66"].value, 4.5)
        self.assertEqual(stats["attack.melee"].value, 4)
        self.assertEqual(stats["attack"].value, 4)

    def test_rival_dependent_effects_are_declared_not_applied(self):
        catalog = unit_catalog("• Infantry +2 attack vs. Ranged Soldiers<br>• Infantry receive -25% bonus damage")
        stats = effective_stats(catalog, "Aland", 1, Scenario(FEUDAL, frozenset()))
        self.assertEqual(stats["attack.melee"].value, 4)
        self.assertTrue(stats["attack.melee"].not_applied)
        self.assertEqual(stats["hp"].not_applied, ())

    def test_team_civ_and_unavailable_units(self):
        catalog = unit_catalog("• Copper Guard +4 HP<br><b>Team Bonus:</b> Copper Guard +1 melee armor")
        scenario = Scenario(FEUDAL, frozenset(), team_bonuses=False)
        stats = effective_stats(catalog, "Aland", 1, scenario)
        self.assertEqual((stats["hp"].value, stats["armor.melee"].value), (24, 2))
        stats = effective_stats(catalog, "Aland", 1, replace(scenario, team_bonuses=True, civ_bonuses=False))
        self.assertEqual((stats["hp"].value, stats["armor.melee"].value), (20, 3))
        with self.assertRaises(UnitUnavailable):
            effective_stats(catalog, "Aland", 8, scenario)
        with self.assertRaises(UnitUnavailable):
            effective_stats(catalog, "Aland", 1, replace(scenario, age=DARK))

    def test_variant_uses_the_available_units_catalog_stats(self):
        catalog = unit_catalog("• Copper Guard +4 HP")
        catalog.data["entities"]["unit"]["9"] = {"name": "Copper Guard"}
        catalog.data["upgrade_techs"] = {"1": {"id": 52}, "9": {"id": 52}}
        stats = effective_stats(catalog, "Aland", 9, Scenario(FEUDAL, frozenset()))
        self.assertEqual((stats["hp"].base, stats["hp"].value), (20, 24))
