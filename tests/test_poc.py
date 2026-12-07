"""Pruebas del PoC: PYTHONPATH=src .venv/Scripts/python -X utf8 -m unittest discover -s tests -v"""
import json, os, struct, tempfile, unittest, zlib
from pathlib import Path
from unittest import mock
from rtslab import cli
from rtslab.config import load
from rtslab.events.parse import age_arrivals, infer_winner, parse_replay
from rtslab.ingest import header as H
from rtslab.ingest import ingest as I
from rtslab.metrics.metrics import idle_tc, order_gaps, age_ups


# ---------- constructores sintéticos ----------
def ds(s):
    b = s.encode(); return b"\x60\x0a" + struct.pack("<H", len(b)) + b


def player_block(number, civ, custom=(), name="x", typ=2, pre=None):
    if pre is None:  # layout observado: [ANCHOR][flag][civ][nº custom][custom...] justo antes del bloque
        pre = struct.pack("<IIII", H.CIV_ANCHOR, 0, civ, len(custom)) + b"".join(struct.pack("<I", c) for c in custom)
    body = ds("") + b"\x00" + ds("") + ds(name) + ds(name) + struct.pack("<II", typ, 1000 + number) + b"\x00\x00\x00\x00" + struct.pack("<i", number)
    return pre + body


def raw_header(*blocks, save=68.9):
    r = b"VER 9.4\x00" + struct.pack("<f", -1.0) + struct.pack("<I", int(save * 65536)) + b"\0" * 40
    return r + b"".join(blocks) + b"\0" * 64


def vq(t, tc=1, n=1, seq=0, p=1):
    return dict(t_ms=t, seq=seq, player=p, category="villager", unit="Villager", amount=n, building_ids=[tc])


def ageres(t, age="Feudal Age", tc=1, p=1):
    return dict(t_ms=t, seq=0, player=p, tech=age, building_ids=[tc], is_age_up=True)


def age_row(p, age, order, arrival):
    from rtslab.knowledge import refdata as R
    return dict(player=p, age=age, order_ms=order, effective_start_ms=arrival - R.TC_SECONDS[age] * 1000, arrival_ms=arrival)


def total(rows, exp=1.0, **k):
    return sum(r["idle_s"] for r in rows if r["batch_exponent"] == exp and all(r[a] == b for a, b in k.items()))


