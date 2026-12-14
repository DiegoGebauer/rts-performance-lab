import unittest

from rtslab.analysis.progression import PROGRESSION_ALGORITHM_VERSION, summarize
from rtslab.knowledge.catalog import Catalog
from rtslab.knowledge.refdata import obj, tech


def root():
    return dict(status="available", requires={})


def step(prior, age=None):
    return dict(status="requires_research", requires=dict(kind="unit", id=prior), upgrade_step=True, age=age)


def order(kind, ident, t_ms, *, player=1, seq=1, amount=1):
    return dict(kind=kind, id=ident, player=player, t_ms=t_ms, seq=seq, amount=amount)


class ProgressionTests(unittest.TestCase):
    def setUp(self):
        self.rules = {
            "Demo": {"unit": {"473": step(77, "Imperial Age"), "74": root(),
                              "77": step(75, "Castle Age"), "75": step(74, "Feudal Age"),
                              "448": root(), "546": step(448)}},
            "Short": {"unit": {"74": root(), "75": step(74), "77": step(75)}},
            "Variant": {"unit": {"74": root(), "75": step(74), "77": step(75),
                                 "567": step(77), "473": dict(status="not_available")}},
            "Empty": {"unit": {"74": root()}},
        }
        units = {"74": {"name": "Militia"}, "75": {"name": "Man-at-Arms"}, "77": {"name": "Long Swordsman"},
                 "473": {"name": "Two-Handed Swordsman"}, "567": {}, "448": {"name": "Scout Cavalry"}, "546": {}}
        self.upgrade_techs = {str(unit): {"id": technology} for unit, technology in
                              ((75, 222), (77, 207), (473, 217), (567, 264), (546, 254))}
        civs = {**dict.fromkeys(self.rules), "Without Tree": {"unit": [74], "tech": [], "building": []}}
        self.data = dict(build=1, entities=dict(unit=units, tech={}, building={}),
                         rules=self.rules, civs=civs, upgrade_techs=self.upgrade_techs)
        self.catalog = self.make_catalog()

    def make_catalog(self, schema=3):
        return Catalog(self.data, dict(source="synthetic", commit="0" * 12, schema=schema),
                       dict(civ_names={"Demo Alias": "Demo"}))

    def test_steps_activity_and_repeated_orders(self):
        result = summarize([
            order("tech", 207, 2_400_000), order("tech", 222, 720_001), order("unit", 75, 700_000, amount=4),
            order("unit", 74, 300_000, amount=3), order("tech", 222, 680_000),
            order("unit", 448, 300_000, seq=0, amount=2), order("unit", 74, 310_000, amount=1),
        ], self.catalog, {1: "Demo Alias"})
        self.assertEqual(PROGRESSION_ALGORITHM_VERSION, 2)
        self.assertEqual(self.catalog.lines("Demo Alias"), {74: [(1, 75), (2, 77), (3, 473)], 448: [(1, 546)]})
        self.assertEqual(result[0]["status"], "ready")
        scout, militia = result[0]["lines"]
        self.assertEqual((scout["root_unit_id"], militia["root_unit_id"]), (448, 74))
        self.assertEqual(militia["name"], "Militia")
        self.assertEqual(militia["evidence"], "reconstructed")
        self.assertEqual(militia["units_ordered"], 8)
        self.assertEqual(militia["ordered_units"], [obj(74), obj(75)])
        first, late, unordered = militia["steps"]
        self.assertEqual(first, dict(position=1, unit_id=75, unit="Man-at-Arms", tech_id=222, tech=tech(222),
                                     age="Feudal Age", ordered_s=[680.0, 720.001], evidence="observed"))
        self.assertEqual(late, dict(position=2, unit_id=77, unit="Long Swordsman", tech_id=207, tech=tech(207),
                                    age="Castle Age", ordered_s=[2400.0], evidence="observed"))
        self.assertEqual((unordered["ordered_s"], unordered["evidence"]), ([], "unknown"))

    def test_civ_variants_and_civ_without_a_listed_step(self):
        orders = [order("unit", 74, 300_000), order("unit", 74, 310_000, player=2),
                  order("tech", 264, 400_000, player=2), order("tech", 217, 500_000)]
        short, variant = summarize(orders, self.catalog, {1: "Short", 2: "Variant"})
        self.assertEqual([step["unit_id"] for step in short["lines"][0]["steps"]], [75, 77])
        final = variant["lines"][0]["steps"][-1]
        self.assertEqual((final["position"], final["unit_id"], final["ordered_s"]), (3, 567, [400.0]))
        self.assertIsNone(final["age"])
        self.assertEqual(final["unit"], obj(567))

    def test_missing_rules_or_technology_and_legacy_schema(self):
        self.rules["Demo"]["unit"]["546"].pop("requires")
        self.upgrade_techs.pop("75")
        self.assertEqual(self.catalog.lines("Demo"), {74: [(1, 75), (2, 77), (3, 473)]})
        only_missing = [order("tech", 222, 300_000), order("unit", 546, 400_000)]
        self.assertEqual(summarize(only_missing, self.catalog, {1: "Demo"})[0]["lines"], [])
        with_units = only_missing + [order("unit", 75, 410_000, amount=4)]
        line, = summarize(with_units, self.catalog, {1: "Demo"})[0]["lines"]
        self.assertEqual([step["position"] for step in line["steps"]], [2, 3])
        self.assertEqual((line["units_ordered"], line["ordered_units"]), (4, [obj(75)]))
        self.assertIsNone(self.make_catalog(schema=2).lines("Demo"))

    def test_unknown_ids_and_civs_are_distinct_from_empty(self):
        orders = [order("unit", 9999, 200), order("unit", None, 210),
                  order("tech", 9999, 220), order("tech", None, 230)]
        self.assertIsNone(self.catalog.lines("Unlisted"))
        self.assertEqual(self.catalog.lines("Empty"), {})
        result = summarize(orders, self.catalog, {1: "Demo", 2: "Empty", 3: "Unlisted", 4: None})
        self.assertEqual([(p["status"], p["lines"]) for p in result],
                         [("ready", []), ("ready", []), ("unknown_civ", []), ("unknown_civ", [])])

    def test_listed_civ_without_rules_is_unknown(self):
        self.assertIsNone(self.catalog.lines("Without Tree"))
        participant, = summarize([order("unit", 74, 200)], self.catalog, {1: "Without Tree"})
        self.assertEqual((participant["status"], participant["lines"]), ("unknown_civ", []))

    def test_tech_only_line_and_unit_only_line(self):
        orders = [order("tech", 254, 1300), order("unit", 74, 1500, amount=2)]
        scout, militia = summarize(orders, self.catalog, {1: "Demo"})[0]["lines"]
        self.assertEqual((scout["units_ordered"], scout["ordered_units"]), (0, []))
        self.assertEqual(scout["steps"][0]["ordered_s"], [1.3])
        self.assertEqual(militia["units_ordered"], 2)
        self.assertTrue(all(step["evidence"] == "unknown" for step in militia["steps"]))
