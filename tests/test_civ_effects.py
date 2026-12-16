"""Las descripciones y el árbol de CI-0 son sintéticos."""

import unittest

from rtslab.analysis.civ_effects import CIV_EFFECTS_VERSION, coverage, effects, effects_extended, effects_v2, value_at
from rtslab.analysis.investment import AGES
from rtslab.knowledge.catalog import Catalog


DARK, FEUDAL, CASTLE, IMPERIAL = AGES


def effect_catalog(text: str, *, schema: int = 4) -> Catalog:
    names = ("Copper Guard", "Copper Ranger", "Copper Rider", "Copper Drifter",
             "Copper Engine", "Copper Ward", "Copper Ward", "Copper Voyager")
    units = {str(i): dict(name=name) for i, name in enumerate(names, 1)}
    buildings = {str(i): dict(name=name) for i, name in enumerate(
        ("Barracks", "Archery Range", "Stable", "Castle", "Siege Workshop"), 101)}
    tree = {
        str(i): dict(age=FEUDAL, building=building, status="available", requires=dict(kind="building", id=building))
        for i, building in enumerate((101, 102, 103, 104, 105, 101, 104, 101), 1)
    }
    tree["4"].update(upgrade_step=True, status="requires_research", requires=dict(kind="unit", id=3))
    tree["8"]["status"] = "not_available"
    stats = {str(i): {"armours": [{"Class": cls} for cls in classes]} for i, classes in enumerate(
        ((1,), (15,), (8,), (8, 15, 28), (), (), (), (1,)), 1)}
    return Catalog(dict(build=123, civs={"Aland": {}}, rules={"Aland": {"unit": tree}},
                        entities=dict(unit=units, building=buildings, tech={}), stats={"unit": stats},
                        civ_texts={"Aland": text}),
                   dict(source="synthetic", commit="abc123abc123", schema=schema, catalog_sha256="b" * 64),
                   dict(civ_names={"Alias": "Aland"}))


