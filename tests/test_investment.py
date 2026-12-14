"""Pruebas de inversión nominal con un catálogo completamente sintético."""

from copy import deepcopy
from typing import Any
import unittest

from rtslab.analysis import investment as inv
from rtslab.knowledge.catalog import Catalog


def resources(food=0, wood=0, gold=0, stone=0):
    return dict(food=food, wood=wood, gold=gold, stone=stone)


def make_catalog(verified=None):
    data = {
        "build": 7,
        "entities": {
            "unit": {
                "1": dict(name="Villager", cost=resources(5)),
                "2": dict(name="Synthetic Unit"),
                "3": dict(name="Knight", cost=resources(6, 0, 7)),
                "4": dict(name="Monk", cost=resources(gold=9)),
                "6": dict(cost=resources(1, 1, 1, 1)),
            },
            "building": {"10": dict(name="House", cost=resources(wood=3))},
            "tech": {
                "5": dict(name="Loom", cost=resources(2, 0, 1)),
                "8": dict(cost=None, conflicts=["cost"]),
                "9": dict(cost=resources()),
                "101": dict(name="Feudal Age", cost=resources(50)),
            },
        },
        "civs": {"Aland": {"unit": [1, 3], "building": [10], "tech": [5, 101]}},
    }
    return Catalog(data, dict(source="synthetic", commit="abc123abc123", schema=3), verified or {})


def order(kind, ident, t_ms=0, seq=0, player=1, **fields):
    return dict(kind=kind, id=ident, player=player, t_ms=t_ms, seq=seq, **fields)


