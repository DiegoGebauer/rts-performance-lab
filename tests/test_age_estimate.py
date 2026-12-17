"""Llegadas estimadas (CAL-1b): intervalo, Idle TC acotado, Strategy y Coach con datos sintéticos."""

import unittest

from rtslab.analysis.age_estimate import (
    IDLE_BOUND_EXCEEDED_ISSUE, IDLE_BOUND_TOLERANCE_S, IDLE_ESTIMATED_BOUNDARY_ISSUE,
    estimate_arrivals, idle_age_bound, usable,
)
from rtslab.analysis.review import review
from rtslab.analysis.strategy import classify
from rtslab.metrics.metrics import idle_tc
from rtslab.validation.manual import compare

from tests.test_poc import age_row, ageres, vq
from tests.test_review import (
    ARCHER, CASTLE, DARK, FEUDAL, SKIRM, VILLAGER, entries, extended_catalog, idle_row, synthetic_facts,
    unit,
)


def one(clicks, civ: str | None = "Franks", duration: int | None = 2_000_000, age=FEUDAL, observed=None):
    return estimate_arrivals({(1, age): clicks}, observed or {}, {1: civ}, duration)


class EstimatorTests(unittest.TestCase):
    def test_interval_covers_nominal_time_and_queue_wait(self):
        item, = one([100_000])
        self.assertEqual((item.lo_ms, item.hi_ms), (100_000 + int(130_000 / 1.02), 320_000))
        self.assertEqual((item.status, item.n_clicks), ("bounded", 1))

    def test_first_and_last_click_bound_each_end(self):
        item, = one([150_000, 100_000])
        self.assertEqual((item.click_first_ms, item.click_last_ms, item.n_clicks), (100_000, 150_000, 2))
        self.assertEqual(item.hi_ms, 150_000 + 220_000)
        self.assertEqual(item.lo_ms, one([100_000])[0].lo_ms)

    def test_faster_civilizations_and_unknown_civilization_lower_the_bound(self):
        base = one([0])[0].lo_ms
        self.assertLess(one([0], civ="Persians")[0].lo_ms, base)
        self.assertLess(one([0], civ="Malay")[0].lo_ms, one([0], civ="Persians")[0].lo_ms)
        self.assertEqual(one([0], civ=None)[0].lo_ms, one([0], civ="Malay")[0].lo_ms)
        self.assertEqual(one([0], civ="Malay")[0].hi_ms, one([0])[0].hi_ms)

    def test_status_depends_on_the_duration_and_only_bounded_is_usable(self):
        lo, hi = one([0])[0].lo_ms, one([0])[0].hi_ms
        for duration, status in ((lo - 1, "not_reached"), (lo, "possibly_not_reached"),
                                 (hi - 1, "possibly_not_reached"), (hi, "bounded"), (None, "bounded")):
            with self.subTest(duration=duration):
                items = one([0], duration=duration)
                self.assertEqual(items[0].status, status)
                self.assertEqual(usable(items), {1: {FEUDAL: lo}} if status == "bounded" else {})

    def test_observed_arrivals_are_not_estimated_and_order_is_stable(self):
        self.assertEqual(one([0], observed={(1, FEUDAL): 140_000}), [])
        clicks = {(2, FEUDAL): [0], (1, CASTLE): [500_000], (1, FEUDAL): [0]}
        first = estimate_arrivals(clicks, {}, {}, None)
        self.assertEqual(first, estimate_arrivals(dict(reversed(clicks.items())), {}, {}, None))
        self.assertEqual([(item.player, item.age) for item in first],
                         [(1, CASTLE), (1, FEUDAL), (2, FEUDAL)])


def rows_by_age(rows):
    return {row["age"]: row for row in rows
            if row["multi_tc_rule"] == "earliest_finish" and row["batch_exponent"] == 1.0}


def run_idle(prod, res, duration, estimates=()):
    rows, _ = idle_tc(prod, res, [], duration, 1.0, estimates=estimates, civs={1: "Franks"})
    return rows_by_age(rows)


