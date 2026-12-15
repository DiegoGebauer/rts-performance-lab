from unittest import TestCase

from rtslab.analysis import game_state_v3, game_state_v4, production_summary
from test_game_state import INITIAL, event, queue, research
from test_game_state_v2 import V2Catalog, commands, replay, special, special_bytes


class ProductionSummaryTests(TestCase):
    def summarize(self, *events, cancellations=()):
        source = replay(events)
        source["players"].append(dict(number=2))
        raw = [(seq, "SPECIAL", special_bytes(*ids, slot=slot)) for seq, ids, slot in cancellations]
        state = game_state_v3.build(source, V2Catalog(), INITIAL, commands=commands(events, *raw))
        return production_summary.summarize(state)

    def test_multi_building_commands_and_unknown_targets(self):
        result = self.summarize(
            queue(1, 0, [100, 101], 279, 3), special(2, 1000), special(3, 2000),
            queue(4, 3000, [102], 279, player=2),
            cancellations=[(2, [100, 101], 0), (3, [101], 9)],
        )
        first, second = result["unit_orders"]["participants"]
        self.assertEqual(first["cancel_commands"], dict(value=2, evidence="observed"))
        self.assertEqual(first["unmatched_cancellations"]["value"], 1)
        self.assertTrue(first["net_is_upper_bound"])
        self.assertEqual(second["cancel_commands"]["value"], 0)
        self.assertFalse(second["net_is_upper_bound"])
        unit = first["units"][0]
        self.assertEqual([unit[key]["value"] for key in ("ordered", "cancelled", "net_ordered")], [3, 2, 1])
        self.assertEqual([(r["seq"], r["order_seq"], r["unit_id"], r["status"])
                          for r in result["unit_orders"]["cancellations"]],
                         [(2, 1, 279, "matched"), (2, 1, 279, "matched"), (3, None, None, "no_pending_item")])
        self.assertEqual(result["order_removals"][0]["removed"], 2)

    def test_ambiguous_slot_and_original_unit_id(self):
        result = self.summarize(
            queue(1, 0, [100], 83, 2), queue(2, 1000, [100], 293), special(3, 2000),
            cancellations=[(3, [100], 2)],
        )
        participant = result["unit_orders"]["participants"][0]
        one, two = participant["units"]
        self.assertTrue(participant["net_is_upper_bound"])
        self.assertEqual(one["net_ordered"]["value"], 2)
        self.assertEqual(two["cancelled_ambiguous"]["value"], 1)
        self.assertEqual(two["net_ordered"]["value"], 0)
        self.assertEqual(result["unit_orders"]["cancellations"][0]["unit_id"], 293)

    def test_double_entry_delete_and_unqueued_orders(self):
        result = self.summarize(
            queue(1, 0, [100], 2579, 3), special(2, 1000), event(3, 20_000, "DELETE", [100]),
            queue(4, 21_000, [], 279, 2),
            cancellations=[(2, [100], 0)],
        )
        unqueued, pair = result["unit_orders"]["participants"][0]["units"]
        self.assertEqual([pair[k]["value"] for k in ("ordered", "cancelled", "removed_with_building", "net_ordered")],
                         [3, 1, 1, 1])
        self.assertEqual(unqueued["unqueued"]["value"], 2)
        self.assertEqual(unqueued["net_ordered"]["value"], 2)
        self.assertEqual([row["estimated_produced"]["value"] for row in result["unit_estimates"]], [None, 2])
        self.assertEqual(len(result["unit_orders"]["cancellations"]), 1)

    def test_unknown_decode_is_not_zero(self):
        source = replay([queue(1, 0, [100]), research(2, 1000, 22)])
        result = production_summary.summarize(game_state_v3.build(source, V2Catalog(), INITIAL))
        self.assertIsNone(result["unit_orders"]["cancellations"])
        participant = result["unit_orders"]["participants"][0]
        self.assertEqual(participant["cancel_commands"], dict(value=None, evidence="unknown"))
        self.assertIsNone(participant["units"][0]["net_ordered"]["value"])
        self.assertIsNone(result["order_removals"])

    def test_partial_decode_preserves_observed_commands(self):
        events = [queue(1, 0, [100], 279), special(2, 1000), special(3, 2000)]
        raw: production_summary.Row = commands(events, (2, "SPECIAL", special_bytes(100)))
        raw["by_seq"][3] = dict(action="SPECIAL", layout_mismatch=True)
        raw["layout_mismatch"]["SPECIAL"] = 1
        state = game_state_v3.build(replay(events), V2Catalog(), INITIAL, commands=raw)
        result = production_summary.summarize(state)
        participant = result["unit_orders"]["participants"][0]
        self.assertEqual(participant["cancel_commands"]["value"], 1)
        self.assertTrue(participant["net_is_upper_bound"])
        self.assertEqual(result["unit_orders"]["cancellations"][0]["status"], "matched")
        self.assertIsNone(result["unit_estimates"][0]["estimated_produced"]["value"])

    def test_extend_marks_only_the_cancelling_participants_net_as_upper_bound(self):
        events = [queue(1, 0, [100], amount=5), queue(2, 0, [101], amount=2, player=2),
                  special(3, 1000), special(4, 2000)]
        events[3]["player"] = 2
        source = replay(events)
        source["players"].append(dict(number=2))
        raw = commands(events, (3, "SPECIAL", special_bytes(100, slot=4, extend=True)),
                       (4, "SPECIAL", special_bytes(101, slot=1, player=2)))
        result = production_summary.summarize(game_state_v4.build(source, V2Catalog(), INITIAL, commands=raw))
        first, second = result["unit_orders"]["participants"]
        self.assertTrue(first["net_is_upper_bound"])
        self.assertFalse(second["net_is_upper_bound"])
        for participant, net in ((first, 4), (second, 1)):
            unit, = participant["units"]
            self.assertEqual([unit[key]["value"] for key in ("cancelled", "cancelled_ambiguous", "net_ordered")],
                             [1, 0, net])
        self.assertEqual([(row["slot_semantics"], row["multiple_unverified"])
                          for row in result["unit_orders"]["cancellations"]], [("unit", True), ("unit", False)])