class ValueOrderTests(unittest.TestCase):
    def setUp(self):
        self.catalog = make_catalog()

    def assert_shape(self, result):
        self.assertEqual(set(result), {
            "status", "reason", "name", "category", "unit_cost", "cost_status", "quantity",
            "quantity_per_building", "total", "total_per_building", "availability", "catalog_id",
            "modifiers_applied", "evidence",
        })
        self.assertIs(result["modifiers_applied"], False)
        self.assertEqual(result["evidence"], "estimated")

    def assert_unpriced(self, result, status):
        self.assert_shape(result)
        self.assertEqual(result["status"], status)
        for field in ("unit_cost", "cost_status", "quantity", "quantity_per_building", "total", "total_per_building"):
            self.assertIsNone(result[field], field)

    def test_priced_quantities_and_totals(self):
        cases = (
            (dict(kind="unit", id=1, amount=3, building_ids=[100]), 3, 3, resources(5)),
            (dict(kind="unit", id=3, amount=2, building_ids=[100, 101, 102]), 2, 6, resources(6, 0, 7)),
            (dict(kind="unit", id=1, building_ids=[100, 100]), 1, 1, resources(5)),
            (dict(kind="unit", id=1), 1, 1, resources(5)),
            (dict(kind="tech", id=5, amount=5, building_ids=[100, 101]), 1, 1, resources(2, 0, 1)),
            (dict(kind="building", id=10, amount=None, building_ids=[100, 101]), 1, 1, resources(wood=3)),
            (dict(kind="tech", id=9), 1, 1, resources()),
        )
        for command, quantity, alternative, cost in cases:
            with self.subTest(command=command):
                result = inv.value_order(command, self.catalog, "ok")
                self.assert_shape(result)
                self.assertEqual(result["status"], "priced")
                self.assertIsNone(result["reason"])
                self.assertEqual(result["cost_status"], "source")
                self.assertEqual(result["unit_cost"], cost)
                self.assertEqual((result["quantity"], result["quantity_per_building"]), (quantity, alternative))
                self.assertEqual(result["total"], {key: value * quantity for key, value in cost.items()})
                self.assertEqual(result["total_per_building"], {key: value * alternative for key, value in cost.items()})

    def test_unavailable_cost_precedes_invalid_amount(self):
        for kind, ident, status, name, category in (
            ("unit", 999, "unknown_id", None, "unclassified_unit"),
            ("unit", None, "unknown_id", None, "unclassified_unit"),
            ("unit", 2, "unknown_field", "Synthetic Unit", "military_unit"),
            ("tech", 8, "conflict", None, "technology"),
        ):
            with self.subTest(kind=kind, ident=ident):
                result = inv.value_order(dict(kind=kind, id=ident, amount=0), self.catalog, "ok", "Aland")
                self.assert_unpriced(result, status)
                self.assertIsNone(result["reason"])
                self.assertEqual((result["name"], result["category"], result["catalog_id"]),
                                 (name, category, self.catalog.id))
                self.assertEqual(result["availability"], "unknown" if status == "unknown_id" else "not_listed")

    def test_invalid_amount(self):
        for amount in (0, -1, None, "2", True, 1.5):
            with self.subTest(amount=amount):
                result = inv.value_order(dict(kind="unit", id=1, amount=amount), self.catalog, "ok", "Aland")
                self.assert_unpriced(result, "invalid_amount")
                self.assertEqual((result["name"], result["category"], result["availability"]),
                                 ("Villager", "economic_unit", "available"))

    def test_no_catalog(self):
        for state in ("unsupported_build", "not_imported", "invalid", "no_build"):
            with self.subTest(state=state):
                result = inv.value_order(dict(kind="unit", id=1, amount=False), None, state)
                self.assert_unpriced(result, "no_catalog")
                self.assertEqual(result["reason"], state)
                self.assertEqual(result["availability"], "unknown")
                for field in ("name", "category", "catalog_id"):
                    self.assertIsNone(result[field])

    def test_cost_overrides(self):
        command = dict(kind="unit", id=1)
        for cost, status in (
            (resources(4, 3, 2, 1), "verified_game"), (resources(wood=5), "verified_replay"),
        ):
            with self.subTest(status=status):
                fact = dict(kind="unit", id=1, field="cost", value=cost, status=status)
                result = inv.value_order(command, make_catalog(dict(facts=[fact])), "ok")
                self.assertEqual(result["status"], "priced")
                self.assertEqual(result["cost_status"], status)
                self.assertEqual(result["total"], cost)

    def test_malformed_cost_overrides(self):
        for cost in (dict(food=1, wood=2, gold=3), dict(resources(), extra=1),
                     resources(food=-1), resources(food=True), dict(resources(), food=1.0), [1, 2, 3, 4]):
            with self.subTest(cost=cost):
                fact = dict(kind="unit", id=1, field="cost", value=cost, status="verified_game")
                result = inv.value_order(dict(kind="unit", id=1), make_catalog(dict(facts=[fact])), "ok")
                self.assert_unpriced(result, "unknown_field")

    def test_availability_is_informative(self):
        for ident, civ, availability in ((1, "Aland", "available"), (4, "Aland", "not_listed"),
                                         (1, None, "unknown")):
            with self.subTest(ident=ident, civ=civ):
                result = inv.value_order(dict(kind="unit", id=ident), self.catalog, "ok", civ)
                self.assertEqual((result["availability"], result["status"]), (availability, "priced"))

    def test_categories(self):
        for kind, ident, name, category in (
            ("unit", 1, "Villager", "economic_unit"), ("unit", 3, "Knight", "military_unit"),
            ("unit", 4, "Monk", "support_unit"), ("unit", 6, None, "unclassified_unit"),
            ("tech", 101, "Feudal Age", "age_up"), ("tech", 5, "Loom", "technology"),
            ("tech", 9, None, "technology"), ("building", 10, "House", "building"),
        ):
            with self.subTest(kind=kind, ident=ident):
                result = inv.value_order(dict(kind=kind, id=ident), self.catalog, "ok")
                self.assertEqual((result["name"], result["category"]), (name, category))

    def test_input_and_result_are_isolated(self):
        building_ids = [100, 101]
        command = dict(kind="unit", id=1, amount=2, building_ids=building_ids, extra=[0])
        original = deepcopy(command)
        result = inv.value_order(command, self.catalog, "ok")
        self.assertEqual(command, original)
        expected = deepcopy(result)
        for field in ("unit_cost", "total", "total_per_building"):
            result[field]["food"] = 100
        building_ids.append(102)
        self.assertEqual(inv.value_order(original, self.catalog, "ok"), expected)

    def test_unknown_kind_is_rejected_even_without_catalog(self):
        for catalog in (self.catalog, None):
            with self.assertRaises(ValueError):
                inv.value_order(dict(kind="army", id=1), catalog, "ok")