class BoundedIdleTests(unittest.TestCase):
    def test_without_arrivals_or_clicks_the_dark_age_keeps_the_whole_game(self):
        rows = run_idle([vq(0, n=2)], [], 200_000)
        self.assertEqual(list(rows), [DARK, FEUDAL, CASTLE, "Imperial Age"])
        self.assertEqual([row["idle_s"] for row in rows.values()], [150, 0, 0, 0])
        self.assertTrue(all("bound_exceeded" not in row for row in rows.values()))

    def test_clicks_without_arrivals_split_the_game_at_the_estimate(self):
        estimates = one([100_000], duration=600_000)
        rows = run_idle([vq(0, n=2)], [ageres(100_000)], 600_000, estimates)
        self.assertEqual(list(rows), [DARK, FEUDAL])
        self.assertEqual({row["boundary"] for row in rows.values()}, {"estimated"})
        lo = estimates[0].lo_ms / 1000
        self.assertLess(rows[DARK]["idle_s"], lo)
        self.assertEqual(rows[FEUDAL]["idle_s"], round(600 - 100 - 130, 1))

    def test_estimated_research_flushes_the_modelled_queue_like_an_observed_one(self):
        prod, res = [vq(0, n=10)], [ageres(100_000)]
        observed, _ = idle_tc(prod, res, [age_row(1, FEUDAL, 100_000, 230_000)], 600_000, 1.0)
        estimated = run_idle(prod, res, 600_000, one([100_000], duration=600_000))
        self.assertEqual(estimated[FEUDAL]["idle_s"], 370)
        self.assertEqual(rows_by_age(observed)[FEUDAL]["idle_s"], 370)

    def test_a_value_above_the_physical_bound_is_withheld(self):
        # La investigación no ocupa ningún TC conocido: todo el tramo parece inactivo.
        research = dict(ageres(10_000), building_ids=[])
        estimates = one([10_000], duration=600_000)
        dark = run_idle([vq(0)], [research], 600_000, estimates)[DARK]
        self.assertIsNone(dark["idle_s"])
        self.assertIsNone(dark["idle_inner_s"])
        self.assertIsNone(dark["idle_tail_s"])
        self.assertTrue(dark["bound_exceeded"])

    def test_a_long_queue_before_the_click_stays_within_the_bound(self):
        rows = run_idle([vq(0, n=4)], [ageres(100_000)], 600_000, one([100_000], duration=600_000))
        self.assertEqual(rows[DARK]["idle_s"], 0)
        self.assertNotIn("bound_exceeded", rows[DARK])

    def test_research_cut_by_the_end_of_the_game_is_not_discounted(self):
        research = dict(ageres(100_000), building_ids=[])
        estimates = one([100_000], duration=150_000)
        self.assertEqual(estimates[0].status, "not_reached")
        dark = run_idle([vq(0)], [research], 150_000, estimates)[DARK]
        self.assertEqual((dark["idle_s"], dark["idle_bound_s"]), (125, 150))

    def test_tc_count_uses_first_modelled_order_and_half_open_age_windows(self):
        prod = [vq(5_000), vq(200_000, tc=2), vq(300_000, tc=3), vq(350_000, tc=4),
                dict(vq(100_000, tc=5), unit="Unknown"), vq(600_000, tc=6)]
        research = [dict(ageres(250_000, tc=4), tech="Loom", is_age_up=False)]
        ages = [age_row(1, FEUDAL, None, 200_000)]
        rows, _ = idle_tc(prod, research, ages, 600_000, 1.0)
        dark, feudal, castle, imperial = rows_by_age(rows).values()
        fields = ("n_tcs_identified", "tc_active_s", "tc_equivalent")
        self.assertEqual([tuple(row[key] for key in fields) for row in (dark, feudal, castle, imperial)],
                         [(1, 200.0, 1.0), (4, 1450.0, 3.62), (None, None, None), (None, None, None)])
        self.assertEqual({row["n_tcs"] for row in rows}, {6})
        self.assertEqual({row["unknown_tc_orders"] for row in rows}, {1})

    def test_zero_length_reached_age_has_no_tc_equivalent(self):
        rows, _ = idle_tc([vq(0)], [], [age_row(1, FEUDAL, None, 50_000)], 50_000, 1.0)
        feudal = rows_by_age(rows)[FEUDAL]
        self.assertEqual((feudal["n_tcs_identified"], feudal["tc_active_s"]), (1, 0.0))
        self.assertIsNone(feudal["tc_equivalent"])

    def test_observed_scenarios_preserve_the_v3_idle_components(self):
        from scripts.idle_tc_tc_count_repro import MID_CASTLE_TC, ONE_TC, SECOND_TC, rows_for

        cases = [
            (ONE_TC, [0, 0, 0, 0], [0, 0, 0, 0], [1, 1, 1, 1], [600, 600, 600, 200]),
            (ONE_TC + SECOND_TC, [0, 0, 475, 200], [0, 0, 475, 200], [1, 1, 2, 2], [600, 600, 1100, 400]),
            (ONE_TC + MID_CASTLE_TC, [0, 0, 275, 200], [0, 0, 275, 200], [1, 1, 2, 2], [600, 600, 900, 400]),
        ]
        for prod, totals, tails, counts, bounds in cases:
            with self.subTest(counts=counts, bounds=bounds):
                rows = rows_for(prod)
                self.assertEqual([row["n_tcs"] for row in rows], [counts[-1]] * 4)
                self.assertEqual([row["idle_s"] for row in rows], totals)
                self.assertEqual([row["idle_inner_s"] for row in rows], [0] * 4)
                self.assertEqual([row["idle_tail_s"] for row in rows], tails)
                self.assertEqual([row["n_tcs_identified"] for row in rows], counts)
                self.assertEqual([row["idle_bound_s"] for row in rows], bounds)
                for row in rows:
                    self.assertLessEqual(row["idle_s"], row["idle_bound_s"] + IDLE_BOUND_TOLERANCE_S)
        self.assertEqual(rows_for(ONE_TC + MID_CASTLE_TC)[2]["tc_equivalent"], 1.5)

    def test_estimated_windows_use_end_hi_for_identified_tcs(self):
        estimates = one([100_000], duration=600_000)
        lo, hi = estimates[0].lo_ms / 1000, estimates[0].hi_ms / 1000
        for late_order in (None, 200_000, 250_000, 400_000):
            for research in ([], [ageres(100_000)]):
                with self.subTest(late_order=late_order, research=bool(research)):
                    prod = [vq(0)] + ([vq(late_order, tc=2)] if late_order is not None else [])
                    rows = run_idle(prod, research, 600_000, estimates)
                    dark = rows[DARK]
                    first_orders = [0.]
                    if late_order == 200_000:
                        first_orders.append(200.)
                    clicks = [100.] if research else []
                    self.assertEqual(dark["n_tcs_identified"], len(first_orders))
                    self.assertAlmostEqual(dark["tc_active_s"], sum(lo - start for start in first_orders))
                    self.assertAlmostEqual(dark["idle_bound_s"], idle_age_bound(DARK, first_orders, 0., hi, clicks, "Franks"))
                    for row in rows.values():
                        self.assertNotIn("bound_exceeded", row)
                        self.assertLessEqual(row["idle_s"], row["idle_bound_s"] + IDLE_BOUND_TOLERANCE_S)

    def test_late_tc_no_longer_masks_bound_exceeded_from_untargeted_research(self):
        research = dict(ageres(10_000), building_ids=[])
        estimates = one([10_000], duration=600_000)
        hi = estimates[0].hi_ms / 1000
        v3_idle = round((estimates[0].lo_ms - 25_000) / 1000, 1)
        self.assertEqual(v3_idle, 112.5)
        v3_bound = idle_age_bound(DARK, 2, 0., hi, [10.], "Franks")
        self.assertAlmostEqual(v3_bound, 332.55, places=2)
        self.assertLess(v3_idle, v3_bound)

        dark = run_idle([vq(0), vq(400_000, tc=2)], [research], 600_000, estimates)[DARK]
        self.assertEqual((dark["n_tcs"], dark["n_tcs_identified"]), (2, 1))
        self.assertAlmostEqual(dark["idle_bound_s"], 102.55, places=2)
        self.assertGreater(v3_idle, dark["idle_bound_s"] + IDLE_BOUND_TOLERANCE_S)
        self.assertTrue(dark["bound_exceeded"])
        self.assertEqual([dark[field] for field in ("idle_s", "idle_inner_s", "idle_tail_s")], [None] * 3)

    def test_physical_bound_also_applies_to_the_published_rounding(self):
        prod = [vq(1_452, n=5), vq(300_000, tc=2)]
        research = dict(ageres(50_000), building_ids=[])
        ages = [age_row(1, FEUDAL, 50_000, 200_012)]
        rows, _ = idle_tc(prod, [research], ages, 600_000, 1.0, civs={1: "Franks"})
        dark = rows_by_age(rows)[DARK]
        total = (200_012 - 126_452) / 1000
        limit = dark["idle_bound_s"] + IDLE_BOUND_TOLERANCE_S
        self.assertLessEqual(total, limit)
        self.assertGreater(round(total, 1), limit)
        self.assertTrue(dark["bound_exceeded"])
        self.assertIsNone(dark["idle_s"])

    def test_manual_validation_does_not_add_up_a_withheld_row(self):
        row = dict(player=1, age=DARK, batch_exponent=1.0, idle_s=None, algorithm_version=3,
                   multi_tc_rule="earliest_finish")
        result = dict(meta=dict(me=1), players=[], tables=dict(idle_tc=[row]))
        observed = dict(idle_by_age={DARK: 10}, idle_total=10)
        self.assertEqual([(item[2], item[3]) for item in compare(result, observed)], [(None, None)] * 2)


