"""Casos sintéticos del lector, el contrato táctico y su validación."""

from contextlib import redirect_stdout
from copy import deepcopy
from importlib.util import find_spec
from io import BytesIO, StringIO
import json
from pathlib import Path
from struct import pack, pack_into
from tempfile import TemporaryDirectory
from typing import Any
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from mgz.fast.enums import Action, Operation

from rtslab.analysis import military, tactical, tactical_review
from rtslab.ingest import queue_commands, unit_commands
from rtslab.knowledge.catalog import Fact
from scripts import p1_diagnose, tactical_report, validate_tactical_sage as sage


def packet(raw, player=1):
    return pack("<bh", player, len(raw)) + raw


def move(target=-1, x: float = 50, y: float = 60, *, n=1, ids=(300,), player=1):
    return packet(pack("<iffhBB4x", target, x, y, n, 1, 0) + b"".join(pack("<I", i) for i in ids), player)


def log_action(action, data):
    return pack("<IIB", Operation.ACTION.value, len(data) + 1, Action[action].value) + data + pack("<I", 127)


def read_log(*operations):
    # Cabecera y meta mínimos. El lector se prueba en memoria con un stream seekable.
    blob = pack("<II", 8, 0) + bytes(40) + b"".join(operations)
    with patch("rtslab.ingest.unit_commands.open", return_value=BytesIO(blob)) as mock:
        result = unit_commands.read("synthetic")
    mock.assert_called_once_with("synthetic", "rb")
    return result


