"""Pruebas sintéticas del algoritmo 2 y la lectura binaria complementaria."""

import json
from importlib.util import find_spec
from io import BytesIO
from pathlib import Path
from struct import pack
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from mgz.fast.enums import Action, Operation

from rtslab.analysis import game_state, game_state_v2 as v2, production_modifiers as pm
from rtslab.ingest import queue_commands as wire
from scripts import game_state_report as report, p1_diagnose, validate_game_state2_sage as validation
from test_game_state import Catalog, INITIAL, build_order, event, queue, research, target


class V2Catalog(Catalog):
    data: v2.Row = dict(Catalog.data, entities={"building": {"170": {"name": "House"}}}, build=175278)
    times = dict(Catalog.times)
    times.update({("unit", 2579): 18, ("unit", 2581): 18, ("tech", 14): 20, ("building", 170): 25,
                  ("building", 70): 25, ("building", 82): 60, ("building", 87): 50})


def frame(raw, player=1):
    return pack("<bh", player, len(raw)) + raw


def queue_bytes(*ids, building=109, unit=83, amount=1):
    return frame(pack("<h4xhhh4x", len(ids), building, unit, amount) + pack(f"<{len(ids)}I", *ids))


def special_bytes(*ids, slot=0, order=4, extend=False, player=1):
    return frame(pack("<IiffIIB", len(ids), -1, 0.0, 0.0, 0xffffffff, slot, order)
                 + bytes((extend, 0, 1, 0)) + pack(f"<{len(ids)}I", *ids), player=player)


def ungar_bytes(*ids):
    return frame(pack("<I17x", len(ids)) + pack(f"<{len(ids)}I", *ids))


def commands(events, *entries):
    return dict(status="ok", actions=len(events), by_seq={
        seq: dict(action=action, **(wire.decode(action, data) or {})) for seq, action, data in entries
    }, layout_mismatch={})


def special(seq, time, ident=100, slot=0, order=4):
    return event(seq, time, "SPECIAL", [ident * 256], slot_id=slot, order_id=order)


def replay(events) -> v2.Row:
    return dict(events=list(events), players=[dict(number=1, name="synthetic private label", profile_id=876545)],
                chat=[(100, {"message": "synthetic private chat"})], meta=dict(duration_ms=180000, game_build=175278))


def run(*events, raw=(), catalog: V2Catalog | None = V2Catalog(), initial=INITIAL, sync=None, **flags):
    return v2.build(replay(events), catalog, initial, sync, commands=commands(events, *raw), **flags)


def snapshot(state, t):
    return v2.state_at(state, t)["players"]["1"]["production"]


def decode_frames(*actions):
    return b"".join(pack("<IIB", Operation.ACTION.value, len(data) + 1, action.value) + data + pack("<I", seq)
                    for seq, (action, data) in enumerate(actions, 50))


class BinaryCommandsTests(TestCase):
    def test_raw_fields_and_wrong_layouts(self):
        q = queue_bytes(100, 101, building=87, unit=2579, amount=3)
        self.assertEqual((wire.decode("DE_QUEUE", q) or {})["queue"],
                         dict(building_type=87, unit_id=2579, amount=3, building_ids=[100, 101]))
        self.assertEqual(wire.decode("SPECIAL", special_bytes(100, 101, slot=7)),
                         dict(object_ids=[100, 101], cancel=dict(building_ids=[100, 101], slot=7, player=1,
                                                                extend=False)))
        self.assertEqual(wire.decode("SPECIAL", special_bytes(321, order=5)), dict(object_ids=[321]))
        self.assertEqual(wire.decode("UNGARRISON", ungar_bytes(400, 345)), dict(object_ids=[400, 345]))
        for action, data in (("DE_QUEUE", q[:-1]), ("DE_QUEUE", frame(pack("<h14x", -1))),
                             ("DE_QUEUE", frame(q[3:] + b"\0")), ("SPECIAL", special_bytes(100)[:-1]),
                             ("SPECIAL", frame(special_bytes(100)[3:28] + b"\0\0\0\0" + pack("<I", 100))),
                             ("UNGARRISON", frame(pack("<I16xI", 1, 400)))):
            with self.subTest(action=action):
                self.assertIsNone(wire.decode(action, data))

    def test_special_extend_byte(self):
        extended = special_bytes(100, slot=7, extend=True)
        payload = extended[3:]
        self.assertEqual(wire.decode("SPECIAL", extended),
                         dict(object_ids=[100], cancel=dict(building_ids=[100], slot=7, player=1, extend=True)))
        for offset, value in ((25, 2), (26, 1), (27, 0), (28, 1), (16, 0)):
            broken = bytearray(payload)
            broken[offset] = value
            with self.subTest(offset=offset):
                self.assertIsNone(wire.decode("SPECIAL", frame(bytes(broken))))

    def test_reader_sequence_and_atomic_failure(self):
        data = pack("<II", 8, 0) + decode_frames(
            (Action.DE_QUEUE, queue_bytes(100)), (Action.STOP, frame(pack("<II", 1, 200))),
            (Action.SPECIAL, special_bytes(100)[:-1]), (Action.UNGARRISON, ungar_bytes(100)))
        with TemporaryDirectory() as directory, patch.object(wire.fast, "meta"):
            path = Path(directory) / "synthetic.bin"
            path.write_bytes(data)
            result = wire.read(path)
            self.assertEqual(result["actions"], 4)
            self.assertEqual(result["layout_mismatch"], {"SPECIAL": 1})
            self.assertEqual(result["by_seq"][4]["object_ids"], [100])
            self.assertEqual(sorted(result["by_seq"]), [1, 3, 4])
            path.write_bytes(data[:-1])
            self.assertEqual(wire.read(path), dict(status="read_error", actions=0, by_seq={}, layout_mismatch={}))