class EstimatedStrategyTests(unittest.TestCase):
    def setUp(self):
        self.facts = synthetic_facts()
        self.arrivals = {player: {age: times["arrival_s"] * 1000 for age, times in ages.items()}
                         for player, ages in self.facts["ages"].items()}

    def classify(self, arrivals, **extra):
        return classify(self.facts["orders"], self.facts["catalog"], "ok", usable=True,
                        players=self.facts["players"], age_arrivals=arrivals, map_name="Arabia",
                        duration_s=1700, **extra)

    def test_without_usable_estimates_the_report_is_identical(self):
        base = self.classify(self.arrivals)
        self.assertEqual(base, self.classify(self.arrivals, estimated_arrivals={}))
        # Una llegada observada prevalece sobre cualquier estimación.
        self.assertEqual(base, self.classify(self.arrivals, estimated_arrivals={1: {FEUDAL: 1}}))

    def test_estimates_classify_but_never_read_as_observed(self):
        hidden = {2: self.arrivals[2]}
        report = self.classify(hidden, estimated_arrivals={1: self.arrivals[1]})
        own, rival = report["participants"]
        self.assertIn("age_arrivals_estimated", report["limits"])
        self.assertIsNotNone(own["opening"]["window"])
        evidence = [item["evidence"] for level in ("opening", "transition", "plan")
                    for item in own[level]["evidence"]]
        self.assertTrue(evidence)
        self.assertNotIn("observed", evidence)
        self.assertIsNone(own["signals"]["feudal_arrival_s"])
        self.assertIsNone(own["signals"]["castle_arrival_s"])
        self.assertEqual(rival, self.classify(hidden)["participants"][1])


    def test_an_unknown_military_share_does_not_imply_aggression_on_estimates(self):
        def plan(arrivals, **extra):
            report = self.classify(arrivals, investment=None, **extra)
            return {label["id"] for label in report["participants"][0]["plan"]["labels"]}

        # Con llegadas observadas la regla conserva su tolerancia a la cuota desconocida.
        self.assertIn("plan.early_aggression", plan(self.arrivals))
        hidden = {2: self.arrivals[2]}
        self.assertNotIn("plan.early_aggression", plan(hidden, estimated_arrivals={1: self.arrivals[1]}))