class CommandTest(unittest.TestCase):
    def test_all_layouts_and_trailing_or_truncated_payloads(self):
        route = pack("<IB2xB20f", 1, 1, 2, 4, 8, *([0] * 8), 5, 9, *([0] * 8))
        layouts = {
            "MOVE": (move(), {"x": 50, "y": 60, "n": 1, "control_held": 1, "queued": 0}),
            "ORDER": (move(999), {"target_id": 999}),
            "PATROL": (packet(route + pack("<I", 300)), {"waypoints": [[4, 5], [8, 9]], "reset": 1, "point_count": 2}),
            "DE_ATTACK_MOVE": (packet(route + pack("<I", 300)), {"waypoints": [[4, 5], [8, 9]]}),
            "SPECIAL": (packet(pack("<IiffiIB4sI", 1, 999, 4, 5, -1, 1000, 4, b"\0\0\1\0", 300)),
                        {"order_id": 4, "slot": 1000, "target_id": 999, "x": 4, "y": 5}),
            "UNGARRISON": (packet(pack("<Iffi5xI", 1, 4, 5, 999, 300)), {"target_id": 999, "x": 4, "y": 5}),
            "FORMATION": (packet(pack("<III", 1, 3, 300)), {"formation_id": 3}),
            "STANCE": (packet(pack("<III", 1, 4, 300)), {"stance_id": 4}),
            "STOP": (packet(pack("<II", 1, 300)), {}),
            "DE_AUTOSCOUT": (packet(pack("<II", 1, 300)), {}),
            "FOLLOW": (packet(pack("<III", 1, 999, 300)), {"target_id": 999}),
            "GUARD": (packet(pack("<III", 1, 999, 300)), {"target_id": 999}),
            "ATTACK_GROUND": (packet(pack("<Iff4xI", 1, 4, 5, 300)), {"x": 4, "y": 5}),
            "GATHER_POINT": (packet(pack("<h2xffii1xI", 1, 4, 5, 999, 9999, 300)), {"target_type": 9999}),
            "BUILD": (packet(pack("<h2xffI12xI", 1, 4, 5, 203, 300)), {"building_id": 203}),
            "REPAIR": (packet(pack("<II4xI", 1, 999, 300)), {"target_id": 999}),
            "WALL": (packet(pack("<I4HI8xI", 1, 4, 5, 9, 11, 203, 300)),
                     {"building_id": 203, "x_end": 9, "y_end": 11}),
            "DELETE": (packet(pack("<I", 300)), {"object_id": 300}),
            "BACK_TO_WORK": (packet(pack("<I", 300)), {"object_id": 300}),
        }
        self.assertEqual(set(layouts), set(unit_commands.LAYOUTS))
        for action, (data, expected) in layouts.items():
            with self.subTest(action=action):
                row = unit_commands.decode(action, data)
                assert row is not None
                self.assertEqual((row["action"], row["player"], row["ids"], row["ids_source"]),
                                 (action, 1, [300], "explicit"))
                self.assertEqual({k: row[k] for k in expected}, expected)
                for invalid in (data[:-1], data + b"\0", packet(data[3:-1]), packet(data[3:] + b"\0")):
                    self.assertIsNone(unit_commands.decode(action, invalid))

    def test_special_extend_and_empty_slots(self):
        flagged = pack("<IiffiIB4sI", 1, 999, 4, 5, -1, 0, 5, b"\x01\0\x01\0", 300)
        row = unit_commands.decode("SPECIAL", packet(flagged))
        assert row is not None
        self.assertEqual((row["extend"], row["target_id"], row["ids"]), (1, 999, [300]))
        row = unit_commands.decode("UNGARRISON", packet(pack("<Iffi5xII", 2, 4, 5, 999, unit_commands.EMPTY_ID, 300)))
        assert row is not None
        self.assertEqual(row["ids"], [300])

    def test_special_flag26_only_admits_measured_layouts(self):
        def special(order, marker, slot=0, extend=1, flag=1, tail=b"\x01\x00"):
            return packet(pack("<IiffIIBBB2sI", 1, 999, 4, 5, marker, slot, order, extend, flag, tail, 300))

        for order, marker in ((5, 0xFFFFFFFF), (1, 100), (1, 0)):
            for extend in (0, 1):
                data = special(order, marker, extend=extend)
                decoded = unit_commands.decode("SPECIAL", data)
                assert decoded is not None
                self.assertEqual({k: decoded[k] for k in ("target_id", "x", "y", "order_id", "extend", "ids", "flag26")},
                                 dict(target_id=999, x=4, y=5, order_id=order, extend=extend, ids=[300], flag26=1))
                self.assertEqual(queue_commands.decode("SPECIAL", data), dict(object_ids=[300]))
        standard = unit_commands.decode("SPECIAL", special(4, 0xFFFFFFFF, slot=7, flag=0))
        assert standard is not None
        self.assertNotIn("flag26", standard)
        for data in (special(4, 0xFFFFFFFF), special(8, 0xFFFFFFFF), special(1, 0xFFFFFFFF), special(1, 101),
                     special(5, 100), special(5, 0), special(5, 0xFFFFFFFF, slot=1), special(1, 100, slot=1 << 24),
                     special(5, 0xFFFFFFFF, extend=2), special(5, 0xFFFFFFFF, flag=2),
                     special(5, 0xFFFFFFFF, tail=b"\0\0"), special(5, 0xFFFFFFFF, tail=b"\1\1"),
                     special(1, 100, flag=0)):
            with self.subTest(data=data.hex()):
                self.assertIsNone(unit_commands.decode("SPECIAL", data))
                self.assertIsNone(queue_commands.decode("SPECIAL", data))

    def test_malformed_values(self):
        self.assertIsNone(unit_commands.decode("MOVE", move(1)))
        self.assertIsNone(unit_commands.decode("ORDER", move(n=-2, ids=())))
        for count in (0, 11):
            route = bytearray(88)
            route[7] = count
            self.assertIsNone(unit_commands.decode("PATROL", packet(route)))
        for offset in (16, 27):
            payload = bytearray(pack("<IiffiIB4s", 0, -1, 1, 1, -1, 0, 8, b"\0\0\1\0"))
            payload[offset] ^= 1
            self.assertIsNone(unit_commands.decode("SPECIAL", packet(payload)))
        row = unit_commands.decode("MOVE", move(x=float("nan")))
        assert row is not None
        self.assertIsNone(row["x"])

    def test_reuse_is_local_to_pair_and_player(self):
        reused = move(n=-1, ids=())
        data = read_log(log_action("ORDER", reused), log_action("MOVE", move(ids=(300,))),
                        log_action("STANCE", packet(pack("<III", 1, 0, 400))),
                        log_action("ORDER", move(ids=(500,), player=2)),
                        pack("<II", Operation.SYNC.value, 1050),
                        log_action("ORDER", reused), log_action("MOVE", move(n=-1, ids=(), player=2)),
                        log_action("ORDER", move(n=0, ids=())), log_action("MOVE", reused))
        self.assertEqual(data["status"], "ok")
        self.assertEqual(data["actions"], 8)
        self.assertEqual([data["by_seq"][i]["ids"] for i in (1, 5, 6, 8)], [[], [300], [500], []])
        self.assertEqual([data["by_seq"][i]["ids_source"] for i in (1, 5, 6, 8)],
                         ["unknown", "reused", "reused", "reused"])
        self.assertEqual(data["by_seq"][5]["t_ms"], 1050)

    def test_mismatch_diagnostic_and_read_error(self):
        special = log_action("SPECIAL", packet(b"\xff" * 29))
        chat_payload = b"CHAT_SENTINEL"
        chat = pack("<III", Operation.CHAT.value, 0, len(chat_payload)) + chat_payload
        data = read_log(special, chat, log_action("MOVE", move()))
        self.assertEqual(data["layout_mismatch"], {"SPECIAL": 1})
        self.assertEqual(data["unrecognized"][0]["seq"], 1)
        self.assertEqual(data["unrecognized"][0]["length"], 29)
        self.assertIn("ff ff ff", data["unrecognized"][0]["raw_hex"])
        self.assertEqual(read_log(special, chat, b"\x01")["by_seq"], {})
        self.assertEqual(read_log(special, chat, b"\x01")["status"], "read_error")
        replay, _ = fixture([row("ERROR", 0), row("MOVE", 0, ids=(300,), point=(50, 60))])
        md = p1_diagnose.diagnose(replay, {"status": "read_error", "actions": 0, "by_seq": {}, "layout_mismatch": {}}, data)
        self.assertIn("Comandos de juego con formato no reconocido", md)
        self.assertIn("| 0:00.0 | 1 | SPECIAL | 29 |", md)
        self.assertNotIn("CHAT_SENTINEL", md)


def row(action, t_ms, player=1, ids=(), point=None, **extra):
    xy = dict(x=point[0], y=point[1]) if point is not None else {}
    return dict(action=action, player=player, t_ms=t_ms, ids=list(ids), ids_source="explicit", **xy, **extra)


def fixture(rows: list[dict[str, Any]], *, civ="Britons") -> tuple[dict[str, Any], dict[str, Any]]:
    commands = {i: dict(r, seq=i) for i, r in enumerate(rows, 1)}
    events = [dict(seq=i, t_ms=r["t_ms"], player=r["player"], action=r["action"],
                   p=dict(r.get("p", {}), object_ids=r["ids"])) for i, r in commands.items()]
    return (dict(meta=dict(mode="ranked_1v1", game_build=175278, duration_ms=200_000,
                           usable=True, end_confirmed=True, header_validated=True),
                 players=[dict(number=1, civ=civ, civ_id=1, name="PRIVATE_SENTINEL"),
                          dict(number=2, civ="Franks", civ_id=2, profile_id="ACCOUNT_SENTINEL")],
                 events=events),
            dict(status="ok", by_seq=commands, actions=len(rows), layout_mismatch={}, unrecognized=[]))


def obj(i, owner, kind, master, x=90, y=90, class_id=70):
    return dict(instance_id=i, owner=owner, category=kind, object_id=master, class_id=class_id, x=x, y=y)


