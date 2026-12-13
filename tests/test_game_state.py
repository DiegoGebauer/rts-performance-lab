"""Pruebas del Game State Engine con comandos y referencias sintéticos."""

from importlib.util import find_spec
import json
from pathlib import Path
from struct import pack
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from mgz.fast.enums import Operation
from rtslab.analysis import game_state
from rtslab.ingest import sync_samples
from rtslab.knowledge.catalog import Fact
from scripts import game_state_report as report, validate_game_state_sage as validation


class Catalog:
    id = "synthetic-v1"
    data = {
        "rules": {
            "first": {"unit": {"83": {"building": 109}, "279": {"building": 49}},
                      "tech": {"22": {"building": 109},
                               "101": {"building": 109, "requires": {"kind": "tech", "id": 22}},
                               "202": {"building": 49, "requires": {"kind": "unit", "id": 279}}}},
            "second": {"unit": {"279": {"building": 87}}},
        },
        "upgrade_techs": {"279": {"id": 201}},
    }
    times = {("building", 49): 40, ("building", 621): 120, ("unit", 83): 25, ("unit", 279): 30,
             ("tech", 22): 25, ("tech", 101): 130, ("tech", 201): 20, ("tech", 202): 30}

    def fact(self, kind, ident, field):
        return Fact(self.times.get((kind, ident)), "source" if (kind, ident) in self.times else "unknown_field")


INITIAL = dict(status="ok", objects=[
    dict(instance_id=90, owner=1, class_id=70, object_id=83, x=1, y=2),
    dict(instance_id=100, owner=1, class_id=80, object_id=109, x=2, y=2),
])


def event(seq, time, action, ids=(), player=1, **payload):
    return dict(seq=seq, t_ms=time, action=action, player=player, p=dict(object_ids=ids, **payload))


def build_order(seq, time, x, kind=49, player=1, ids=(90,)):
    return event(seq, time, "BUILD", ids, player, building_id=kind, x=x, y=2)


def target(seq, time, ident, x, player=1):
    return event(seq, time, "ORDER", [90], player, target_id=ident, x=x, y=2)


def queue(seq, time, ids, unit=83, amount=1, player=1):
    return event(seq, time, "DE_QUEUE", ids, player, unit_id=unit, amount=amount)


def research(seq, time, ident, ids=(100,)):
    return event(seq, time, "RESEARCH", ids, technology_id=ident)


def run(*events, catalog: Catalog | None = Catalog(), initial=INITIAL, chat=(), sync=None, enable_l2=False):
    replay = dict(events=list(events), players=[dict(number=1, name="Private player", profile_id=98765),
                                               dict(number=2)], chat=chat, meta=dict(duration_ms=200000))
    return game_state.build(replay, catalog, initial, sync, enable_l2=enable_l2)


def entity(state, ident):
    return next(e for e in state["entities"] if e["id"] == ident)


def player(state, t_ms):
    return game_state.state_at(state, t_ms)["players"]["1"]


