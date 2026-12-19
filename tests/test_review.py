"""Contrato del Coach con órdenes, tiempos y catálogo completamente sintéticos."""

import ast
from copy import deepcopy
from pathlib import Path
from typing import Any
import unittest
from unittest.mock import patch

from rtslab.analysis.counters import COUNTERS, CounterOption, Matchup
from rtslab.analysis.investment import summarize
from rtslab.analysis.review import REVIEW_ALGORITHM_VERSION, _comparable_idle, review
from rtslab.analysis.review_rules import CHECK_VERDICTS, DEFAULT_THRESHOLDS, REVIEW_RULES_VERSION, RULES
from rtslab.analysis.strategy import classify
from rtslab.knowledge.catalog import Catalog
from tests.test_investment import order, resources


DARK = "Dark Age"
FEUDAL = "Feudal Age"
CASTLE = "Castle Age"
IMPERIAL = "Imperial Age"
ARCHER, SKIRM, KNIGHT, SCOUT, VILLAGER, SPEAR, PIKE = 4, 7, 38, 448, 83, 93, 358
FLETCHING, BLOODLINES, PIKEMAN = 199, 435, 197


def synthetic_catalog() -> Catalog:
    units = {
        ARCHER: ("Archer", FEUDAL, resources(wood=25, gold=45)),
        SKIRM: ("Skirmisher", FEUDAL, resources(food=25, wood=35)),
        KNIGHT: ("Knight", CASTLE, resources(food=60, gold=75)),
        SCOUT: ("Scout Cavalry", FEUDAL, resources(food=80)),
        VILLAGER: ("Villager", "Dark Age", resources(food=50)),
        SPEAR: ("Spearman", FEUDAL, resources(food=35, wood=25)),
        PIKE: ("Pikeman", CASTLE, resources(food=35, wood=25)),
    }
    techs = {
        FLETCHING: ("Fletching", FEUDAL, resources(food=100, gold=50)),
        BLOODLINES: ("Bloodlines", FEUDAL, resources(food=150, gold=100)),
        PIKEMAN: ("Pikeman", CASTLE, resources(food=160, gold=90)),
    }
    buildings = {
        87: ("Archery Range", FEUDAL, resources(wood=175)),
        101: ("Stable", FEUDAL, resources(wood=175)),
    }
    rows = dict(unit=units, building=buildings, tech=techs)
    entities = {kind: {str(ident): dict(name=name, cost=cost) for ident, (name, _, cost) in entries.items()}
                for kind, entries in rows.items()}
    rules: dict[str, dict[str, dict[str, Any]]] = {
        kind: {str(ident): dict(status="available", age=age, requires=dict(kind="building", id=87))
               for ident, (_, age, _) in entries.items()} for kind, entries in rows.items()
    }
    rules["unit"][str(PIKE)].update(status="requires_research", requires=dict(kind="unit", id=SPEAR),
                                   upgrade_step=True)
    return Catalog(dict(build=7, entities=entities, civs={"Aland": {kind: list(items) for kind, items in rows.items()}},
                        rules={"Aland": rules}, upgrade_techs={str(PIKE): dict(id=PIKEMAN)}),
                   dict(source="synthetic", commit="abc123abc123", schema=3), {})


def unit(ident, time, amount=1, player=1):
    return order("unit", ident, time * 1000, seq=time, player=player, amount=amount)


def recalculated(facts: dict[str, Any]) -> dict[str, Any]:
    arrivals = {player: {age: round(times["arrival_s"] * 1000) for age, times in ages.items()
                         if times.get("arrival_s") is not None} for player, ages in facts["ages"].items()}
    facts["investment"] = summarize(facts["orders"], facts["catalog"], facts["catalog_state"],
                                    civs={p["player"]: p["civ"] for p in facts["players"]}, age_arrivals=arrivals)
    facts["strategy"] = classify(facts["orders"], facts["catalog"], facts["catalog_state"], usable=True,
                                 players=facts["players"], age_arrivals=arrivals, map_name=facts["map_name"],
                                 investment=facts["investment"], duration_s=facts["duration_s"])
    return facts


def idle_row(seconds, *, comparable=True, n_tcs: int | None = 1):
    return dict(idle_s=seconds, comparable=comparable, issues=[], n_tcs=n_tcs)


def synthetic_facts() -> dict[str, Any]:
    def timing(click, arrival):
        return {"click_s": click, "arrival_s": arrival}

    return recalculated(dict(
        players=[dict(player=i, civ="Aland", team=None) for i in (1, 2)],
        me=1, duel_confirmed=True, map_name="Arabia", duration_s=1700,
        ages={1: {FEUDAL: timing(490, 600), CASTLE: timing(1070, 1230)},
              2: {FEUDAL: timing(550, 660), CASTLE: timing(1150, 1310)}},
        orders=[order("building", 87, 620000, seq=620, player=1),
                unit(ARCHER, 650, 8), unit(SKIRM, 800, 2),
                order("tech", FLETCHING, 820000, seq=820, player=1), unit(KNIGHT, 1400, 8),
                order("building", 87, 700000, seq=700, player=2),
                unit(ARCHER, 720, 4, player=2), unit(VILLAGER, 730, 10, player=2)],
        idle_tc={1: {FEUDAL: idle_row(110)}, 2: {FEUDAL: idle_row(20)}},
        catalog=synthetic_catalog(), catalog_state="ok",
    ))


def entries(report, id_):
    return [item for item in report["findings"] if item["id"] == id_]


def add_catalog_row(catalog, kind, ident, name, age, **rule):
    catalog.data["entities"][kind][str(ident)] = {"name": name}
    catalog.data["rules"]["Aland"][kind][str(ident)] = dict(
        {"status": "available", "age": age, "requires": {"kind": "building", "id": 87}}, **rule)


def extended_catalog(text):
    base = synthetic_catalog()
    stats = {"unit": {str(SKIRM): {"armours": [{"Class": 38}]}}}
    data: dict[str, Any] = dict(base.data, civ_texts={"Aland": text}, stats=stats, objects={}, modifiers={})
    return Catalog(data,
                   dict(base.manifest, schema=4, catalog_sha256="a" * 64), {})


def selected(report, section):
    return [report["findings"][priority - 1] for priority in report[section]]