INITIAL = dict(status="ok", map_size=120, validation="sage_67_2", objects=[
    obj(90, 1, "town_center", 109, 10, 10, 80), obj(91, 2, "town_center", 109, class_id=80),
    obj(10, 1, "unknown", 448, 10, 10), obj(20, 2, "unknown", 448),
    obj(21, 2, "villager", 83), obj(22, 0, "herdable", 833), obj(23, 0, "gold", 66, 88, 90, 30),
])


def build(rows, **kwargs):
    replay, commands = fixture(rows)
    return tactical.build(replay, commands, INITIAL, **kwargs)


class MilitaryTest(unittest.TestCase):
    def test_optional_rules_for_fishing_builders_and_resource_orders(self):
        rows = [row("BUILD", 1, ids=(30,), building_id=199, point=(40, 50)),
                row("BUILD", 2, ids=(31,), building_id=598, point=(41, 50)),
                row("BUILD", 3, ids=(32,), building_id=1665, point=(42, 50)),
                row("BUILD", 4, ids=(33,), building_id=70, point=(43, 50)),
                row("ORDER", 5, ids=(30, 31, 34), target_id=23, point=(88, 90)),
                row("STANCE", 6, ids=(30, 31, 33)),
                row("MOVE", 7, ids=(30, 31), point=(50, 50)),
                row("ORDER", 8, player=2, ids=(20,), target_id=30, point=(50, 50))]
        baseline = build(rows)
        self.assertEqual(baseline, build(rows, options=tactical.Options(entity_rules=1)))
        report = build(rows, options=tactical.Options(entity_rules=2))
        self.assertEqual([report["entities"][i]["class"]["value"] for i in range(30, 35)],
                         ["fishing_ship", "military", "unknown", "villager", "villager"])
        self.assertTrue(all(30 not in g["members"] for g in report["groups"]))
        self.assertEqual(report["orders"][-1]["target_class"], "enemy_unknown")
        self.assertEqual(report["entities"][30]["family"]["value"], None)
        self.assertEqual(report["algorithm_version"], 3)
        variant = report["variants"]["hostile_target/1"]
        self.assertEqual(variant["options"]["entity_rules"], 2)
        self.assertTrue(report["events"] and variant["events"])
        self.assertTrue(all(e["algorithm_version"] == 3 for e in report["events"] + variant["events"]))
        filtered = build(rows, options=tactical.Options(entity_rules=2, military_only=True))
        self.assertEqual(filtered["variants"]["hostile_target/1"]["events"], variant["events"])

    def test_delete_uses_moves_on_both_sides_of_the_command(self):
        rows = [row("MOVE", 1, ids=(30,)), row("DELETE", 2, ids=(30, 31, 32)),
                row("STANCE", 3, ids=(30, 31, 32)), dict(row("MOVE", 4, ids=(31,)), ids_source="reused")]
        replay, commands = fixture(rows)
        first = military.infer(replay["events"], commands, [], rules=1)["entities"]
        second = military.infer(replay["events"], commands, [], rules=2)["entities"]
        self.assertEqual([first[i]["class"]["value"] for i in range(30, 33)], ["building"] * 3)
        self.assertEqual([second[i]["class"]["value"] for i in range(30, 33)], ["military", "military", "building"])
        cutoff = build(rows, options=tactical.Options(entity_rules=2, reuse=False), until=3)
        self.assertEqual(cutoff["entities"][31]["class"]["value"], "military")

    def test_attack_move_and_autoscout_classify_selected_ids(self):
        result = build([
            row("DE_ATTACK_MOVE", 100, ids=(11,), point=(88, 90)),
            row("DE_AUTOSCOUT", 200, ids=(12,)), row("MOVE", 300, ids=(12, 13), point=(89, 90)),
        ])
        self.assertEqual(result["orders"][0]["classes"], ["military"])
        self.assertEqual(result["orders"][1]["classes"], ["military", "unknown"])
        self.assertEqual(result["entities"][12]["class"]["rule"], "selected_in_de_autoscout")
        self.assertEqual(result["unit_names"], {448: "Scout Cavalry"})

    def test_owners_and_class_conflicts(self):
        replay, commands = fixture([
            row("MOVE", 100, ids=(22,)), row("BUILD", 110, ids=(11,), building_id=70),
            row("ORDER", 120, ids=(12,), target_id=23), row("STANCE", 130, ids=(11, 22, 13)),
            row("REPAIR", 140, player=2, ids=(13,)), row("DE_QUEUE", 150, ids=(11,)),
            row("SPECIAL", 160, ids=(14,), order_id=4), row("SPECIAL", 170, ids=(15,), order_id=8),
        ])
        entities = military.infer(replay["events"], commands, INITIAL["objects"], players=replay["players"])["entities"]
        self.assertEqual(entities[10]["owner"]["evidence"], "observed")
        self.assertEqual(entities[12]["owner"]["value"], 1)
        self.assertEqual(entities[13]["owner"]["rule"], "multiple_selecting_players")
        self.assertIsNone(entities[13]["owner"]["value"])
        self.assertEqual(entities[11]["class"]["rule"], "class_conflict")
        self.assertEqual(entities[12]["class"]["rule"], "order_on_initial_resource")
        self.assertEqual(entities[13]["class"]["value"], "villager")
        self.assertEqual(entities[14]["class"]["value"], "building")
        self.assertEqual(entities[15]["class"]["value"], "unknown")
        self.assertEqual(entities[22]["class"]["value"], "animal")

    def test_family_uses_only_requests_through_first_selection(self):
        def queue(t, ident):
            return row("DE_QUEUE", t, ids=(90,), queue=dict(unit_id=ident, amount=1))

        rows = [queue(0, 83), queue(1, 4), queue(2, 13), row("MOVE", 3, ids=(11,)),
                queue(4, 448), row("STANCE", 4, ids=(11, 12)), row("STANCE", 5, player=2, ids=(13,))]
        replay, commands = fixture(rows)
        entities = military.infer(replay["events"], commands, INITIAL["objects"], players=replay["players"])["entities"]
        self.assertEqual(entities[11]["family"]["value"], 4)
        self.assertEqual(entities[11]["family"]["evidence"], "reconstructed")
        self.assertEqual(entities[12]["family"]["candidates"], [4, 448])
        self.assertIsNone(entities[12]["family"]["value"])
        self.assertIsNone(entities[13]["family"]["value"])

        class Catalog:
            def line_root(self, civ, unit):
                return 4

        entities = military.infer(replay["events"], commands, INITIAL["objects"], Catalog(),
                                  players=replay["players"])["entities"]
        self.assertEqual(entities[12]["family"]["value"], 4)

    def test_jaccard_cutoff_and_stable_members(self):
        rows = [row("STOP", 0, ids=(10, 11)), row("STOP", 5, ids=(10,)),
                row("STOP", 10, ids=(11, 12)), row("STOP", 120_006, ids=(10,)),
                row("STOP", 120_010, player=2, ids=(20,))]
        output = build(rows)
        groups = output["groups"]
        self.assertEqual(len(groups), 4)
        self.assertEqual(groups[0]["members"], [10, 11])
        self.assertEqual(groups[0]["last_members"], [10])
        self.assertEqual((groups[0]["first_seq"], groups[0]["last_seq"]), (1, 2))


