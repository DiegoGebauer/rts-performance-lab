import unittest

from rtslab.knowledge.refdata import villager_ids
from rtslab.metrics.metrics import BATCH_EXPONENTS, compute, idle_tc
from rtslab.ui.data import idle_by_age, tbl
from rtslab.validation.manual import compare

from test_poc import age_row, ageres, vq


def multi(t, targets, amount=1, seq=0):
    return dict(vq(t, n=amount, seq=seq), building_ids=targets)


def dark_idle(rows, rule="earliest_finish", exponent=1.0):
    return next(r for r in rows if r["age"] == "Dark Age" and r["multi_tc_rule"] == rule
                and r["batch_exponent"] == exponent)


def tail_starts(gaps):
    return {g["tc_id"]: g["start_ms"] for g in gaps if g["kind"] == "tail"}


class IdleTCVersionTwoTests(unittest.TestCase):
    def test_single_unit_adds_25_seconds_to_earlier_queue(self):
        initial = [vq(0, tc=1, n=2), vq(0, tc=2)]
        before, _ = idle_tc(initial, [], [], 100_000, 1.0)
        after, gaps = idle_tc([*initial, multi(5_000, [1, 2])], [], [], 100_000, 1.0)
        self.assertEqual(dark_idle(before)["idle_s"] - dark_idle(after)["idle_s"], 25)
        self.assertEqual(tail_starts(gaps), {1: 50_000, 2: 50_000})
        self.assertEqual(dark_idle(after)["ambiguous_multi_orders"], 0)
        self.assertTrue(all(row["algorithm_version"] == 3 and row["evidence"] == "estimated"
                            for row in after + gaps))
        self.assertTrue(all(g["multi_tc_rule"] == "earliest_finish" for g in gaps))

    def test_single_tc_preserves_both_batch_exponents(self):
        rows, _ = idle_tc([vq(0, n=2), vq(60_000)], [], [], 110_000, 1.0)
        for exp, expected_idle in ((1.0, 35), (0.8, 41.5)):
            with self.subTest(exponent=exp):
                base = dark_idle(rows, exponent=exp)
                legacy = dark_idle(rows, "per_building", exp)
                self.assertEqual(base["idle_s"], expected_idle)
                self.assertEqual(base, dict(legacy, multi_tc_rule="earliest_finish"))

    def test_ambiguous_three_units_are_total_with_per_building_sensitivity(self):
        rows, gaps = idle_tc([multi(0, [2, 1], amount=3)], [], [], 100_000, 1.0)
        self.assertEqual(tail_starts(gaps), {1: 25_000, 2: 50_000})
        self.assertEqual(dark_idle(rows)["idle_s"], 200 - 25 * 3)
        self.assertEqual(dark_idle(rows, "per_building")["idle_s"], 200 - 25 * 3 * 2)
        self.assertTrue(all(row["ambiguous_multi_orders"] == 1 for row in rows))
        self.assertEqual(dark_idle(rows, exponent=0.8)["idle_s"], round(200 - 25 * (1 + 2 ** .8), 1))
        self.assertEqual(dark_idle(rows, "per_building", 0.8)["idle_s"], round(200 - 50 * 3 ** .8, 1))

    def test_successive_orders_respect_queue_and_order_of_ids(self):
        orders = [multi(0, [2, 1], seq=0), multi(0, [2, 1], seq=1), multi(0, [1, 2], seq=2)]
        for n, expected in enumerate(({1: 0, 2: 25_000}, {1: 25_000, 2: 25_000},
                                      {1: 50_000, 2: 25_000}), start=1):
            with self.subTest(order_count=n):
                _, gaps = idle_tc(orders[:n][::-1], [], [], 100_000, 1.0)
                self.assertEqual(tail_starts(gaps), expected)
        _, gaps = idle_tc([*orders, multi(60_000, [2, 1])], [], [], 100_000, 1.0)
        self.assertEqual(tail_starts(gaps), {1: 50_000, 2: 85_000})

    def test_age_resync_with_single_and_multi_tc_research(self):
        prod = [vq(0, tc=1, n=4), vq(0, tc=2, n=3)]
        ages = [age_row(1, "Feudal Age", 10_000, 145_000)]
        for targets, phantom, total, tails in (([1], 85, 180, {1: 145_000, 2: 75_000}),
                                               ([1, 2], 145, 110, {1: 145_000, 2: 145_000})):
            with self.subTest(targets=targets):
                res = [dict(ageres(10_000), building_ids=targets)]
                rows, gaps = idle_tc(prod, res, ages, 200_000, 1.0)
                self.assertEqual(sum(r["idle_s"] for r in rows if r["multi_tc_rule"] == "earliest_finish"
                                     and r["batch_exponent"] == 1.0), total)
                self.assertEqual(dark_idle(rows)["queue_resync_phantom_s"], phantom)
                actual_tails = {tc: min(g["start_ms"] for g in gaps if g["tc_id"] == tc and g["kind"] == "tail")
                                for tc in targets}
                self.assertEqual(actual_tails, {tc: tails[tc] for tc in targets})
                for exp in BATCH_EXPONENTS:
                    base = [r for r in rows if r["multi_tc_rule"] == "earliest_finish" and r["batch_exponent"] == exp]
                    legacy = [dict(r, multi_tc_rule="earliest_finish") for r in rows
                              if r["multi_tc_rule"] == "per_building" and r["batch_exponent"] == exp]
                    self.assertEqual(base, legacy)

    def test_civilization_does_not_change_nominal_production_time(self):
        replay = dict(meta=dict(duration_ms=100_000), chat=[],
                      events=[dict(action="DE_QUEUE", seq=0, t_ms=0, player=1,
                                   p=dict(unit_id=min(villager_ids()), amount=1, object_ids=[1]))])
        with_bonus, cal = compute(dict(replay, players=[dict(number=1, civ="Persians")]))
        without_bonus, _ = compute(dict(replay, players=[dict(number=1, civ="Franks")]))
        self.assertEqual(with_bonus["idle_tc"], without_bonus["idle_tc"])
        self.assertEqual(dark_idle(with_bonus["idle_tc"])["idle_s"], 75)
        self.assertEqual({k: cal[k] for k in ("idle_tc_version", "multi_tc_rule", "amount_rule_evidence")},
                         dict(idle_tc_version=3, multi_tc_rule="earliest_finish", amount_rule_evidence="sage_build_175278"))
        self.assertIn("bonificaciones de producción de civilización", idle_tc.__doc__ or "")

    def test_streamlit_and_manual_read_only_the_primary_rule(self):
        legacy = dict(player=1, age="Dark Age", batch_exponent=1.0, idle_s=50,
                      idle_inner_s=0, idle_tail_s=50, n_tcs=2)
        base = dict(legacy, algorithm_version=2, multi_tc_rule="earliest_finish", idle_s=75, idle_tail_s=75)
        alternate = dict(legacy, algorithm_version=2, multi_tc_rule="per_building")
        for rows, expected in (([legacy], 50), ([legacy, base, alternate], 75)):
            with self.subTest(expected=expected):
                result = dict(meta=dict(me=1), players=[], tables=dict(idle_tc=rows))
                self.assertEqual(tbl(result, "idle_tc").idle_s.tolist(), [expected])
                self.assertEqual(idle_by_age(result, 1).iloc[0].idle_s, expected)
                self.assertEqual(compare(result, dict(idle_total=0))[0][2], expected)