class CoachFiveTests(unittest.TestCase):
    def setUp(self):
        self.facts: dict[str, Any] = dict(
            players=[dict(player=i, civ="Aland", team=i) for i in (1, 2)],
            me=1, duel_confirmed=True, complete=True, duration_s=1000,
            ages={1: {FEUDAL: dict(click_s=490, arrival_s=600)},
                  2: {FEUDAL: dict(click_s=600, arrival_s=700)}},
            orders=[], catalog=synthetic_catalog(), catalog_state="ok",
        )

    def findings(self, rule, **changes):
        return entries(review(dict(self.facts, **changes)), "finding." + rule)

    def test_short_feudal_win_has_strengths_and_no_forced_improvement(self):
        self.facts.update(winner=1, duration_s=665, orders=[unit(ARCHER, 635, 3)],
                          ages={1: {FEUDAL: dict(arrival_s=600)}},
                          idle_tc={1: {DARK: idle_row(0), FEUDAL: idle_row(10)}})
        report = review(self.facts)
        hit, = selected(report, "strengths")
        self.assertEqual(hit["id"], "finding.villager_production_steady")
        self.assertEqual(entries(report, "finding.age_followthrough"), [])
        for block in ("improvements", "strategic", "practice"):
            self.assertEqual(report[block], [])
        self.assertEqual(review(dict(self.facts, winner=2)), report)

    def test_victory_with_timely_upgrade_and_no_pending_upgrades(self):
        self.facts.update(winner=1, duration_s=1050,
                          orders=[unit(ARCHER, 620, 8), order("tech", FLETCHING, 675000)])
        report = review(self.facts)
        self.assertEqual({item["id"] for item in selected(report, "strengths")},
                         {"finding.age_window", "finding.line_upgrade_on_time"})
        self.assertEqual(entries(report, "finding.line_upgrade_not_ordered"), [])
        self.assertEqual(report["improvements"], [])

    def test_followthrough_slow_absent_intermediate_and_unclassified(self):
        check = "age_followthrough"
        self.facts["orders"] = [unit(ARCHER, 720), unit(SKIRM, 719, player=2)]
        slow, = self.findings(check)
        self.assertEqual((slow["verdict"], slow["params"]["delay_s"], slow["params"]["rival_delay_s"]),
                         ("improvement", 120, 19))
        self.assertEqual(self.findings(check, orders=[unit(ARCHER, 719)]), [])
        self.assertEqual(self.findings(check, orders=[unit(999999, 610), unit(ARCHER, 630)]), [])
        self.assertEqual(self.findings(check, orders=[unit(ARCHER, 645), unit(999999, 650)]), [])
        absent, = self.findings(check, orders=[unit(VILLAGER, 635)], duration_s=720)
        self.assertEqual((absent["verdict"], absent["params"]["delay_s"], absent["params"]["elapsed_s"]),
                         ("improvement", None, 120))
        self.assertEqual(self.findings(check, orders=[], duration_s=719), [])
        self.assertEqual(self.findings(check, complete=False), [])
        self.assertEqual(self.findings(check, orders=None), [])

    def test_followthrough_castle_counts_tc_and_excludes_house_and_advances(self):
        self.facts["ages"][1][CASTLE] = dict(arrival_s=800)
        catalog = self.facts["catalog"]
        add_catalog_row(catalog, "building", 5100, "House", DARK)
        add_catalog_row(catalog, "building", 5101, "Town Center", DARK)
        add_catalog_row(catalog, "tech", 6100, IMPERIAL, CASTLE)
        self.facts["orders"] = [
            order("building", 5100, 810000), order("tech", 6100, 815000),
            unit(VILLAGER, 818, 5), order("building", 5101, 820000),
        ]
        castle, = [item for item in self.findings("age_followthrough") if item["params"]["age"] == CASTLE]
        self.assertEqual((castle["params"]["first_name"], castle["params"]["delay_s"], castle["verdict"]),
                         ("Town Center", 20, "strength"))

    def test_age_window_military_expansion_empty_and_context(self):
        self.facts["duration_s"] = 718
        check = "age_window"
        self.facts["orders"] = [unit(ARCHER, t, 2) for t in range(610, 660, 10)] + [unit(SKIRM, 700, 5)]
        hit, = self.findings(check)
        self.assertEqual((hit["verdict"], hit["theme"], hit["params"]["gap_s"]), ("strength", "timing", 100))
        self.assertEqual(hit["params"]["orders"], [dict(t_s=t, name="Archer", amount=2) for t in range(610, 650, 10)])
        rival, = self.findings(check, me=2)
        self.assertEqual((rival["verdict"], rival["params"]["user_side"]), ("context", "later"))
        add_catalog_row(self.facts["catalog"], "building", 5101, "Town Center", DARK)
        expansion, = self.findings(check, orders=[order("building", 5101, 625000)])
        self.assertEqual((expansion["verdict"], expansion["params"]["use"]), ("context", "expansion"))
        # Una ventana de Feudal sin militar no se señala; la misma en Castle, sí.
        self.assertEqual(self.findings(check, orders=[unit(SKIRM, 700, 5), unit(VILLAGER, 621, 5)]), [])
        castle_ages = {player: dict(rows, **{CASTLE: dict(arrival_s=seconds)})
                       for (player, rows), seconds in zip(self.facts["ages"].items(), (800, 900))}
        idle, = [item for item in self.findings(check, orders=[], ages=castle_ages, duration_s=1000)
                 if item["params"]["age"] == CASTLE]
        self.assertEqual((idle["verdict"], idle["params"]["use"]), ("improvement", "none"))
        tech, = self.findings(check, orders=[order("tech", FLETCHING, 650000)])
        self.assertEqual((tech["verdict"], tech["params"]["orders"][0]["name"]), ("strength", "Fletching"))
        self.assertEqual(self.findings(check, orders=[unit(99999, 630)]), [])
        self.assertEqual(self.findings(check, duel_confirmed=False), [])
        self.facts["ages"][2][FEUDAL]["arrival_s"] = 689
        self.assertEqual(self.findings(check, orders=[]), [])
        self.facts["ages"][2][FEUDAL]["arrival_s"] = 659
        self.assertEqual(self.findings(check), [])

    def test_age_window_displaces_same_age_click_when_timing_is_selected(self):
        self.facts["strategy"] = synthetic_facts()["strategy"]
        self.facts["orders"] = [unit(ARCHER, 650, 5), unit(ARCHER, 702, 4, player=2)]
        report = review(self.facts)
        hits = entries(report, "finding.age_click_gap")
        self.assertEqual(hits[0]["verdict"], "strength")
        self.assertEqual([item["id"] for item in selected(report, "strengths")], ["finding.age_window"])

    def test_click_verdict_counts_requested_villagers_before_each_click(self):
        self.facts["strategy"] = synthetic_facts()["strategy"]
        self.facts["orders"] = [unit(VILLAGER, 450, 4), unit(VILLAGER, 490, 9), unit(VILLAGER, 580, 4, player=2)]
        earlier, = self.findings("age_click_gap")
        self.assertEqual((earlier["verdict"], earlier["params"]["villagers_at_click"]), ("strength", [4, 4]))
        later, = self.findings("age_click_gap", me=2)
        self.assertEqual(later["verdict"], "improvement")
        self.facts["orders"].append(unit(VILLAGER, 500, 1, player=2))
        neutral, = self.findings("age_click_gap")
        self.assertEqual((neutral["verdict"], neutral["params"]["villagers_at_click"]), ("context", [4, 5]))
        unknown, = self.findings("age_click_gap", orders=None)
        self.assertEqual((unknown["verdict"], unknown["params"]["villagers_at_click"]), ("context", [None, None]))

    def test_upgrades_next_step_then_exact_catalog_names_and_cap(self):
        self.facts["ages"][1][CASTLE] = dict(arrival_s=800)
        self.facts.update(duration_s=1100, orders=[unit(ARCHER, 825, 9)])
        catalog = self.facts["catalog"]
        add_catalog_row(catalog, "unit", 5002, "Copper Crossbow", CASTLE, status="requires_research",
                        requires=dict(kind="unit", id=ARCHER), upgrade_step=True)
        add_catalog_row(catalog, "tech", 6001, "Copper Crossbow Drill", CASTLE, requires=dict(kind="unit", id=ARCHER))
        add_catalog_row(catalog, "tech", 6002, "Bodkin Arrow", CASTLE)
        add_catalog_row(catalog, "tech", 6003, "Ballistics", CASTLE)
        catalog.data["upgrade_techs"]["5002"] = {"id": 6001}
        miss, = self.findings("line_upgrade_not_ordered")
        self.assertEqual([item["tech_name"] for item in miss["params"]["missing"]],
                         ["Copper Crossbow Drill", "Fletching", "Bodkin Arrow"])
        self.facts["orders"].extend([order("tech", 6001, 890000), order("tech", FLETCHING, 720000)])
        miss, = self.findings("line_upgrade_not_ordered")
        self.assertEqual([item["tech_id"] for item in miss["params"]["missing"]], [6002, 6003])
        timed, = self.findings("line_upgrade_on_time")
        self.assertEqual(timed["params"], dict(line="archer", line_units=9, tech_id=6001,
                                              tech_name="Copper Crossbow Drill", age=CASTLE,
                                              ordered_s=890, after_arrival_s=90))
        self.assertEqual(self.findings("line_upgrade_on_time", orders=[unit(ARCHER, 825, 9),
                                                                     order("tech", 6001, 891000)]), [])
        self.assertEqual(self.findings("line_upgrade_on_time", orders=[unit(ARCHER, 825, 5),
                                                                     order("tech", 6001, 890000)]), [])
        repeated, = self.findings("line_upgrade_on_time", orders=[
            unit(ARCHER, 825, 9), order("tech", 6001, 799000), order("tech", 6001, 890000),
        ])
        self.assertEqual(repeated["params"]["ordered_s"], 890)
        self.assertEqual(self.findings("line_upgrade_not_ordered", me=2), [])

    def test_counter_option_uses_quantity_availability_age_research_and_ci(self):
        self.facts["catalog"] = extended_catalog(
            "• Skirmishers +17% HP, +12 carry capacity in Feudal Age<br>"
            "• Skirmishers cost -10% food<br>• Skirmishers +3 line of sight<br>"
            "• Skirmishers +5 attack vs. Copper Guards")
        self.facts["orders"] = [unit(ARCHER, 750, 6, player=2), unit(VILLAGER, 760, 6),
                                order("tech", FLETCHING, 640000)]
        check = "counter_option"
        item, = self.findings(check)
        self.assertEqual((item["type"], item["theme"], item["verdict"]), ("hypothesis", "matchup", "improvement"))
        self.assertEqual(item["params"]["opposing_units"], 6)
        options = {row["unit_id"]: row for row in item["params"]["options"]}
        self.assertEqual(options[SKIRM], dict(unit_id=SKIRM, unit_name="Skirmisher", age=FEUDAL,
                                             required_tech_name=None, civ_effects=[
                                                 dict(kind="hp", damage=None, value=17, target_text="Skirmishers")],
                                             available_from_s=600))
        self.assertNotIn(KNIGHT, options)
        report = review(self.facts)
        self.assertNotIn("civ_effects_partial", report["limits"])
        practice = next(item for item in selected(report, "practice") if item["params"]["habit"] == "prepare_counter")
        self.assertEqual(practice["params"]["options"], item["params"]["options"])
        self.assertEqual(self.findings(check, orders=[unit(ARCHER, 750, 5, player=2)]), [])
        # Espejo: el usuario hace la misma línea que el rival.
        self.assertEqual(self.findings(check, orders=[*self.facts["orders"], unit(ARCHER, 770, 4)]), [])
        self.assertEqual(self.findings(check, me=None), [])
        self.assertEqual(self.findings(check, orders=[*self.facts["orders"], unit(SKIRM, 950)]), [])
        late, = self.findings("counter_late", orders=[*self.facts["orders"], unit(SKIRM, 950)])
        self.assertEqual(late["params"]["delay_s"], 200)
        self.facts["ages"][2][CASTLE] = dict(arrival_s=800)
        self.facts["orders"].append(unit(ARCHER, 850, 6, player=2))
        self.assertEqual(len(self.findings(check)), 1)
        self.facts["orders"].pop()
        self.facts["orders"].append(unit(SKIRM, 950))
        self.assertEqual(self.findings(check), [])
        self.facts["orders"].pop()
        self.facts["orders"].append(unit(KNIGHT, 850, 6, player=2))
        self.assertEqual([item["params"]["opposing_line"] for item in self.findings(check)], ["archer"])
        self.facts["ages"][1][CASTLE] = dict(arrival_s=800)
        self.facts["duration_s"] = 1100
        self.facts["orders"].append(order("tech", PIKEMAN, 880000))
        options = [item["params"]["options"] for item in self.findings(check)
                   if item["params"]["opposing_line"] == "knight"]
        self.assertEqual(options, [[dict(unit_id=PIKE, unit_name="Pikeman", age=CASTLE,
                                         required_tech_name="Pikeman", civ_effects=[], available_from_s=800)]])
        data: dict[str, Any] = self.facts["catalog"].data
        data["civs"]["Aland"]["tech"].remove(PIKEMAN)
        data["rules"]["Aland"]["tech"][str(PIKEMAN)]["status"] = "not_available"
        self.assertFalse(any(item["params"]["opposing_line"] == "knight" for item in self.findings(check)))

    def test_early_military_gap_ignores_economy_and_support_and_respects_fc(self):
        add_catalog_row(self.facts["catalog"], "unit", 5051, "Missionary", CASTLE)
        self.facts["orders"] = [unit(VILLAGER, 400, 3), unit(5051, 610),
                                unit(ARCHER, 800), unit(SKIRM, 710, player=2)]
        first, = self.findings("early_military_gap")
        self.assertEqual(first["params"], dict(first_s=[800, 710], first_name=["Archer", "Skirmisher"],
                                               gap_s=90, user_side="later"))
        self.assertEqual(first["verdict"], "improvement")
        self.assertEqual(self.findings("early_military_gap", orders=[unit(ARCHER, 799), unit(SKIRM, 710, player=2)]), [])
        self.assertEqual(self.findings("early_military_gap", orders=[unit(99999, 740), *self.facts["orders"]]), [])
        self.assertEqual(self.findings("early_military_gap", duel_confirmed=False), [])
        strategy = synthetic_facts()["strategy"]
        strategy["participants"][0]["opening"].update(status="classified", labels=[dict(id="opening.drush_fc")])
        fc, = self.findings("early_military_gap", strategy=strategy)
        self.assertEqual(fc["verdict"], "context")
        self.facts["ages"][1][CASTLE] = dict(click_s=900, arrival_s=None)
        later_game, = self.findings("early_military_gap")
        self.assertEqual(later_game["verdict"], "context")

    def test_steady_tc_needs_both_comparable_ages_and_keeps_unknown_opponent(self):
        self.facts["idle_tc"] = {1: {DARK: idle_row(0), FEUDAL: idle_row(30)}, 2: {DARK: idle_row(1)}}
        steady, = self.findings("villager_production_steady")
        self.assertEqual(steady["params"], dict(ages=[DARK, FEUDAL], idle_tc_s={DARK: 0, FEUDAL: 30},
                                               opponent_idle_tc_s=None))
        self.facts["idle_tc"][2][FEUDAL] = idle_row(8)
        steady, = self.findings("villager_production_steady")
        self.assertEqual(steady["params"]["opponent_idle_tc_s"], {DARK: 1, FEUDAL: 8})
        self.facts["idle_tc"][1][FEUDAL] = idle_row(30.1)
        self.assertEqual(self.findings("villager_production_steady"), [])
        self.facts["idle_tc"][1][FEUDAL] = idle_row(1, comparable=False)
        self.assertEqual(self.findings("villager_production_steady"), [])
        self.assertEqual(self.findings("villager_production_steady", me=None), [])

    def test_civ_edges_rank_ordered_amounts_exclude_versus_and_bound_ages(self):
        self.facts["catalog"] = extended_catalog(
            "• Archers +3 attack in Castle Age<br>• Archers +5% HP in Feudal Age<br>"
            "• Skirmishers +8 range in Feudal Age<br>• Archers +2 pierce armor<br>"
            "• Archers +9 attack vs. Copper Patrol<br>• Archers train +12% faster<br>"
            "• Rewrites the wind<br>")
        self.facts["orders"] = [unit(ARCHER, 590, 3), unit(ARCHER, 630, 8), unit(SKIRM, 645, 6),
                                unit(ARCHER, 750, 4, player=2), unit(SKIRM, 770, 2, player=2)]
        report = review(self.facts)
        edges = entries(report, "finding.civ_edge")
        own = [item["params"] for item in edges if item["players"] == [1]]
        rival = [item["params"] for item in edges if item["players"] == [2]]
        self.assertEqual({(item["kind"], item["units"]) for item in own}, {("armor", 11), ("hp", 8)})
        self.assertEqual({(item["kind"], item["units"]) for item in rival}, {("armor", 4), ("hp", 4)})
        self.assertTrue(all(item["evidence"] == "estimated" and item["verdict"] == "context" for item in edges))
        self.assertIn("civ_effects_partial", report["limits"])
        self.assertIn("civ_effects_described_only", report["limits"])
        self.assertNotIn("civ_specific_rules_not_modelled", report["limits"])
        self.assertEqual(self.findings("civ_edge", catalog=synthetic_catalog()), [])
        self.assertIn("civ_specific_rules_not_modelled", review(dict(self.facts, catalog=synthetic_catalog()))["limits"])

    def test_unused_civ_effect_requires_accessible_units_and_other_military_orders(self):
        self.facts["catalog"] = extended_catalog(
            "• Skirmishers +17% HP, +12 carry capacity in Feudal Age<br>• Knights +10 range in Castle Age")
        self.facts["orders"] = [unit(ARCHER, 620, 6)]
        item, = self.findings("civ_edge_unused")
        self.assertEqual((item["verdict"], item["params"]["unit_names"], item["params"]["other_units"]),
                         ("context", ["Skirmisher"], 6))
        self.assertEqual((item["params"]["kind"], item["params"]["value"]), ("hp", 17))
        self.assertEqual(self.findings("civ_edge_unused", orders=[unit(ARCHER, 620, 5)]), [])
        self.assertEqual(self.findings("civ_edge_unused", orders=[unit(VILLAGER, 620, 12)]), [])
        self.assertEqual(self.findings("civ_edge_unused", orders=[*self.facts["orders"], unit(SKIRM, 810)]), [])
        self.assertEqual(self.findings("civ_edge_unused", me=None), [])
        data: dict[str, Any] = self.facts["catalog"].data
        data["rules"]["Aland"]["unit"][str(SKIRM)]["status"] = "not_available"
        self.assertEqual(self.findings("civ_edge_unused"), [])

    def test_denied_uses_explicit_tree_status_and_resolves_name_per_player(self):
        self.facts["orders"] = [unit(ARCHER, 620, 6), unit(ARCHER, 720, 6, player=2)]
        rules = self.facts["catalog"].data["rules"]["Aland"]["tech"]
        self.assertEqual(self.findings("upgrade_denied"), [])
        self.facts["catalog"].data["civs"]["Aland"]["tech"].remove(FLETCHING)
        rules[str(FLETCHING)]["status"] = "not_available"
        hits = self.findings("upgrade_denied")
        self.assertEqual([item["params"]["player"] for item in hits], [1, 2])
        self.assertTrue(all(item["verdict"] == "context" and item["params"]["tech_names"] == ["Fletching"] for item in hits))
        self.assertEqual(self.findings("line_upgrade_not_ordered"), [])
        rules[str(FLETCHING)]["status"] = None
        self.assertEqual(self.findings("upgrade_denied"), [])

    def test_upgrade_without_rule_is_reported_and_can_be_a_requirement(self):
        self.facts["ages"][1][CASTLE] = dict(arrival_s=800)
        self.facts["ages"][2][CASTLE] = dict(arrival_s=900)
        catalog = self.facts["catalog"]
        del catalog.data["rules"]["Aland"]["tech"][str(PIKEMAN)]
        self.facts.update(duration_s=1200, orders=[unit(SPEAR, 810, 8), unit(KNIGHT, 910, 8, player=2)])
        miss, = self.findings("line_upgrade_not_ordered")
        self.assertEqual(miss["params"]["missing"], [
            dict(tech_id=PIKEMAN, tech_name="Pikeman", unlock_age=CASTLE),
        ])
        self.facts["orders"] = [unit(KNIGHT, 910, 8, player=2)]
        # La opción existe por árbol y edad aunque su mejora no se haya ordenado.
        counter, = self.findings("counter_option")
        self.assertEqual(counter["params"]["options"][0]["required_tech_name"], "Pikeman")
        add_catalog_row(catalog, "unit", 5901, "Copper Guard", CASTLE, status="requires_research",
                        requires=dict(kind="tech", id=PIKEMAN))
        self.facts["orders"].extend(unit(ident, 850) for ident in (ARCHER, SKIRM, SPEAR, SCOUT))
        window, = self.findings("age_window")
        self.assertIn(5901, {item["unit_id"] for item in window["params"]["tree_options"]})
        del catalog.data["rules"]["Aland"]["unit"][str(PIKE)]
        del catalog.data["civs"]["Aland"]["tech"]
        self.assertEqual(self.findings("counter_option"), [])
        self.assertEqual(self.findings("line_upgrade_not_ordered", orders=[unit(SPEAR, 810, 8)]), [])
        window, = self.findings("age_window")
        self.assertNotIn(5901, {item["unit_id"] for item in window["params"]["tree_options"]})

    def test_counter_accepts_the_upgrade_unit_via_its_tree_variant(self):
        catalog = self.facts["catalog"]
        add_catalog_row(catalog, "unit", 5908, "Pikeman", CASTLE, status="requires_research",
                        requires=dict(kind="unit", id=SPEAR), upgrade_step=True)
        catalog.data["upgrade_techs"]["5908"] = {"id": PIKEMAN}
        catalog.data["civs"]["Aland"]["unit"].remove(PIKE)
        del catalog.data["rules"]["Aland"]["unit"][str(PIKE)]
        del catalog.data["rules"]["Aland"]["tech"][str(PIKEMAN)]
        for player in (1, 2):
            self.facts["ages"][player][CASTLE] = dict(arrival_s=800)
        knight = unit(KNIGHT, 850, 8, player=2)
        pikeman = order("tech", PIKEMAN, 880000)
        self.facts["duration_s"] = 1060
        option, = self.findings("counter_option", orders=[knight, pikeman])
        self.assertEqual(option["params"]["options"][0]["unit_id"], PIKE)
        check, = self.findings("counter_check", orders=[knight, pikeman, unit(5908, 925)])
        self.assertEqual(check["params"]["options"][0]["required_tech_id"], PIKEMAN)
        self.assertEqual(self.findings("counter_option", orders=[knight, pikeman, unit(5908, 925)]), [])

    def test_age_window_tree_options_prioritize_bonuses_and_skip_unknown_or_ordered_units(self):
        catalog = extended_catalog("• Siege Weapons attack +11/+19% faster in Castle/Imperial Age")
        add_catalog_row(catalog, "unit", 5902, "Copper Engine", CASTLE)
        add_catalog_row(catalog, "unit", 5903, "Monk", CASTLE)
        add_catalog_row(catalog, "unit", 5904, "Copper Guard", CASTLE, status=None)
        add_catalog_row(catalog, "unit", 5905, "Copper Lancer", IMPERIAL)
        catalog.data["stats"]["unit"] = {"5902": {"armours": [{"Class": 20}]}}
        self.facts["ages"][1][CASTLE] = dict(arrival_s=800)
        self.facts["ages"][2][CASTLE] = dict(arrival_s=900)
        self.facts.update(catalog=catalog, orders=[unit(ARCHER, 850), unit(VILLAGER, 850), unit(5903, 850)])
        window, = self.findings("age_window")
        options = window["params"]["tree_options"]
        self.assertEqual([option["unit_id"] for option in options], [5902, SKIRM, SPEAR, SCOUT])
        self.assertEqual(options[0]["civ_effects"][0]["value"], 11)
        self.assertEqual(options[0]["age"], CASTLE)
        self.assertEqual(self.findings("age_window", orders=[unit(59999, 850)]), [])
        self.assertEqual(self.findings("age_window", catalog=None), [])
        self.assertNotIn("tree_options", self.findings("age_window", me=2)[0]["params"])
        catalog.data["rules"]["Aland"]["unit"].clear()
        window, = self.findings("age_window", orders=[])
        self.assertEqual(window["params"]["tree_options"], [])

    def test_rival_armor_compares_the_dominant_line_without_estimating_damage(self):
        catalog = extended_catalog("• Knights +4 melee armor in Castle Age")
        add_catalog_row(catalog, "unit", 5906, "Copper Engine", CASTLE)
        add_catalog_row(catalog, "unit", 5907, "Monk", CASTLE)
        catalog.data["stats"]["unit"] = {
            str(SPEAR): {"attacks": [{"Class": 4, "Amount": 4}]},
            str(PIKE): {"attacks": [{"Class": 3, "Amount": 3}, {"Class": 4, "Amount": 0}]},
            str(ARCHER): {"attacks": [{"Class": 3, "Amount": 4}]},
            str(KNIGHT): {"attacks": [{"Class": 3, "Amount": 2}, {"Class": 4, "Amount": 4}]},
            "5906": {"attacks": [{"Class": 20, "Amount": 5}]},
        }
        self.facts["ages"][1][CASTLE] = dict(arrival_s=800)
        self.facts["ages"][2][CASTLE] = dict(arrival_s=800)
        self.facts.update(catalog=catalog)
        rival = unit(KNIGHT, 880, 8, player=2)
        for orders, expected in (
            ([unit(SPEAR, 825, 8)], True),
            ([unit(ARCHER, 825, 8)], False),
            ([unit(SPEAR, 825, 8), unit(PIKE, 840)], False),
            ([unit(KNIGHT, 825, 8)], None),
            ([unit(SPEAR, 825, 8), unit(ARCHER, 830, 8)], None),
            ([unit(5906, 825, 8)], None),
            ([unit(5907, 825, 8)], None),
            ([unit(SPEAR, 799, 8)], None),
            ([], None),
        ):
            with self.subTest(orders=orders):
                facts = dict(self.facts, orders=[*orders, rival])
                report = review(facts)
                self.assertEqual(report, review(facts))
                edge, = [item for item in entries(report, "finding.civ_edge") if item["players"] == [2]]
                self.assertIs(edge["params"]["opposes_your_line_damage"], expected)
        self.assertEqual(self.findings("civ_edge", orders=[rival], catalog=None), [])
        self.assertEqual(self.findings("civ_edge", orders=[rival], duel_confirmed=False), [])
        own_edge, = self.findings("civ_edge", orders=[rival], me=2)
        self.assertNotIn("opposes_your_line_damage", own_edge["params"])

    def test_combat_abstention_limit_follows_findings(self):
        def check_params(value):
            if isinstance(value, dict):
                self.assertFalse(value.keys() & {"hits", "dps", "win", "kills", "casualties"})
                if "damage" in value:
                    self.assertIn(value["damage"], (None, "melee", "pierce"))
                for nested in value.values():
                    check_params(nested)
            elif isinstance(value, list):
                for nested in value:
                    check_params(nested)

        denial_catalog = synthetic_catalog()
        denial_catalog.data["civs"]["Aland"]["tech"].remove(FLETCHING)
        denial_catalog.data["rules"]["Aland"]["tech"][str(FLETCHING)]["status"] = "not_available"
        own_archers = [unit(ARCHER, 650, 8)]
        catalog = extended_catalog("• Archers +5% HP<br>• Skirmishers +2 melee armor")
        for available_catalog, orders, expected in (
            (catalog, own_archers, {"civ_edge", "civ_edge_unused"}),
            (denial_catalog, own_archers, {"upgrade_denied"}),
            (extended_catalog("• Skirmishers +2 melee armor"), [unit(ARCHER, 750, 8, player=2)], {"counter_option"}),
            (None, own_archers, set()),
        ):
            with self.subTest(expected=expected):
                report = review(dict(self.facts, catalog=available_catalog, orders=orders))
                related = {item["id"].removeprefix("finding.") for item in report["findings"]
                           if item["theme"] == "civ" or item["id"] == "finding.counter_option"}
                self.assertEqual(related, expected)
                self.assertEqual("combat_advantage_not_quantified" in report["limits"], bool(expected))
                for finding in report["findings"]:
                    check_params(finding["params"])


