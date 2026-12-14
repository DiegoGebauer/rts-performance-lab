"""Contrato del Coach con órdenes, tiempos y catálogo completamente sintéticos."""

import ast
from copy import deepcopy
from pathlib import Path
from typing import Any
import unittest
from unittest.mock import patch

from rtslab.analysis.counters import COUNTERS, CounterOption, Matchup
from rtslab.analysis.investment import summarize
from rtslab.analysis.review import REVIEW_ALGORITHM_VERSION, review
from rtslab.analysis.review_rules import DEFAULT_THRESHOLDS, REVIEW_RULES_VERSION, RULES
from rtslab.analysis.strategy import classify
from rtslab.knowledge.catalog import Catalog
from tests.test_investment import order, resources


FEUDAL = "Feudal Age"
CASTLE = "Castle Age"
IMPERIAL = "Imperial Age"
ARCHER, SKIRM, KNIGHT, SCOUT, VILLAGER, SPEAR, PIKE = 4, 7, 38, 448, 83, 93, 358
FLETCHING, BLOODLINES, PIKEMAN = 199, 435, 197


def synthetic_catalog():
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
                related = [item for item in report["findings"] if item["params"].get("finding_id") == gap_id]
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
        self.assertEqual(item["params"]["tech_id"], BLOODLINES)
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
        self.assertEqual((item["params"]["age"], item["params"]["tech_id"]), (FEUDAL, FLETCHING))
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
        self.assertEqual(item["params"]["options"], [dict(unit_id=SKIRM, required_tech_id=None)])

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
        self.assertEqual(item["params"]["options"], [dict(unit_id=SPEAR, required_tech_id=None),
                                                    dict(unit_id=PIKE, required_tech_id=PIKEMAN)])

    def test_base_button_counter_reports_required_tech_and_checks_unlock_at_order(self):
        self.facts["orders"] = [unit(KNIGHT, 1350, 9, player=2), unit(SPEAR, 1390, 5)]
        id_ = "finding.counter_check"
        item, = entries(review(self.facts), id_)
        self.assertEqual(item["params"]["options"], [dict(unit_id=PIKE, required_tech_id=PIKEMAN)])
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

    def test_long_windows_and_imperial_do_not_prompt_practice(self):
        self.facts["ages"][1]["Imperial Age"] = dict(click_s=1500, arrival_s=1690)
        self.facts["ages"][2]["Imperial Age"] = dict(click_s=1400, arrival_s=1590)
        self.facts["idle_tc"][1]["Imperial Age"] = idle_row(500)
        report = review(self.facts)
        imperial = next(item for item in entries(report, "finding.age_click_gap")
                        if item["params"]["age"] == "Imperial Age")
        self.assertEqual(imperial["type"], "fact")
        self.assertNotIn(imperial["priority"], report["headline"])
        self.assertFalse(any(item["type"] == "recommendation" and item["params"].get("age") == "Imperial Age"
                             for item in report["findings"]))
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
                         {"finding.feudal_military_investment_gap", "finding.villager_production_gap"})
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
                         {"keep_tc_queue", "match_upgrade_with_line"})
        for item in report["findings"]:
            if item["type"] == "recommendation":
                self.assertTrue(entries(report, item["params"]["finding_id"]))
                self.assertFalse(any("target" in key for key in item["params"]))
                self.assertNotIn("reference", item["params"])
        self.facts["idle_tc"][1][FEUDAL]["idle_s"] = 64
        self.check(id_, 1)
        self.facts["me"] = None
        self.check(id_, 0)
        self.facts.update(me=1, idle_tc=None, orders=None)
        self.check(id_, 0)

    def test_team_without_user_has_only_participant_facts_and_strategy(self):
        self.facts.update(me=None, duel_confirmed=False)
        self.facts["players"] += [dict(player=3, civ="Aland", team=1), dict(player=4, civ="Aland", team=2)]
        recalculated(self.facts)
        report = review(self.facts)
        self.assertEqual(report["headline"], [])
        self.assertEqual(report["practice"], [])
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
        self.assertEqual(len(report["headline"]), 3)
        self.assertEqual(len(report["practice"]), 2)
        by_priority = {item["priority"]: item for item in ranked}
        for selection in (report["headline"], report["practice"]):
            self.assertEqual(selection, sorted(set(selection)))
            self.assertTrue(all(type(value) is int and value in by_priority for value in selection))
        headline = [by_priority[priority] for priority in report["headline"]]
        self.assertEqual([item["id"] for item in headline],
                         ["finding.age_click_gap", "finding.age_click_gap", "finding.line_upgrade_not_ordered"])
        practice = [by_priority[priority] for priority in report["practice"]]
        self.assertEqual([item["id"] for item in practice], ["recommendation.practice_habit"] * 2)
        self.assertEqual([item["params"]["habit"] for item in practice],
                         ["match_upgrade_with_line", "keep_tc_queue"])
        self.assertEqual([item["id"] for item in ranked[:2]],
                         ["finding.age_click_gap", "finding.age_click_gap"])
        self.assertEqual(ranked[0]["params"]["age"], CASTLE)
        own_hypothesis = next(item for item in ranked if item["id"] == "finding.strategy_read"
                              and item["players"] == [1])
        own_fact = next(item for item in ranked if item["id"] == "finding.line_upgrade_not_ordered"
                        and item["players"] == [1])
        self.assertLess(own_fact["priority"], own_hypothesis["priority"])
        self.facts["me"] = None
        neutral = review(self.facts)
        self.assertEqual(len(neutral["headline"]), 3)
        self.assertEqual(neutral["practice"], [])
        self.assertEqual(entries(neutral, "finding.age_timing")[0]["t_s"], 490)

        self.facts["me"] = 1
        self.facts["orders"].append(unit(KNIGHT, 1480, 8, player=2))
        self.facts["ages"][2][CASTLE]["click_s"] = 1130
        report = review(self.facts)
        own_read = next(item for item in entries(report, "finding.strategy_read") if item["players"] == [1])
        opponent_fact = next(item for item in entries(report, "finding.line_upgrade_not_ordered")
                             if item["players"] == [2])
        self.assertLess(own_read["priority"], opponent_fact["priority"])
        self.assertEqual(entries(report, "finding.age_click_gap")[0]["params"]["age"], FEUDAL)
        self.assertFalse(any(item["params"].get("finding_players") == [2] for item in report["findings"]))

    def test_practice_selects_first_recommendation_per_source_finding_id(self):
        self.facts["ages"][2][CASTLE]["arrival_s"] = 1260
        report = review(dict(self.facts, me=2))
        windows = entries(report, "recommendation.review_window")
        self.assertEqual([item["params"]["finding_id"] for item in windows],
                         ["finding.age_click_gap", "finding.age_click_gap", "finding.feudal_military_investment_gap"])
        self.assertEqual(report["practice"], [windows[0]["priority"], windows[2]["priority"]])

    def test_determinism_versions_thresholds_and_no_mutations(self):
        initial = deepcopy(self.facts)
        expected = review(self.facts)
        self.assertEqual(expected["review_algorithm_version"], REVIEW_ALGORITHM_VERSION)
        self.assertEqual(expected["review_rules_version"], REVIEW_RULES_VERSION)
        self.assertEqual((REVIEW_ALGORITHM_VERSION, REVIEW_RULES_VERSION), (4, 4))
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
        self.assertEqual({finding["id"] for finding in report["findings"]}, RULES.keys())

    def test_state_tracks_absent_inputs_and_empty_age_metrics(self):
        self.assertEqual(review(self.facts)["state"], "ready")
        for key in ("strategy", "investment", "catalog"):
            with self.subTest(key=key):
                self.assertEqual(review(dict(self.facts, **{key: None}))["state"], "limited")
        self.assertEqual(review(dict(self.facts, catalog_state="bad_schema"))["state"], "limited")
        self.facts.update(orders=[], ages={1: {FEUDAL: dict(click_s=None, arrival_s=None)}})
        self.assertEqual(review(self.facts)["state"], "insufficient")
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
