"""Pruebas sintéticas de los huecos individuales del Game State Engine."""

from unittest import TestCase

from rtslab.analysis import game_state_v2 as v2, game_state_v3 as v3, game_state_v4 as v4
from scripts import game_state_report, p1_diagnose
from test_game_state import INITIAL, queue, research
from test_game_state_v2 import V2Catalog, commands, queue_bytes, replay, special, special_bytes

MILITIA = 74
SPEARMAN = 93
BARRACKS = 12


class BarracksCatalog(V2Catalog):
    times = {**V2Catalog.times, ("unit", MILITIA): 21, ("unit", SPEARMAN): 22}


P1_QUEUE = (
    queue(1, 0, [100], MILITIA, 5),
    queue(2, 100, [100], SPEARMAN),
    queue(3, 200, [100], SPEARMAN),
    queue(4, 300, [100], SPEARMAN),
    queue(5, 400, [100], MILITIA, 2),
)
P1_INITIAL = dict(status="ok", objects=[
    dict(instance_id=100, owner=1, class_id=80, object_id=BARRACKS, x=2, y=2),
])


def simulate(*events, cancels=(), engine=v4, initial=INITIAL, raw=()):
    entries = [(seq, "SPECIAL", special_bytes(100, slot=slot)) for seq, slot in cancels]
    return engine.build(replay(events), BarracksCatalog(), initial, commands=commands(events, *raw, *entries))


class GameState4Tests(TestCase):
    def test_p1_b_queue_of_ten(self):
        for slot, entry in ((9, (5, 1)), (6, (3, 0)), (0, (1, 0))):
            with self.subTest(slot=slot):
                state = simulate(*P1_QUEUE, special(6, 1000), cancels=[(6, slot)], initial=P1_INITIAL)
                row, = state["cancellations"]
                self.assertEqual((row["status"], row["slot_semantics"], row["item"]["evidence"]),
                                 ("matched", "unit", "reconstructed"))
                jobs = state["queues"][0]["jobs"]
                self.assertEqual([job["entry"] for job in jobs if job["status"] == "cancelled"], [entry])
                if slot == 0:
                    self.assertEqual(jobs[1]["start_ms"]["value"], 1000)
        for slot, status, entry in ((9, "no_pending_item", []), (6, "no_pending_item", []),
                                    (2, "matched", [(5, 1)])):
            with self.subTest(group_slot=slot):
                state = simulate(*P1_QUEUE, special(6, 1000), cancels=[(6, slot)], engine=v3, initial=P1_INITIAL)
                row, = state["cancellations"]
                self.assertEqual((row["status"], row["slot_semantics"]), (status, "group"))
                self.assertEqual([job["entry"] for job in state["queues"][0]["jobs"]
                                  if job["status"] == "cancelled"], entry)

    def test_mixed_queue_cancels_technology_and_releases_it_for_research(self):
        orders = (queue(1, 0, [100], amount=2), research(2, 100, 22), queue(3, 200, [100]))
        state = simulate(*orders, special(4, 300), special(5, 400), research(6, 500, 22),
                         cancels=[(4, 4), (5, 2)])
        missing, matched = state["cancellations"]
        self.assertEqual(missing["status"], "no_pending_item")
        self.assertEqual(missing["item"]["reason"], "no_pending_item")
        self.assertEqual((matched["status"], matched["item"]["value"]["kind"]), ("matched", "tech"))
        cancelled, = state["orders"][1]["jobs"]
        self.assertEqual(cancelled["status"], "cancelled")
        self.assertIsNone(cancelled["effective_finish_ms"]["value"])
        retried, = state["orders"][-1]["jobs"]
        self.assertEqual(retried["status"], "completed")

    def test_villagers_use_individual_slots(self):
        events = (queue(1, 0, [100], amount=5), special(2, 1000), special(3, 2000))
        for engine, status in ((v4, "matched"), (v3, "ambiguous_slot")):
            with self.subTest(engine=engine.VERSION):
                state = simulate(*events, cancels=[(2, 4), (3, 3)], engine=engine)
                self.assertEqual([row["status"] for row in state["cancellations"]], [status, status])
                jobs = state["queues"][0]["jobs"]
                self.assertEqual([job["terminal_seq"] for job in reversed(jobs) if job["status"] == "cancelled"],
                                 [2, 3])

    def test_repeated_slot_removes_successive_entries_in_order(self):
        orders = (queue(1, 0, [100], amount=6),)
        state = simulate(*orders, special(2, 1000), special(3, 2000), cancels=[(2, 1), (3, 1)])
        jobs = state["queues"][0]["jobs"]
        self.assertEqual([(job["entry"], job["terminal_seq"]) for job in jobs if job["status"] == "cancelled"],
                         [((1, 1), 2), ((1, 2), 3)])
        self.assertEqual([(job["entry"], job["start_ms"]["value"]) for job in jobs if job["status"] == "completed"],
                         [((1, 0), 0), ((1, 3), 25000), ((1, 4), 50000), ((1, 5), 75000)])

    def test_extend_removes_one_entry_per_selected_building(self):
        raw = [(1, "DE_QUEUE", queue_bytes(100, 101, amount=6)),
               (2, "SPECIAL", special_bytes(100, 101, slot=1, extend=True)),
               (3, "SPECIAL", special_bytes(100, slot=1))]
        state = simulate(queue(1, 0, [100, 101], amount=6), special(2, 1000), special(3, 2000), raw=raw)
        self.assertEqual([(row["building_instance_id"], row.get("multiple_unverified", False))
                          for row in state["cancellations"]], [(100, True), (101, True), (100, False)])
        for producer in state["queues"]:
            self.assertEqual(sum(job["status"] == "cancelled" and job["terminal_seq"] == 2
                                 for job in producer["jobs"]), 1)

    def test_no_cancellation_matches_v3(self):
        baseline = simulate(*P1_QUEUE, initial=P1_INITIAL, engine=v3)
        state = simulate(*P1_QUEUE, initial=P1_INITIAL)
        self.assertEqual(state["algorithm"]["version"], 4)
        self.assertEqual(state["algorithm"]["rules"]["cancel_slots"], "unit")
        self.assertEqual(baseline["algorithm"]["version"], 3)
        self.assertEqual(baseline["algorithm"]["rules"]["cancel_slots"], "group")
        self.assertEqual(state, dict(baseline, algorithm=dict(
            baseline["algorithm"], version=4, rules=dict(baseline["algorithm"]["rules"], cancel_slots="unit"))))
        self.assertEqual(v4.state_at(state, 30_000), v3.state_at(baseline, 30_000))
        self.assertIn('id="gantt"', game_state_report.render_html(state, 30_000))

    def test_invalid_slot_semantics_raise(self):
        with self.assertRaises(ValueError):
            v2._build(replay([]), None, INITIAL, cancel_slots="invalid")

    def test_p1_report_displays_both_readings_and_extend(self):
        events = (*P1_QUEUE, special(6, 1000))
        raw = commands(events, (6, "SPECIAL", special_bytes(100, slot=9, extend=True)))
        markdown = p1_diagnose.diagnose(replay(events), raw)
        self.assertIn("| Hueco individual |", markdown)
        self.assertIn("Cancelaciones con extend=1: 1", markdown)
        row = next(line for line in markdown.splitlines() if "SPECIAL / no_pending_item" in line)
        self.assertIn("74 Militia / matched", row)
        self.assertTrue(row.endswith("| extend=1 |"))