class CoachTimingTests(unittest.TestCase):
    def setUp(self):
        self.facts = synthetic_facts()
        self.facts["orders"] = [unit(ARCHER, 710, 2, player=2), unit(ARCHER, 750, 4, player=2)]
        self.facts["ages"][2][CASTLE] = dict(click_s=960, arrival_s=1120)

    def report(self, *own_orders, **changes):
        return review(dict(self.facts, **(dict(orders=[*self.facts["orders"], *own_orders]) | changes)))

    def counter(self, *own_orders, **changes):
        report = self.report(*own_orders, **changes)
        matchup, = report["matchups"]
        return report, matchup

    def test_matchup_states_and_exact_response_boundaries(self):
        responses = (
            (unit(SKIRM, 749), "already_ordered", "counter_option", "context"),
            (unit(SKIRM, 750), "answered", "counter_check", "strength"),
            (unit(SKIRM, 930), "answered", "counter_check", "strength"),
            (unit(SKIRM, 930.001), "late", "counter_late", "improvement"),
        )
        for order_, state, rule, verdict in responses:
            with self.subTest(state=state, time=order_["t_ms"]):
                report, matchup = self.counter(order_)
                self.assertEqual(matchup["status"], state)
                self.assertEqual(matchup["threat_s"], 750)
                self.assertEqual(matchup["ready_s"], 750)
                finding, = entries(report, f"finding.{rule}")
                self.assertEqual(finding["verdict"], verdict)
                if state == "already_ordered":
                    self.assertEqual(finding["params"]["prior_orders"][0]["last_t_s"], 749)
        report, matchup = self.counter(unit(ARCHER, 800, 9))
        self.assertEqual(matchup["status"], "composition")
        self.assertEqual(entries(report, "finding.counter_option"), [])
        for duration, state in ((929.999, "too_short"), (930, "not_ordered")):
            report, matchup = self.counter(duration_s=duration)
            self.assertEqual(matchup["status"], state)
            self.assertEqual(bool(entries(report, "finding.counter_option")), state == "not_ordered")

    def test_matchup_abstains_on_unknown_orders_history_age_or_tree(self):
        absent_amount = unit(VILLAGER, 901)
        del absent_amount["amount"]
        for orders, changes in (
            ([unit(99123, 870)], {}), ([absent_amount], {}), ([dict(unit(VILLAGER, 870), amount=None)], {}),
            ([], {"complete": False}), ([], {"ages": {2: self.facts["ages"][2]}}),
        ):
            with self.subTest(orders=orders, changes=changes):
                report, matchup = self.counter(*orders, **changes)
                self.assertEqual(matchup["status"], "unknown")
                self.assertFalse(entries(report, "finding.counter_option") or entries(report, "finding.counter_late"))
        with patch.dict(COUNTERS, archer=Matchup((CounterOption("synthetic", (99123,)),))):
            _, matchup = self.counter()
            self.assertEqual(matchup["status"], "unknown")
        report = self.report(orders=[unit(ARCHER, 750, 5, player=2), unit(SKIRM, 800)])
        self.assertEqual(report["matchups"], [])
        self.assertEqual(entries(report, "finding.counter_check")[0]["verdict"], "context")

    def test_estimated_ages_use_two_bounds_and_first_rival_window(self):
        def age(click, lo, hi):
            return dict(click_s=click, arrival_s=None, arrival_est_s=dict(lo=lo, hi=hi))

        self.facts["ages"] = {1: {FEUDAL: age(640, 770, 860)}, 2: {FEUDAL: age(560, 690, 780),
                               CASTLE: dict(arrival_s=1150)}}
        self.facts["orders"].append(unit(ARCHER, 1190, 10, player=2))
        report, matchup = self.counter(unit(SKIRM, 1040))
        self.assertEqual(matchup, dict(opposing_line="archer", status="answered", threat_s=750, ready_s=860,
                                       response_s=1040, age_basis="estimated", prior_units=0))
        report, matchup = self.counter(unit(SKIRM, 1041), unit(VILLAGER, 900, 4),
                                       order("tech", FLETCHING, 980000), order("building", 109, 924000))
        finding, = entries(report, "finding.counter_late")
        self.assertEqual(finding["evidence"], "estimated")
        self.assertEqual(finding["params"]["instead"], dict(units=[dict(name="Villager", amount=4)],
                         techs=["Fletching"], town_centers=1))
        self.assertEqual(finding["params"]["end_s"], 1041)
        report, _ = self.counter()
        self.assertEqual(entries(report, "finding.counter_option")[0]["params"]["end_s"], 1460)

    def test_late_upgrade_needs_delay_and_continued_orders(self):
        base = unit(ARCHER, 650, 8)
        cases = ((950, 6, 850, False), (950.001, 6, 850, True), (1100, 5, 850, False),
                 (1100, 8, 1100, False), (700, 8, 675, False))
        for at, amount, meanwhile, late in cases:
            with self.subTest(at=at, amount=amount, meanwhile=meanwhile):
                report = self.report(base, unit(ARCHER, meanwhile, amount), order("tech", FLETCHING, round(at * 1000)))
                self.assertEqual(bool(entries(report, "finding.line_upgrade_late")), late)

    def test_late_upgrade_requirement_and_interval(self):
        catalog = self.facts["catalog"]
        catalog.data["rules"]["Aland"]["tech"][str(FLETCHING)]["requires"] = dict(kind="tech", id=BLOODLINES)
        self.facts["ages"][1][FEUDAL] = dict(click_s=490, arrival_est_s=dict(lo=620, hi=710))
        base = [unit(ARCHER, 650, 8), unit(ARCHER, 890, 9), order("tech", FLETCHING, 1155000),
                order("tech", 213, 905000)]
        report = self.report(*base)
        self.assertEqual(entries(report, "finding.line_upgrade_late"), [])
        report = self.report(*base, order("tech", BLOODLINES, 800000))
        finding, = entries(report, "finding.line_upgrade_late")
        self.assertEqual((finding["type"], finding["evidence"], finding["section"]), ("fact", "estimated", "military"))
        self.assertEqual(finding["params"], dict(
            line="archer", tech_id=FLETCHING, tech_name="Fletching", age=FEUDAL, relevant_s=800,
            ordered_s=1155, delay_s=355, units_meanwhile=9, start_s=800, end_s=1155,
            techs_meanwhile=["Wheelbarrow"], age_basis="estimated"))
        actions = [item for item in report["findings"] if item["params"].get("finding_id") == finding["id"]]
        self.assertEqual({item["id"] for item in actions}, {"recommendation.practice_habit", "recommendation.review_window"})
        self.assertEqual(entries(self.report(*base, order("tech", BLOODLINES, 870000)), "finding.line_upgrade_late"), [])
        self.assertEqual(entries(self.report(*base, order("tech", BLOODLINES, 800000), complete=False),
                                 "finding.line_upgrade_late"), [])

    def test_age_window_shows_alternative_orders(self):
        report = self.report(unit(VILLAGER, 1370, 4), order("tech", BLOODLINES, 1390000),
                             ages={1: {FEUDAL: dict(arrival_s=610), CASTLE: dict(arrival_s=1200)},
                                   2: {FEUDAL: dict(arrival_s=630), CASTLE: dict(arrival_s=1420)}})
        finding, = entries(report, "finding.age_window")
        self.assertEqual(finding["verdict"], "improvement")
        self.assertEqual(finding["params"]["instead"], dict(units=[dict(name="Villager", amount=4)],
                         techs=["Bloodlines"], town_centers=0))

    def test_unit_upgrade_ignores_other_units_that_share_the_line(self):
        add_catalog_row(self.facts["catalog"], "unit", 5002, "Copper Crossbow", CASTLE, status="requires_research",
                        requires=dict(kind="unit", id=ARCHER), upgrade_step=True)
        add_catalog_row(self.facts["catalog"], "tech", 6001, "Copper Crossbow Drill", FEUDAL)
        self.facts["catalog"].data["upgrade_techs"]["5002"] = {"id": 6001}
        upgrade = order("tech", 6001, 1500000)
        with patch.dict("rtslab.analysis.review.LINE_BY_NAME", {"Archer": "shared", "Skirmisher": "shared"}):
            others = self.report(unit(ARCHER, 650, 2), unit(SKIRM, 660, 9), unit(SKIRM, 900, 9), upgrade)
            self.assertEqual(entries(others, "finding.line_upgrade_late"), [])
            own = self.report(unit(ARCHER, 650, 6), unit(ARCHER, 900, 7), upgrade)
            finding, = entries(own, "finding.line_upgrade_late")
            self.assertEqual(finding["params"]["units_meanwhile"], 7)

    def test_only_upgrade_with_most_continued_orders_is_reported_for_a_line(self):
        ballistics = 93
        add_catalog_row(self.facts["catalog"], "tech", ballistics, "Ballistics", CASTLE)
        report = self.report(
            unit(ARCHER, 650, 6), unit(ARCHER, 850, 6), order("tech", FLETCHING, 1100000),
            unit(ARCHER, 1330, 9), order("tech", ballistics, 1650000),
        )
        finding, = entries(report, "finding.line_upgrade_late")
        self.assertEqual((finding["params"]["tech_name"], finding["params"]["units_meanwhile"]), ("Ballistics", 9))

    def test_composition_that_already_answered_is_not_a_late_response(self):
        report, matchup = self.counter(unit(ARCHER, 800, 9), unit(SKIRM, 1000))
        self.assertEqual(matchup["status"], "composition")
        self.assertEqual(entries(report, "finding.counter_late"), [])

    def test_threat_count_is_the_count_at_that_time(self):
        report = self.report(unit(ARCHER, 800, 5, player=2))
        finding, = entries(report, "finding.counter_option")
        self.assertEqual((finding["params"]["threat_units"], finding["params"]["opposing_units"]), (6, 11))

    def test_missed_opportunities_stay_in_the_denominator(self):
        def status(report, id_):
            return next(row["status"] for row in report["checks"] if row["id"] == id_)

        unanswered = self.report()
        for rule in ("finding.counter_check", "finding.counter_late"):
            self.assertEqual(status(unanswered, rule), "clear")
        never_upgraded = self.report(unit(ARCHER, 650, 8))
        self.assertEqual(status(never_upgraded, "finding.line_upgrade_on_time"), "clear")

    def test_checks_follow_evaluation_and_match_findings(self):
        keys = {(id_, verdict) for id_, verdicts in CHECK_VERDICTS.items() for verdict in verdicts}
        for report in (self.report(unit(SKIRM, 930)), self.report(unit(SKIRM, 950)), self.report(),
                       self.report(orders=None, complete=False), self.report(duel_confirmed=False),
                       self.report(catalog=None, catalog_state="not_imported")):
            checks = {(row["id"], row["verdict"]): row["status"] for row in report["checks"]}
            self.assertEqual(set(checks), keys)
            self.assertEqual(len(report["checks"]), len(keys))
            self.assertEqual({key for key, status in checks.items() if status == "flagged"},
                             {(row["id"], row["verdict"]) for row in report["findings"]
                              if 1 in row["players"] and row["verdict"] in ("strength", "improvement")})
        for report, state in ((self.report(unit(SKIRM, 900)), "clear"),
                              (self.report(unit(99123, 900)), "insufficient"),
                              (self.report(duration_s=850), "no_opportunity")):
            self.assertEqual(next(row["status"] for row in report["checks"] if row["id"] == "finding.counter_late"), state)
        self.assertEqual(self.report(me=None)["checks"], [])
        self.assertEqual(self.report(me=None)["matchups"], [])