class GameState2Tests(TestCase):
    def test_cancel_front_and_recompute_following_research(self):
        state = run(queue(1, 0, [100]), research(2, 1000, 22), queue(3, 2000, [100], 279),
                    special(4, 5000), raw=[(4, "SPECIAL", special_bytes(100))])
        first, second, third = state["queues"][0]["jobs"]
        self.assertEqual(first["status"], "cancelled")
        self.assertEqual(first["effective_finish_ms"]["evidence"], "unknown")
        self.assertEqual(second["start_ms"]["value"], 5000)
        self.assertEqual(second["effective_finish_ms"]["value"], 30000)
        self.assertEqual(third["start_ms"]["value"], 30000)
        self.assertEqual(state["cancellations"][0]["evidence"], "observed")
        self.assertEqual(state["cancellations"][0]["item"]["evidence"], "reconstructed")
        villager = snapshot(state, 7000)["groups"]["villager"]
        self.assertEqual(villager["ordered"]["value"], 1)
        self.assertEqual(villager["ordered_max"]["value"], 0)

    def test_cancel_middle_research_and_unmatched_slot(self):
        state = run(queue(1, 0, [100], 279), research(2, 1000, 22), queue(3, 2000, [100], 2579),
                    special(4, 3000, slot=1), special(5, 5000, slot=8),
                    raw=[(4, "SPECIAL", special_bytes(100, slot=1)), (5, "SPECIAL", special_bytes(100, slot=8))])
        self.assertEqual([r["status"] for r in state["cancellations"]], ["matched", "no_pending_item"])
        self.assertEqual(state["cancellations"][0]["item"]["value"]["kind"], "tech")
        tech = state["technologies"][0]
        self.assertEqual(tech["status"], "cancelled")
        self.assertEqual(tech["possible_cancellation"]["evidence"], "reconstructed")
        self.assertEqual(tech["estimated_finish_ms"]["value"], 26000)
        self.assertEqual(state["queues"][0]["jobs"][2]["start_ms"]["value"], 30000)
        view = v2.state_at(state, 90000)["players"]["1"]["technologies"]
        self.assertEqual(view[0]["state"], "estimated_complete")

    def test_ambiguous_villager_groups_use_last_and_remove_last_entry(self):
        state = run(queue(1, 0, [100], 83, 2), queue(2, 1000, [100], 293), special(3, 2000, slot=2),
                    raw=[(3, "SPECIAL", special_bytes(100, slot=2))])
        self.assertEqual(state["cancellations"][0]["status"], "ambiguous_slot")
        jobs = state["queues"][0]["jobs"]
        self.assertEqual([(j["id"], j["status"]) for j in jobs], [(83, "completed"), (83, "completed"), (83, "cancelled")])
        self.assertEqual(jobs[1]["start_ms"]["value"], 25000)
        self.assertEqual(snapshot(state, 90000)["groups"]["villager"]["ordered_max"]["value"], 2)

    def test_slot_after_villager_run_uses_expected_group_count(self):
        # Tres aldeanos y Loom: el hueco 1 suele ser otro grupo de aldeanos, no la investigación.
        events = (queue(1, 0, [100], 83, 3), research(2, 1000, 22), special(3, 2000, slot=1))
        row = run(*events, raw=[(3, "SPECIAL", special_bytes(100, slot=1))])["cancellations"][0]
        self.assertEqual((row["status"], row["item"]["value"]["kind"]), ("ambiguous_slot", "unit"))
        events = (queue(1, 0, [100]), research(2, 1000, 22), special(3, 2000, slot=1))
        row = run(*events, raw=[(3, "SPECIAL", special_bytes(100, slot=1))])["cancellations"][0]
        self.assertEqual((row["status"], row["item"]["value"]["kind"]), ("matched", "tech"))

    def test_valid_cancellation_without_producer_keeps_observation(self):
        state = run(special(1, 1000), raw=[(1, "SPECIAL", special_bytes())])
        row = state["cancellations"][0]
        self.assertEqual(row["evidence"], "observed")
        self.assertIsNone(row["building_instance_id"])
        self.assertEqual(row["item"]["reason"], "production_building_unresolved")

    def test_multi_queue_balances_entry_count_and_delete_empties(self):
        state = run(queue(1, 0, [100], 279), queue(2, 1, [100, 110], 2579, 3),
                    event(3, 2000, "DELETE", [110]),
                    raw=[(2, "DE_QUEUE", queue_bytes(100, 110, building=87, unit=2579, amount=3))])
        self.assertEqual([j["building_instance_id"] for j in state["orders"][1]["jobs"]], [110, 100, 110])
        self.assertEqual([j["status"] for j in state["queues"][1]["jobs"]], ["producer_deleted"] * 2)
        group = snapshot(state, 70000)["groups"]["military"]
        self.assertEqual(group["ordered"]["value"], 4)
        self.assertEqual(group["ordered_max"]["value"], 3)
        self.assertEqual(group["simulated"]["value"], 3)

    def test_verified_pair_and_wei_civ_only_after_completed_research(self):
        events = (queue(1, 0, [100], 2579), queue(2, 20000, [110], 2581), research(3, 25000, 14))
        state = run(*events, civs={1: "wei"})
        self.assertEqual(snapshot(state, 18000)["groups"]["military"]["simulated"]["value"], 2)
        self.assertEqual(snapshot(state, 44000)["groups"]["villager"]["ordered_max"]["value"], 0)
        self.assertEqual(snapshot(state, 45000)["groups"]["villager"]["ordered_max"]["value"], 1)
        self.assertEqual(snapshot(state, 90000)["groups"]["military"]["ordered_max"]["value"], 3)
        self.assertEqual(state["civs"]["1"]["source"], "external")
        self.assertEqual(len(state["free_units"]), 1)
        self.assertEqual(run(*events)["free_units"], [])
        self.assertEqual(run(*events, civs={1: "Wei"}, modifiers=False)["free_units"], [])

    def test_explicit_building_type_corrected_ids_and_retrospective_bound(self):
        events = (build_order(1, 1000, 5, 87), queue(2, 5000, [150], 2579),
                  event(3, 12000, "MOVE", [140]), special(4, 14000, 150),
                  event(5, 15000, "UNGARRISON", [99999]))
        raw = [(2, "DE_QUEUE", queue_bytes(150, building=87, unit=2579)), (4, "SPECIAL", special_bytes(150)),
               (5, "UNGARRISON", ungar_bytes(150))]
        state = run(*events, raw=raw)
        entities = {e["id"]: e for e in state["entities"]}
        self.assertEqual(entities[150]["link"]["rule"], "L2")
        self.assertEqual(entities[150]["last_reference"]["seq"], 5)
        self.assertNotIn(99999, entities)
        self.assertEqual(snapshot(state, 1000)["lower_bound_units"]["value"], 1)
        self.assertEqual(snapshot(run(*events, raw=raw, id_order_bound=False), 1000)["lower_bound_units"]["value"], 0)
        self.assertTrue(entities[140]["id_order_bounds"]["1"]["units"]["retrospective"])

    def test_link_fixed_point(self):
        events = (build_order(1, 1000, 5, 87), build_order(2, 2000, 6, 49), build_order(3, 3000, 7, 87),
                  queue(4, 4000, [140], 2579), research(5, 5000, 202, ids=(150,)))
        raw = [(4, "DE_QUEUE", queue_bytes(140, building=87, unit=2579))]
        # La investigación enlaza el taller; su ID mayor deja una sola opción para el pedido anterior.
        links = {e["id"]: e["link"].get("build_seq") for e in run(*events, raw=raw)["entities"]}
        self.assertEqual([links[i] for i in (140, 150)], [1, 2])

    def test_cancelled_building_and_functional_upper_limit(self):
        state = run(build_order(1, 1000, 5, 70), target(2, 2000, 110, 5),
                    event(3, 3000, "DELETE", [110]), build_order(4, 4000, 6, 87),
                    target(5, 4500, 120, 6), special(6, 9000, 120),
                    raw=[(6, "SPECIAL", special_bytes(120))])
        a, b = state["buildings"]
        self.assertEqual(a["cancelled"]["evidence"], "reconstructed")
        self.assertIsNone(a["estimated_finish_ms"]["value"])
        self.assertEqual(b["finish_window"]["value"], [4000, 9000])
        self.assertEqual(b["estimated_finish_ms"]["reason"], "trimmed_to_functional_use")
        transitions = [r["state"] for r in state["transitions"] if r.get("seq") == 1]
        self.assertEqual(transitions, ["ordered", "cancelled"])

    def test_dynamic_builders_accumulate_stop_resume_and_work_rate(self):
        events = (build_order(1, 1000, 5, ids=(90,)), target(2, 11000, 120, 5),
                  event(3, 11000, "MOVE", [90]), event(4, 21000, "REPAIR", [90, 91], target_id=120),
                  event(5, 31000, "MOVE", [91]))
        result = run(*events, dynamic_builders=True)["buildings"][0]
        self.assertAlmostEqual(result["estimated_finish_ms"]["value"], 47666.666666667)
        never = run(*events[:3], dynamic_builders=True)["buildings"][0]
        self.assertEqual(never["estimated_finish_ms"]["reason"], "builder_work_incomplete")

    def test_capacity_candidates_built_and_deleted_but_alive_unknown(self):
        state = run(build_order(1, 1000, 5, 170), build_order(2, 2000, 8, 82),
                    target(3, 3000, 115, 8), event(4, 80000, "DELETE", [115]))
        self.assertEqual(snapshot(state, 0)["population_capacity"]["value"], 5)
        self.assertEqual(snapshot(state, 26000)["population_capacity"]["value"], 10)
        self.assertEqual(snapshot(state, 63000)["population_capacity"]["value"], 30)
        self.assertEqual(snapshot(state, 80000)["population_capacity"]["value"], 10)
        self.assertIsNone(state["unknowns"]["population_alive"]["value"])
        self.assertIsNone(state["unknowns"]["population_blocked"]["value"])

    def test_duplicate_default_and_separate_calibration(self):
        events = (queue(1, 0, [100]), queue(2, 400, [100]), queue(3, 900, [100]))
        default = run(*events, calibration={"villager": 0.5})
        trial = run(*events, duplicate_rule=True)
        self.assertNotIn("likely_rejected", default["orders"][1])
        self.assertEqual(trial["orders"][1]["likely_rejected"]["evidence"], "estimated")
        self.assertNotIn("likely_rejected", trial["orders"][2])
        self.assertEqual(snapshot(trial, 90000)["groups"]["villager"]["ordered"]["value"], 3)
        self.assertEqual(snapshot(trial, 90000)["groups"]["villager"]["simulated"]["value"], 2)
        self.assertEqual(snapshot(default, 90000)["groups"]["villager"]["calibrated"]["value"], 1.5)
        self.assertNotIn("calibrated", snapshot(default, 90000)["groups"]["military"])

    def test_degradation_and_unknown_catalog(self):
        events = (queue(1, 0, [100]), special(2, 2000))
        absent = v2.build(replay(events), V2Catalog(), INITIAL)
        unknown = run(*events, catalog=None)
        self.assertIn("queue_commands_unavailable", absent["warnings"])
        self.assertEqual(absent["cancellations"], [])
        self.assertEqual(absent["orders"][0]["jobs"][0]["effective_finish_ms"]["value"], 25000)
        self.assertIsNone(snapshot(unknown, 30000)["groups"]["villager"]["estimated"]["value"])
        self.assertEqual(snapshot(unknown, 30000)["groups"]["villager"]["ordered"]["value"], 1)
        raw = dict(status="ok", actions=2, by_seq={2: dict(action="SPECIAL", layout_mismatch=True)},
                   layout_mismatch={"SPECIAL": 1})
        degraded = v2.build(replay(events), V2Catalog(), INITIAL, commands=raw)
        self.assertIn("queue_layout_mismatch", degraded["warnings"])
        self.assertEqual(degraded["cancellations"], [])

    def test_tc_idle_and_sync_provenance(self):
        state = run(queue(1, 1000, [100]), research(2, 30000, 22),
                    sync=([(1000, {1: {"obj_count": 10, "total_res": 100}})], None))
        dark = next(r for r in v2.tc_idle(state) if r["age"] == "Dark Age")
        self.assertEqual(dark["production_s"]["value"], 25)
        self.assertEqual(dark["research_s"]["value"], 25)
        self.assertEqual(dark["empty_queue_s"]["value"], 130)
        self.assertEqual(dark["idle_s"]["value"], 129)
        self.assertIsNone(dark["potentially_blocked_s"]["value"])
        signals = state["sync"]["samples"][0]["players"]["1"]
        self.assertEqual(signals["total_res"]["status"], "experimental_signal")
        self.assertEqual(signals["obj_count"]["evidence"], "observed")

    def test_age_arrival_aligns_nominal_research_and_preserves_unknown_wait(self):
        events = (queue(1, 0, [100]), research(2, 30000, 101))
        r = replay(events)
        r["chat"] = [(170000, dict(player=1, message="Player advanced to the Feudal Age", messageAGP="yes"))]
        state = v2.build(r, V2Catalog(), INITIAL, commands=commands(events))
        age = state["orders"][1]["jobs"][0]
        self.assertEqual(age["start_ms"]["value"], 40000)
        self.assertEqual(age["effective_finish_ms"], {"value": 170000, "evidence": "corroborated"})
        dark = v2.tc_idle(state)[0]
        self.assertEqual(dark["research_s"]["value"], 130)
        self.assertEqual(dark["unknown_s"]["value"], 10)

    def test_outputs_escape_filter_and_omit_personal_fields(self):
        events = (queue(1, 1500, [100]), special(2, 5000))
        raw = [(1, "DE_QUEUE", queue_bytes(100)), (2, "SPECIAL", special_bytes(100))]
        state = run(*events, raw=raw)
        payload = json.dumps(state, ensure_ascii=False, allow_nan=False)
        self.assertEqual(payload, json.dumps(run(*reversed(events), raw=raw), ensure_ascii=False, allow_nan=False))
        self.assertEqual(v2.state_at(state, 5000), v2.state_at(json.loads(payload), 5000))
        state["catalog"]["value"] = '</template><img src=x onerror="alert(1)">'
        baseline = game_state.build(replay(events), V2Catalog(), INITIAL)
        markup = report.render_html(state, 30000, baseline=baseline)
        self.assertIn("&lt;/template&gt;&lt;img", markup)
        self.assertNotIn("<img", markup)
        self.assertNotRegex(markup, r"https?://|<script\s+src=")
        self.assertIn('id="gantt"', markup)
        self.assertIn("estimado", markup)
        markdown = p1_diagnose.diagnose(replay(events), commands(events, *raw))
        self.assertIn("0:01.5", markdown)
        self.assertIn("DE_QUEUE", markdown)
        self.assertIn("SPECIAL / matched", markdown)
        for value in (payload, markup, markdown):
            self.assertNotIn("synthetic private", value)
            self.assertNotIn("876545", value)


