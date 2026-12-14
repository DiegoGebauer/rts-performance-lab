"""Regresión sintética de cotas, horizontes y comparación entre motores."""

from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from rtslab.analysis import game_state as v1, game_state_v2 as v2, game_state_v3 as v3
from scripts import game_state_report as report
from test_game_state import INITIAL, build_order, entity, event, queue, target
from test_game_state_v2 import V2Catalog, commands, queue_bytes, special, special_bytes
from test_resources import extract_nomad


def replay(events):
    return dict(events=list(events), players=[dict(number=1), dict(number=2)],
                meta=dict(duration_ms=1_300_000, game_build=175278, usable=True, end_confirmed=True))


def run(*events, initial=INITIAL, engine=v3, raw=(), **options):
    return engine.build(replay(events), V2Catalog(), initial, commands=commands(events, *raw), **options)


def snapshot(state, time, player=1):
    return v3.state_at(state, time)["players"][str(player)]["production"]


def bounds(state, time, player=1):
    row = snapshot(state, time, player)
    return row["lower_bound_units"]["value"], row["lower_bound_villagers"]["value"]


class BoundsTests(TestCase):
    def test_first_selector_and_exclusions_in_chronological_order(self):
        events = [event(9, 200, "MOVE", [150], player=2), event(5, 100, "WALL", [150], player=2),
                  event(4, 100, "MOVE", [150], player=1), event(6, 90, "MOVE", [151], player=2),
                  event(1, 95, "MOVE", [151], player=1), event(2, 98, "MOVE", [100, 152, 153, 154]),
                  queue(10, 210, [152]), special(11, 220, ident=153),
                  build_order(12, 230, 22), target(13, 240, 154, 22), target(14, 250, 155, 23)]
        raw = [(11, "SPECIAL", special_bytes(153))]
        state = run(*events, raw=raw, id_order_bound=False)
        self.assertEqual(bounds(state, 89), (0, 0))
        self.assertEqual(bounds(state, 100), (1, 1))
        self.assertEqual(bounds(state, 200, 2), (1, 0))
        self.assertEqual(bounds(state, 250), (1, 1))
        self.assertEqual(entity(state, 150)["lower_bounds"]["units"],
                         dict(player=1, t_ms=100, evidence="reconstructed", guaranteed=False))
        self.assertTrue(all("lower_bounds" not in entity(state, ident) for ident in (100, 152, 153, 154, 155)))
        self.assertEqual(state, run(*reversed(events), raw=raw, id_order_bound=False))

    def test_villager_evidence_is_retrospective_and_traps_veto_it(self):
        events = [event(1, 10, "MOVE", [110, 111, 112, 113, 114]),
                  build_order(2, 20, 1, kind=199, ids=(110,)), event(3, 25, "WALL", [110, 114]),
                  build_order(4, 30, 2, kind=598, ids=(111,)), build_order(5, 35, 3, kind=1665, ids=(112,)),
                  build_order(6, 40, 4, kind=70, ids=(113,))]
        state = run(*events, id_order_bound=False)
        self.assertEqual(bounds(state, 9), (0, 0))
        self.assertEqual(bounds(state, 10), (5, 2))
        for ident in (110, 111, 112):
            self.assertEqual(set(entity(state, ident)["lower_bounds"]), {"units"})
        for ident in (113, 114):
            self.assertEqual(entity(state, ident)["lower_bounds"]["villagers"]["t_ms"], 10)

    def test_id_order_uses_selected_and_target_ids_without_foundation_timestamps(self):
        events = [build_order(1, 10, 50), target(2, 20, 149, 7),
                  target(3, 30, 155, 7), target(4, 40, 160, 50),
                  event(5, 45, "DELETE", [165]), event(6, 50, "SPECIAL", target_id=-1),
                  event(7, 60, "MOVE", [150, 161, 166]), event(8, 70, "WALL", [150])]
        state = run(*events)
        self.assertEqual(bounds(state, 29), (0, 0))
        self.assertEqual(bounds(state, 30), (1, 1))
        self.assertEqual(bounds(state, 45), (2, 1))
        self.assertEqual(bounds(state, 60), (3, 1))
        self.assertEqual(entity(state, 150)["id_order_bounds"]["1"]["villagers"],
                         dict(value=30, evidence="reconstructed", guaranteed=False,
                              retrospective=True, first_selection_ms=60))
        without = run(*events, id_order_bound=False)
        self.assertEqual(bounds(without, 59), (0, 0))
        self.assertEqual(bounds(without, 60), (3, 1))
        self.assertNotIn("id_order_bounds", entity(without, 150))
        previous = run(*events, engine=v2)
        self.assertEqual(v2.state_at(previous, 10)["players"]["1"]["production"]["lower_bound_units"]["value"], 1)

    def test_mule_cart_deduction_starts_at_order_and_respects_the_floors(self):
        events = [build_order(1, 10, 10, kind=1808), event(2, 20, "WALL", [150]),
                  event(3, 30, "MOVE", [151, 152]), build_order(4, 40, 40, kind=1808), target(5, 50, 180, 40),
                  build_order(6, 60, 60, kind=1808), build_order(7, 70, 70, kind=1808),
                  event(8, 80, "MOVE", [160], player=2)]
        state = run(*events, id_order_bound=False)
        self.assertEqual([bounds(state, t) for t in (9, 10, 20, 30, 40, 50, 60, 70)],
                         [(0, 0), (0, 0), (1, 1), (2, 1), (2, 1), (2, 1), (1, 1), (1, 1)])
        self.assertEqual(bounds(state, 80, 2), (1, 0))
        self.assertEqual(entity(state, 180)["link"]["build_seq"], 4)

    def test_bound_evidence_and_nomad_registry(self):
        nomad = extract_nomad()
        events = [queue(1, 5000, [1000]), event(2, 5500, "MOVE", [998, 999, 1001])]
        raw = [(1, "DE_QUEUE", queue_bytes(1000))]
        first = v1.build(replay(events), V2Catalog(), nomad)
        second = run(*events, initial=nomad, raw=raw, engine=v2)
        third = run(*events, initial=nomad, raw=raw)
        for state, engine in ((first, v1), (second, v2), (third, v3)):
            self.assertEqual(state["initial_max_id"]["value"], 999)
            prod = engine.state_at(state, 5500)["players"]["1"]["production"]
            self.assertEqual(prod["lower_bound_units"]["value"], 1)
            for key in ("lower_bound_units", "lower_bound_villagers"):
                self.assertEqual((prod[key]["evidence"], prod[key]["guaranteed"]), ("reconstructed", False))
        for state in (second, third):
            self.assertEqual(state["queues"][0]["start_ms"], 5000)
            self.assertEqual(state["production"][0]["population_capacity"]["reason"], "initial_tc_unavailable")
        self.assertEqual(bounds(run(*events, initial=None), 5500), (None, None))