class CoachNineTests(unittest.TestCase):
    def setUp(self):
        self.facts = dict(synthetic_facts(), duration_s=2150, strategy={}, investment={})
        self.knights = unit(KNIGHT, 1350, 6, player=2)
        self.spears = unit(SPEAR, 900, 8)
        self.dominant = (unit(SCOUT, 700, 12), unit(KNIGHT, 1240, 12))
        self.pikeman = order("tech", PIKEMAN, 1280000)

    def report(self, *orders, **changes):
        return review(dict(self.facts, orders=orders) | changes)

    def progression(self, report, rule=None):
        findings = entries(report, f"finding.line_upgrade_{rule}") if rule else report["findings"]
        return [item for item in findings if item["params"].get("scope") == "counter_progression"]

    def test_earlier_spearmen_still_get_a_pikeman_review_window(self):
        report = self.report(self.knights, self.spears, *self.dominant)
        matchup, = report["matchups"]
        self.assertEqual(matchup["status"], "already_ordered")
        finding, = self.progression(report, "not_ordered")
        self.assertEqual(finding["verdict"], "context")
        self.assertEqual(finding["evidence"], "observed")
        params = finding["params"]
        self.assertEqual((params["opposing_line"], params["focus_line"], params["line"]), ("knight", "spear", "spear"))
        self.assertEqual((params["matchup_status"], params["line_units"]), ("already_ordered", 8))
        self.assertEqual((params["confirmed_error"], params["rule_status"], params["age_basis"]),
                         (False, "hypothesis", "observed"))
        self.assertEqual([row["tech_name"] for row in params["missing"]], ["Pikeman"])
        self.assertEqual(params["start_s"], matchup["threat_s"])
        self.assertEqual(params["end_s"], params["start_s"] + DEFAULT_THRESHOLDS["review_window_max_s"])

    def test_pikeman_ordered_on_time_can_precede_the_threat(self):
        report = self.report(self.knights, self.spears, *self.dominant, self.pikeman)
        finding, = self.progression(report, "on_time")
        self.assertEqual(finding["verdict"], "strength")
        params = finding["params"]
        self.assertEqual((params["tech_name"], params["after_arrival_s"], params["matchup_status"]),
                         ("Pikeman", 50, "already_ordered"))
        self.assertEqual((params["confirmed_error"], params["rule_status"]), (False, "hypothesis"))
        self.assertFalse(any(item["params"]["line"] == "spear"
                             for item in entries(report, "finding.line_upgrade_not_ordered")))

    def test_thresholds_and_window_end_limit_the_opportunity(self):
        for extra, expected in (((), False), ((unit(SPEAR, 1950),), True), ((unit(SPEAR, 1950.001),), False)):
            with self.subTest(extra=extra):
                report = self.report(self.knights, dict(self.spears, amount=5), *self.dominant, *extra)
                self.assertEqual(bool(self.progression(report)), expected)
        report = self.report(dict(self.knights, amount=5), self.spears, *self.dominant)
        self.assertEqual(report["matchups"], [])
        self.assertEqual(self.progression(report), [])

    def test_excluded_matchups_and_incomplete_orders(self):
        for orders, changes, status in (
            ((), {}, "not_ordered"), ((), {"duration_s": 1500}, "too_short"),
            ((dict(unit(SPEAR, 1400), amount=None),), {}, "unknown"),
            ((self.spears,), {"complete": False}, "unknown"),
            ((self.spears, dict(unit(SPEAR, 1400), amount=None)), {}, "already_ordered"),
            ((self.spears, order("tech", None, 1400000)), {}, "already_ordered"),
        ):
            with self.subTest(orders=orders, changes=changes, status=status):
                args = (self.knights, *self.dominant, *orders)
                report = self.report(*args, **changes)
                self.assertEqual(report["matchups"][0]["status"], status)
                self.assertEqual(self.progression(report), [])
                with patch.dict("rtslab.analysis.review.PROGRESSION_FOCUS", clear=True):
                    baseline = self.report(*args, **changes)
                    for result in (report, baseline):
                        result["checks"] = [row for row in result["checks"]
                                            if row["id"] != "finding.counter_upgrade_late"]
                    self.assertEqual(report, baseline)

    def test_dominant_upgrade_takes_precedence_for_both_verdicts(self):
        for orders, suffix, verdict in (((), "not_ordered", "improvement"), ((self.pikeman,), "on_time", "strength")):
            with self.subTest(verdict=verdict):
                report = self.report(self.knights, unit(SPEAR, 1300, 8), *orders)
                finding, = entries(report, f"finding.line_upgrade_{suffix}")
                self.assertEqual(finding["verdict"], verdict)
                self.assertEqual(finding["params"]["line"], "spear")
                self.assertEqual(self.progression(report), [])

    def test_skirmisher_checks_fletching_against_archers(self):
        orders = (unit(ARCHER, 700, 6, player=2), unit(SKIRM, 720, 6), unit(SCOUT, 760, 12))
        report = self.report(*orders)
        finding, = self.progression(report, "not_ordered")
        self.assertEqual(finding["verdict"], "context")
        self.assertEqual(finding["params"]["matchup_status"], "answered")
        self.assertEqual([row["tech_name"] for row in finding["params"]["missing"]], ["Fletching"])
        report = self.report(*orders, order("tech", FLETCHING, 680000))
        finding, = self.progression(report, "on_time")
        self.assertEqual(finding["verdict"], "strength")
        self.assertEqual((finding["params"]["tech_name"], finding["params"]["focus_line"]), ("Fletching", "skirmisher"))
        self.assertEqual(self.progression(report, "not_ordered"), [])

    def test_late_and_composition_matchups_still_review_progression(self):
        threat = unit(ARCHER, 700, 6, player=2)
        for main, status in ((SCOUT, "late"), (ARCHER, "composition")):
            with self.subTest(status=status):
                report = self.report(threat, unit(SKIRM, 900, 6), unit(main, 910, 12))
                finding, = self.progression(report, "not_ordered")
                self.assertEqual(finding["params"]["matchup_status"], status)

    def test_isolated_progression_does_not_change_rule_coverage(self):
        # Bloodlines ya da cobertura a la regla existente de mejoras tardías.
        orders = (self.knights, self.spears, *self.dominant, order("tech", BLOODLINES, 710000))
        missing = self.report(*orders)
        timely = self.report(*orders, self.pikeman)
        def previous_checks(report):
            return [row for row in report["checks"] if row["id"] != "finding.counter_upgrade_late"]

        self.assertEqual(previous_checks(missing), previous_checks(timely))
        with patch.dict("rtslab.analysis.review.PROGRESSION_FOCUS", clear=True):
            self.assertEqual(previous_checks(missing), previous_checks(self.report(*orders)))
            self.assertEqual(previous_checks(timely), previous_checks(self.report(*orders, self.pikeman)))
        self.assertEqual(set(timely["thresholds"]), set(DEFAULT_THRESHOLDS))
        self.assertEqual({(row["id"], row["verdict"]) for row in timely["checks"]},
                         {(id_, verdict) for id_, verdicts in CHECK_VERDICTS.items() for verdict in verdicts})

    def test_progression_continues_when_the_first_age_window_is_too_short(self):
        self.facts["ages"][1][IMPERIAL] = dict(arrival_s=1450)
        report = self.report(self.knights, self.spears, *self.dominant)
        finding, = self.progression(report, "not_ordered")
        self.assertEqual((finding["params"]["age"], finding["params"]["start_s"]), (IMPERIAL, 1450))

    def test_estimated_age_determinism_and_evidence_limits(self):
        self.facts["ages"][1][CASTLE] = dict(click_s=1070, arrival_est_s=dict(lo=1190, hi=1260))
        self.facts["ages"][1][IMPERIAL] = dict(click_s=1740, arrival_s=1930)
        for techs, suffix in (((), "not_ordered"), ((self.pikeman,), "on_time")):
            with self.subTest(suffix=suffix):
                orders = (self.knights, self.spears, *self.dominant, *techs)
                report = self.report(*orders)
                self.assertEqual(report, self.report(*reversed(orders)))
                finding, = self.progression(report, suffix)
                self.assertEqual((finding["evidence"], finding["params"]["age_basis"]), ("estimated", "estimated"))
                if suffix == "on_time":
                    self.assertEqual(finding["params"]["after_arrival_s"], 20)
                forbidden = {"hits", "dps", "win", "kills", "casualties"}
                self.assertTrue(all(forbidden.isdisjoint(item["params"]) for item in report["findings"]))