# ---------- cabecera ----------
class HeaderTests(unittest.TestCase):
    def write(self, d, data):
        p = Path(d) / "x.aoe2record"; p.write_bytes(data); return p

    def test_header_len_out_of_range_and_truncated(self):
        with tempfile.TemporaryDirectory() as d:
            for data in (b"abc", struct.pack("<II", 4, 0) + b"\0" * 20, struct.pack("<II", 9999, 0) + b"\0" * 20,
                         struct.pack("<II", 28, 0) + b"not-deflate-data!!!!"):
                with self.assertRaises(H.HeaderError):
                    H.read_header(self.write(d, data))

    def test_valid_header_roundtrip(self):
        raw = raw_header(player_block(1, 24))
        with tempfile.TemporaryDirectory() as d:
            z = zlib.compressobj(wbits=-15); comp = z.compress(raw) + z.flush()
            hl, got, game, save = H.read_header(self.write(d, struct.pack("<II", 8 + len(comp), 0) + comp))
        self.assertEqual((game, save, got), ("VER 9.4", 68.9, raw))

    def test_civ_found_even_if_custom_list_does_not_contain_it(self):
        # regresión: la lista de civs personalizadas [52] no incluye la civ elegida (24)
        pl = H.parse_players(raw_header(player_block(1, 24, custom=(52,)), player_block(2, 12, custom=(12, 10))), 68.9)
        self.assertEqual([(p["number"], p["civ_id"], p["civ_status"]) for p in pl], [(1, 24, "ok"), (2, 12, "ok")])
        self.assertEqual(H.parse_players(raw_header(player_block(1, 5, custom=())), 68.9)[0]["civ_id"], 5)

    def test_civ_ambiguous_not_found_and_unvalidated_version(self):
        amb = struct.pack("<5I", H.CIV_ANCHOR, H.CIV_ANCHOR, 5, 1, 0)  # dos lecturas válidas (civ 1 o civ 5)
        p = H.parse_players(raw_header(player_block(1, 0, pre=amb)), 68.9)[0]
        self.assertEqual((p["civ_id"], p["civ_status"]), (None, "ambiguous"))
        p = H.parse_players(raw_header(player_block(1, 0, pre=b"\x00" * 20)), 68.9)[0]
        self.assertEqual((p["civ_id"], p["civ_status"]), (None, "not_found"))  # sin ancla: nunca un candidato arbitrario
        self.assertEqual(H.parse_players(raw_header(player_block(1, 24)), 66.6)[0]["civ_status"], "version_no_validada")

    def test_duplicate_player_numbers_rejected_and_empty_slots_ignored(self):
        with self.assertRaises(H.HeaderError):
            H.parse_players(raw_header(player_block(1, 24), player_block(1, 12)), 68.9)
        self.assertEqual(H.parse_players(raw_header(player_block(1, 24), player_block(2, 12, typ=1)), 68.9)[0]["number"], 1)

    def test_string_longer_than_header_is_error_not_crash(self):
        bad = b"\x60\x0a\x00\x00\x00\x60\x0a\x00\x00\x60\x0a\xff\xff" + b"A" * 5
        self.assertEqual(H.parse_players(raw_header(bad), 68.9), [])  # candidato casual descartado
        with self.assertRaises(H.HeaderError):
            H._str(b"\x60\x0a\xff\xff", 0)

    def test_map_ambiguous_or_unvalidated(self):
        self.assertEqual(H.parse_map(raw_header(), 66.6)["map_status"], "version_no_validada")
        self.assertIsNone(H.parse_map(raw_header(), 68.9)["map_id"])  # sin lista de DLC -> not_found


