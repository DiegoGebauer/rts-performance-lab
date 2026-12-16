"""Pruebas sintéticas para las reglas y el contrato de Strategy Intelligence."""

import ast
import json
from pathlib import Path
from typing import Any
import unittest

from rtslab.analysis.investment import summarize
from rtslab.analysis.strategy import classify, features
from rtslab.analysis.strategy_rules import DEFAULT_THRESHOLDS, TAXONOMY
from rtslab.knowledge.catalog import Catalog
from tests.test_investment import make_catalog, order, resources


FEUDAL = 600
CASTLE = 1200
PLAYERS = [{"player": player, "civ": "Aland"} for player in (1, 2)]
ARRIVALS = {1: {"Feudal Age": FEUDAL * 1000, "Castle Age": CASTLE * 1000}}
UNITS = {
    "Villager": 1, "Knight": 3, "Monk": 4, "Militia": 11, "Archer": 12,
    "Scout Cavalry": 13, "Skirmisher": 14, "Spearman": 15, "Camel Rider": 16,
    "Cavalry Archer": 17, "Eagle Scout": 18, "Battle Elephant": 19,
    "Mangonel": 20, "Synthetic Guard": 21, "Crossbowman": 22, "Synthetic Rider": 23,
    "Man-at-Arms": 24, "Champi Scout": 25,
}
BUILDINGS = {
    "Archery Range": 31, "Stable": 32, "Watch Tower": 33, "Town Center": 34,
    "Castle": 35, "Guard Tower": 36, "Keep": 37,
}
TECHS = {"Castle Age": 41, "Man-at-Arms": 42, "Crossbowman": 43}


def strategy_catalog():
    fixture = make_catalog()
    data = fixture.data
    for kind, names in (("unit", UNITS), ("building", BUILDINGS), ("tech", TECHS)):
        for name, ident in names.items():
            data["entities"][kind].setdefault(str(ident), dict(name=name, cost=resources(food=1)))
        data["civs"]["Aland"][kind].extend(names.values())

    roots: dict[str, dict] = {str(ident): dict(status="available", requires={}) for ident in UNITS.values()}
    for unique in ("Synthetic Guard", "Synthetic Rider"):
        roots[str(UNITS[unique])]["building"] = BUILDINGS["Castle"]
    data["upgrade_techs"] = {}
    # Como el catálogo real: la tecnología de mejora no tiene nombre y se llega a ella por la unidad.
    for name, root in (("Crossbowman", "Archer"), ("Man-at-Arms", "Militia")):
        roots[str(UNITS[name])] = dict(
            status="requires_research", requires={"id": UNITS[root]}, upgrade_step=True,
        )
        data["upgrade_techs"][str(UNITS[name])] = dict(id=TECHS[name])
        data["entities"]["tech"][str(TECHS[name])]["name"] = None
    data["rules"] = {"Aland": {"unit": roots}}
    return Catalog(data, dict(source="synthetic", commit="abc123abc123", schema=3),
                   {"civ_names": {"Synthetic Alias": "Aland"}})


def unit(name, time, amount=1, player=1):
    return order("unit", UNITS[name], time * 1000, player=player, amount=amount)


def building(name, time):
    return order("building", BUILDINGS[name], time * 1000)


def tech(name, time):
    return order("tech", TECHS[name], time * 1000)