class EstimatedReviewTests(unittest.TestCase):
    def setUp(self):
        self.facts = synthetic_facts()
        self.facts["ages"][1][CASTLE] = dict(click_s=1070, arrival_s=None)

    def with_estimate(self):
        ages = {player: dict(values) for player, values in self.facts["ages"].items()}
        ages[1][CASTLE] = dict(ages[1][CASTLE], arrival_est_s=dict(lo=1226.0, hi=1320.0))
        return dict(self.facts, ages=ages)

    @staticmethod
    def others(report):
        return [{key: value for key, value in item.items() if key != "priority"}
                for item in report["findings"] if item["id"] != "finding.age_timing"]

    def test_estimate_only_reaches_the_timing_finding(self):
        plain, estimated = review(self.facts), review(self.with_estimate())
        timing = next(item for item in entries(estimated, "finding.age_timing")
                      if item["params"]["age"] == CASTLE)
        self.assertEqual(timing["evidence"], "estimated")
        self.assertIsNone(timing["params"]["arrival_s"])
        self.assertEqual((timing["params"]["arrival_est_s"], timing["params"]["arrival_basis"]),
                         ([1226.0, 1320.0], "estimated"))
        self.assertIn("age_arrivals_estimated", estimated["limits"])
        self.assertNotIn("age_arrivals_estimated", plain["limits"])
        self.assertEqual(self.others(estimated), self.others(plain))

    def idle(self, issues, comparable=False):
        row = dict(idle_s=400, comparable=comparable, issues=issues, n_tcs=1)
        self.facts["idle_tc"] = {1: {FEUDAL: row}, 2: {FEUDAL: idle_row(0)}}
        return review(self.facts)

    def test_estimated_window_uses_only_the_absolute_threshold(self):
        finding, = entries(self.idle([IDLE_ESTIMATED_BOUNDARY_ISSUE]), "finding.villager_production_gap")
        self.assertEqual(finding["params"]["age_boundary"], "estimated")
        self.assertNotIn("opponent_idle_tc_s", finding["params"])
        self.assertNotIn("gap_s", finding["params"])

    def test_any_other_reason_still_blocks_the_row(self):
        for issues in ([IDLE_ESTIMATED_BOUNDARY_ISSUE, IDLE_BOUND_EXCEEDED_ISSUE], ["otro motivo"]):
            with self.subTest(issues=issues):
                report = self.idle(issues)
                self.assertEqual(entries(report, "finding.villager_production_gap"), [])
                self.assertIn("idle_tc_not_comparable", report["limits"])