class TacticalTest(unittest.TestCase):
    orders = [
        row("RESEARCH", 1, ids=(90,), p={"technology_id": 101}),
        row("BUILD", 5, player=2, ids=(21,), point=(86, 90), building_id=50),
        row("BUILD", 6, ids=(30,), point=(87, 90), building_id=79),
        row("FORMATION", 10, ids=(10, 11)),
        row("ORDER", 1000, ids=(10,), point=(90, 90), target_id=21),
        row("ORDER", 2000, ids=(10, 11), point=(87, 91), target_id=91),
        row("ORDER", 3000, ids=(10, 11), point=(87, 50), target_id=91),
        row("MOVE", 4000, ids=(10, 11), point=(88, 90)),
        row("MOVE", 5000, player=2, ids=(20,), point=(88, 89)),
        row("ORDER", 6000, player=2, ids=(20,), point=(10, 10), target_id=10),
        row("MOVE", 7000, ids=(10, 11), point=(10, 10)),
        row("RESEARCH", 8000, ids=(90,), p={"technology_id": 102}),
    ]
    table = {"175278": {"nominal": {"79": {"range": 7, "min_range": 0, "source": "synthetic"}}}}

    def test_events_hypotheses_and_moments(self):
        result = build(self.orders, threat_table=self.table)
        self.assertEqual(result["state"], "ok")
        self.assertEqual(result["schema"], "tactical.experimental/1")
        self.assertEqual(result["orders"][0]["target_class"], "enemy_villager")
        self.assertEqual(result["orders"][1]["nearest_enemy_building"]["seq"], 2)
        self.assertEqual(result["orders"][0]["zone"], "forward")
        self.assertEqual(result["orders"][0]["nearest_enemy_deposit"]["type"], "gold")
        order_types = {"contact_candidate", "economic_pressure_candidate", "building_pressure_candidate"}
        geometric_types = {"forward_fortification", "fortification_exposure"}
        hypotheses = {"early_aggression", "defensive_response", "counter_activity", "reinforcement",
                      "target_shift", "withdrawal", "multi_front"}
        self.assertEqual({e["type"] for e in result["events"]}, order_types | geometric_types | hypotheses)
        for event in result["events"]:
            self.assertEqual(event["validation"], tactical.VALIDATION[event["type"]])
            self.assertEqual(event["algorithm_version"], 2)
            self.assertTrue(event["limitations"])
            if event["type"] in hypotheses:
                self.assertEqual(event["claim"], "hypothesis")
                self.assertEqual(event["evidence"], "estimated")
        self.assertTrue(any(e.get("town_center") for e in result["events"]))
        self.assertIn("ordered_destinations_back_home", result["episodes"][0]["contradicting"])
        self.assertEqual(result["episodes"][0]["groups"], [result["orders"][0]["group"]])
        moment_events = [i for m in result["moments"] for i in m["events"]]
        self.assertEqual(len(moment_events), len(set(moment_events)))
        for moment in result["moments"]:
            self.assertEqual(moment["score"], sum(tactical.MOMENT_WEIGHTS[s] for s in set(moment["signals"])))
        json_result = json.dumps(result, sort_keys=True, allow_nan=False)
        self.assertEqual(json_result, json.dumps(build(self.orders, threat_table=self.table), sort_keys=True))
        self.assertNotIn("PRIVATE_SENTINEL", json_result)
        self.assertNotIn("ACCOUNT_SENTINEL", json_result)

    def test_unknown_class_and_only_earlier_builds(self):
        rows = [row("MOVE", 0, ids=(11, 22, 90), point=(89, 88)),
                row("MOVE", 1000, ids=(11,), point=(89, 88)),
                row("BUILD", 1000, player=2, ids=(21,), point=(89, 88), building_id=50),
                row("MOVE", 1000, ids=(11,), point=(89, 88))]
        result = build(rows)
        self.assertEqual(result["orders"][0]["ids"], [11])
        self.assertTrue(result["orders"][1]["nearest_enemy_building"]["initial_tc"])
        self.assertEqual(result["orders"][2]["nearest_enemy_building"]["seq"], 3)
        self.assertIn("all_selected_classes_unknown", result["episodes"][0]["contradicting"])
        self.assertEqual(build(rows, options=tactical.Options(military_only=True))["orders"], [])
        self.assertEqual(build(rows, until=1)["buildings"], [])

    def test_unsupported_and_escaped_html(self):
        replay, commands = fixture(self.orders, civ='</script><b>&"Civilización</b>')
        result = tactical.build(replay, commands, INITIAL)
        html = tactical_report.render_html(result)
        self.assertNotIn("</script><b>", html)
        self.assertIn(r"\u003c/script\u003e", html)
        self.assertNotIn("://", html)
        self.assertNotIn("PRIVATE_SENTINEL", html)
        self.assertNotIn("ACCOUNT_SENTINEL", html)
        self.assertIn("Sin validar para esta configuración", html)
        self.assertEqual(tactical.build(replay, commands, {})["state"], "unsupported")
        replay["meta"]["mode"] = "ranked_team"
        self.assertEqual(tactical.build(replay, commands, INITIAL)["reason"], "not_duel")

    def test_range_requires_nominal_stats(self):
        self.assertFalse(any(e["type"] == "fortification_exposure" for e in build(self.orders)["events"]))
        self.assertTrue(any(e["type"] == "fortification_exposure" for e in
                            build(self.orders, threat_table=self.table)["events"]))

    def test_multiple_pairs_preserve_old_moments_before_event_id_remap(self):
        rows = [
            row("ORDER", t, player=p, ids=(10 if p == 1 else 20,), point=pt, target_id=21 if p == 1 else 10)
            for t, p, pt in ((1000, 1, (60, 60)), (2000, 1, (50, 15)), (3000, 1, (40, 105)),
                             (4000, 2, (10, 10)), (5000, 2, (10, 35)), (16_000, 1, (60, 60)),
                             (30_000, 1, (60, 60)))
        ]
        rows.append(row("BUILD", 15_000, ids=(30,), point=(75, 70), building_id=79))
        previous = tactical._moments
        baseline: dict[str, Any] = {}

        def capture(events, *args):
            moments = previous(events, *args)
            baseline.update(events=deepcopy(events), moments=deepcopy(moments))
            return moments

        with patch.object(tactical, "_moments", side_effect=capture):
            result = build(rows)
        raw = baseline["events"]
        merged = result["events"]
        by_key = {(e.get("episode"), e["type"]): e["id"] for e in merged if e["type"] in tactical.PAIR_EVENT_TYPES}
        remap = {e["id"]: by_key.get((e.get("episode"), e["type"]), e["id"]) for e in raw}
        for kind, related in (("counter_activity", ["ep-4", "ep-5"]), ("target_shift", ["ep-2", "ep-3"]),
                              ("multi_front", ["ep-2", "ep-3"])):
            before = [e for e in raw if (e.get("episode"), e["type"]) == ("ep-1", kind)]
            after = [e for e in merged if (e.get("episode"), e["type"]) == ("ep-1", kind)]
            self.assertEqual([e["related_episode"] for e in before], related)
            self.assertEqual(len(after), 1)
            self.assertEqual(after[0]["related_episodes"], related)
            self.assertNotIn("related_episode", after[0])
            for e in before:
                self.assertEqual({k: v for k, v in e.items() if k not in {"id", "related_episode"}},
                                 {k: v for k, v in after[0].items() if k not in {"id", "related_episodes"}})
        expected = [dict(m, events=list(dict.fromkeys(remap[i] for i in m["events"]))) for m in baseline["moments"]]
        self.assertEqual(result["moments"], expected)
        self.assertNotEqual([m["point"] for m in result["moments"]],
                            [m["point"] for m in previous(merged, [], [], {1: (10, 10), 2: (90, 90)}, [1, 2])])

    def test_frozen_variant_contract(self):
        rows = [
            row("MOVE", 100, ids=(10,), point=(90, 90)),
            row("MOVE", 200, ids=(10,), point=(89, 90)),
            row("ORDER", 300, ids=(10,), point=(88, 90), target_id=21),
        ]
        result = build(rows)
        variant = result["variants"]["hostile_target/1"]
        self.assertEqual(variant["status"], "frozen_unvalidated")
        self.assertEqual(variant["options"], dict(radius=10, gap_ms=30_000, distance=20, reuse=True,
                                                 hostile_target=True, proximity=False, military_only=False,
                                                 entity_rules=1))
        self.assertEqual(variant["comparison"], dict(baseline=3, variant=1, shared_orders=1,
                                                     baseline_only_orders=2, variant_only_orders=0))
        self.assertEqual([(e["type"], e["start_ms"], e["end_ms"], e["order_seqs"], e["validation"], e["supporting"])
                          for e in variant["events"]],
                         [("contact_candidate", 300, 300, [3], "not_validated",
                           ["hostile_target", "in_enemy_zone"])])
        self.assertEqual(result["episodes"][0]["order_seqs"], [1, 2, 3])
        alternative = build(rows, options=tactical.Options(hostile_target=False, proximity=False))
        self.assertEqual(alternative["variants"]["hostile_target/1"]["events"], variant["events"])
        self.assertEqual(alternative["variants"]["hostile_target/1"]["comparison"]["variant_only_orders"], 1)
        filtered = build([row("ORDER", 100, ids=(11,), point=(90, 90), target_id=21)],
                         options=tactical.Options(military_only=True))
        self.assertEqual(filtered["orders"], [])
        self.assertEqual(filtered["variants"]["hostile_target/1"]["events"][0]["order_seqs"], [1])
        self.assertIn("solo vigentes 2", tactical_report.summarize(result))

    def test_contact_and_review_validation_matches_configuration(self):
        replay, commands = fixture([row("ORDER", 100, ids=(10,), point=(90, 90), target_id=21)])
        report = tactical.build(replay, commands, INITIAL)
        contact, review = report["contact"], report["review"]
        self.assertEqual(contact["event_ids"], [e["id"] for e in report["variants"][contact["signal"]]["events"]])
        validation = dict(status="independent_sample", reference_build=175278,
                          evaluated_configuration="tactical/2 + hostile_target/1")
        self.assertEqual(contact["validation"], dict(validation, precision=0.92, recall=0.88))
        self.assertEqual(review, dict(config="review/1", episodes="primary", suggestions=5, claim="review_suggestion",
                                      validation=dict(validation, evaluated_configuration="tactical/2 + review/1",
                                                      top5_damage_precision=0.89)))
        scenarios: list[dict[str, Any]] = [dict(options=tactical.Options(entity_rules=2)), dict(options=tactical.Options(radius=11)),
                                           dict(options=tactical.Options(reuse=False)), dict(until=100), dict(include_context=False)]
        for flags in scenarios:
            state = tactical.build(replay, commands, INITIAL, **flags)
            self.assertTrue(all(state[k]["validation"]["status"] == "not_validated_for_this_configuration"
                                for k in ("contact", "review")))
        for build_id in (None, 175279):
            other = dict(replay, meta=dict(replay["meta"], game_build=build_id))
            state = tactical.build(other, commands, INITIAL)
            for name in ("contact", "review"):
                self.assertEqual(state[name]["validation"]["status"], "not_validated_for_this_configuration")
            self.assertEqual(state["review_moments"], report["review_moments"])
            self.assertEqual(state["events"], report["events"])

    def test_cli_selects_the_entity_rules(self):
        replay, commands = fixture([row("ORDER", 100, ids=(10,), point=(90, 90), target_id=21)])
        for args, version in (([], 2), (["--algorithm", "3"], 3)):
            output = StringIO()
            with (patch("sys.argv", ["report", "synthetic", *args]),
                  patch.object(tactical_report, "parse_replay", return_value=replay),
                  patch.object(tactical_report.initial_objects, "read", return_value=INITIAL),
                  patch.object(tactical_report.unit_commands, "read", return_value=commands),
                  patch.object(tactical_report.threat, "load_table", return_value={}), redirect_stdout(output)):
                tactical_report.main()
            self.assertIn(f"algoritmo {version}", output.getvalue())

    def test_html_controls_and_data(self):
        report = build(self.orders, threat_table=self.table)
        html = tactical_report.render_html(report)
        for text in ('id="action"', 'id="unit-class"', 'id="contact"', 'id="wide-moments"',
                     '<option value="40000">', '<option value="8" selected>', 'Densidad de destinos ordenados.',
                     "Empezó antes y sigue en la ventana", "sin órdenes en la ventana",
                     "IDs de la última orden visible", "Math.sqrt(counts.total / maximum)",
                     "contact.value = data.contact.signal", "Proximidad y objetivo", "Sugerencias de revisión",
                     "Más puntos (sin validar)"):
            self.assertIn(text, html)
        payload = json.loads(html.split('id="dataset">', 1)[1].split("</script>", 1)[0])
        self.assertTrue(payload["review_moments"])
        self.assertIn("hostile_target/1", payload["variants"])
        self.assertIn("Scout Cavalry", payload["unit_names"].values())
        self.assertTrue(all({"action", "point", "waypoints", "classes", "player"} <= o.keys() for o in payload["orders"]))

    def test_context_requires_catalog_of_same_build(self):
        class Catalog:
            id = "synthetic"
            schema = 4
            data = {"build": 175278}

            def line_root(self, civ, unit):
                return unit

            def fact(self, kind, ident, field):
                return Fact(25, "source") if field == "time_s" else Fact(None, "unknown_field")

            stat = fact

        rows = [
            row("DE_QUEUE", 0, ids=(90,), queue=dict(building_type=109, unit_id=4, amount=1, building_ids=[90])),
            row("DE_QUEUE", 1000, ids=(90,), queue=dict(building_type=109, unit_id=448, amount=1, building_ids=[90])),
            row("ORDER", 2000, ids=(10,), point=(88, 90), target_id=21),
            row("SPECIAL", 3000, ids=(90,), order_id=4, slot=0),
        ]
        catalog = Catalog()
        state = build(rows, catalog=catalog)
        context = state["moments"][0]["production_context"]
        self.assertIn("requested_line_change", {r["type"] for r in context})
        self.assertTrue(all(r["evidence"] == "estimated" for r in context))
        self.assertNotIn("production_context", state["events"][0])
        catalog.data = {"build": 1}
        self.assertEqual(build(rows, catalog=catalog)["moments"][0]["production_context"], [])


