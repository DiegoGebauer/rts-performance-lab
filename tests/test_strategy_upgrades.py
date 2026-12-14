"""Mejoras militares de S1 sobre un catálogo creado con el importador real de K1.

El importador solo nombra las tecnologías que tienen un nodo `Tech`. Las mejoras de unidad figuran como
nodos `Unit`, así que quedan con `name = null`, igual que en el catálogo del build 188329.
"""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
import unittest

from rtslab.analysis.progression import summarize
from rtslab.analysis.strategy import classify
from rtslab.knowledge import aoe2techtree
from rtslab.knowledge.catalog import Catalog


MILITIA, MAN_AT_ARMS, ARCHER, CROSSBOWMAN = 74, 75, 4, 24
VARIANT, OTHER_ROOT, OTHER_UNIT = 9075, 2550, 2552
MAA_TECH, CROSSBOW_TECH, VARIANT_TECH, OTHER_TECH, CASTLE_AGE = 222, 100, 9222, 1351, 102
UPGRADES = {MAN_AT_ARMS: MAA_TECH, CROSSBOWMAN: CROSSBOW_TECH, VARIANT: VARIANT_TECH, OTHER_UNIT: OTHER_TECH}


def node(kind, ident, name, status="ResearchedCompleted", link: int | None = 12,
         relation: str | None = "BuildingNonTech") -> dict[str, Any]:
    return dict(use_type=kind, node_id=ident, name=name, age_id=2, node_status=status, building_id=12,
                link_id=link, link_node_type=relation)


def upgraded(ident, name, prior, status="ResearchRequired"):
    return node("Unit", ident, name, status, link=prior, relation="Unit")


militia = node("Unit", MILITIA, "Militia")
archer = node("Unit", ARCHER, "Archer")
age = node("Tech", CASTLE_AGE, "Castle Age", relation="BuildingTech")
TREES = {
    "Full": [age, militia, upgraded(MAN_AT_ARMS, "Man-at-Arms", MILITIA),
             archer, upgraded(CROSSBOWMAN, "Crossbowman", ARCHER)],
    # Sin las dos mejoras y con otra línea en el lugar de la milicia.
    "Lacks": [age, militia, upgraded(MAN_AT_ARMS, "Man-at-Arms", MILITIA, "NotAvailable"),
              archer, upgraded(CROSSBOWMAN, "Crossbowman", ARCHER, "NotAvailable"),
              node("Unit", OTHER_ROOT, "Champi Scout"), upgraded(OTHER_UNIT, "Champi Warrior", OTHER_ROOT)],
    # Otra unidad con el mismo nombre y su propia tecnología sustituye a la estándar.
    "Variant": [age, militia, upgraded(MAN_AT_ARMS, "Man-at-Arms", MILITIA, "NotAvailable"),
                upgraded(VARIANT, "Man-at-Arms", MILITIA)],
    # Man-at-Arms sin enlace con Militia y Crossbowman fuera del árbol: el catálogo no permite saberlo.
    "Broken": [age, militia, node("Unit", MAN_AT_ARMS, "Man-at-Arms", link=None, relation=None), archer],
}


def imported_catalog(root, trees_by_civ=TREES, upgrades=UPGRADES):
    trees = root / "data" / "trees"
    trees.mkdir(parents=True)
    entities = {"Unit": {}, "Building": {}, "Tech": {}}
    civs = {}
    for civ, nodes in trees_by_civ.items():
        listed = civs[civ] = {kind: [] for kind in entities}
        for item in nodes:
            kind, ident = item["use_type"], item["node_id"]
            entities[kind][str(ident)] = {"Cost": {"Food": 1}}
            if item["node_status"] != "NotAvailable":
                listed[kind].append(ident)
        (trees / f"{civ}.json").write_text(json.dumps(dict(units_techs=nodes, buildings=[])), encoding="utf8")
    for tech in upgrades.values():
        entities["Tech"][str(tech)] = {"Cost": {"Food": 1}, "internal_name": f"internal {tech}"}
    entities["unit_upgrades"] = {str(unit): dict(ID=tech, Cost={"Food": 1}) for unit, tech in upgrades.items()}
    (root / "data" / "data.json").write_text(json.dumps(dict(data=entities, civs=civs)), encoding="utf8")
    data, _ = aoe2techtree.build(root, 7)
    return Catalog(data, dict(source="aoe2techtree", commit="abc123abc123", schema=data["schema"]), {})


