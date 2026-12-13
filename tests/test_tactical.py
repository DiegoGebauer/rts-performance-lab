"""Casos sintéticos del lector, el contrato táctico y su validación."""

from importlib.util import find_spec
from io import BytesIO
import json
from pathlib import Path
from struct import pack, pack_into
from tempfile import TemporaryDirectory
from typing import Any
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from mgz.fast.enums import Action, Operation

from rtslab.analysis import military, tactical
from rtslab.ingest import unit_commands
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
            self.assertEqual(event["algorithm_version"], 1)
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
        self.assertIn("señales no validadas", html)
        self.assertEqual(tactical.build(replay, commands, {})["state"], "unsupported")
        replay["meta"]["mode"] = "ranked_team"
        self.assertEqual(tactical.build(replay, commands, INITIAL)["reason"], "not_duel")

    def test_range_requires_nominal_stats(self):
        self.assertFalse(any(e["type"] == "fortification_exposure" for e in build(self.orders)["events"]))
        self.assertTrue(any(e["type"] == "fortification_exposure" for e in
                            build(self.orders, threat_table=self.table)["events"]))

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
