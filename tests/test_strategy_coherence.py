"""SI-2. Escenarios funcionales y propiedades temporales sintéticas."""

import random
import unittest

from unittest.mock import patch

from rtslab.analysis import age_estimate, review_rules
from rtslab.analysis.strategy_coherence import evaluate_coherence
from rtslab.analysis.review import review
from rtslab.analysis.strategy import classify
from tests.test_strategy import ARRIVALS, PLAYERS, UNITS, building, strategy_catalog, tech, unit


ARCHERS = [building("Archery Range", 640), unit("Archer", 650, 4)]
BOOM = [building("Town Center", 1210), building("Town Center", 1230), unit("Villager", 1250)]
LAST = unit("Villager", 2100)


def scenario(rows, *, arrivals=ARRIVALS, catalog=None, duration=2400, map_name="Arabia", me=1,
             players=PLAYERS, clicks=None) -> dict:
    catalog = catalog or strategy_catalog()
    clicks = clicks or {}
    estimates = age_estimate.estimate_arrivals(
        {(1, age): [t * 1000 for t in times] for age, times in clicks.items()},
        {(p, age): t for p, times in arrivals.items() for age, t in times.items()},
        {1: "Aland"}, duration * 1000)
    report = classify(rows, catalog, "ok", players=players, age_arrivals=arrivals, estimated_arrivals=age_estimate.usable(estimates),
                      map_name=map_name, duration_s=duration, usable=True)
    ages = {p: {age: dict(arrival_s=t / 1000) for age, t in times.items()} for p, times in arrivals.items()}
    for estimate in estimates:
        if estimate.status == "bounded":
            ages[1][estimate.age] = dict(arrival_s=None, arrival_est_s=dict(lo=estimate.lo_ms / 1000,
                                                                          hi=estimate.hi_ms / 1000))
    return dict(orders=rows, strategy=report, catalog=catalog, catalog_state="ok", players=players, age_clicks_s={1: clicks},
                ages=ages, complete=True, duration_s=duration, map_name=map_name, me=me)


def coherence(facts) -> dict:
    return {item["id"].removeprefix("finding.coherence_"): item["params"]
            for item in review(facts)["findings"] if item["theme"] == "coherence"}