class CivEffectsTests(unittest.TestCase):
    def test_versions_scopes_damage_and_age_values(self):
        text = ("• Copper Rider-line +2/+5 melee and pierce armor in Castle/Imperial Age<br>"
                "• Copper Guards +17% HP starting in Feudal Age<br>"
                "<b>Unique Techs:</b><br>• Copper Guard +99 range<br>"
                "<b>Team Bonus:</b> Copper Ranger +3 attack vs. River Patrol in Castle Age<br>")
        catalog = effect_catalog(text)
        self.assertEqual(catalog.civ_text("Alias"), text)
        parsed, total, interpreted = effects("Alias", catalog)
        self.assertEqual((CIV_EFFECTS_VERSION, total, interpreted), (2, 3, 3))
        self.assertEqual([effect["damage"] for effect in parsed], ["melee", "pierce", None, None])
        armor, _, hp, attack = parsed
        self.assertEqual(armor["values_by_age"], {CASTLE: 2, IMPERIAL: 5})
        self.assertEqual(armor["unit_ids"], [3, 4])
        self.assertEqual(armor["source_text"], text.split("<br>")[0].removeprefix("• "))
        self.assertEqual(hp["values_by_age"], {FEUDAL: 17, CASTLE: 17, IMPERIAL: 17})
        self.assertIsNone(value_at(hp, DARK))
        self.assertEqual((attack["scope"], attack["versus"], attack["status"]), ("team", "River Patrol", "described"))
        self.assertEqual(attack["values_by_age"], {CASTLE: 3})
        self.assertEqual(effects("Alias", catalog), (parsed, total, interpreted))
        self.assertEqual(effects("Alias", effect_catalog(text, schema=3)), ([], 0, 0))
        self.assertEqual(effects("Unknown", catalog), ([], 0, 0))

    def test_groups_resolve_against_available_units(self):
        targets = {
            "Infantry": [1], "Mounted Units": [3, 4], "Cavalry": [3], "Foot Archers": [2],
            "Cavalry Archers": [4], "Archery Range Units": [2], "Stable Units": [3],
            "Barracks Units": [1, 6], "Siege Workshop Units": [5], "Military Units": list(range(1, 8)),
            "Copper Guard Warriors": [1], "Copper Rider-line": [3, 4],
            "Copper Guard, Copper Ranger and Copper Rider": [1, 2, 3],
        }
        for target, ids in targets.items():
            with self.subTest(target=target):
                rows, total, parsed = effects("Aland", effect_catalog(f"• {target} +3 range"))
                self.assertEqual((total, parsed), (1, 1))
                self.assertEqual(rows[0]["unit_ids"], ids)
                self.assertEqual(rows[0]["values_by_age"], dict.fromkeys(AGES, 3))

    def test_foot_archers_exclude_skirmishers(self):
        catalog = effect_catalog("• Foot Archers +3 range")
        catalog.data["stats"]["unit"]["2"]["armours"] = [{"Class": 15}, {"Class": 38}]
        self.assertEqual(effects("Aland", catalog)[:1], ([],))

    def test_scalar_and_multi_age_speed_range_and_resource_cost(self):
        cases = (
            ("attack +19% faster", "attack_speed", dict.fromkeys(AGES, 19), None),
            ("moves +3/5/8% faster starting in Feudal Age", "move_speed", {FEUDAL: 3, CASTLE: 5, IMPERIAL: 8}, None),
            ("trains +21% faster in Castle/Imperial Age", "train_speed", {CASTLE: 21, IMPERIAL: 21}, None),
            ("costs -12/18% gold in Castle/Imperial Age", "cost", {CASTLE: -12, IMPERIAL: -18}, "gold"),
            ("cost -13%", "cost", dict.fromkeys(AGES, -13), None),
            ("+4/9 range in Castle/Imperial Age", "range", {CASTLE: 4, IMPERIAL: 9}, None),
            ("+4/+9 attack in Castle/Imperial Age", "attack", {CASTLE: 4, IMPERIAL: 9}, None),
        )
        for phrase, kind, ages, resource in cases:
            with self.subTest(phrase=phrase):
                rows, total, parsed = effects("Aland", effect_catalog(f"• Copper Guard {phrase}"))
                self.assertEqual((total, parsed), (1, 1))
                self.assertEqual((rows[0]["kind"], rows[0]["values_by_age"], rows[0]["resource"]),
                                 (kind, ages, resource))

    def test_rejects_ambiguous_targets_uncovered_grammar_and_age_mappings(self):
        phrases = (
            "Copper Ward +4 melee armor", "Copper Wards +4 melee armor", "Copper Voyager +4 range",
            "Copper Guard and Mist Runners +4 range", "Copper Guard, Copper Ward +3 attack",
            "Copper Guard-line and Unknown-line +3 attack", "Copper Guard +3 range and +5 attack",
            "Copper Guard has +2 range", "Copper Guard +2 attack vs. Marsh Patrol except at night",
            "Copper Guard +2 attack vs. Marsh Patrol in Future Age",
            "Copper Guard +2/4 attack", "Copper Guard +2/+4 attack in Castle Age",
            "Copper Guard +2/4 range starting in Feudal Age", "Copper Guard +2 attack in Imperial/Castle Age",
            "Copper Guard +2/4/6 range in Feudal/Castle/Imperial Age", "Copper Guard cost -4 silver",
        )
        for phrase in phrases:
            with self.subTest(phrase=phrase):
                self.assertEqual(effects("Aland", effect_catalog("• " + phrase)), ([], 1, 0))

    def test_v2_closed_grammar(self):
        phrases = (
            "Infantry +1/+2/+4 attack in Feudal/Castle/Imperial Age",
            "Mounted Units deal +12/23/34% bonus damage in Feudal/Castle/Imperial Age",
            "Infantry, Copper Rangers and Skirmishers +6/11/16 HP in Feudal/Castle/Imperial Age",
            "Infantry attacks +25% faster starting in Feudal Age",
            "Cavalry Archers attack +20% faster",
            "Siege Weapons attack +30% faster",
            "Foot Archers and Skirmishers +3 attack vs. buildings",
            "Copper Rider-line +2 attack vs. Ranged Soldiers",
            "Copper Rider-line +2 pierce armor and upgrades free",
            "Elephant Units receive -20% bonus damage",
            "Copper Voyagers +80% HP, +12 carry capacity",
            "Military Units train +20% faster",
        )
        catalog = effect_catalog("<br>".join(f"• {phrase}" for phrase in phrases))
        for unit, armor_class in ((5, 20), (6, 38), (7, 5)):
            catalog.data["stats"]["unit"][str(unit)]["armours"] = [{"Class": armor_class}]
        catalog.data["rules"]["Aland"]["unit"]["8"]["status"] = "available"
        result = effects_v2("Aland", catalog)
        self.assertEqual(len(result), 13)
        self.assertEqual(result[0].values_by_age, {FEUDAL: 1, CASTLE: 2, IMPERIAL: 4})
        self.assertEqual((result[1].attribute, result[1].values_by_age[CASTLE]), ("bonus_damage", 1.23))
        self.assertEqual(result[2].targets.unit_ids, (1, 2, 6, 8))
        self.assertEqual((result[2].op, result[2].values_by_age[IMPERIAL]), ("add", 16))
        self.assertEqual(result[3].attribute, "reload_time")
        self.assertEqual(result[3].values_by_age, {FEUDAL: .8, CASTLE: .8, IMPERIAL: .8})
        self.assertEqual(result[4].targets.unit_ids, (4,))
        self.assertEqual(result[5].targets.unit_ids, (5,))
        self.assertEqual(result[6].condition.versus_group, "buildings")
        self.assertEqual(result[7].condition.versus_group, "Ranged Soldiers")
        self.assertEqual(result[8].armor_class, 3)
        self.assertEqual((result[9].attribute, result[9].op, result[9].condition.upgrade_only), ("cost", "set", True))
        self.assertEqual(result[9].values_by_age[DARK], 0)
        self.assertEqual((result[10].direction, result[10].values_by_age[DARK]), ("received", .8))
        self.assertEqual((result[11].attribute, result[11].values_by_age[DARK]), ("hp", 1.8))
        self.assertEqual((result[12].attribute, result[12].op), ("train_time", "mul"))
        self.assertTrue(all(row.status == "described" and row.sources[0].family == "strings" for row in result))
        counts = coverage(catalog)["Aland"]
        self.assertEqual((counts["lines"], counts["interpreted"], counts["added"]), (12, 12, 7))
        self.assertEqual(result, effects_v2("Aland", catalog))
        descriptions, total, interpreted = effects_extended("Alias", catalog)
        self.assertEqual((total, interpreted), (12, 12))
        self.assertEqual([row["kind"] for row in descriptions],
                         ["attack", "bonus_dealt", "hp_flat", "attack_speed", "attack_speed", "attack_speed",
                          "attack", "attack", "armor", "free_upgrade", "bonus_received", "hp", "train_speed"])
        self.assertEqual(descriptions[5]["values_by_age"], dict.fromkeys(AGES, 30))
        self.assertEqual(descriptions[5]["target_text"], "Siege Weapons")
        self.assertEqual(descriptions[8]["damage"], "pierce")
        self.assertEqual(descriptions[9]["target_text"], "Copper Rider-line")
        self.assertEqual(descriptions[10]["values_by_age"], dict.fromkeys(AGES, -20))
        self.assertEqual(descriptions[11]["values_by_age"], dict.fromkeys(AGES, 80))
        self.assertEqual(effects_extended(None, catalog), ([], 0, 0))
        self.assertEqual(effects_extended("Aland", catalog), (descriptions, total, interpreted))

    def test_v2_reports_rejection_reasons(self):
        catalog = effect_catalog("• Copper Ward +4 range<br>• Copper Guard +1/3 HP starting in Feudal Age<br>"
                                 "• Copper Guards gather +12% faster<br>• Copper Guard +4 range and +5 HP")
        counts = coverage(catalog)["Aland"]
        self.assertEqual(counts["interpreted"], 0)
        self.assertEqual(counts["reasons"], {"ambiguous_target": 1, "unsupported_shape": 2, "non_combat": 1})

    def test_v2_effect_ids_remain_stable_through_civ_aliases(self):
        catalog = effect_catalog("• Copper Guard +4 range")
        self.assertEqual(effects_v2("Alias", catalog), effects_v2("Aland", catalog))