class ReviewTest(unittest.TestCase):
    def test_review_motives_context_and_bounds(self):
        def order(seq, t, category=None, point=(50, 50), group="g1", ids=(10,), player=1):
            return dict(seq=seq, t_ms=t, target_class=category, point=point, group=group, ids=ids, player=player,
                        signals=["hostile_target"] if category else [], zone="intermediate")

        one = order(1, 10_000, "enemy_villager")
        two = order(2, 60_000, "enemy_building", (70, 50), "g2", (20, 21, 22))
        three = order(3, 65_000, "enemy_building", (70, 50), "g2", (20, 21, 22))
        rival = order(4, 90_000, point=(95, 50), player=2)
        episode = dict(id="ep-1", player=1, start_ms=10_000, end_ms=65_000, rows=[one, two, three])
        other = dict(id="ep-2", player=2, start_ms=90_000, end_ms=90_000, rows=[rival])
        events = [dict(type="forward_fortification", start_ms=30_000, point=(70, 75), player=1)]
        context = [dict(t_ms=90_000, seq=5, player=2)]
        points = tactical_review.build([episode, other], events, context, [], tactical.LIMITATIONS)
        self.assertEqual(points[0]["reasons"], ["first_identified_target"])
        self.assertEqual(points[0]["rank"], 2)
        best = points[1]
        self.assertEqual(best["rank"], 1)
        self.assertEqual(best["reasons"], ["new_target_category", "resumed_after_pause", "target_area_shift",
                                           "group_joined", "rival_orders_nearby", "fortification_ordered",
                                           "production_change_nearby"])
        self.assertEqual(best["score"], 8.5)
        self.assertEqual((best["from_ms"], best["to_ms"]), (50_000, 90_000))
        self.assertEqual(best["players"], [1, 2])
        self.assertEqual(best["order_seqs"], [2, 3, 4])
        self.assertEqual([e["id"] for e in best["episodes"]], ["ep-1", "ep-2"])
        self.assertEqual(best["evidence_tier"], "identified_target")
        self.assertEqual(best["absorbed_reasons"]["approach_without_target"], 1)
        self.assertEqual(best["claim"], "review_suggestion")
        self.assertEqual(best["validation"], "not_validated")
        alone = tactical_review.build([other], [], [], [], tactical.LIMITATIONS)[0]
        self.assertEqual((alone["reasons"], alone["score"], alone["evidence_tier"]),
                         (["approach_without_target"], .5, "proximity_only"))

    def test_long_episode_stays_intact_and_suppression_does_not_chain(self):
        rows = [row("ORDER" if t % 30_000 == 0 else "MOVE", t, ids=(10,), point=(90, 90),
                    **({"target_id": 21} if t % 30_000 == 0 else {})) for t in range(0, 200_000, 10_000)]
        report = build(rows)
        self.assertEqual([(ep["start_ms"], ep["end_ms"]) for ep in report["episodes"]], [(0, 190_000)])
        points = report["review_moments"]
        self.assertEqual([p["t_ms"] for p in points], [0, 60_000, 120_000, 180_000])
        self.assertEqual([p["absorbed"] for p in points], [1, 1, 1, 0])
        self.assertEqual(points[0]["absorbed_reasons"], {"resumed_after_pause": 1})
        self.assertEqual(points[0]["score"], 3)
        self.assertEqual(report["review_options"]["id"], "review/1")
        self.assertEqual(report["review_options"]["primary_count"], 8)
        self.assertEqual(report, build(rows))
        self.assertIn("00:00 · J1 · Primer objetivo rival", tactical_report.summarize(report))

    def test_suppression_ties_and_exact_cutoffs(self):
        def point(seq, t, x, targets=1, ids=1):
            return dict(seq=seq, t_ms=t, point=(x, 30), score=2, reasons=["resumed_after_pause"],
                        target_orders=targets, distinct_ids=ids)

        candidates = [point(1, 1_000, 0), point(2, 2_000, 0, ids=3), point(3, 3_000, 0, targets=2),
                      point(4, 48_000, 25), point(5, 47_999, 25), point(6, 4_000, 26)]
        self.assertEqual([(p["seq"], p["rank"], p["absorbed"]) for p in tactical_review._suppress(candidates)],
                         [(3, 1, 3), (6, 2, 1)])
        spaced = [point(1, 0, 0, targets=2), point(2, 44_999, 25), point(3, 45_000, 25)]
        self.assertEqual([(p["seq"], p["absorbed"]) for p in tactical_review._suppress(spaced)], [(1, 1), (3, 0)])