class CoherenceTests(unittest.TestCase):
    def test_si3_unrelated_research_and_s1_invariance(self):
        rows = [*ARCHERS, unit("Knight", 1300, 6), unit("Archer", 1300, 4), LAST]
        base = scenario(rows)
        loom = dict(tech("Castle Age", 710), id=5)
        for variant in (rows + [loom], rows[:2] + [rows[3], rows[2], LAST],
                        rows + [unit("Knight", 700, 8, 2)]):
            facts = scenario(variant)
            for level in ("opening", "transition", "plan"):
                self.assertEqual(base["strategy"]["participants"][0][level],
                                 facts["strategy"]["participants"][0][level])
            self.assertEqual(coherence(base), coherence(facts))

    def test_si3_contrary_evidence(self):
        rows = [tech("Castle Age", 920), LAST]
        before = scenario(rows)["strategy"]["participants"][0]["opening"]
        after = scenario([*rows, unit("Scout Cavalry", 650)])["strategy"]["participants"][0]["opening"]
        self.assertEqual(before["labels"], after["labels"])
        self.assertEqual((before["status"], after["status"]), ("classified", "ambiguous"))
        self.assertIn("against", {e["supports"] for e in after["evidence"]})
        # Límite de la propiedad: una contradicción aislada degrada la hipótesis, pero acumularla puede
        # sustituirla por otra lectura (legítimo; la degradación se comprueba por etiqueta, no globalmente).
        many = scenario([*rows, unit("Scout Cavalry", 650, 4)])["strategy"]["participants"][0]["opening"]
        self.assertNotEqual((many["status"], many["labels"]), (before["status"], before["labels"]))

        # En SI-2 el empate elimina el seguimiento concluyente de la línea original.
        rows = [*ARCHERS, unit("Archer", 1300, 4), LAST]
        self.check(scenario(rows), "opening", "continued", "clear")
        self.check(scenario([*rows, unit("Knight", 1300, 4)]), "opening")

    def check(self, facts, key, outcome=None, status="insufficient", limit=None) -> dict:
        report = review(facts)
        rule = "finding.coherence_" + key
        self.assertIn(dict(id=rule, verdict="context", status=status), report["checks"])
        if limit:
            self.assertIn(limit, report["limits"])
        items = [item for item in report["findings"] if item["id"] == rule]
        if outcome is None:
            self.assertFalse(items)
            return {}
        item, = items
        self.assertEqual((item["verdict"], item["evidence"]), ("context", "estimated"))
        p = item["params"]
        self.assertEqual(p["follow"]["outcome"], outcome)
        self.assertIn("orders_not_execution", p["limits"])
        self.assertEqual("review" in p, status == "flagged")
        self.assertLessEqual(p["hypothesis"]["known_at_s"], p["follow"]["from_s"])
        return p

    def test_continuation_and_same_root(self):
        facts = scenario([*ARCHERS, unit("Crossbowman", 1200, 4), unit("Archer", 1620, 4),
                          unit("Villager", 1700), LAST])
        for key in ("opening", "transition", "economy"):
            self.check(facts, key, "continued", "clear")
        self.check(facts, "pivot", "same_line", "clear")

    def test_pivot_and_contradictory_orders(self):
        facts = scenario([*ARCHERS, unit("Knight", 1300, 5), unit("Archer", 1700, 4), LAST])
        for key, outcome in (("opening", "shifted"), ("transition", "changed"), ("pivot", "new_line")):
            p = self.check(facts, key, outcome, "clear")
            self.assertIn("deliberate_pivot", p["alternatives"])
            self.assertEqual(p["against"][0]["military_class"], p["follow"]["observed"]["destination"])
        p = self.check(facts, "economy", "ceased", "clear")
        self.assertIn("saturated_economy", p["alternatives"])
        self.assertIn("resources_unknown", p["limits"])

    def test_boom_and_ceased(self):
        rows = [*ARCHERS, *BOOM, building("Stable", 1800), LAST]
        facts = scenario(rows)
        self.check(facts, "pivot", "economic_path", "clear")
        self.check(facts, "transition", status="no_opportunity")
        for key in ("opening", "economy"):
            self.check(facts, key, "ceased", "flagged")
        for order in (unit("Villager", 1700), building("Town Center", 1700)):
            self.check(scenario([*rows, order]), "economy", "continued", "clear")
        self.check(scenario([unit("Knight", 1210, 4), unit("Villager", 1700), LAST]),
                   "transition", "ceased", "flagged")

    def test_abstention(self):
        self.check(scenario([ARCHERS[0], unit("Archer", 650, 2), tech("Castle Age", 900), LAST]), "opening")
        for rows in ([unit("Archer", 1300, 3)], [], [dict(unit("Knight", 1300), amount=None)]):
            self.check(scenario([*ARCHERS, *rows, LAST]), "opening")
        facts = scenario([*ARCHERS, unit("Archer", 1300, 4), LAST])
        for changes in (dict(complete=False), dict(catalog_state="missing"), dict(orders=None)):
            self.check(dict(facts, **changes), "opening")
        self.assertFalse(coherence(dict(facts, me=None)))

    def test_unsupported_context(self):
        rows = [*ARCHERS, unit("Archer", 1300, 4), LAST]
        self.check(scenario(rows), "opening", "continued", "clear")
        for facts in (scenario(rows, map_name="Islands"), scenario(rows, players=[dict(player=1, civ="Unknown")])):
            self.assertEqual(facts["strategy"]["participants"][0]["opening"]["status"], "unsupported")
            self.assertFalse(coherence(facts))

    def test_destination_unavailable(self):
        catalog = strategy_catalog()
        catalog.data["rules"]["Aland"]["unit"][str(UNITS["Knight"])]["status"] = "not_available"
        facts = scenario([*ARCHERS, unit("Knight", 1300, 5), LAST], catalog=catalog)
        for key in ("opening", "pivot"):
            self.check(facts, key, limit="coherence_line_unverified")
        facts = scenario([*ARCHERS, unit("Crossbowman", 1300, 5), unit("Knight", 1700, 5), LAST], catalog=catalog)
        self.check(facts, "transition", limit="coherence_line_unverified")

    def test_origin_continues_despite_larger_class(self):
        for key, t in (("opening", 1300), ("transition", 1700)):
            rows = [*ARCHERS, unit("Knight", t, 7), LAST]
            if key == "transition":
                rows.append(unit("Crossbowman", 1300, 5))
            for amount in (4, 6):
                p = self.check(scenario([*rows, unit("Archer", t, amount)]), key, "continued", "clear")
                self.assertIn("knight", [x.get("military_class") for x in p["against"]])
            self.check(scenario([*rows, unit("Archer", t, 7)]), key)
            self.check(scenario([*rows, unit("Archer", t, 3)]), key,
                       "shifted" if key == "opening" else "changed", "clear")

    def test_card_limit_keeps_review_opportunities_over_continuity(self):
        facts = scenario([*ARCHERS, unit("Crossbowman", 1200, 4), unit("Archer", 1620, 4), unit("Villager", 1700), LAST])
        results = [(key, dict(params)) for key, params in evaluate_coherence(
            facts, 1, "Aland", facts["catalog"], review_rules.DEFAULT_THRESHOLDS, review_rules.Checks(), set())]
        self.assertEqual(len(results), 4)
        # Peor orden posible: tres observaciones de continuidad y, al final, una que merece revisión.
        results[-1][1]["review"] = dict(from_s=1620.0, to_s=1920.0)
        with patch("rtslab.analysis.review.evaluate_coherence", return_value=results):
            report = review(facts)
        shown = [item for item in report["findings"] if item["priority"] in report["coherence"]]
        self.assertEqual(len(shown), 3)
        self.assertIn(results[-1][0], [item["id"] for item in shown])

    def test_exact_boundary_and_custom_threshold(self):
        rows = [*ARCHERS, unit("Knight", 1499, 4), unit("Archer", 1500, 10)]
        facts = scenario(rows)
        self.check(facts, "opening", "shifted", "clear")
        report = review(facts, thresholds={"coherence_units_min": 5})
        self.assertFalse(report["coherence"])
        report = review(facts, thresholds={"coherence_follow_s": 301})
        self.assertIn("follow_window_incomplete", report["limits"])
        self.assertFalse(report["coherence"])

    def test_coverage_and_tree(self):
        rows = [*ARCHERS, unit("Villager", 1300)]
        for duration, extra in ((1499, [LAST]), (2400, []), (2400, [unit("Villager", 2500)])):
            self.check(scenario(rows + extra, duration=duration), "opening", limit="follow_window_incomplete")
        catalog = strategy_catalog()
        catalog.data["rules"]["Aland"]["unit"][str(UNITS["Archer"])]["status"] = "not_available"
        self.check(scenario([*rows, LAST], catalog=catalog), "opening", limit="coherence_line_unverified")

    def test_unusual_mixed_opening(self):
        facts = scenario([*ARCHERS, unit("Champi Scout", 710, 6), unit("Champi Scout", 1300, 4),
                          unit("Champi Scout", 1650, 4), LAST])
        for key in ("opening", "transition"):
            p = self.check(facts, key, "continued", "clear")
            self.assertNotRegex(str(p), "frequency|population")

    def test_irrelevant_information_and_simultaneous_orders(self):
        rows = [*ARCHERS, unit("Knight", 1300, 6), unit("Archer", 1300, 4),
                unit("Knight", 1700, 4), unit("Villager", 1700), LAST]
        expected = coherence(scenario(rows))
        self.assertTrue(expected)
        self.assertEqual(expected, coherence(dict(scenario(rows), winner=2, resignation=1,
                                                  my_result="loss", duel_confirmed=True)))
        plan = scenario(rows)
        plan["strategy"]["participants"][0]["plan"] = dict(status="unsupported", labels=[])
        self.assertEqual(expected, coherence(plan))
        for extra in ([], [unit("Knight", 2300, 8, 2)], [unit("Archer", 630, 4, 2)],
                      [unit("Knight", 1300, 40, 2)], [unit("Archer", 1300, 50, 2), unit("Knight", 1700, 30, 2)]):
            facts = scenario([dict(row, seq=i) for i, row in enumerate(reversed(rows + extra))])
            self.assertEqual(expected, coherence(facts))
        both = [*rows, *(dict(row, player=2) for row in rows)]
        self.assertEqual(expected, coherence(scenario(both, me=2, arrivals={1: ARRIVALS[1], 2: ARRIVALS[1]})))

    def test_repeated_click_changes_prefix(self):
        rows = [ARCHERS[0], unit("Archer", 650, 2), tech("Castle Age", 900), tech("Castle Age", 1250),
                unit("Knight", 1300, 5), LAST]
        facts = scenario(rows, arrivals={1: {"Feudal Age": 600000, "Castle Age": 1450000}})
        self.assertEqual(facts["strategy"]["participants"][0]["opening"]["status"], "classified")
        for key in ("opening", "pivot"):
            self.check(facts, key, limit="hypothesis_window_unstable")

    def test_later_click_cannot_replace_an_earlier_window(self):
        rows = [*ARCHERS, tech("Castle Age", 900), unit("Archer", 960, 4), LAST]
        self.check(scenario(rows), "opening", "continued", "clear")
        self.check(scenario([*rows, tech("Castle Age", 1150)]), "opening", limit="hypothesis_window_unstable")

    def test_late_observation_changes_only_evidence(self):
        rows = [*ARCHERS, tech("Castle Age", 1100), unit("Knight", 1300, 5), LAST]
        clicks = {"Castle Age": [1100]}
        facts = scenario(rows, arrivals={1: dict(ARRIVALS[1], **{"Castle Age": 1200001})}, clicks=clicks)
        prefix = scenario(rows[:3], arrivals={1: {"Feudal Age": 600000}}, clicks=clicks)
        for case, evidence in ((facts, "observed"), (prefix, "reconstructed")):
            opening = case["strategy"]["participants"][0]["opening"]
            self.assertEqual(opening["window"]["to_s"], 1100)
            self.assertEqual({x["evidence"] for x in opening["evidence"]}, {evidence})
        self.check(facts, "opening", limit="hypothesis_window_unstable")

    def test_later_estimate_changes_evidence(self):
        rows = [*ARCHERS, unit("Knight", 1300, 5), LAST]
        self.check(scenario(rows), "opening", "shifted", "clear")
        facts = scenario(rows, clicks={"Imperial Age": [1700]})
        self.check(facts, "opening", limit="hypothesis_window_unstable")

    def test_arrival_precision_and_provenance(self):
        facts = scenario([*ARCHERS, unit("Archer", 1300, 4), LAST],
                         arrivals={1: {"Feudal Age": 600001, "Castle Age": 1300000}})
        age = facts["ages"][1]["Feudal Age"]
        age["arrival_s"] = 600.0005
        self.check(facts, "opening", "continued", "clear")
        age.update(arrival_s=600.001, evidence="estimated")
        self.check(facts, "opening", limit="hypothesis_window_unstable")

    def test_seeded_prefix_and_suffix_properties(self):
        rng = random.Random(20261219)
        seen = set()
        for _ in range(60):
            rows = [*ARCHERS, LAST]
            arrivals = {1: {"Feudal Age": 600000, "Castle Age": rng.choice([1200000, 1200001, 1450000])}}
            clicks = {}
            if rng.choice([True, False]):
                click = rng.randint(900, 1180)
                clicks["Castle Age"] = [click]
                rows.append(tech("Castle Age", click))
            if rng.choice([True, False]):
                clicks["Imperial Age"] = [1700]
            for t in (1230, 1320, 1430, 1650, 1760):
                rows.append(unit(rng.choice(["Archer", "Knight", "Villager"]), t, rng.randint(1, 8)))
            if rng.choice([True, False]):
                rows.extend(BOOM)
            def full(orders):
                return scenario(orders, arrivals=arrivals, clicks=clicks)

            facts = full(rows)
            for key, p in coherence(facts).items():
                seen.add(key)
                h = p["hypothesis"]
                t, level = h["known_at_s"], h["level"]
                prefix_rows = [row for row in rows if row["t_ms"] <= t * 1000]
                self.assertEqual(full(prefix_rows)["strategy"]["participants"][0][level],
                                 facts["strategy"]["participants"][0][level])
                prefix = scenario(prefix_rows, arrivals={1: {a: v for a, v in arrivals[1].items() if v <= t * 1000}},
                                  clicks={a: [v for v in times if v <= t] for a, times in clicks.items()})
                detail = prefix["strategy"]["participants"][0][level]
                self.assertEqual(detail, facts["strategy"]["participants"][0][level])
                self.assertEqual(h, dict(level=level, known_at_s=detail["window"]["to_s"], window=detail["window"],
                                         status=detail["status"], label=h["label"], rule_id=h["rule_id"]))
                self.assertIn((h["label"], h["rule_id"]), [(x["id"], x["rule_id"]) for x in detail["labels"]])
                def prior(params):
                    return [x for side in ("support", "against") for x in params[side] if "signal" in x]
                self.assertTrue(all(x in detail["evidence"] and (x["t_s"] is None or x["t_s"] <= t)
                                    for x in prior(p)))
                after = coherence(full(rows + [unit("Knight", p["follow"]["to_s"] + 1, 12)]))
                self.assertEqual(after[key], p)
                inside = coherence(full(rows + [unit("Villager", t + 1)]))[key]
                self.assertEqual((inside["hypothesis"], prior(inside)), (h, prior(p)))
        self.assertEqual(seen, {"opening", "transition", "economy", "pivot"})