# ---------- resultado / parseo ----------
class ResultTests(unittest.TestCase):
    def test_winner_inference_rules(self):
        self.assertEqual(infer_winner({1, 2}, [2], True, 2)[0], 1)
        self.assertIsNone(infer_winner({1, 2}, [], True, 2)[0])          # sin rendición
        self.assertIsNone(infer_winner({1, 2}, [3], True, 2)[0])         # rendición de un ajeno
        self.assertIsNone(infer_winner({1, 2}, [1, 2], True, 2)[0])      # dos rendiciones
        self.assertIsNone(infer_winner({1}, [1], True, 2)[0])            # ids duplicados/ausentes
        self.assertIsNone(infer_winner({1, 2}, [2], False, 2)[0])        # partida no usable
        self.assertIsNone(infer_winner({1, 2, 3, 4}, [2], True, 4)[0])   # no es 1v1

    def test_age_arrivals_ignores_start_artifacts(self):
        msg = lambda p, agp: dict(player=p, message="x advanced to the Feudal Age.", messageAGP=agp)
        self.assertEqual(age_arrivals([(104, msg(1, "")), (9000, msg(1, "@#1 ok"))]), {(1, "Feudal Age"): 9000})

    def test_unreadable_or_truncated_replays_are_not_usable(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "a.aoe2record"; p.write_bytes(b"\0" * 100)
            m = parse_replay(p)["meta"]; self.assertFalse(m["usable"]); self.assertTrue(m["errors"][0].startswith("header"))
        cfg = load(); man = I.load_manifest(cfg["data_dir"] / "raw" / "manifest.jsonl")
        if not man:
            self.skipTest("sin data/raw")
        src = cfg["data_dir"] / "raw" / man[0]["name"]; data = src.read_bytes()
        with tempfile.TemporaryDirectory() as d:
            for cut in (400, len(data) // 2):  # cortada dentro de la cabecera / en medio del cuerpo
                p = Path(d) / "t.aoe2record"; p.write_bytes(data[:cut])
                m = parse_replay(p)["meta"]; self.assertFalse(m["usable"], cut); self.assertTrue(m["errors"], cut)
                self.assertFalse(m["end_confirmed"])


# ---------- idle TC ----------
class IdleTests(unittest.TestCase):
    def test_gap_between_queues_and_continuous_queue(self):
        rows, _ = idle_tc([vq(0), vq(40_000)], [], [], 60_000, 1.0)
        self.assertAlmostEqual(sum(r["idle_inner_s"] for r in rows if r["batch_exponent"] == 1.0), 15.0, places=1)
        rows, _ = idle_tc([vq(0), vq(10_000)], [], [], 50_000, 1.0)
        self.assertEqual(sum(r["idle_s"] for r in rows), 0)

    def test_tail_until_game_end_is_counted_separately(self):
        rows, gaps = idle_tc([vq(0)], [], [], 100_000, 1.0)  # ocupado hasta 25 s; fin a 100 s
        self.assertAlmostEqual(sum(r["idle_tail_s"] for r in rows if r["batch_exponent"] == 1.0), 75.0, places=1)
        self.assertEqual([g["kind"] for g in gaps], ["tail"])

    def test_gap_crossing_age_boundary_is_split(self):
        ages = [age_row(1, "Feudal Age", 0, 60_000)]  # llegada a Feudal en 60 s
        rows, gaps = idle_tc([vq(0)], [], ages, 100_000, 1.0)  # hueco 25 s -> 100 s cruza el límite de 60 s
        self.assertAlmostEqual(total(rows, age="Dark Age"), 35.0, places=1)
        self.assertAlmostEqual(total(rows, age="Feudal Age"), 40.0, places=1)

    def test_age_up_resync_removes_phantom_backlog(self):
        # 10 aldeanos a la vez = 250 s de cola en el modelo; la edad empezó en 5 s (llegada 135 s) => la cola ya estaba vacía
        prod = [vq(0, seq=i) for i in range(10)]
        res = [ageres(5_000)]
        ages = [age_row(1, "Feudal Age", 5_000, 135_000)]
        rows, _ = idle_tc(prod, res, ages, 200_000, 1.0)
        self.assertAlmostEqual(sum(r["idle_tail_s"] for r in rows if r["batch_exponent"] == 1.0), 65.0, places=1)  # 200-135
        self.assertGreater(rows[0]["queue_resync_phantom_s"], 100)

    def test_simultaneous_and_unknown_orders_do_not_crash(self):
        unk = dict(vq(0, seq=1), unit="Zeppelin", category="military_or_other")
        rows, _ = idle_tc([vq(0, seq=2), unk, vq(0, seq=0)], [], [], 120_000, 1.0)
        self.assertEqual(rows[0]["unknown_tc_orders"], 1)

    def test_batches_and_multiple_tcs(self):
        rows, _ = idle_tc([vq(0, n=5), vq(0, tc=2, n=5)], [], [], 400_000, 1.0)
        for e, dur in ((1.0, 125), (0.8, 25 * 5 ** 0.8)):
            tail = sum(r["idle_tail_s"] for r in rows if r["batch_exponent"] == e)
            self.assertAlmostEqual(tail, 2 * (400 - dur), places=0)
        self.assertEqual(rows[0]["n_tcs"], 2)
        multi = dict(vq(0), building_ids=[1, 2])
        rows, _ = idle_tc([multi, vq(1000, tc=2)], [], [], 100_000, 1.0)
        self.assertEqual(rows[0]["multi_target_orders"], 1)

    def test_order_gaps_threshold(self):
        ev = [dict(player=1, t_ms=t, action="BUILD") for t in (1000, 50_000)]
        self.assertTrue(any(x["kind"] == "economic_order" and x["seconds"] == 49 for x in order_gaps(ev, 60_000, [1])))

    def test_age_up_effective_start_separate_from_order(self):
        res = [dict(t_ms=420_000, player=1, tech="Feudal Age")]
        chat = [(555_000, dict(player=1, message="x advanced to the Feudal Age.", messageAGP="@"))]
        a = age_ups(res, chat, 600_000)[0]
        self.assertEqual((a["order_ms"], a["effective_start_ms"], a["arrival_ms"]), (420_000, 425_000, 555_000))
        self.assertAlmostEqual(a["queue_wait_s"], 5.0)


# ---------- ingesta / CLI ----------
class IngestTests(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); self.d = Path(self.t.name)
        for n, c in (("a", b"abc"), ("b", b"abc"), ("c", b"xyz")):
            (self.d / f"{n}.aoe2record").write_bytes(c)
        self.raw, self.man = self.d / "raw", self.d / "m.jsonl"

    def tearDown(self):
        self.t.cleanup()

    def src(self, *n):
        return [self.d / f"{x}.aoe2record" for x in n]

    def test_dedup_by_content_and_integrity(self):
        self.assertEqual(len(I.ingest(self.src("a", "b"), self.raw, self.man)), 1)
        self.assertEqual(I.sha256(self.raw / "a.aoe2record"), I.sha256(self.d / "a.aoe2record"))
        self.assertEqual(I.ingest(self.src("a"), self.raw, self.man), [])

    def test_same_name_different_content_never_overwrites(self):
        I.ingest(self.src("a"), self.raw, self.man)
        (self.d / "a.aoe2record").write_bytes(b"different")
        new = I.ingest(self.src("a"), self.raw, self.man)
        self.assertEqual(len(I.load_manifest(self.man)), 2); self.assertNotEqual(new[0]["name"], "a.aoe2record")
        self.assertEqual((self.raw / "a.aoe2record").read_bytes(), b"abc")

    def test_interrupted_ingest_leftovers_and_damaged_copy_recovered(self):
        (self.raw).mkdir(); (self.raw / "a.aoe2record.part").write_bytes(b"corto")  # residuo de interrupción
        I.ingest(self.src("a"), self.raw, self.man)
        self.assertEqual(I.verify(self.raw, I.load_manifest(self.man)), [])
        (self.raw / "a.aoe2record").write_bytes(b"danado")  # copia alterada tras registrar
        self.assertEqual(I.verify(self.raw, I.load_manifest(self.man))[0][0], "a.aoe2record")
        self.assertEqual(len(I.ingest(self.src("a"), self.raw, self.man)), 1)  # se recopia
        self.assertEqual(I.verify(self.raw, I.load_manifest(self.man)), [])

    def test_stale_lock_blocks_and_does_not_corrupt(self):
        Path(str(self.man) + ".lock").write_text("x")
        with self.assertRaises(RuntimeError):
            I.ingest(self.src("a"), self.raw, self.man)
        self.assertFalse(self.man.exists())

    def test_empty_or_corrupt_manifest(self):
        self.assertEqual(I.load_manifest(self.man), [])
        self.man.write_text("")
        self.assertEqual(I.load_manifest(self.man), [])
        self.man.write_text('{"name": "x"}\n')
        with self.assertRaises(ValueError):
            I.load_manifest(self.man)
        self.man.write_text("no-json\n")
        with self.assertRaises(ValueError):
            I.load_manifest(self.man)

    def test_cli_guards(self):
        with self.assertRaises(SystemExit):
            cli.classify(0)
        cfg = dict(load(), data_dir=self.d)
        with mock.patch.object(cli, "load", return_value=cfg), self.assertRaises(SystemExit):
            cli.process()  # manifiesto ausente


class Integration(unittest.TestCase):
    def test_raw_replays_parse_and_hash(self):
        cfg = load(); man = I.load_manifest(cfg["data_dir"] / "raw" / "manifest.jsonl")
        if not man:
            self.skipTest("sin data/raw")
        self.assertEqual(I.verify(cfg["data_dir"] / "raw", man), [])
        for r in man:
            m = parse_replay(cfg["data_dir"] / "raw" / r["name"], cfg["my_profile_ids"])["meta"]
            self.assertTrue(m["usable"], (r["name"], m["errors"]))
            self.assertEqual(m["mode"], "ranked_1v1"); self.assertEqual(m["map_status"], "ok")


if __name__ == "__main__":
    unittest.main()