class ValidationProtocolTest(unittest.TestCase):
    def test_review_hits_use_anchor_window_and_coverage_uses_first_damage(self):
        state = dict(
            review_moments=[dict(t_ms=90_000, rank=1, point=(50, 0), evidence_tier="identified_target", absorbed=2),
                            dict(t_ms=110_000, rank=6, point=(81, 0), evidence_tier="proximity_only", absorbed=0)],
            moments=[dict(start_ms=5000, end_ms=120_000, point=(50, 0))],
            events=[dict(type="contact_candidate", start_ms=46_000, end_ms=145_000, point=(50, 0))],
        )
        damage = [dict(start_ms=t, end_ms=t, point=(x, 0), player=1) for t, x in
                  ((75_000, 25), (88_000, 40), (90_000, 60), (140_001, 81))]
        reference = tactical.cluster(damage, 30_000, 20)
        # El punto a +15 s del inicio está a exactamente 25 casillas del primer daño.
        actual = sage._review_checks(state, [dict(start_ms=1000, point=(50, 0))], damage,
                                     [dict(start_ms=75_000, rows=damage[:3]), reference[-1]])
        self.assertEqual(actual["review"], dict(predicted=1, matched=1))
        self.assertEqual(actual["review_all"], dict(predicted=2, matched=1))
        self.assertEqual(actual["moments"]["matched"], 0)
        self.assertEqual(actual["episode_start"]["matched"], 0)
        self.assertEqual(actual["covered"], 1)
        summary = sage._summarize_review([dict(review=actual)], 20)
        self.assertIsNone(summary["RV1"]["pass"])
        self.assertIsNone(summary["RV2"]["pass"])
        self.assertEqual(summary["review"]["by_evidence_tier"]["proximity_only"]["precision"], 0.0)
        self.assertEqual(summary["review"]["moments_duration_ms"], dict(median=115_000, maximum=115_000))
        summary = sage._summarize_review([dict(review=actual)] * 20, 20)
        self.assertTrue(summary["RV1"]["pass"])
        self.assertTrue(summary["RV2"]["pass"])

    def test_frozen_variant_verdict_requires_independent_data_and_enough_samples(self):
        def counts(predicted, matched, covered):
            return dict(predicted=predicted, matched=matched, covered=covered, significant=20)

        variant = counts(20, 18, 16)
        primary = sage._rates([counts(30, 16, 18)])
        reports = [dict(variant=dict(any_attacker=variant, same_attacker=variant))]
        exposed = sage._summarize_variant(reports, primary, False, 20)
        self.assertEqual(exposed["reason"], "exposed_data")
        self.assertIsNone(exposed["pass"])
        independent = sage._summarize_variant(reports, primary, True, 20)
        self.assertTrue(independent["pass"])
        self.assertIsNone(sage._summarize_variant(reports, primary, True, 21)["pass"])
        self.assertFalse(sage._summarize_variant(reports, sage._rates([variant]), True, 20)["pass"])

    def test_manifest_custom_build_and_partitions(self):
        self.assertEqual(sage._read_manifest(None)["build"], 175278)
        self.assertFalse(sage._read_manifest(None)["independent"])
        raw = dict(build=271828, development=[], evaluation=["00001"], fine=["00001"], independent=True)
        replay, commands = fixture([])
        replay["meta"]["game_build"] = raw["build"]
        truth = dict(civs={1: "Britons", 2: "Franks"}, commands=[], events=[], entities={})
        with (
            patch.object(sage.sys, "argv", ["validate", "synthetic", "unused.json", "--manifest", "split.json"]),
            patch.object(Path, "read_text", return_value=json.dumps(raw)),
            patch.object(sage, "output_path", return_value=Path("unused.json")),
            patch.object(Path, "exists", return_value=False),
            patch.object(sage, "_match_inputs", return_value=(None, None, None)) as inputs,
            patch.object(sage, "parse_replay", return_value=replay),
            patch.object(sage.initial_objects, "read", return_value=INITIAL),
            patch.object(sage.unit_commands, "read", return_value=commands),
            patch.object(sage.threat, "load_table", return_value={}),
            patch.object(sage, "read_reference", return_value=truth),
            patch.object(sage, "write_new") as write,
            patch("builtins.print"),
        ):
            sage.main()
        self.assertEqual(inputs.call_args.args[1:], ("00001", ("00001",)))
        report = json.loads(write.call_args.args[1])
        self.assertEqual(report["build"], 271828)
        self.assertEqual(report["manifest"], raw)
        self.assertEqual(report["development"]["matches"], {})
        self.assertNotIn("reason", report["evaluation"]["aggregate"]["variants"]["hostile_target/1"])
        invalid = dict(raw, development="00001")
        with patch.object(Path, "read_text", return_value=json.dumps(invalid)), self.assertRaises(ValueError):
            sage._read_manifest(Path("split.json"))