class GameStateTests(TestCase):
    def test_l1_latest_position_across_players_with_tolerance(self):
        state = run(build_order(1, 1000, 5), build_order(2, 1000, 5, player=2),
                    target(3, 1000, 120, 5.009), target(4, 1200, 121, 5.011),
                    event(5, 1300, "SPECIAL", [1000000]))
        link = entity(state, 120)["link"]
        self.assertEqual((link["rule"], link["build_seq"]), ("L1", 2))
        self.assertNotIn("rule", entity(state, 121)["link"])
        self.assertNotIn(1000000, [e["id"] for e in state["entities"]])
        record = entity(state, 90)
        self.assertEqual(record["initial"]["evidence"], "observed")
        self.assertEqual(record["first_reference"]["seq"], 1)
        self.assertEqual(record["last_reference"]["seq"], 4)
        self.assertEqual([ref["player"] for ref in record["selectors"]], [1, 2])

    def test_l1_rejects_inversions_and_keeps_independent_link(self):
        state = run(build_order(1, 100, 5), build_order(2, 200, 6), build_order(3, 300, 7),
                    target(4, 400, 120, 5), target(5, 500, 110, 6), target(6, 600, 130, 7))
        for ident in (110, 120):
            self.assertEqual(entity(state, ident)["link"]["status"], "conflict")
        self.assertEqual(entity(state, 130)["link"]["build_seq"], 3)
        state = run(build_order(1, 100, 5), target(2, 200, 120, 5), target(3, 300, 130, 5))
        self.assertEqual(entity(state, 120)["link"]["reason"], "multiple_instance_ids")
        self.assertEqual(entity(state, 130)["link"]["status"], "conflict")

    def test_l2_disabled_by_default_and_filters_by_anchors_owner_and_type(self):
        sequence = (build_order(1, 100, 4), build_order(2, 200, 5), build_order(3, 300, 6, 87),
                    build_order(4, 400, 7, 87, player=2), build_order(5, 500, 8, 109),
                    build_order(6, 600, 9), target(7, 700, 110, 5),
                    target(8, 800, 130, 9), queue(9, 1000, [120], unit=279))
        self.assertEqual(entity(run(*sequence), 120)["link"]["evidence"], "unknown")
        link = entity(run(*sequence, enable_l2=True), 120)["link"]
        self.assertEqual((link["rule"], link["build_seq"]), ("L2", 3))

    def test_l2_rejects_ambiguity_and_out_of_order(self):
        ambiguous = run(build_order(1, 100, 5), build_order(2, 200, 6, 87),
                        queue(3, 500, [125], unit=279), enable_l2=True)
        self.assertEqual(entity(ambiguous, 125)["link"]["reason"], "ambiguous_producer")
        out_of_order = run(build_order(1, 100, 5), build_order(2, 200, 6, 87),
                           target(3, 300, 120, 6), queue(4, 500, [130], unit=279), enable_l2=True)
        self.assertEqual(entity(out_of_order, 130)["link"]["reason"], "no_producer_candidate")

    def test_town_center_replacement_has_a_separate_id(self):
        sequence = (build_order(1, 0, 5, 621), target(2, 500, 113, 5),
                    build_order(3, 1000, 6), target(4, 1500, 120, 6), target(5, 100000, 152, 5),
                    queue(6, 101000, [152]))
        state = run(*sequence)
        building = state["buildings"][0]
        self.assertEqual(building["instance_ids"]["value"], [113, 152])
        self.assertEqual(building["corroborated_complete"]["instance_id"], 152)
        self.assertEqual(entity(state, 120)["link"]["build_seq"], 3)
        l2 = run(*sequence[:4], sequence[-1], enable_l2=True)
        self.assertEqual(entity(l2, 152)["link"]["rule"], "L2")
        self.assertEqual(l2["buildings"][0]["instance_ids"]["value"], [113, 152])

    def test_building_states_keep_their_evidence(self):
        state = run(build_order(1, 1000, 5, ids=[90, 91]), target(2, 2000, 120, 5),
                    queue(3, 35000, [120], unit=279), event(4, 36000, "DELETE", [120]),
                    event(5, 37000, "WALL", [90], building_id=72, x=5, y=2))
        for time, status, evidence in ((1000, "ordered", "observed"), (31000, "estimated_complete", "estimated"),
                                       (35000, "corroborated_complete", "corroborated"),
                                       (36000, "delete_ordered", "observed")):
            buildings = player(state, time)["buildings"]
            self.assertEqual(len(buildings), 1)
            self.assertEqual((buildings[0]["state"], buildings[0]["evidence"]), (status, evidence))
        self.assertEqual(player(state, 999)["buildings"], [])
        self.assertEqual(state["buildings"][0]["nominal_time_s"]["value"], 40)

    def test_queue_is_shared_and_distributes_total_by_earliest_finish(self):
        state = run(queue(1, 0, [100]), research(2, 1000, 22), queue(3, 2000, [102, 100], amount=3))
        a, b = state["queues"]
        self.assertEqual([r["finish_ms"]["value"] for r in a["jobs"]], [25000, 50000, 75000])
        self.assertEqual([r["finish_ms"]["value"] for r in b["jobs"]], [27000, 52000])
        self.assertEqual([r["kind"] for r in a["jobs"]], ["unit", "tech", "unit"])
        row = player(state, 50000)["production"]["groups"]["villager"]
        self.assertEqual((row["ordered"]["value"], row["simulated"]["value"]), (4, 2))

    def test_only_last_research_and_age_chat_substitutes_finish(self):
        chat = [(95000, dict(message="Jugador advanced to the Feudal Age", messageAGP="yes", player=1))]
        state = run(research(1, 1000, 22), research(2, 2000, 22), research(3, 5000, 101),
                    queue(4, 6000, [100]), chat=chat)
        jobs = state["queues"][0]["jobs"]
        self.assertEqual([r["seq"] for r in jobs], [2, 3, 4])
        self.assertEqual(jobs[1]["finish_ms"]["value"], 157000)
        self.assertEqual(jobs[1]["effective_finish_ms"]["value"], 95000)
        self.assertEqual(jobs[2]["start_ms"]["value"], 95000)
        early = player(state, 5000)["technologies"]
        self.assertEqual(early[0]["implication"]["state"], "implied_by_successor")
        self.assertEqual(player(state, 95000)["technologies"][1]["evidence"], "corroborated")
        self.assertFalse(any(r["kind"] == "technology" and r["id"] == 101 and r["evidence"] == "estimated"
                             for r in state["transitions"]))

    def test_implicit_upgrade_uses_upgrade_tech_and_stays_informative(self):
        state = run(research(1, 1000, 201), research(2, 2000, 202))
        rows = player(state, 2000)["technologies"]
        self.assertEqual(rows[0]["state"], "ordered")
        self.assertEqual(rows[0]["implication"]["successor_id"], 202)
        self.assertEqual(rows[0]["implication"]["evidence"], "reconstructed")

    def test_warns_when_initial_objects_are_not_verified_for_the_save(self):
        self.assertEqual(run(initial=dict(INITIAL, validation="sage_67_2"))["warnings"], [])
        self.assertEqual(run(initial=dict(INITIAL, validation="unverified"))["warnings"],
                         ["initial_objects_unverified_save"])
        self.assertEqual(run(initial=None)["warnings"], ["initial_objects_unavailable"])

    def test_research_estimate_ignores_the_queue_backlog(self):
        # Los aldeanos ordenados pueden no producirse: la cola no retrasa la estimación publicada.
        state = run(queue(1, 0, [100], amount=4), research(2, 1000, 201))
        row = state["technologies"][0]
        self.assertEqual(row["estimated_finish_ms"]["value"], 1000 + 20 * 1000)
        self.assertGreater(row["queue_scenario_finish_ms"]["value"], row["estimated_finish_ms"]["value"])
        self.assertEqual(state["algorithm"]["validation"]["queue_research_scenario"], "rejected")

    def test_lower_bounds_use_whole_match_exclusions_and_keep_conflict(self):
        state = run(queue(1, 0, [100]), event(2, 1000, "MOVE", [111, 112, 113, 90, 1_000_000]),
                    build_order(3, 2000, 5, ids=[111, 114, 90]), event(4, 2500, "MOVE", [115]),
                    queue(5, 50000, [112]), target(6, 54000, 115, 5))
        prod = player(state, 2500)["production"]
        self.assertEqual(prod["lower_bound_units"]["value"], 3)
        self.assertEqual(prod["lower_bound_villagers"]["value"], 2)
        villagers = prod["groups"]["villager"]
        self.assertEqual(villagers["ordered"]["value"], 1)
        self.assertEqual(villagers["simulated"]["value"], 0)
        self.assertEqual((villagers["estimated"]["value"], villagers["estimated"]["status"]), (2, "conflict"))
        self.assertIsNone(prod["groups"]["military"]["lower_bound"]["value"])
        self.assertEqual(player(state, 200000)["production"]["lower_bound_units"]["value"], 3)

    def test_unknown_inputs_and_partial_queues(self):
        opts = (queue(1, 1000, [100]), build_order(2, 1100, 5), target(3, 1200, 120, 5))
        no_catalog = run(*opts, catalog=None, enable_l2=True)
        self.assertEqual(entity(no_catalog, 120)["link"]["rule"], "L1")
        self.assertIsNone(no_catalog["buildings"][0]["estimated_finish_ms"]["value"])
        self.assertEqual(player(no_catalog, 50000)["production"]["groups"]["villager"]["simulated"]["reason"],
                         "catalog_unavailable")
        no_initial = run(*opts, initial=dict(status="error", reason="private location"))
        self.assertIsNone(no_initial["initial_max_id"]["value"])
        self.assertEqual(entity(no_initial, 120)["link"]["reason"], "initial_objects_unavailable")
        self.assertIsNone(player(no_initial, 50000)["production"]["lower_bound_units"]["value"])
        self.assertNotIn("private location", json.dumps(no_initial))
        self.assertIsNone(game_state.state_at(no_initial, 0)["unknowns"]["resources"]["wood"]["value"])
        state = run(queue(1, 0, [100], unit=999), queue(2, 1000, [100]))
        self.assertEqual(state["orders"][1]["queue_estimate"]["reason"], "prior_queue_duration_unresolved")
        self.assertIsNone(player(state, 60000)["production"]["groups"]["villager"]["simulated"]["value"])

    def test_json_roundtrip_determinism_and_html_escape(self):
        events = (queue(1, 0, [100]), build_order(2, 1000, 5), target(3, 2000, 120, 5))
        sync = ([(1500, {1: dict(total_res=12, obj_count=23)})], None)
        state = run(*events, sync=sync)
        serial = json.dumps(state, allow_nan=False)
        self.assertEqual(serial, json.dumps(run(*reversed(events), sync=sync), allow_nan=False))
        self.assertNotIn("Private player", serial)
        self.assertNotIn("98765", serial)
        self.assertEqual(game_state.state_at(state, 30000), game_state.state_at(json.loads(serial), 30000))
        state["catalog"]["value"] = "</template><img src=x onerror=alert(1)>"
        markup = report.render_html(state, 30000, {"1": {"villager": [25000], "military": []}})
        self.assertIn("&lt;/template&gt;&lt;img", markup)
        self.assertNotIn("<img", markup)
        self.assertNotRegex(markup, r"https?://|<script\s+src=")
        self.assertIn("estimado − referencia 0", markup)
        self.assertEqual(state["sync"]["samples"][0]["status"], "experimental_signal")

    def test_sync_reads_mgz_payload_and_discards_partial_failure(self):
        payload = (0, 1, {"current_time": 100, 1: {"total_res": 3, "obj_count": 5, "dp_obj_ttl": 2}})
        with TemporaryDirectory() as directory:
            recording = Path(directory) / "synthetic.bin"
            recording.write_bytes(pack("<II", 8, 0) + b"ab")

            def operation(stream):
                stream.read(1)
                return Operation.SYNC, payload

            with patch.object(sync_samples.fast, "meta"), patch.object(sync_samples.fast, "operation", operation):
                self.assertEqual(sync_samples.read(recording), ([(100, {1: {"total_res": 3, "obj_count": 5}})] * 2, None))
            with patch.object(sync_samples.fast, "meta"), patch.object(
                    sync_samples.fast, "operation", side_effect=[(Operation.SYNC, payload), EOFError()]):
                self.assertEqual(sync_samples.read(recording), ([], "sync_read_error"))

    def test_validation_gates_and_no_data(self):
        self.assertFalse(any(h["pass"] is not None for h in validation._summarize([], evaluation=True).values()))
        self.assertIsNone(validation._precision([True] * 9, 0.99, minimum_n=10)["pass"])
        self.assertTrue(validation._precision([True] * 10 + [None], 0.99, minimum_n=10)["pass"])
        self.assertFalse(validation._precision([True] * 9 + [False], 0.99, minimum_n=10)["pass"])
        self.assertTrue(validation._timing([([(1, 20)] * 10, 2)], "H8")["pass"])
        self.assertFalse(validation._timing([([(1, 1)] * 10, 0)], "H8")["pass"])

    def test_h6_requires_both_the_aggregate_gain_and_six_better_games(self):
        def sample(estimated):
            counts = dict(ordered=10, baseline_no_queue=8, simulated=estimated, estimated=estimated)
            groups = {g: {k: dict(value=v) for k, v in counts.items()} for g in game_state.GROUPS}
            point = dict(t_ms=60000, player=1, truth={g: 5 for g in game_state.GROUPS},
                         production=dict(groups=groups))
            return dict(points=[point], final=[point])

        six_better = [sample(5)] * 6 + [sample(8)] * 3
        self.assertTrue(validation._h6(six_better, aggregate=True)["pass"])
        only_five_better = [sample(5)] * 5 + [sample(8)] * 4
        self.assertFalse(validation._h6(only_five_better, aggregate=True)["pass"])
        bad_aggregate = [sample(5)] * 6 + [sample(20)] * 3
        self.assertFalse(validation._h6(bad_aggregate, aggregate=True)["pass"])

    def test_reference_zip_reads_first_rows_and_temporal_fields(self):
        if find_spec("pyarrow") is None:
            self.skipTest("pyarrow no disponible")
        import pyarrow as pa
        import pyarrow.parquet as pq

        state = run(build_order(1, 0, 5), target(2, 1000, 111, 5), research(3, 1100, 22),
                    research(4, 2000, 101), queue(5, 2000, [111], unit=279),
                    sync=([(2000, {1: dict(total_res=10, obj_count=3)})], None))
        w, c, m = validation.WINDOW, validation.CREATION, validation.MODEL
        building = {"type": 80, "id": 111, "masterId": 49, "refMasterId": 49, "ownerId": 1,
                    w: 2, c: 0, m: "BuildingEntity", "worldX": 5, "worldY": 2, "built": True}
        unit = dict(building, type=70, id=120, masterId=0, refMasterId=83, worldX=1, **{c: 1200, m: "Entity"})
        dopple = dict(unit, type=0, id=130, **{m: "DoppleEntity"})
        transfer = dict(unit, ownerId=2, **{w: 3})
        data = {
            "world": [{w: 3, "time": 3000}, {w: 1, "time": 1000}, {w: 2, "time": 2000}],
            "players": [{w: 2, "id": 1, "food": 1, "wood": 2, "stone": 3, "gold": 4},
                        {w: 3, "id": 2, "food": 0, "wood": 0, "stone": 0, "gold": 0}],
            "entities": [transfer, unit, building, dopple],
            "research-states": [{w: 2, "playerId": 1, "researchId": 22, "state": 3},
                                {w: 1, "playerId": 1, "researchId": 22, "state": 2},
                                {w: 2, "playerId": 1, "researchId": 999, "state": 3}],
        }
        with TemporaryDirectory() as directory:
            path = Path(directory) / "synthetic.zip"
            with ZipFile(path, "w") as archive:
                for name, rows in data.items():
                    stream = pa.BufferOutputStream()
                    pq.write_table(pa.Table.from_pylist(rows), stream)
                    archive.writestr(name + ".parquet", stream.getvalue().to_pybytes())
            ref = validation.read_reference(path, 100, state=state, fine=True)
        self.assertEqual(ref.unit_times[1]["villager"], [1200])
        self.assertEqual(ref.unit_times[2]["villager"], [])
        self.assertEqual(validation._links(state, ref, "L1")["correct"], 1)
        self.assertEqual(validation._functional(state, ref), [True])
        without_link = run(build_order(1, 0, 5))
        self.assertEqual(validation._construction(without_link, ref), ([(38, 38)], 0))
        self.assertEqual(validation._technology(state, ref)[1], [True])
        signals, _ = validation._sync_errors(state, ref)
        self.assertEqual(signals["obj_count", 0], [0])
        self.assertEqual(signals["total_res", 0], [0])