class Validation2Tests(TestCase):
    def test_calibration_and_empty_hypotheses(self):
        rows = [dict(truth={"villager": 5}, scenarios={"v2": {
            "lower_bound_villagers": {"value": 1},
            "groups": {"villager": {"simulated": {"value": 9}}}}})]
        self.assertEqual(validation.fit_alpha(rows, "v2", "villager"), {"n": 1, "alpha": 0.5})
        fits = {s: {g: {"alpha": None} for g in v2.v1.GROUPS} for s in ("v2", "duplicates")}
        hypotheses = validation._summarize([], fits)
        self.assertEqual(list(hypotheses), [f"H{n}" for n in range(11, 27)])
        self.assertTrue(all(row["pass"] is None for row in hypotheses.values()))

    def test_cancellation_validation_accounts_for_a_finish_and_later_enqueue(self):
        reference = validation.p1.Reference([0, 1000, 2000], [0, 1, 2])
        events = (queue(1, 1500, [100], 2579), special(2, 1600, slot=1))
        state = run(*events, raw=[(2, "SPECIAL", special_bytes(100, slot=1))])
        changes = {(100, 2): dict(owner=1, before=[("unit", 83, 1), ("unit", 279, 1)],
                                  after=[("unit", 2579, 1)], complete=("unit", 83, 1700, 1),
                                  possible=("unit", 83))}
        precision, recall, classification = validation._queue_checks(state, state, reference, changes)
        self.assertEqual(precision, [(1, True)])
        self.assertEqual(recall, [(1, True)])
        self.assertIsNone(classification[0][3])

    def test_registry_keeps_catalog_team_bonuses_as_candidates(self):
        catalog = V2Catalog()
        catalog.data = dict(catalog.data, modifiers={"Synthetic": [dict(
            scope="team", kind="work_rate_percent", target_resolution="exact", source_text="sample",
            targets=[dict(kind="building", id=87)], ages=[], age_mode=None, values=[20])]})
        candidates = [e for e in pm.registry(catalog) if e["id"].startswith("team_")]
        self.assertEqual({e["type"] for e in candidates}, {"train_rate", "research_rate"})
        self.assertEqual({e["status"] for e in candidates}, {"candidate"})
        value, applied = pm.factor(candidates, "train_rate", building=87, team={"synthetic"})
        self.assertAlmostEqual(value, 1.2)
        self.assertEqual(len(applied), 1)

    def test_synthetic_reference_export_exercises_the_validation_pipeline(self):
        if find_spec("pyarrow") is None:
            self.skipTest("PyArrow no está disponible.")
        import pyarrow as pa
        import pyarrow.parquet as pq

        clock = [0, 1000, 2000, 3000, 4000]
        entities = []
        for window, time in enumerate(clock):
            groups = [{"unitId": 83, "refUnitId": 83, "techId": -1, "unitCount": 1}] if window == 1 else []
            entities.append({"sage:windowId": window, "sage:creationTime": 0, "id": 100, "type": 80,
                             "sage:modelType": "BuildingEntity", "masterId": 109, "refMasterId": 109,
                             "ownerId": 1, "worldX": 2.0, "worldY": 2.0, "built": True, "productionQueue": groups,
                             "currentProductionQueueAction": {"workDone": 0.5} if window == 1 else None})
        tables = dict(world=[{"sage:windowId": w, "time": t} for w, t in enumerate(clock)], entities=entities,
                      players=[{"sage:windowId": w, "id": 1, "civilization": 51, "currentAge": 0,
                                "population": 3, "maxPop": 2, "food": 100, "wood": 40, "stone": 20, "gold": 30}
                               for w in range(len(clock))],
                      commands=[{"sage:modelType": "multiqueue", "issuer": 1, "worldTime": 500,
                                 "objId": 83, "unitIds": [100]}])
        tables["research-states"] = [{"sage:windowId": 0, "playerId": 1, "researchId": 22, "state": 0}]
        events = (queue(1, 500, [100]), special(2, 1500))
        r = replay(events)
        r["meta"].update(duration_ms=4000, usable=True, end_confirmed=True)
        decoded = commands(events, (1, "DE_QUEUE", queue_bytes(100)), (2, "SPECIAL", special_bytes(100)))
        with TemporaryDirectory() as folder:
            root = Path(folder)
            archive = root / "synthetic.zip"
            with ZipFile(archive, "w") as stream:
                for table, rows in tables.items():
                    buffer = BytesIO()
                    pq.write_table(pa.Table.from_pylist(rows), buffer)
                    stream.writestr(table + ".parquet", buffer.getvalue())
            with (patch.object(validation.p1, "_inputs", return_value=(archive, archive, archive)),
                  patch.object(validation, "parse_replay", return_value=r),
                  patch.object(validation.initial_objects, "read", return_value=INITIAL),
                  patch.object(validation.sync_samples, "read",
                               return_value=([(1000, {1: {"total_res": 190, "obj_count": 2}})], None)),
                  patch.object(validation.queue_commands, "read", return_value=decoded)):
                raw, meta = validation._evaluate(root, validation.DEVELOPMENT, V2Catalog(), pm.registry(V2Catalog())[2:])
        fits = {s: {g: validation.fit_alpha(raw["points"], s, g) for g in v2.v1.GROUPS}
                for s in ("v2", "duplicates")}
        partition = validation._partition([raw], {validation.DEVELOPMENT: meta}, fits, "v2")
        self.assertEqual(partition["aggregate"]["H11"]["precision"]["correct"], 1)
        self.assertEqual(partition["aggregate"]["H12"]["precision"], 1.0)
        self.assertTrue(partition["aggregate"]["H24"]["pass"])
        self.assertEqual(partition["aggregate"]["H26"]["n"], 1)
        self.assertNotIn("synthetic", json.dumps(partition, allow_nan=False))