@unittest.skipUnless(find_spec("pyarrow"), "PyArrow no instalado")
class SageTest(unittest.TestCase):
    def test_small_export(self):
        import pyarrow as pa
        import pyarrow.parquet as pq

        raw = read_log(log_action("MOVE", move(x=88, y=90, ids=(10, 11), n=2)),
                       pack("<II", Operation.SYNC.value, 1000),
                       log_action("ORDER", move(21, 89, 90, n=-1, ids=())))
        replay, _ = fixture([row("MOVE", 0, ids=(10, 11)), row("ORDER", 1000, ids=(10, 11))])
        entity_rows = [
            dict(zip(sage.ENTITY_COLUMNS, (w, i, 70, master, master, p, x, 90, 30, 0, None)))
            for w, x in ((0, 88), (1, 89), (2, 90)) for i, master, p in ((10, 448, 1), (11, 448, 1), (21, 83, 2))
        ]
        tables = dict(
            players=[{sage.WINDOW: 0, "id": p, "civilization": p, "name": "PLAYER_COLUMN_SENTINEL",
                      "profileId": 1000} for p in (1, 2)],
            world=[{sage.WINDOW: i, "time": t} for i, t in enumerate((0, 1000, 60_000))],
            entities=entity_rows,
            commands=[dict(zip(sage.COMMAND_COLUMNS, (name, t, 1, [10, 11], targets, x, 90, [float("nan")] * 2)))
                      for name, t, targets, x in (("move", 0, [], 88), ("interact", 1000, [21], 89))],
            events=[dict(zip(sage.EVENT_COLUMNS, ("damage", t, 89, 90, 21, 10, 2, 1)))
                    for t in (1200, 1500, 2000)] + [
                        dict(zip(sage.EVENT_COLUMNS, ("damage", 1300, 89, 90, 22, 10, 0, 1))),
                        dict(zip(sage.EVENT_COLUMNS, ("death", 1300, 89, 90, 21, 10, 2, 1))),
                    ],
        )
        with TemporaryDirectory() as directory:
            path = Path(directory) / "synthetic.zip"
            with ZipFile(path, "w") as archive:
                for table, rows in tables.items():
                    stream = BytesIO()
                    pq.write_table(pa.Table.from_pylist(rows), stream)
                    archive.writestr(table + ".parquet", stream.getvalue())
            truth = sage.read_reference(path)
            actual = sage._evaluate(replay, raw, INITIAL, truth, prefix="01864", fine=path)
        self.assertNotIn("PLAYER_COLUMN_SENTINEL", json.dumps(truth))
        self.assertEqual(len(truth["events"]), 3)
        self.assertEqual(sage._damage(truth)[0]["victim"], "villager")
        result = sage.summarize([actual])
        self.assertTrue(result["T1"]["pass"])
        self.assertTrue(result["T1"]["by_action"]["ORDER"]["checks"]["selection_reuse"]["pass"])
        self.assertEqual(result["T5"]["value"], 1.0)
        self.assertEqual(result["T6"]["metrics"]["primary"]["any_attacker"]["precision"], 1.0)
        self.assertEqual(result["T6"]["metrics"]["primary"]["same_attacker"]["recall"], 1.0)
        self.assertEqual(result["T6"]["metrics"]["null_+300s"]["any_attacker"]["matched"], 0)
        self.assertIsNone(sage.summarize([actual], aggregate=True)["T6"]["pass"])
        self.assertEqual(len(result["sensitivity"]), 27)
        self.assertEqual(len(result["ablation"]), 4)
        self.assertTrue(result["T12"]["pass"])
        self.assertEqual(result["T13"]["fraction"], 1)
        self.assertIsNone(result["T13"]["pass"])
        self.assertTrue(result["T14"]["pass"])
        self.assertNotIn("PLAYER_COLUMN_SENTINEL", json.dumps(result, allow_nan=False))


if __name__ == "__main__":
    unittest.main()
