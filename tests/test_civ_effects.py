"""Las descripciones y el árbol de CI-0 son sintéticos."""

import unittest

from rtslab.analysis.civ_effects import CIV_EFFECTS_VERSION, effects, value_at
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
        self.assertEqual((CIV_EFFECTS_VERSION, total, interpreted), (1, 3, 3))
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