class CounterOptionTimingTests(unittest.TestCase):
    def facts(self, own_feudal=600, orders=()):
        return dict(
            players=[dict(player=i, civ="Aland", team=i) for i in (1, 2)],
            me=1, duel_confirmed=True, complete=True, duration_s=1000,
            ages={1: {FEUDAL: dict(click_s=490, arrival_s=own_feudal)},
                  2: {FEUDAL: dict(click_s=600, arrival_s=700)}},
            orders=[*orders, unit(ARCHER, 750, 6, player=2), unit(VILLAGER, 760, 6)],
            catalog=extended_catalog("• Skirmishers +17% HP, +12 carry capacity in Feudal Age<br>"),
            catalog_state="ok",
        )

    def test_options_say_since_when_they_were_available(self):
        item, = entries(review(self.facts()), "finding.counter_option")
        params = item["params"]
        self.assertEqual((item["verdict"], params["threat_s"], params["prior_orders"]), ("improvement", 750, []))
        self.assertEqual({option["available_from_s"] for option in params["options"]}, {600})

    def test_margin_starts_at_access_when_no_option_existed_at_the_threat(self):
        report = review(self.facts(own_feudal=800))
        item, = entries(report, "finding.counter_option")
        self.assertEqual((item["params"]["threat_s"], item["params"]["ready_s"]), (750, 800))
        short = review(dict(self.facts(own_feudal=800), duration_s=979))
        self.assertEqual(short["matchups"][0]["status"], "too_short")
        self.assertEqual(entries(short, "finding.counter_option"), [])

    def test_earlier_orders_of_the_response_turn_it_into_context(self):
        report = review(self.facts(orders=[unit(SKIRM, 620, 2), unit(SKIRM, 650, 3)]))
        item, = entries(report, "finding.counter_option")
        self.assertEqual(item["verdict"], "context")
        self.assertEqual(item["params"]["prior_orders"],
                         [dict(unit_id=SKIRM, unit_name="Skirmisher", amount=5, last_t_s=650)])


if __name__ == "__main__":
    unittest.main()