class CoachTenTests(unittest.TestCase):
    late = "finding.counter_upgrade_late"

    def setUp(self):
        self.facts = dict(synthetic_facts(), duration_s=2150, strategy={}, investment={})

    def report(self, *extra, knights=6, spears=8, **changes):
        orders = (unit(KNIGHT, 1350, knights, player=2), unit(SPEAR, 900, spears),
                  unit(SCOUT, 700, 12), unit(KNIGHT, 1240, 12), *extra)
        return review(dict(self.facts, orders=orders) | changes)

    def test_coach_nine_regression_matrix(self):
        delayed = order("tech", PIKEMAN, 1700000)
        cases: tuple[tuple[str, tuple[dict, ...], dict, str | None, str], ...] = (
            ("A", (), {}, "line_upgrade_not_ordered", "no_opportunity"),
            ("B", (order("tech", PIKEMAN, 1280000),), {}, "line_upgrade_on_time", "clear"),
            ("C", (order("tech", PIKEMAN, 1380000),), {}, None, "clear"),
            ("D", (delayed,), {}, "counter_upgrade_late", "flagged"),
            ("E", (delayed, unit(SPEAR, 1500, 8)), {}, "line_upgrade_late", "clear"),
            ("F", (delayed, unit(SPEAR, 1500, 5)), {}, "counter_upgrade_late", "flagged"),
            ("G", (order("tech", PIKEMAN, 2000000),), {}, "counter_upgrade_late", "flagged"),
            ("H", (delayed,), {"knights": 5}, None, "no_opportunity"),
            ("I", (), {"spears": 6}, "line_upgrade_not_ordered", "no_opportunity"),
            ("J", (), {"spears": 5}, None, "no_opportunity"),
            ("K", (delayed,), {"ages": {1: {FEUDAL: self.facts["ages"][1][FEUDAL]},
                                       2: self.facts["ages"][2]}}, None, "insufficient"),
            ("L", (delayed, order("tech", None, 1500000)), {}, None, "insufficient"),
        )
        for label, extra, changes, expected, check_status in cases:
            with self.subTest(label=label):
                report = self.report(*extra, **changes)
                findings = [item for item in report["findings"] if item["params"].get("line") == "spear"
                            and (item["id"].startswith("finding.line_upgrade_") or item["id"] == self.late)]
                self.assertEqual([item["id"] for item in findings], [f"finding.{expected}"] if expected else [])
                check, = [row for row in report["checks"] if row["id"] == self.late]
                self.assertEqual(check, dict(id=self.late, verdict="context", status=check_status))
                self.assertEqual({(row["id"], row["verdict"]) for row in report["checks"]},
                                 {(id_, verdict) for id_, verdicts in CHECK_VERDICTS.items() for verdict in verdicts})
                if expected == "counter_upgrade_late":
                    finding, = findings
                    end = 1950 if label == "G" else 1700
                    ordered = next(row["t_ms"] / 1000 for row in extra if row["id"] == PIKEMAN)
                    self.assertEqual((finding["type"], finding["verdict"], finding["theme"], finding["section"],
                                      finding["evidence"]), ("fact", "context", "upgrades", "military", "observed"))
                    self.assertEqual(finding["params"], dict(
                        line="spear", focus_line="spear", opposing_line="knight", matchup_status="already_ordered",
                        line_units=8, tech_id=PIKEMAN, tech_name="Pikeman", age=CASTLE, pressure_s=1350,
                        relevant_s=1350, ordered_s=ordered, delay_s=ordered - 1350, start_s=1350, end_s=end,
                        age_basis="observed", catalog_id=self.facts["catalog"].id, confirmed_error=False,
                        rule_status="hypothesis", scope="counter_progression",
                    ))
                    forbidden = {"hits", "dps", "win", "kills", "casualties"}
                    self.assertTrue(forbidden.isdisjoint(finding["params"]))

    def test_late_threshold_uses_first_order_and_excludes_match_end(self):
        for seconds, repeats, expected in ((1530, (2000,), False), (1531, (), True), (2150, (), False)):
            with self.subTest(seconds=seconds):
                report = self.report(*(order("tech", PIKEMAN, at * 1000) for at in (seconds, *repeats)))
                self.assertEqual(bool(entries(report, self.late)), expected)

    def test_incomplete_or_unidentified_orders_are_insufficient(self):
        delayed = order("tech", PIKEMAN, 1700000)
        for extra, changes in (
            ((), {"complete": False}),
            ((dict(unit(SPEAR, 1400), amount=None),), {}),
            ((unit(None, 1400),), {}),
            ((order("tech", 999999, 1500000),), {}),
        ):
            with self.subTest(extra=extra, changes=changes):
                report = self.report(delayed, *extra, **changes)
                self.assertEqual(entries(report, self.late), [])
                self.assertIn(dict(id=self.late, verdict="context", status="insufficient"), report["checks"])

    def test_unlock_after_threat_and_estimated_arrival(self):
        orders = (unit(KNIGHT, 1350, 6, player=2), unit(SPEAR, 900, 8),
                  unit(SCOUT, 700, 12), unit(KNIGHT, 1500, 12), order("tech", PIKEMAN, 1700000))
        for arrival, basis in ((dict(arrival_s=1500), "observed"),
                               (dict(click_s=1320, arrival_est_s=dict(lo=1470, hi=1500)), "estimated")):
            with self.subTest(basis=basis):
                self.facts["ages"][1][CASTLE] = arrival
                report = review(dict(self.facts, orders=orders))
                self.assertEqual(report, review(dict(self.facts, orders=orders[::-1])))
                finding, = entries(report, self.late)
                params = finding["params"]
                self.assertEqual((finding["evidence"], params["age_basis"], params["pressure_s"],
                                  params["start_s"], params["relevant_s"], params["delay_s"]),
                                 (basis, basis, 1350, 1500, 1500, 200))
                # El intervalo que abre la web sale de start_s: threat_s lo desplazaría al inicio de la presión.
                self.assertNotIn("threat_s", params)

    def test_fletching_delay_starts_when_skirmisher_orders_reach_the_minimum(self):
        orders = (unit(ARCHER, 700, 6, player=2), unit(SKIRM, 720, 5), unit(SKIRM, 750),
                  unit(SCOUT, 760, 12), order("tech", FLETCHING, 1000000))
        finding, = entries(review(dict(self.facts, orders=orders)), self.late)
        params = finding["params"]
        self.assertEqual((params["opposing_line"], params["focus_line"], params["tech_id"], params["matchup_status"]),
                         ("archer", "skirmisher", FLETCHING, "answered"))
        self.assertEqual((params["relevant_s"], params["delay_s"], params["line_units"]), (750, 250, 6))

        tech_rules = self.facts["catalog"].data["rules"]["Aland"]["tech"]
        tech_rules[str(FLETCHING)]["requires"] = dict(kind="tech", id=BLOODLINES)
        missing = review(dict(self.facts, orders=orders))
        self.assertEqual(entries(missing, self.late), [])
        self.assertIn(dict(id=self.late, verdict="context", status="insufficient"), missing["checks"])
        unlocked = review(dict(self.facts, orders=(*orders, order("tech", BLOODLINES, 800000))))
        finding, = entries(unlocked, self.late)
        self.assertEqual((finding["params"]["relevant_s"], finding["params"]["delay_s"]), (800, 200))


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.facts = synthetic_facts()

    def check(self, id_, expected, **thresholds):
        self.assertEqual(len(entries(review(self.facts, thresholds=thresholds), id_)), expected)

    def test_strategy_read_uses_s1_and_preserves_uncertainty(self):
        id_ = "finding.strategy_read"
        report = review(self.facts)
        self.assertEqual(len(entries(report, id_)), 2)
        left = report["strategy"][0]
        self.assertEqual(left["opening"], dict(status="classified", labels=[
            dict(id="opening.archers", rule_id="opening.archers")]))
        self.assertTrue(left["experimental"])
        item = self.facts["strategy"]["participants"][0]
        labels = [dict(id="opening.archers"), dict(id="opening.scouts")]
        for status, candidates in (("mixed", labels), ("ambiguous", labels[:1]), ("insufficient_signals", []),
                                   ("unsupported", [])):
            with self.subTest(status=status):
                item["opening"].update(status=status, labels=candidates)
                report = review(self.facts)
                self.assertEqual(report["strategy"][0]["opening"], dict(status=status, labels=candidates))
                finding = entries(report, id_)[0]
                self.assertEqual(finding["params"]["opening"], report["strategy"][0]["opening"])
                self.assertTrue(finding["params"]["experimental"])
                self.assertEqual(finding["type"], "hypothesis")
                self.assertEqual(finding["evidence"], "estimated")
        self.facts["players"] = self.facts["players"][1:]
        self.check(id_, 1)
        self.facts["strategy"] = None
        self.check(id_, 0)

    def test_age_timing_supports_a_single_observed_timestamp(self):
        id_ = "finding.age_timing"
        self.check(id_, 2)
        self.facts["ages"][1][FEUDAL]["arrival_s"] = None
        first = entries(review(self.facts), id_)[0]
        self.assertEqual(first["params"], dict(age=FEUDAL, click_s=490, arrival_s=None))
        self.facts["ages"][1][FEUDAL]["click_s"] = None
        self.check(id_, 1)
        self.facts["me"] = 2
        self.assertTrue(all(row["players"] == [2] for row in entries(review(self.facts), id_)))
        self.facts["ages"] = None
        self.check(id_, 0)

    def test_click_gap_requires_context_family_and_both_clicks(self):
        id_ = "finding.age_click_gap"
        self.check(id_, 2)
        self.check(id_, 1, age_gap_min_s=61)
        self.check(id_, 0, age_gap_min_s=81)
        self.facts["duel_confirmed"] = False
        self.check(id_, 2)
        self.facts["me"] = None
        self.check(id_, 0)
        self.facts["duel_confirmed"] = True
        self.check(id_, 2)
        self.facts["ages"][2][FEUDAL]["click_s"] = None
        self.check(id_, 1)
        self.facts["ages"][2][CASTLE]["click_s"] = None
        self.check(id_, 0)

    def test_fast_castle_and_scouts_never_compare_even_if_clicks_differ(self):
        id_ = "finding.age_click_gap"
        left, right = self.facts["strategy"]["participants"]
        left["opening"]["labels"] = [dict(id="opening.fast_castle")]
        right["opening"]["labels"] = [dict(id="opening.scouts")]
        self.check(id_, 0)
        right["opening"]["labels"] = [dict(id="opening.drush_fc")]
        self.check(id_, 2)
        right["opening"]["status"] = "ambiguous"
        self.check(id_, 0)

    def test_age_click_recommendations_require_user_to_click_later(self):
        gap_id = "finding.age_click_gap"
        for me, side in ((1, "earlier"), (2, "later"), (None, None)):
            with self.subTest(me=me):
                report = review(dict(self.facts, me=me))
                gaps = entries(report, gap_id)
                self.assertEqual({gap["params"]["age"] for gap in gaps}, {FEUDAL, CASTLE})
                self.assertTrue(all(gap["params"]["user_side"] == side for gap in gaps))
                related = [item for item in entries(report, "recommendation.review_window")
                           if item["params"]["finding_id"] == gap_id]
                if side == "later":
                    self.assertEqual(len(related), 2)
                    for item, gap in zip(related, gaps):
                        self.assertEqual(item["id"], "recommendation.review_window")
                        self.assertEqual(item["players"], [me])
                        self.assertEqual(item["params"]["age"], gap["params"]["age"])
                        self.assertEqual(item["params"]["user_side"], "later")
                else:
                    self.assertEqual(related, [])

    def test_feudal_military_gap_uses_principal_and_present_amounts(self):
        id_ = "finding.feudal_military_investment_gap"
        finding, = entries(review(self.facts), id_)
        self.assertEqual(finding["params"]["military_amount"], [680, 280])
        self.assertEqual(finding["params"]["scenario"], "amount_total")
        self.assertEqual(finding["evidence"], "estimated")
        self.check(id_, 0, feudal_military_share_gap_min=1, feudal_military_amount_gap_min=401)
        self.check(id_, 1, feudal_military_share_gap_min=1, feudal_military_amount_gap_min=400)
        self.check(id_, 1, feudal_military_amount_gap_min=401)
        self.facts["duel_confirmed"] = False
        self.check(id_, 0)
        self.facts["duel_confirmed"] = True
        self.facts["ages"][2][FEUDAL]["arrival_s"] = None
        self.check(id_, 0)
        self.facts["ages"][2][FEUDAL]["arrival_s"] = 660
        self.facts["investment"] = None
        self.check(id_, 0)

    def test_partial_coverage_preserves_estimate_when_both_have_feudal_charges(self):
        id_ = "finding.feudal_military_investment_gap"
        self.facts["orders"].append(unit(99999, 810))
        recalculated(self.facts)
        report = review(self.facts)
        finding, = entries(report, id_)
        self.assertTrue(finding["params"]["partial_coverage"])
        self.assertIn("investment_partial_coverage", report["limits"])
        self.assertFalse(entries(report, "finding.investment_overview"))
        self.facts["orders"] = [row for row in self.facts["orders"] if row["player"] == 1] + [unit(99999, 850, player=2)]
        recalculated(self.facts)
        self.check(id_, 0)
        self.facts["orders"].pop()
        recalculated(self.facts)
        self.check(id_, 0)

    def test_missing_line_upgrade_is_an_observed_order_fact(self):
        id_ = "finding.line_upgrade_not_ordered"
        item, = entries(review(self.facts), id_)
        self.assertEqual((item["type"], item["evidence"]), ("fact", "observed"))
        self.assertIs(item["params"]["confirmed_error"], False)
        self.assertEqual(item["verdict"], "improvement")
        self.assertEqual(item["params"]["missing"],
                         [dict(tech_id=BLOODLINES, tech_name="Bloodlines", unlock_age=FEUDAL)])
        self.assertEqual(item["params"]["line_units"], 8)
        self.check(id_, 0, line_units_min=9)
        self.check(id_, 0, line_upgrade_age_min_s=471)
        self.check(id_, 1, line_units_min=8, line_upgrade_age_min_s=470)
        self.facts["orders"].append(order("tech", BLOODLINES, 1500000, seq=1500))
        self.check(id_, 0)
        self.facts["orders"].pop()
        self.facts["duration_s"] = None
        self.check(id_, 0)
        self.facts["duration_s"] = 1700
        self.facts["ages"][1][CASTLE]["arrival_s"] = None
        self.check(id_, 0)
        self.facts["ages"][1][CASTLE]["arrival_s"] = 1230
        self.facts["orders"] = None
        self.check(id_, 0)

    def test_upgrade_requires_current_catalog_civ_and_known_age(self):
        id_ = "finding.line_upgrade_not_ordered"
        catalog = self.facts["catalog"]
        rule = catalog.data["rules"]["Aland"]["tech"][str(BLOODLINES)]
        catalog.data["civs"]["Aland"]["tech"].remove(BLOODLINES)
        rule["status"] = "not_available"
        self.check(id_, 0)
        rule.update(status="available", age=IMPERIAL)
        self.check(id_, 0)
        rule["age"] = FEUDAL
        self.facts["players"][0]["civ"] = None
        self.check(id_, 0)
        self.facts["players"][0]["civ"] = "Aland"
        self.facts["catalog_state"] = "missing"
        self.check(id_, 0)
        self.facts["catalog_state"] = "ok"
        catalog.schema = 2
        self.check(id_, 0)
        self.facts["catalog"] = None
        self.check(id_, 0)

    def test_fletching_applies_to_the_archer_line_and_respects_prerequisites(self):
        id_ = "finding.line_upgrade_not_ordered"
        self.facts["orders"] = [row for row in self.facts["orders"] if row["id"] != FLETCHING]
        item = next(item for item in entries(review(self.facts), id_) if item["params"]["line"] == "archer")
        self.assertEqual((item["params"]["age"], item["params"]["missing"][0]["tech_id"]), (FEUDAL, FLETCHING))
        rules = self.facts["catalog"].data["rules"]["Aland"]["tech"]
        rules[str(FLETCHING)]["requires"] = dict(kind="tech", id=BLOODLINES)
        self.check(id_, 1)

    def test_counter_requires_ordered_response_clear_rival_and_duel(self):
        id_ = "finding.counter_check"
        report = review(self.facts)
        item, = entries(report, id_)
        self.assertEqual(item["players"], [1, 2])
        self.assertEqual(item["t_s"], 800)
        self.assertEqual(item["params"]["counter"], "skirmisher")
        self.assertEqual(item["params"]["ages"], [FEUDAL])
        self.assertEqual(item["params"]["rule_status"], "hypothesis")
        self.assertEqual(item["verdict"], "context")
        rival, = entries(review(dict(self.facts, me=2)), id_)
        self.assertEqual(rival["verdict"], "context")
        self.assertFalse(any(finding["params"].get("finding_id") == id_ for finding in report["findings"]))
        self.facts["orders"].append(unit(KNIGHT, 820, 4, player=2))
        self.check(id_, 0)
        self.facts["orders"].pop()
        self.facts["duel_confirmed"] = False
        self.check(id_, 0)
        self.facts["duel_confirmed"] = True
        self.facts["orders"][2] = unit(SKIRM, 659)
        self.check(id_, 0)
        self.facts["orders"][2] = unit(SKIRM, 800)
        self.facts["orders"].append(unit(12345, 820, player=2))
        self.check(id_, 0)
        self.facts["orders"] = None
        self.check(id_, 0)

    def test_counter_checks_group_only_matching_lines_and_counters_across_ages(self):
        feudal = [unit(ARCHER, 720, 4, player=2), unit(SKIRM, 800, 2)]
        self.facts["orders"] = [*feudal, unit(ARCHER, 1350, 4, player=2), unit(SKIRM, 1400, 2)]
        id_ = "finding.counter_check"
        item, = entries(review(self.facts), id_)
        self.assertEqual(item["params"]["ages"], [FEUDAL, CASTLE])
        self.assertEqual((item["params"]["age"], item["t_s"]), (FEUDAL, 800))
        self.assertEqual(item["params"]["options"], [
            dict(unit_id=SKIRM, unit_name="Skirmisher", required_tech_id=None, required_tech_name=None),
        ])

        for rival, response in ((ARCHER, KNIGHT), (KNIGHT, SPEAR)):
            with self.subTest(rival=rival, response=response):
                self.facts["orders"] = [*feudal, unit(rival, 1350, 4, player=2), unit(response, 1400, 2)]
                first, second = entries(review(self.facts), id_)
                self.assertEqual([first["params"]["ages"], second["params"]["ages"]], [[FEUDAL], [CASTLE]])

    def test_counter_checks_union_options_unlocked_in_later_ages(self):
        self.facts["orders"] = [unit(SCOUT, 720, 4, player=2), unit(SPEAR, 800, 2),
                                unit(SCOUT, 1350, 4, player=2), unit(SPEAR, 1400, 2)]
        matchup = Matchup((CounterOption("synthetic_spear_line", (SPEAR, PIKE)),))
        with patch.dict(COUNTERS, {"scout": matchup}):
            item, = entries(review(self.facts), "finding.counter_check")
        self.assertEqual(item["params"]["ages"], [FEUDAL, CASTLE])
        self.assertEqual(item["params"]["options"], [
            dict(unit_id=SPEAR, unit_name="Spearman", required_tech_id=None, required_tech_name=None),
            dict(unit_id=PIKE, unit_name="Pikeman", required_tech_id=PIKEMAN, required_tech_name="Pikeman"),
        ])

    def test_base_button_counter_reports_required_tech_and_checks_unlock_at_order(self):
        self.facts["orders"] = [unit(KNIGHT, 1350, 9, player=2), unit(SPEAR, 1390, 5)]
        id_ = "finding.counter_check"
        item, = entries(review(self.facts), id_)
        self.assertEqual(item["params"]["options"], [
            dict(unit_id=PIKE, unit_name="Pikeman", required_tech_id=PIKEMAN, required_tech_name="Pikeman"),
        ])
        self.assertEqual(item["params"]["ordered_root_id"], SPEAR)
        self.facts["ages"][1][CASTLE]["arrival_s"] = 1410
        self.check(id_, 0)
        self.facts["ages"][1][CASTLE]["arrival_s"] = 1230
        self.facts["catalog"].data["rules"]["Aland"]["unit"][str(PIKE)]["status"] = "not_available"
        self.check(id_, 0)

    def test_idle_tc_absolute_or_duel_gap_requires_user_and_known_estimate(self):
        id_ = "finding.villager_production_gap"
        item, = entries(review(self.facts), id_)
        self.assertEqual(item["evidence"], "estimated")
        self.assertEqual(item["verdict"], "improvement")
        self.assertEqual(item["params"]["gap_s"], 90)
        self.facts["idle_tc"][1][FEUDAL]["idle_s"] = 65
        self.check(id_, 1)
        self.facts["idle_tc"][1][FEUDAL]["idle_s"] = 64
        self.check(id_, 0)
        self.facts["idle_tc"] = {1: {FEUDAL: idle_row(90)}}
        self.check(id_, 0)
        self.facts["idle_tc"][1][FEUDAL]["idle_s"] = 91
        self.check(id_, 1)
        self.facts["me"] = None
        self.check(id_, 0)
        self.facts["me"] = 1
        self.facts["idle_tc"] = {1: {FEUDAL: idle_row(None)}, 2: {FEUDAL: idle_row(0)}}
        self.check(id_, 0)

    def test_investment_overview_needs_two_totals_with_full_coverage(self):
        id_ = "finding.investment_overview"
        item, = entries(review(self.facts), id_)
        self.assertEqual(item["evidence"], "estimated")
        largest = item["params"]["gap"]
        self.check(id_, 1, investment_gap_min=largest)
        self.check(id_, 0, investment_gap_min=largest + 1)
        self.facts["duel_confirmed"] = False
        self.check(id_, 0)
        self.facts["duel_confirmed"] = True
        total = self.facts["investment"]["players"][2]["views"]["principal"]["total"]
        total["gold"] = None
        self.check(id_, 0)
        self.facts["investment"] = None
        self.check(id_, 0)

    def test_idle_comparability_and_castle_per_tc_threshold(self):
        finding = "finding.villager_production_gap"
        self.facts["idle_tc"] = {
            1: {FEUDAL: idle_row(65), CASTLE: idle_row(180, n_tcs=2)},
            2: {FEUDAL: idle_row(20, comparable=False), CASTLE: idle_row(100, n_tcs=1)},
        }
        report = review(self.facts)
        self.assertEqual(entries(report, finding), [])
        self.assertIn("idle_tc_not_comparable", report["limits"])
        self.facts["idle_tc"][1][CASTLE]["idle_s"] = 182
        castle, = entries(review(self.facts), finding)
        self.assertEqual((castle["params"]["age"], castle["params"]["idle_tc_s"]), (CASTLE, 91))
        self.assertTrue(castle["params"]["per_tc"])
        self.assertFalse(any(item["params"].get("habit") == "keep_tc_queue" for item in review(self.facts)["findings"]))
        for unavailable in (idle_row(500, n_tcs=None), {"idle_s": 500}, 500):
            self.facts["idle_tc"] = {1: {CASTLE: unavailable}}
            self.check(finding, 0)

    def test_castle_idle_uses_fractional_tc_equivalent_and_preserves_legacy_fallback(self):
        from scripts.idle_tc_tc_count_repro import MID_CASTLE_TC, ONE_TC, rows_for

        castle = dict(next(row for row in rows_for(ONE_TC + MID_CASTLE_TC) if row["age"] == CASTLE),
                      comparable=True)
        legacy = dict(castle)
        del legacy["tc_equivalent"]
        per_tc = _comparable_idle(castle, CASTLE)
        assert per_tc is not None
        self.assertAlmostEqual(per_tc, 275 / 1.5)
        self.assertEqual(_comparable_idle(legacy, CASTLE), 275 / 2)
        self.assertEqual(_comparable_idle(dict(castle, tc_equivalent=0.75), CASTLE), 275)
        self.assertEqual(_comparable_idle(castle, FEUDAL), 275)
        self.assertIsNone(_comparable_idle(dict(legacy, n_tcs=None), CASTLE))

        self.facts["idle_tc"] = {1: {CASTLE: castle}}
        finding, = entries(review(self.facts), "finding.villager_production_gap")
        self.assertAlmostEqual(finding["params"]["idle_tc_s"], 275 / 1.5)

    def test_long_windows_and_imperial_do_not_prompt_practice(self):
        self.facts["ages"][1]["Imperial Age"] = dict(click_s=1500, arrival_s=1690)
        self.facts["ages"][2]["Imperial Age"] = dict(click_s=1400, arrival_s=1590)
        self.facts["idle_tc"][1]["Imperial Age"] = idle_row(500)
        report = review(self.facts)
        imperial = next(item for item in entries(report, "finding.age_click_gap")
                        if item["params"]["age"] == "Imperial Age")
        self.assertEqual(imperial["type"], "fact")
        for block in ("strengths", "improvements", "strategic"):
            self.assertNotIn(imperial["priority"], report[block])
        self.assertFalse(any(item["params"].get("finding_id") == "finding.age_click_gap"
                             and item["params"].get("age") == "Imperial Age" for item in report["findings"]))
        idle, = entries(report, "finding.villager_production_gap")
        self.assertEqual(idle["params"]["age"], FEUDAL)
        self.assertFalse(any(item["params"]["finding_id"] == idle["id"]
                             for item in entries(report, "recommendation.review_window")))

    def test_large_size_is_capped_and_evidence_precedes_size(self):
        self.facts["investment"]["players"][1]["views"]["principal"]["total"]["gold"] = 1_000_000
        self.facts["idle_tc"][1][FEUDAL]["idle_s"] = 155
        report = review(self.facts)
        investment, = entries(report, "finding.investment_overview")
        idle, = entries(report, "finding.villager_production_gap")
        self.assertEqual(report["thresholds"]["investment_gap_min"], 200)
        self.assertGreater(investment["params"]["gap"], 999_000)
        self.assertLess(idle["priority"], investment["priority"])
        self.assertTrue(all(item["priority"] < idle["priority"] for item in report["findings"]
                            if item["evidence"] == "observed"))

    def test_review_windows_are_linked_to_facts_and_valid_bounds(self):
        id_ = "recommendation.review_window"
        self.facts["ages"][1][CASTLE]["arrival_s"] = 1200
        report = review(self.facts)
        self.assertEqual({entry["params"]["finding_id"] for entry in entries(report, id_)},
                         {"finding.feudal_military_investment_gap", "finding.villager_production_gap", "finding.age_window"})
        for item in entries(report, id_):
            self.assertLess(item["params"]["t_start"], item["params"]["t_end"])
            self.assertTrue(entries(report, item["params"]["finding_id"]))
        self.facts.update(strategy=None, investment=None, ages={1: {FEUDAL: dict(arrival_s=600)}}, duration_s=1000)
        self.facts["idle_tc"][1][FEUDAL]["idle_s"] = 90
        self.check(id_, 0)
        self.facts["idle_tc"][1][FEUDAL]["idle_s"] = 91
        self.check(id_, 1)
        self.facts["duration_s"] = None
        self.check(id_, 0)
        self.facts["duration_s"] = 1000
        self.facts["me"] = None
        self.check(id_, 0)

    def test_practice_habits_require_actionable_findings_and_have_no_targets(self):
        id_ = "recommendation.practice_habit"
        report = review(self.facts)
        self.assertEqual({item["params"]["habit"] for item in entries(report, id_)},
                         {"keep_tc_queue", "match_upgrade_with_line", "queue_age_action"})
        for item in report["findings"]:
            if item["type"] == "recommendation":
                self.assertTrue(entries(report, item["params"]["finding_id"]))
                self.assertFalse(any("target" in key for key in item["params"]))
                self.assertNotIn("reference", item["params"])
        self.facts["idle_tc"][1][FEUDAL]["idle_s"] = 64
        self.check(id_, 2)
        self.facts["me"] = None
        self.check(id_, 0)
        self.facts.update(me=1, idle_tc=None, orders=None)
        self.check(id_, 0)

    def test_team_without_user_has_only_participant_facts_and_strategy(self):
        self.facts.update(me=None, duel_confirmed=False)
        self.facts["players"] += [dict(player=3, civ="Aland", team=1), dict(player=4, civ="Aland", team=2)]
        recalculated(self.facts)
        report = review(self.facts)
        for block in ("strengths", "improvements", "strategic", "practice"):
            self.assertEqual(report[block], [])
        self.assertFalse(any(item["type"] == "recommendation" for item in report["findings"]))
        self.assertEqual(len(report["strategy"]), 4)
        for item in report["findings"]:
            self.assertEqual(len(item["players"]), 1)
            self.assertTrue(item["type"] == "fact" or item["id"] == "finding.strategy_read")
        self.facts["me"] = 1
        self.facts["duel_confirmed"] = True
        self.assertFalse(any(len(item["players"]) > 1 for item in review(self.facts)["findings"]))

    def test_selection_caps_and_priority_order(self):
        report = review(self.facts)
        ranked = report["findings"]
        self.assertEqual([item["priority"] for item in ranked], list(range(1, len(ranked) + 1)))
        by_priority = {item["priority"]: item for item in ranked}
        for block, verdict, limit in (("strengths", "strength", 2), ("improvements", "improvement", 3),
                                      ("strategic", "context", 4), ("practice", "context", 2)):
            selection = report[block]
            self.assertLessEqual(len(selection), limit)
            self.assertEqual(selection, sorted(set(selection)))
            self.assertTrue(all(type(value) is int and value in by_priority for value in selection))
            self.assertTrue(all(by_priority[value]["verdict"] == verdict for value in selection))
        self.assertEqual({by_priority[value]["theme"] for value in report["strengths"]}, {"timing"})
        self.assertEqual({by_priority[value]["theme"] for value in report["improvements"]},
                         {"timing", "upgrades", "economy"})
        click = next(item for item in entries(report, "finding.age_click_gap") if item["params"]["age"] == FEUDAL)
        window, = entries(report, "finding.age_window")
        self.assertEqual(click["verdict"], window["verdict"])
        self.assertNotIn(click["priority"], report["strengths"])
        practice = [by_priority[priority] for priority in report["practice"]]
        self.assertEqual([item["id"] for item in practice], ["recommendation.practice_habit"] * 2)
        self.assertEqual([item["params"]["habit"] for item in practice],
                         ["queue_age_action", "match_upgrade_with_line"])
        own_hypothesis = next(item for item in ranked if item["id"] == "finding.strategy_read"
                              and item["players"] == [1])
        own_fact = next(item for item in ranked if item["id"] == "finding.line_upgrade_not_ordered"
                        and item["players"] == [1])
        self.assertLess(own_fact["priority"], own_hypothesis["priority"])
        self.facts["me"] = None
        neutral = review(self.facts)
        self.assertEqual(len(neutral["strategic"]), 3)
        for block in ("strengths", "improvements", "practice"):
            self.assertEqual(neutral[block], [])
        self.assertEqual(entries(neutral, "finding.age_timing")[0]["t_s"], 490)

        self.facts["me"] = 1
        self.facts["orders"].append(unit(KNIGHT, 1480, 8, player=2))
        self.facts["ages"][2][CASTLE]["click_s"] = 1130
        report = review(self.facts)
        self.assertFalse(any(item["players"] == [2] for item in entries(report, "finding.line_upgrade_not_ordered")))
        self.assertEqual(entries(report, "finding.age_click_gap")[0]["params"]["age"], FEUDAL)
        self.assertFalse(any(item["params"].get("finding_players") == [2] for item in report["findings"]))

    def test_practice_uses_distinct_habits_from_selected_improvements(self):
        self.facts["ages"][2][CASTLE]["arrival_s"] = 1260
        report = review(dict(self.facts, me=2))
        selected = [report["findings"][priority - 1] for priority in report["practice"]]
        improvements = {report["findings"][priority - 1]["id"] for priority in report["improvements"]}
        self.assertEqual(len({item["params"]["habit"] for item in selected}), 2)
        self.assertTrue(all(item["id"] == "recommendation.practice_habit" and
                            item["params"]["finding_id"] in improvements for item in selected))

    def test_practice_prefers_a_second_theme_to_a_second_timing_habit(self):
        self.facts["ages"][1][FEUDAL]["click_s"] = 590
        self.facts["ages"][2][FEUDAL]["click_s"] = 500
        self.facts["orders"].append(order("tech", BLOODLINES, 1500000))
        report = review(self.facts)
        improvements = selected(report, "improvements")
        self.assertEqual([item["theme"] for item in improvements], ["timing", "timing", "economy"])
        self.assertEqual([item["params"]["habit"] for item in selected(report, "practice")],
                         ["plan_age_click", "keep_tc_queue"])

    def test_determinism_versions_thresholds_and_no_mutations(self):
        initial = deepcopy(self.facts)
        expected = review(self.facts)
        self.assertEqual(expected["review_algorithm_version"], REVIEW_ALGORITHM_VERSION)
        self.assertEqual(expected["review_rules_version"], REVIEW_RULES_VERSION)
        self.assertEqual((REVIEW_ALGORITHM_VERSION, REVIEW_RULES_VERSION), (12, 11))
        self.assertEqual(expected["thresholds"], DEFAULT_THRESHOLDS)
        self.assertEqual(self.facts["catalog"].data, initial["catalog"].data)
        self.assertEqual({k: v for k, v in self.facts.items() if k != "catalog"},
                         {k: v for k, v in initial.items() if k != "catalog"})
        self.facts["players"].reverse()
        self.facts["orders"].reverse()
        self.facts["strategy"]["participants"].reverse()
        self.assertEqual(review(self.facts), expected)
        expected["thresholds"]["age_gap_min_s"] = 999
        self.assertEqual(review(self.facts)["thresholds"], DEFAULT_THRESHOLDS)
        override = review(self.facts, thresholds={"age_gap_min_s": 81})
        self.assertEqual(override["thresholds"], DEFAULT_THRESHOLDS | {"age_gap_min_s": 81})
        with self.assertRaisesRegex(ValueError, "unknown_key"):
            review(self.facts, thresholds={"unknown_key": 1})
        for invalid in (0, -1, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                review(self.facts, thresholds={"age_gap_min_s": invalid})

    def test_output_key_scope_and_all_rule_ids(self):
        self.facts["winner"] = 1
        self.facts["cause"] = "synthetic"
        self.facts["strategy"]["participants"][0]["opening"]["labels"][0]["cause"] = "synthetic"
        self.facts["ages"][1][CASTLE]["arrival_s"] = 1200
        report = review(self.facts)

        def check(value):
            if isinstance(value, dict):
                forbidden = ("cause", "result", "outcome", "winner", "loser", "victory", "defeat", "resign")
                self.assertFalse({key for key in value if any(word in key.lower() for word in forbidden)})
                for nested in value.values():
                    check(nested)
            elif isinstance(value, (tuple, list)):
                for nested in value:
                    check(nested)

        check(report)
        self.assertTrue({finding["id"] for finding in report["findings"]} <= RULES.keys())

    def test_state_tracks_absent_inputs_and_empty_age_metrics(self):
        self.assertEqual(review(self.facts)["state"], "ready")
        for key in ("strategy", "investment", "catalog"):
            with self.subTest(key=key):
                self.assertEqual(review(dict(self.facts, **{key: None}))["state"], "limited")
        self.assertEqual(review(dict(self.facts, catalog_state="bad_schema"))["state"], "limited")
        self.facts.update(orders=[], ages={1: {FEUDAL: dict(click_s=None, arrival_s=None)}})
        report = review(self.facts)
        self.assertEqual(report["state"], "insufficient")
        for block in ("strengths", "improvements", "strategic", "practice"):
            self.assertEqual(report[block], [])
        self.assertEqual(review({})["state"], "insufficient")

    def test_engine_imports_stay_outside_presentation_layers(self):
        core = Path(__file__).resolve().parents[1] / "src" / "rtslab" / "analysis"
        for module in ("review.py", "review_rules.py", "counters.py"):
            with self.subTest(module=module):
                tree = ast.parse((core / module).read_text(encoding="utf8"))
                imported = set()
                for node in ast.walk(tree):
                    if isinstance(node, ast.Import):
                        imported.update(alias.name for alias in node.names)
                    elif isinstance(node, ast.ImportFrom):
                        imported.add(node.module or "")
                        imported.update(alias.name for alias in node.names)
                self.assertFalse({name for name in imported if {"api", "ui", "web"} & set(name.split("."))})
                if module == "review.py":
                    self.assertFalse({name for name in imported
                                      if {"combat_facts", "declared_effects"} & set(name.split("."))})


class CoherenceIntegrationTests(unittest.TestCase):
    def test_isolated_priorities_and_performance(self):
        from rtslab.analysis.player_performance import Game, ReviewSignals, aggregate
        from tests.test_strategy_coherence import ARCHERS, LAST, scenario, unit

        report = review(scenario([*ARCHERS, unit("Knight", 1300, 6), unit("Villager", 1700), LAST]))
        items = [item for item in report["findings"] if item["theme"] == "coherence"]
        priorities = {item["priority"] for item in items}
        self.assertEqual(len(set(report["coherence"])), 3)
        self.assertTrue(set(report["coherence"]) <= priorities)
        self.assertIn("review", items[0]["params"])
        for key in ("improvements", "strengths", "strategic", "practice"):
            self.assertTrue(priorities.isdisjoint(report[key]))
        for item in report["findings"]:
            if item["type"] == "recommendation":
                self.assertFalse(item["params"]["finding_id"].startswith("finding.coherence_"))

        def performance(include):
            checks = tuple((c["id"], c["verdict"], c["status"]) for c in report["checks"]
                           if include or not c["id"].startswith("finding.coherence_"))
            signals = ReviewSignals(reviewed=True, checks=checks)
            return aggregate([Game(str(i), "synthetic", review=signals) for i in range(30)])

        self.assertEqual(performance(True), performance(False))