class SummarizeTests(unittest.TestCase):
    def setUp(self):
        self.catalog = make_catalog()

    def summarize(self, orders, civs=None, arrivals=None):
        return inv.summarize(orders, self.catalog, "ok", civs=civs or {}, age_arrivals=arrivals or {})

    def test_tech_charged_at_last_order_including_age_up(self):
        orders = [order("tech", 5, 20, 2), order("tech", 5, 5, 0),
                  order("tech", 101, 30, 3), order("tech", 101, 8, 1)]
        player = self.summarize(orders, arrivals={1: {"Feudal Age": 20}})["players"][1]
        self.assertEqual(player["orders"], dict(raw=4, deduplicated=2, repeated_tech=2,
                                               repeated_building=0, multi_building_unit_orders=0))
        views = player["views"]
        self.assertEqual(player["coverage"]["by_kind"]["tech"], dict(orders=4, valued=4, excluded={}))
        self.assertEqual(views["principal"], views["amount_per_building"])
        self.assertEqual(views["principal"]["timeline"], [dict(t_ms=20, **resources(2, 0, 1)),
                                                          dict(t_ms=30, **resources(52, 0, 1))])
        self.assertEqual(views["principal"]["by_age"]["Dark Age"], resources())
        self.assertEqual(views["principal"]["by_age"]["Feudal Age"], resources(52, 0, 1))
        self.assertEqual(views["raw_orders"]["by_age"]["Dark Age"], resources(52, 0, 1))
        self.assertEqual(views["raw_orders"]["total"], resources(104, 0, 2))

    def test_building_charged_at_first_order_with_same_position(self):
        orders = [order("building", 10, 25, 1, x=0, y=0), order("building", 10, 5, 0, x=0, y=0),
                  order("building", 10, 30, 2, x=1, y=0), order("building", 10, 35, 3, x=0),
                  order("building", 10, 40, 4, x=0), order("building", 10, 45, 5, y=0),
                  order("building", 10, 50, 6, y=0)]
        player = self.summarize(orders, arrivals={1: {"Feudal Age": 20}})["players"][1]
        self.assertEqual(player["orders"], dict(raw=7, deduplicated=6, repeated_tech=0,
                                               repeated_building=1, multi_building_unit_orders=0))
        views = player["views"]
        self.assertEqual(views["principal"], views["amount_per_building"])
        self.assertEqual([point["t_ms"] for point in views["principal"]["timeline"]], [5, 30, 35, 40, 45, 50])
        self.assertEqual(views["principal"]["by_age"]["Dark Age"], resources(wood=3))
        self.assertEqual(views["principal"]["total"], resources(wood=18))
        self.assertEqual(views["raw_orders"]["total"], resources(wood=21))

    def test_units_are_never_deduplicated_and_only_alternative_scales(self):
        orders = [order("unit", 3, 10, seq, amount=2, building_ids=[100, 101, 100]) for seq in (0, 1)]
        orders.append(order("unit", 1, 20, 2, building_ids=[100, 100]))
        player = self.summarize(orders)["players"][1]
        self.assertEqual(player["orders"], dict(raw=3, deduplicated=3, repeated_tech=0,
                                               repeated_building=0, multi_building_unit_orders=2))
        views = player["views"]
        self.assertEqual(views["principal"], views["raw_orders"])
        self.assertEqual(views["principal"]["total"], resources(29, 0, 28))
        self.assertEqual(views["amount_per_building"]["total"], resources(53, 0, 56))

    def test_category_timelines_only_include_charges_for_their_category(self):
        orders = [order("unit", 3, 10, 0, building_ids=[100, 101]), order("unit", 3, 10, 1),
                  order("building", 10, 15, 2), order("unit", 2, 16, 3),
                  order("unit", 3, 20, 4), order("tech", 9, 20, 5)]
        views = self.summarize(orders)["players"][1]["views"]
        for name, view in views.items():
            with self.subTest(view=name):
                timelines = view["timeline_by_category"]
                self.assertEqual(tuple(timelines), inv.CATEGORIES)
                extra = int(name == "amount_per_building")
                self.assertEqual(timelines["military_unit"], [
                    dict(t_ms=10, **resources(6 * (2 + extra), gold=7 * (2 + extra))),
                    dict(t_ms=20, **resources(6 * (3 + extra), gold=7 * (3 + extra))),
                ])
                self.assertEqual(timelines["building"], [dict(t_ms=15, **resources(wood=3))])
                self.assertEqual(timelines["technology"], [dict(t_ms=20, **resources())])
                self.assertEqual(timelines["economic_unit"], [])
                for category, timeline in timelines.items():
                    self.assertEqual({r: timeline[-1][r] for r in inv.RESOURCES} if timeline else resources(),
                                     view["by_category"][category])

    def test_ages_and_nonstandard_start(self):
        orders = [order("unit", 1, time, seq) for seq, time in enumerate((9, 10, 19, 20, 29, 30, 31))]
        orders += [order("unit", 1, 19, 7, player=2), order("unit", 1, 20, 8, player=2),
                   order("unit", 1, 50, 9, player=3)]
        arrivals = {1: {"Imperial Age": 30, "Feudal Age": 10, "Castle Age": 20}, 2: {"Castle Age": 20}}
        players = self.summarize(orders, arrivals=arrivals)["players"]
        self.assertEqual(players[1]["views"]["principal"]["by_age"], {
            "Dark Age": resources(5), "Feudal Age": resources(10), "Castle Age": resources(10),
            "Imperial Age": resources(10), "undetermined": resources(),
        })
        self.assertEqual(players[2]["views"]["principal"]["by_age"], {
            "Dark Age": resources(), "Feudal Age": resources(), "Castle Age": resources(5),
            "Imperial Age": resources(), "undetermined": resources(5),
        })
        self.assertEqual(players[3]["views"]["principal"]["by_age"]["Dark Age"], resources(5))

    def test_category_age_and_timeline_totals_agree(self):
        orders = [order("unit", 1, 10, 0), order("unit", 3, 10, 1), order("unit", 4, 20, 2),
                  order("unit", 6, 20, 3), order("building", 10, 20, 4), order("tech", 5, 20, 5),
                  order("tech", 101, 30, 6)]
        player = self.summarize(orders, arrivals={1: {"Feudal Age": 20}})["players"][1]
        categories = dict(economic_unit=resources(5), military_unit=resources(6, 0, 7),
                          support_unit=resources(gold=9), unclassified_unit=resources(1, 1, 1, 1),
                          building=resources(wood=3), technology=resources(2, 0, 1), age_up=resources(50))
        for name, view in player["views"].items():
            with self.subTest(view=name):
                self.assertEqual(view["by_category"], categories)
                self.assertEqual(view["timeline"], [dict(t_ms=10, **resources(11, 0, 7)),
                                                    dict(t_ms=20, **resources(14, 4, 18, 1)),
                                                    dict(t_ms=30, **resources(64, 4, 18, 1))])
                for resource in inv.RESOURCES:
                    total = view["total"][resource]
                    self.assertEqual(total, sum(row[resource] for row in view["by_category"].values()))
                    self.assertEqual(total, sum(row[resource] for row in view["by_age"].values()))
                    self.assertEqual(total, view["timeline"][-1][resource])
                for age, by_category in view["by_age_category"].items():
                    for category in categories:
                        charged_age = "Dark Age" if category in ("economic_unit", "military_unit") else "Feudal Age"
                        self.assertEqual(by_category[category], categories[category] if age == charged_age else resources())

    def test_cumulative_at_boundaries_and_empty_timeline(self):
        player = self.summarize([order("unit", 1, 10, 1), order("tech", 5, 20, 2)])["players"][1]
        timeline = player["views"]["principal"]["timeline"]
        for time, expected in ((0, resources()), (10, resources(5)), (19, resources(5)),
                               (20, resources(7, 0, 1)), (99, resources(7, 0, 1))):
            self.assertEqual(inv.cumulative_at(timeline, time), expected)
        self.assertEqual(inv.cumulative_at([], 99), resources())

    def test_coverage_counts_raw_orders_and_excludes_unpriced(self):
        orders = [order("unit", 4, 10, 0), order("unit", 2, 20, 1), order("unit", 2, 30, 2),
                  order("tech", 8, 40, 3), order("unit", 1, 50, 4, amount=0),
                  order("unit", 999, 60, 5), order("unit", None, 70, 6)]
        player = self.summarize(orders, civs={1: "Aland"})["players"][1]
        self.assertEqual(player["coverage"], dict(
            by_kind={
                "unit": dict(orders=6, valued=1, excluded=dict(unknown_field=2, invalid_amount=1, unknown_id=2)),
                "tech": dict(orders=1, valued=0, excluded=dict(conflict=1)),
                "building": dict(orders=0, valued=0, excluded={}),
            },
            ratio=1 / 7, partial=True,
            unknown_ids=[["tech", 8], ["unit", 2], ["unit", 999], ["unit", None]], not_listed_valued=1,
        ))
        for view in player["views"].values():
            self.assertEqual(view["total"], resources(gold=9))
            self.assertEqual(view["timeline"], [dict(t_ms=10, **resources(gold=9))])

    def test_no_catalog_preserves_counts_and_coverage(self):
        orders = [order("unit", 4, 10, 0, building_ids=[1, 2]), order("tech", 8, 20, 1),
                  order("tech", 8, 30, 2)]
        result = inv.summarize(orders, None, "no_build", civs={1: "Aland", 2: None}, age_arrivals={})
        self.assertEqual((result["status"], result["reason"]), ("no_catalog", "no_build"))
        self.assertIsNone(result["provenance"]["catalog_id"])
        player, empty = result["players"][1], result["players"][2]
        self.assertEqual(player["orders"], dict(raw=3, deduplicated=2, repeated_tech=1,
                                               repeated_building=0, multi_building_unit_orders=1))
        self.assertEqual(player["coverage"], dict(
            by_kind={
                "unit": dict(orders=1, valued=0, excluded=dict(no_catalog=1)),
                "tech": dict(orders=2, valued=0, excluded=dict(no_catalog=2)),
                "building": dict(orders=0, valued=0, excluded={}),
            }, ratio=0.0, partial=True, unknown_ids=[], not_listed_valued=0,
        ))
        self.assertIsNone(player["views"])
        self.assertIsNone(empty["views"])
        self.assertIsNone(empty["coverage"]["ratio"])
        self.assertIs(empty["coverage"]["partial"], True)

    def test_participants_are_separate_and_order_input_is_independent(self):
        orders = [order("tech", 5, 10, 3, player=1), order("tech", 5, 10, 1, player=2),
                  order("building", 10, 11, 3, player=2, x=0, y=0),
                  order("building", 10, 11, 4, player=3, x=0, y=0),
                  order("unit", 3, 29, 5, player=3), order("tech", 5, 10, 2, player=1)]
        civs = {1: "Aland", 2: "Aland", 4: None}
        result = self.summarize(orders, civs=civs)
        self.assertEqual(result, self.summarize(reversed(orders), civs=civs))
        self.assertEqual(set(result), {"status", "reason", "measure", "evidence", "provenance", "players"})
        self.assertEqual(set(result["players"]), {1, 2, 3, 4})
        for player, total in enumerate((resources(2, 0, 1), resources(2, 3, 1), resources(6, 3, 7), resources()), 1):
            participant = result["players"][player]
            self.assertEqual(set(participant), {"civ", "orders", "coverage", "views"})
            self.assertEqual(participant["civ"], civs.get(player))
            self.assertEqual(participant["views"]["principal"]["total"], total)
            self.assertEqual(participant["coverage"]["ratio"], 1.0 if player < 4 else None)
            self.assertIs(participant["coverage"]["partial"], False)
        for view in result["players"][4]["views"].values():
            self.assertEqual(view["timeline"], [])
            self.assertEqual(view["total"], resources())
            self.assertTrue(all(row == resources() for row in view["by_age"].values()))
            self.assertTrue(all(row == resources() for row in view["by_category"].values()))
            self.assertTrue(all(row == resources() for age in view["by_age_category"].values() for row in age.values()))

    def test_invalid_order_coordinates_in_time_or_player(self):
        for field in ("player", "t_ms", "seq"):
            for value in (None, True, 1.0, "1"):
                command: dict[str, Any] = order("unit", 1)
                if value is None:
                    del command[field]
                else:
                    command[field] = value
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    self.summarize([command])
        with self.assertRaises(ValueError):
            self.summarize([order("unit", 1, t_ms=-1)])

    def test_provenance_and_notes(self):
        result = self.summarize([])
        self.assertEqual((result["status"], result["reason"], result["measure"], result["evidence"]),
                         ("ok", None, "nominal_base_ordered", "estimated"))
        provenance = result["provenance"]
        self.assertEqual({key: value for key, value in provenance.items() if key != "notes"}, dict(
            catalog_id="7/synthetic@abc123abc123/s3+l2", modifiers_applied=False, principal_scenario="amount_total",
            alternative_scenario="amount_per_building", amount_rule_evidence="sage_build_175278",
            algorithm_version=1, classification_version=1,
        ))
        self.assertIs(provenance["modifiers_applied"], False)
        self.assertIsInstance(provenance["notes"], list)
        notes = " ".join(provenance["notes"])
        for phrase in ("Inversión nominal ordenada", "gasto efectivo", "costes base", "bonificaciones de civilización",
                       "de equipo", "amount_per_building", "escenario de sensibilidad", "máximo", "intervalo",
                       "amount = total", "175278", "otros builds", "amount > 1", "cancelaciones", "rechazos",
                       "reembolsos", "tecnología", "última orden", "edificio", "posición", "primera",
                       "unidades", "raw_orders", "inicio no estándar"):
            self.assertIn(phrase, notes)