def unit(ident, t_s, amount=1):
    return dict(player=1, kind="unit", id=ident, t_ms=t_s * 1000, seq=t_s, amount=amount)


def tech(ident, t_s):
    return dict(player=1, kind="tech", id=ident, t_ms=t_s * 1000, seq=t_s)


class ImportedUpgradeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with TemporaryDirectory() as directory:
            cls.catalog = imported_catalog(Path(directory))

    def read(self, orders, civ="Full", level="opening"):
        report = classify(orders, self.catalog, "ok", players=[dict(player=1, civ=civ), dict(player=2, civ=civ)],
                          age_arrivals={1: {"Feudal Age": 600_000, "Castle Age": 1_200_000}},
                          map_name="Arabia", usable=True)
        return report["participants"][0][level]

    def labels(self, orders, civ="Full", level="opening"):
        return {item["id"].split(".")[1] for item in self.read(orders, civ, level)["labels"]}

    def signal_times(self, orders, signal, level="opening"):
        return [item["t_s"] for item in self.read(orders, level=level)["evidence"] if item["signal"] == signal]

    def test_upgrade_techs_arrive_without_name(self):
        for ident in UPGRADES.values():
            self.assertIsNone(self.catalog.fact("tech", ident, "name").value, ident)

    def test_man_at_arms_order_decides_the_opening(self):
        militia_orders = [unit(MILITIA, 620, 2)]
        self.assertEqual(self.labels([*militia_orders, tech(MAA_TECH, 610)]), {"maa"})
        self.assertEqual(self.labels(militia_orders), {"militia_line"})

    def test_dark_age_militia_followed_by_man_at_arms(self):
        opening = self.read([unit(MILITIA, 500, 3), tech(MAA_TECH, 610), unit(MILITIA, 650, 2)])
        self.assertEqual(opening["status"], "classified")
        self.assertEqual({item["id"] for item in opening["labels"]}, {"opening.maa"})
        self.assertTrue(any(item["signal"] == "dark_militia" and item["rule_id"] == "opening.maa"
                            for item in opening["evidence"]))
        # Consta la orden, no que la mejora terminara.
        self.assertEqual(opening["execution"], "not_evaluated")
        self.assertIn(dict(rule_id="opening.maa", signal="man_at_arms", value=True, threshold=True, t_s=610,
                           supports="for", evidence="observed"), opening["evidence"])

    def test_repeated_and_late_upgrade_orders(self):
        orders = [unit(MILITIA, 620, 2), tech(MAA_TECH, 610)]
        repeated = [*orders, tech(MAA_TECH, 660)]
        self.assertEqual(self.labels(repeated), {"maa"})
        self.assertEqual(self.signal_times(repeated, "man_at_arms"), [610])
        late = [unit(MILITIA, 620, 2), tech(CASTLE_AGE, 640), tech(MAA_TECH, 700)]
        self.assertNotIn("maa", self.labels(late))

    def test_crossbowman_order_keeps_the_transition_criteria(self):
        def crossbows(*orders):
            return "crossbows" in self.labels(list(orders), level="transition")

        self.assertTrue(crossbows(unit(ARCHER, 1210), tech(CROSSBOW_TECH, 1220)))
        self.assertTrue(crossbows(tech(CROSSBOW_TECH, 1220)))
        self.assertFalse(crossbows(unit(ARCHER, 1210, 3)))
        self.assertTrue(crossbows(unit(ARCHER, 1210, 4)))
        self.assertFalse(crossbows(tech(CROSSBOW_TECH, 1199)))

    def test_civ_without_the_upgrades(self):
        orders = [unit(MILITIA, 620, 2), tech(MAA_TECH, 610), tech(OTHER_TECH, 615)]
        self.assertEqual(self.labels(orders, "Lacks"), {"militia_line"})
        self.assertEqual(self.labels([tech(CROSSBOW_TECH, 1220)], "Lacks", "transition"), set())

    def test_variant_upgrade_of_the_same_line(self):
        militia_orders = [unit(MILITIA, 620, 2)]
        self.assertEqual(self.labels([*militia_orders, tech(VARIANT_TECH, 610)], "Variant"), {"maa"})
        self.assertEqual(self.labels([*militia_orders, tech(MAA_TECH, 610)], "Variant"), {"militia_line"})

    def test_incomplete_line_neither_confirms_nor_denies(self):
        militia_orders = [unit(MILITIA, 620, 2)]
        for orders in (militia_orders, [*militia_orders, tech(MAA_TECH, 610)]):
            opening = self.read(orders, "Broken")
            self.assertEqual((opening["status"], opening["labels"]), ("insufficient_signals", []))
        self.assertEqual(self.labels([tech(CROSSBOW_TECH, 1220)], "Broken", "transition"), set())

    def test_regional_and_unique_steps_from_the_importer(self):
        first, second, third, unique, elite, variant, variant_elite, unrelated = range(9200, 9208)
        eagle, eagle_warrior = 9208, 9209
        champi = node("Unit", first, "Champi Scout", link=None, relation="Unit")
        regional = node("Unit", second, "Champi Warrior", link=first, relation="RegionalUnit")
        elite_regional = node("Unit", third, "Elite Champi Warrior", link=second, relation="RegionalUnit")
        uniques = [
            node("Unit", unique, "Synthetic Guard", link=None, relation="Unit"),
            node("Unit", elite, "Elite Synthetic Guard", link=unique, relation="UniqueUnit"),
            node("Unit", variant, "Synthetic Guard", link=None, relation="Unit"),
            dict(node("Unit", variant_elite, "Elite Synthetic Guard", link=variant, relation="UniqueUnit"), building_id=82),
        ]
        ordinary = [militia, upgraded(MAN_AT_ARMS, "Man-at-Arms", MILITIA),
                    node("Unit", 77, "Long Swordsman", link=MAN_AT_ARMS, relation="UnitUpgrade")]
        archery = [archer, node("Building", 87, "Archery Range", link=None, relation=None)]
        eagles = [node("Unit", eagle, "Eagle Scout", link=None, relation="Unit"),
                  node("Unit", eagle_warrior, "Eagle Warrior", link=eagle, relation="RegionalUnit")]
        trees = {"Full": [*ordinary, *archery, champi, regional, dict(regional, building_id=82), elite_regional,
                          *uniques, *eagles, node("Unit", unrelated, "Synthetic Rider", link=first, relation="RegionalUnit")],
                 "Lacks": [champi, dict(regional, node_status="NotAvailable"), elite_regional]}
        upgrades = {second: 9300, third: 9301, elite: 9302, variant_elite: 9302, eagle_warrior: 9303,
                    MAN_AT_ARMS: MAA_TECH, 77: 207}
        with TemporaryDirectory() as directory:
            self.catalog = imported_catalog(Path(directory), trees, upgrades)
        cat = self.catalog
        self.assertIsNone(cat.requires("Full", "unit", second))
        self.assertEqual(cat.line_root("Full", third), first)
        self.assertIsNone(cat.line_root("Full", unrelated))
        self.assertIsNone(cat.line_root("Lacks", third))
        self.assertEqual(cat.lines("Full"), {
            first: [(1, second), (2, third)], unique: [(1, elite)], variant: [(1, variant_elite)],
            MILITIA: [(1, MAN_AT_ARMS), (2, 77)], eagle: [(1, eagle_warrior)],
        })
        self.assertEqual(cat.lines("Lacks"), {})

        champi_orders = [unit(first, 510, 2)]
        self.assertEqual(self.labels(champi_orders), {"champi"})
        mixed = self.read([*champi_orders, unit(ARCHER, 650, 2),
                           dict(kind="building", id=87, player=1, t_ms=615000, seq=615)])
        self.assertEqual(mixed["status"], "mixed")
        self.assertEqual({label["id"] for label in mixed["labels"]}, {"opening.champi", "opening.archers"})
        self.assertEqual(self.labels([unit(eagle_warrior, 650, 2)]), {"eagles"})
        self.assertEqual(self.labels([unit(unrelated, 650, 2)]), {"other_military"})

        orders = [unit(first, 500, 3), tech(9300, 610), unit(second, 610, 4) | {"seq": 611},
                  tech(9301, 1400), unit(first, 1410, 5),
                  unit(unique, 1300), unit(variant, 1301, 2), tech(9302, 1350)]
        champi_line, guard_line = summarize(orders, cat, {1: "Full"}, 1800)[0]["lines"]
        self.assertEqual([s["units_ordered"] for s in champi_line["segments"]], [3, 4, 5])
        self.assertEqual(champi_line["units_ordered"], 12)
        self.assertEqual(champi_line["variant_breakdown"], "not_estimated")
        self.assertEqual(guard_line["units_ordered"], 3)
        self.assertEqual(guard_line["segments"][1]["after_tech"], "Elite Synthetic Guard")


if __name__ == "__main__":
    unittest.main()