class StrategyTests(unittest.TestCase):
    def setUp(self):
        self.catalog = strategy_catalog()

    def report(self, rows=(), **overrides):
        options: dict[str, Any] = dict(catalog=self.catalog, catalog_state="ok", players=PLAYERS,
                                       age_arrivals=ARRIVALS, map_name="Arabia", usable=True)
        options.update(overrides)
        return classify(rows, **options)

    def assert_label(self, label, positive, negative):
        level = label.split(".")[0]
        result = self.report(positive)["participants"][0][level]
        self.assertIn(label, {item["id"] for item in result["labels"]})
        rule_id = next(item["rule_id"] for item in result["labels"] if item["id"] == label)
        supporting = [item for item in result["evidence"]
                      if item["rule_id"] == rule_id and item["supports"] == "for"]
        self.assertTrue(supporting)
        self.assertTrue(any(item["t_s"] is not None for item in supporting))
        for item in supporting:
            self.assertEqual(set(item), {
                "rule_id", "signal", "value", "threshold", "t_s", "supports", "evidence",
            })
            self.assertIsNotNone(item["value"])
            self.assertIsNotNone(item["threshold"])
        missing = self.report(negative)["participants"][0][level]["labels"]
        self.assertNotIn(label, {item["id"] for item in missing})

    def test_every_label_has_positive_and_near_negative(self):
        drush = unit("Militia", 599, 3)
        click = tech("Castle Age", 1139)
        militia = unit("Militia", 601, 2)
        maa = tech("Man-at-Arms", 605)
        archers = [unit("Archer", 650, 2), building("Archery Range", 640)]
        towers = [building(name, time) for name, time in
                  zip(("Watch Tower", "Guard Tower", "Keep"), (650, 660, 670))]
        town_centers = [building("Town Center", 1205), building("Town Center", 1215)]
        villagers = unit("Villager", 1225)
        cases = {
            "opening.drush": ([drush], [unit("Militia", 599, 2)]),
            "opening.fast_castle": ([click], [tech("Castle Age", 1140)]),
            "opening.drush_fc": ([drush, click], [drush, tech("Castle Age", 1140)]),
            "opening.maa": ([militia, maa], [militia]),
            "opening.militia_line": ([militia], [militia, maa]),
            "opening.archers": (archers, [archers[0]]),
            "opening.champi": ([unit("Champi Scout", 0, 2)], [unit("Champi Scout", 1200, 2)]),
            "opening.eagles": ([unit("Eagle Scout", 650, 2)], [unit("Eagle Scout", 650)]),
            "opening.other_military": ([unit("Synthetic Guard", 650, 2)], [unit("Synthetic Guard", 650)]),
            "opening.scouts": ([unit("Scout Cavalry", 650, 2), building("Stable", 640)],
                               [unit("Scout Cavalry", 650), building("Stable", 640)]),
            "opening.skirms_spears": ([unit("Skirmisher", 601, 2), unit("Spearman", 602, 2)],
                                     [unit("Skirmisher", 601, 2), unit("Spearman", 602)]),
            "opening.trush": (towers, towers[:2]),
            "transition.boom": ([*town_centers, villagers], [town_centers[0], villagers]),
            "plan.boom": ([*town_centers, villagers], [town_centers[0], villagers]),
            "plan.early_aggression": (archers, [archers[0]]),
            "plan.all_in": ([unit("Archer", 800), unit("Archer", 1100)],
                            [unit("Archer", 800), unit("Archer", 1099)]),
            "plan.tech_switch": ([unit("Archer", 1200, 5), unit("Knight", 1500, 5)],
                                 [unit("Archer", 1200, 5), unit("Knight", 1500, 4)]),
        }
        for label, name, minimum in (
            ("knights", "Knight", 4), ("crossbows", "Crossbowman", 4), ("camels", "Camel Rider", 4),
            ("cavalry_archers", "Cavalry Archer", 4), ("eagles", "Eagle Scout", 4),
            ("elephants", "Battle Elephant", 4), ("monks", "Monk", 4), ("siege", "Mangonel", 2),
            ("unique_unit", "Synthetic Guard", 4), ("champi", "Champi Scout", 4),
        ):
            cases[f"transition.{label}"] = ([unit(name, 1201, minimum)], [unit(name, 1201, minimum - 1)])
        self.assertEqual(set(cases), {label for labels in TAXONOMY.values() for label in labels})
        for label, (positive, negative) in cases.items():
            with self.subTest(label=label):
                self.assert_label(label, positive, negative)

    def test_no_default_and_missing_feudal_arrival(self):
        scenarios = (
            self.report([unit("Villager", 650)]),
            self.report([unit("Militia", 500, 3)], age_arrivals={}),
        )
        for result in scenarios:
            opening = result["participants"][0]["opening"]
            self.assertEqual(opening["status"], "insufficient_signals")
            self.assertEqual(opening["labels"], [])
        self.assertIsNone(scenarios[1]["participants"][0]["opening"]["window"])

    def test_mixed_opening(self):
        result = self.report([unit("Archer", 650, 2), building("Archery Range", 640),
                              unit("Scout Cavalry", 651, 2), building("Stable", 641)])
        opening = result["participants"][0]["opening"]
        self.assertEqual(opening["status"], "mixed")
        self.assertEqual({item["id"] for item in opening["labels"]}, {"opening.archers", "opening.scouts"})

    def test_fast_castle_contradiction_and_compound_label(self):
        enemy = unit("Scout Cavalry", 630, player=2)
        rows = [unit("Scout Cavalry", 650), tech("Castle Age", 920), enemy]
        for extra, label in (([], "opening.fast_castle"), ([unit("Militia", 580, 3)], "opening.drush_fc")):
            with self.subTest(label=label):
                opening = self.report([*rows, *extra])["participants"][0]["opening"]
                self.assertEqual(opening["status"], "ambiguous")
                self.assertEqual(opening["labels"], [{"id": label, "rule_id": label}])
                self.assertIn(dict(rule_id=label, signal="feudal_military", value=1, threshold=1,
                                   t_s=650, supports="against", evidence="observed"), opening["evidence"])
        self.assert_label("opening.fast_castle", rows,
                          [unit("Scout Cavalry", 650, 4), tech("Castle Age", 920)])
        self.assert_label("opening.drush_fc", [unit("Militia", 580, 3), tech("Castle Age", 920)],
                          [tech("Castle Age", 920)])

    def test_unknown_unit_identity_does_not_contradict_fast_castle(self):
        self.catalog.data["entities"]["unit"][str(UNITS["Crossbowman"])].pop("name")
        for ident in (999, UNITS["Crossbowman"]):
            with self.subTest(ident=ident):
                result = self.report([order("unit", ident, 650_000), tech("Castle Age", 920)])
                opening = result["participants"][0]["opening"]
                self.assertEqual(opening["status"], "classified")
                self.assertEqual(opening["labels"], [{"id": "opening.fast_castle", "rule_id": "opening.fast_castle"}])
                self.assertIn("unknown_unit_identity", result["limits"])
                self.assertNotIn("unclassified_military_line", result["limits"])
                values = features(result, 1)
                self.assertEqual(values["feudal_other_military_count"], 0)
                self.assertEqual(values["feudal_archer_count"], 0)

    def test_window_edges_and_castle_click_feature(self):
        rows = [unit("Militia", 600, 3), building("Archery Range", 605),
                unit("Archer", 879), unit("Archer", 880, 2),
                tech("Castle Age", 880), tech("Castle Age", 1300),
                unit("Knight", 1199, 4), unit("Knight", 1200, 3),
                unit("Knight", 1620, 4)]
        result = self.report(rows)
        player = result["participants"][0]
        self.assertEqual(player["opening"]["window"], dict(from_s=0, to_s=880))
        self.assertEqual(player["transition"]["window"], dict(from_s=1200, to_s=1620))
        values = features(result, 1)
        for key, value in dict(dark_militia_count=0, feudal_militia_count=3, feudal_archer_count=1,
                               castle_knight_count=3, plan_knight_count=11, castle_click_s=880).items():
            self.assertEqual(values[key], value)

    def test_recording_end_caps_windows_and_filters_orders_and_arrivals(self):
        rows = [building("Archery Range", 610), unit("Archer", 640, 2),
                unit("Archer", 641, 4), tech("Castle Age", 650),
                unit("Knight", 1300, 4), unit("Knight", 1301, 6)]
        cases = (
            (500, None, None, False, False, None, None, 0),
            (640, 640, None, True, False, 2, None, 0),
            (1300, 650, 1300, False, True, 6, 4, 4),
            (1620, 650, 1620, False, False, 6, 10, 10),
            (2000, 650, 1620, False, False, 6, 10, 10),
            (None, 650, 1620, False, False, 6, 10, 10),
        )
        for duration, opening, transition, opening_cut, transition_cut, archers, knights, plan_knights in cases:
            with self.subTest(duration=duration):
                result = self.report(rows, duration_s=duration)
                player = result["participants"][0]
                for level, start, end in (("opening", 0, opening), ("transition", CASTLE, transition)):
                    window = player[level]["window"]
                    self.assertEqual(window, None if end is None else dict(from_s=start, to_s=end))
                    if end is None:
                        self.assertEqual(player[level]["status"], "insufficient_signals")
                signals = player["signals"]
                self.assertIs(signals["opening_window_truncated"], opening_cut)
                self.assertIs(signals["transition_window_truncated"], transition_cut)
                self.assertEqual(signals["feudal_archer_count"], archers)
                self.assertEqual(signals["castle_knight_count"], knights)
                self.assertEqual(signals["plan_knight_count"], plan_knights)
                self.assertEqual(signals["castle_click_s"], 650 if transition is not None else None)
                self.assertEqual(signals["castle_arrival_s"], CASTLE if transition is not None else None)
                self.assertEqual(player["plan"]["window"]["to_s"], duration if duration is not None else 1301)
                if duration is not None:
                    for participant in result["participants"]:
                        for level in TAXONOMY:
                            if window := participant[level]["window"]:
                                self.assertLessEqual(window["to_s"], duration)
        self.assertEqual(self.report(rows, duration_s=640), self.report(
            rows, duration_s=640, age_arrivals={1: {"Feudal Age": FEUDAL * 1000}},
        ))

    def test_recording_end_at_nominal_limit_keeps_it_exclusive(self):
        rows = [building("Archery Range", 610), unit("Archer", 650, 2), tech("Castle Age", 650),
                unit("Knight", 1620, 4)]
        for duration, level, count in ((650, "opening", "feudal_archer_count"),
                                       (1620, "transition", "castle_knight_count")):
            with self.subTest(level=level):
                player = self.report(rows, duration_s=duration)["participants"][0]
                self.assertEqual(player[level]["window"]["to_s"], duration)
                self.assertIs(player["signals"][f"{level}_window_truncated"], False)
                self.assertEqual(player["signals"][count], 0)

    def test_clipped_orders_do_not_contribute_to_nominal_military_share(self):
        rows = [building("Stable", 610), unit("Scout Cavalry", 620, 2), unit("Villager", 631, 100)]
        investment = summarize(rows, self.catalog, "ok", civs={1: "Aland"}, age_arrivals=ARRIVALS)
        result = self.report(rows, players=PLAYERS[:1], duration_s=630, investment=investment)
        self.assertTrue(features(result, 1)["plan_early_aggression"])

    def test_dark_militia_alone_does_not_support_early_aggression(self):
        militia = unit("Militia", 590, 3)
        for extra, label in (([], "opening.drush"), ([tech("Castle Age", 800)], "opening.drush_fc")):
            for has_share in (False, True):
                with self.subTest(label=label, has_share=has_share):
                    rows = [militia, *extra]
                    investment = None
                    if has_share:
                        rows.append(unit("Archer", 810))
                        investment = summarize(rows, self.catalog, "ok", civs={1: "Aland"}, age_arrivals=ARRIVALS)
                    report = self.report(rows, players=PLAYERS[:1], investment=investment)
                    player = report["participants"][0]
                    self.assertEqual([item["id"] for item in player["opening"]["labels"]], [label])
                    self.assertEqual(player["opening"]["execution"], "not_evaluated")
                    self.assertEqual("investment_unavailable" not in report["limits"], has_share)
                    self.assertIsNone(features(report, 1)["plan_early_aggression"])
        report = self.report([militia, building("Archery Range", 610), unit("Archer", 630, 2)])
        player = report["participants"][0]
        self.assertEqual({item["id"] for item in player["opening"]["labels"]}, {"opening.drush", "opening.archers"})
        evidence, = player["plan"]["evidence"]
        self.assertEqual((evidence["rule_id"], evidence["t_s"]), ("plan.early_aggression", 630))

    def test_man_at_arms_uses_militia_orders_from_both_ages(self):
        maa = tech("Man-at-Arms", 610)
        cases = (
            ([unit("Militia", 580, 2)], {"opening.maa"}, "classified"),
            ([unit("Militia", 580), unit("Militia", 620)], {"opening.maa"}, "classified"),
            ([unit("Militia", 580, 3)], {"opening.maa"}, "classified"),
            ([unit("Militia", 580, 3), tech("Castle Age", 800)],
             {"opening.maa", "opening.drush_fc"}, "mixed"),
            ([], set(), "insufficient_signals"),
            ([unit("Militia", 620, 2), tech("Castle Age", 620)], {"opening.fast_castle"}, "classified"),
        )
        for extra, labels, status in cases:
            with self.subTest(labels=labels):
                opening = self.report([maa, *extra])["participants"][0]["opening"]
                self.assertEqual(opening["status"], status)
                self.assertEqual({item["id"] for item in opening["labels"]}, labels)
                if "opening.maa" in labels:
                    self.assertIn("opening_militia", {item["signal"] for item in opening["evidence"]})

    def test_unsupported_contexts_and_unknown_map(self):
        for overrides in (
            {"catalog": None}, {"catalog_state": "no_build"}, {"usable": False},
            {"map_name": "Islands"}, {"map_name": "Four Lakes"},
            {"players": [{"player": 1, "civ": "Unknown"}, PLAYERS[1]]},
            {"players": [{"player": 1, "civ": None}, PLAYERS[1]]},
        ):
            with self.subTest(overrides=overrides):
                result = self.report(**overrides)
                for level in TAXONOMY:
                    self.assertEqual(result["participants"][0][level]["status"], "unsupported")
                values = features(result, 1)
                self.assertIsNone(values["feudal_arrival_s"])
                self.assertIsNone(values["feudal_archer_count"])
                self.assertIsNone(values["opening_archers"])
        result = self.report([unit("Militia", 580, 3)], map_name="Unlisted Map")
        self.assertEqual(result["context"]["map_class"], "unknown")
        self.assertIn("map_class_unknown", result["limits"])
        self.assertTrue(features(result, 1)["opening_drush"])

    def test_unclassified_opening_is_no_evidence_of_early_aggression(self):
        result = self.report([unit("Synthetic Guard", 650, 2)])["participants"][0]
        self.assertEqual([item["id"] for item in result["opening"]["labels"]], ["opening.other_military"])
        self.assertNotIn("plan.early_aggression", [item["id"] for item in result["plan"]["labels"]])

    def test_castle_unique_id_grouped_by_type_and_other_military(self):
        rows = [unit("Synthetic Guard", 1210, 5), unit("Synthetic Rider", 1220, 3),
                order("unit", 999, 1230_000, amount=1)]
        result = self.report(rows)
        transition = result["participants"][0]["transition"]
        self.assertEqual(transition["labels"], [{
            "id": "transition.unique_unit", "rule_id": "transition.unique_unit",
            "unit_id": UNITS["Synthetic Guard"], "unit_name": "Synthetic Guard",
        }])
        self.assertIn("unique_unit_by_castle_building", result["limits"])
        self.assertIn("unclassified_military_line", result["limits"])
        self.assertIn("unknown_unit_identity", result["limits"])
        self.assertEqual(features(result, 1)["castle_other_military_count"], 8)

    def test_crossbow_research_and_boom_contradiction(self):
        self.assert_label("transition.crossbows", [tech("Crossbowman", 1200)], [tech("Crossbowman", 1199)])
        result = self.report([building("Town Center", 1201), building("Town Center", 1202)])
        for level in ("transition", "plan"):
            with self.subTest(level=level):
                detail = result["participants"][0][level]
                self.assertEqual(detail["status"], "ambiguous")
                self.assertIn(dict(rule_id=f"{level}.boom", signal="castle_villager_orders", value=False,
                                   threshold=False, t_s=None, supports="against", evidence="observed"),
                              detail["evidence"])
        self.assertTrue(features(result, 1)["plan_boom"])

    def test_all_in_resets_at_villager_order_and_stops_at_imperial_arrival(self):
        pair = [unit("Archer", 800), unit("Archer", 1100)]
        self.assertTrue(features(self.report(pair), 1)["plan_all_in"])
        interrupted = self.report([*pair, unit("Villager", 900)])
        self.assertIsNone(features(interrupted, 1)["plan_all_in"])
        arrivals = {1: {**ARRIVALS[1], "Imperial Age": 1500_000}}
        result = self.report([unit("Archer", 1200), unit("Archer", 1500)], age_arrivals=arrivals)
        self.assertIsNone(features(result, 1)["plan_all_in"])

    def test_all_in_start_cutoff_and_evidence(self):
        for name, start, end in (("Archer", 800, 1100), ("Knight", 1250, 1700), ("Knight", 1619, 2050)):
            with self.subTest(start=start, end=end):
                result = self.report([unit(name, start), unit(name, end)])
                self.assertTrue(features(result, 1)["plan_all_in"])
                evidence = result["participants"][0]["plan"]["evidence"]
                self.assertIn(dict(rule_id="plan.all_in", signal="military_without_villager_start",
                                   value=True, threshold=True, t_s=start, supports="for",
                                   evidence="observed"), evidence)
                self.assertIn(dict(rule_id="plan.all_in", signal="military_without_villager_s",
                                   value=end - start, threshold=300, t_s=end, supports="for",
                                   evidence="observed"), evidence)

        rows = [unit("Villager", 1500), unit("Knight", 1600), unit("Knight", 2050)]
        castle = {1: {**ARRIVALS[1], "Castle Age": 1150_000}}
        no_castle = {1: {"Feudal Age": FEUDAL * 1000}}
        self.assertIsNot(features(self.report(rows, age_arrivals=castle), 1)["plan_all_in"], True)
        self.assertTrue(features(self.report(rows, age_arrivals=no_castle), 1)["plan_all_in"])
        self.assertTrue(features(self.report(rows, age_arrivals=castle,
                                            thresholds={"all_in_latest_start_s": 451}), 1)["plan_all_in"])
        at_cutoff = self.report([unit("Knight", 1620), unit("Knight", 2050)])
        self.assertIsNot(features(at_cutoff, 1)["plan_all_in"], True)

    def test_switch_requires_adjacent_segments_and_clear_dominants(self):
        first = unit("Knight", 1200, 5)
        for rows in (
            [first, unit("Archer", 1800, 5)],
            [first, unit("Archer", 1200, 5), unit("Camel Rider", 1500, 5)],
            [first, unit("Knight", 1500, 5)],
        ):
            with self.subTest(rows=rows):
                report = self.report(rows)
                self.assertIsNot(features(report, 1)["plan_tech_switch"], True)

    def test_team_separation_amount_and_alias(self):
        players = [{"player": player, "civ": "Synthetic Alias"} for player in range(1, 9)]
        arrivals = {player["player"]: ARRIVALS[1] for player in players}
        rows = [unit("Militia", 590, 5 if player % 2 else 1, player=player) for player in arrivals]
        result = self.report(rows, players=players, age_arrivals=arrivals)
        self.assertEqual(result["context"], dict(map_name="Arabia", map_class="land_open", game_type="team"))
        self.assertEqual([row["player"] for row in result["participants"]], list(arrivals))
        self.assertIn("team_roles_not_modelled", result["limits"])
        for player in arrivals:
            values = features(result, player)
            self.assertIs(values["opening_drush"], True if player % 2 else None)
            self.assertEqual(values["dark_militia_count"], 5 if player % 2 else 1)

    def test_effective_thresholds_and_determinism(self):
        rows = [unit("Scout Cavalry", 625, 2), building("Stable", 620)]
        overrides = {"scouts_min": 3, "opening_feudal_window_s": 100}
        result = self.report(rows, thresholds=overrides)
        self.assertEqual(result, self.report(iter(reversed(rows)), thresholds=overrides))
        self.assertIsNone(features(result, 1)["opening_scouts"])
        self.assertTrue(features(self.report(rows), 1)["opening_scouts"])
        self.assertEqual(result["thresholds"], DEFAULT_THRESHOLDS | overrides)
        self.assertEqual((result["algorithm_version"], result["rules_version"], result["catalog_id"]),
                         (5, 4, self.catalog.id))
        self.assertEqual(result["limits"], sorted(result["limits"]))
        with self.assertRaises(ValueError):
            self.report(rows, thresholds={"unknown": 10})

    def test_flat_features_preserve_unknowns_and_zero_counts(self):
        result = self.report([unit("Scout Cavalry", 650, 5), building("Stable", 640)])
        observed, unknown = features(result, 1), features(result, 2)
        self.assertEqual(observed.keys(), unknown.keys())
        self.assertEqual(features(json.loads(json.dumps(result)), 1), observed)
        self.assertIs(observed["opening_scouts"], True)
        self.assertIs(observed["opening_archers"], False)
        self.assertIs(unknown["opening_scouts"], None)
        self.assertEqual(observed["feudal_scout_count"], 5)
        self.assertEqual(observed["feudal_archer_count"], 0)
        self.assertIsNone(unknown["feudal_scout_count"])
        self.assertEqual(observed["feudal_arrival_s"], 600)
        self.assertEqual(observed["castle_arrival_s"], 1200)
        self.assertIsNone(observed["castle_click_s"])
        self.assertIsNone(unknown["castle_arrival_s"])
        for level in TAXONOMY:
            self.assertEqual(result["participants"][0][level]["execution"], "not_evaluated")
        for field in ("winner", "loser", "victory", "defeat", "outcome", "result", "cause"):
            self.assertNotIn(f'"{field}"', json.dumps(result))

    def test_early_aggression_respects_principal_feudal_investment(self):
        scouts = {**unit("Scout Cavalry", 620, 2), "building_ids": list(range(10))}
        rows = [scouts, building("Stable", 610)]
        missing = self.report(rows)
        self.assertIn("investment_unavailable", missing["limits"])
        self.assertTrue(features(missing, 1)["plan_early_aggression"])
        for extra, expected in (([], True), ([unit("Villager", 630, 4)], None)):
            with self.subTest(expected=expected):
                investment = summarize([*rows, *extra], self.catalog, "ok", civs={1: "Aland"},
                                       age_arrivals=ARRIVALS)
                result = self.report([*rows, *extra], investment=investment, players=PLAYERS[:1])
                self.assertNotIn("investment_unavailable", result["limits"])
                self.assertNotIn("investment_partial_coverage", result["limits"])
                self.assertIs(features(result, 1)["plan_early_aggression"], expected)
                if expected:
                    evidence = result["participants"][0]["plan"]["evidence"]
                    self.assertIn(dict(rule_id="plan.early_aggression", signal="feudal_military_share",
                                       value=2 / 3, threshold=0.4, t_s=None, supports="for",
                                       evidence="estimated"), evidence)

    def test_partial_investment_coverage_retains_the_military_share(self):
        rows = [unit("Scout Cavalry", 620, 2), building("Stable", 610), order("unit", 999, 630_000)]
        investment = summarize(rows, self.catalog, "ok", civs={1: "Aland"}, age_arrivals=ARRIVALS)
        self.assertEqual(investment["players"][1]["coverage"]["ratio"], 2 / 3)
        result = self.report(rows, investment=investment, players=PLAYERS[:1])
        self.assertIn("investment_partial_coverage", result["limits"])
        self.assertNotIn("investment_unavailable", result["limits"])
        self.assertTrue(features(result, 1)["plan_early_aggression"])
        self.assertIn(dict(rule_id="plan.early_aggression", signal="feudal_military_share",
                           value=2 / 3, threshold=0.4, t_s=None, supports="for", evidence="estimated"),
                      result["participants"][0]["plan"]["evidence"])

    def test_no_app_imports(self):
        analysis = Path(__file__).resolve().parents[1] / "src" / "rtslab" / "analysis"
        for filename in ("strategy.py", "strategy_rules.py"):
            tree = ast.parse((analysis / filename).read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, (ast.Import, ast.ImportFrom)):
                    modules = [alias.name for alias in node.names]
                    if isinstance(node, ast.ImportFrom) and node.module:
                        modules.append(node.module)
                    for name in modules:
                        self.assertFalse({"api", "web", "ui"}.intersection(name.split(".")), name)