class ReliabilityTests(TestCase):
    def test_reliability_is_cumulative_and_does_not_alter_the_simulation(self):
        events = [queue(1, 0, [100], amount=2), special(2, 5), queue(3, 600_000, []),
                  special(4, 700_000), queue(5, 1_200_000, [], player=2)]
        raw = [(2, "SPECIAL", special_bytes(100)), (4, "SPECIAL", special_bytes(100))]
        state = run(*events, raw=raw)
        previous = run(*events, raw=raw, engine=v2)
        for t, horizon, unknown, unmatched in ((5, "0-10", 0, 0), (599_999, "0-10", 0, 0),
                                               (600_000, "10-20", 1, 0), (699_999, "10-20", 1, 0),
                                               (700_000, "10-20", 1, 1), (1_200_000, "20+", 1, 1)):
            with self.subTest(t=t):
                prod = snapshot(state, t)
                self.assertEqual(prod["reliability"], dict(horizon=horizon, unknown_orders=unknown,
                                                           unmatched_cancellations=unmatched))
                prior = v2.state_at(previous, t)["players"]["1"]["production"]
                self.assertEqual({k: r for k, r in prod.items() if k not in {"t_ms", "reliability"}},
                                 {k: r for k, r in prior.items() if k != "t_ms"})
        self.assertEqual(snapshot(state, 1_200_000, 2)["reliability"],
                         dict(horizon="20+", unknown_orders=1, unmatched_cancellations=0))

    def test_report_uses_v3_and_keeps_both_comparisons(self):
        events = [queue(1, 0, [100], amount=2), event(2, 1000, "WALL", [150])]
        output = StringIO()
        with (patch("sys.argv", ["report", "synthetic", "--catalog", "synthetic-catalog", "--json", "synthetic.json",
                                 "--html", "synthetic.html", "--until", "10:00"]),
              patch.object(report, "parse_replay", return_value=replay(events)),
              patch.object(report.knowledge, "load_folder", return_value=V2Catalog()),
              patch.object(report.initial_objects, "read", return_value=INITIAL),
              patch.object(report.sync_samples, "read", return_value=None),
              patch.object(report.queue_commands, "read", return_value=commands(events)),
              patch.object(report, "output_path", side_effect=lambda path: path),
              patch.object(report, "write_new") as write, redirect_stdout(output)):
            report.main()
        outputs = {Path(call.args[0]).suffix: call.args[1] for call in write.call_args_list}
        data = json.loads(outputs[".json"])
        self.assertEqual([data[key]["algorithm"]["version"] for key in ("baseline", "comparison")], [1, 2])
        self.assertEqual(data["algorithm"]["version"], 3)
        self.assertIn("[1 – 2] · estimado 2", output.getvalue())
        self.assertIn("Horizonte 10-20 min", output.getvalue())
        self.assertIn("crece a partir de 10–20 minutos", output.getvalue())
        self.assertIn("Cota no garantizada – máximo ordenado", outputs[".html"])
