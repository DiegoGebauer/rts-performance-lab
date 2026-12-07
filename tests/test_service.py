"""Pruebas de la capa de servicio/persistencia (Alpha 0.1). Las que usan partidas reales se omiten si data/raw no existe."""
import csv, shutil, tempfile, time, unittest
from pathlib import Path
from unittest import mock
from rtslab import service
from rtslab.config import ROOT
from rtslab.events.parse import parse_replay
from rtslab.metrics.metrics import compute
from rtslab.storage import results as S
from rtslab.validation.manual import compare

RAW = ROOT / "data" / "raw"
# Partida real privada (no se versiona): cualquier .aoe2record de data/raw; sin ellas, estas pruebas se omiten.
_raw = sorted(RAW.glob("*.aoe2record")) if RAW.exists() else []
CELTS_PERSIANS = _raw[0].name if _raw else ""  # nombre histórico; ya no depende de una partida concreta
have = bool(_raw) and (ROOT / "data/processed/idle_tc.csv").exists()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, self.tmp, True)
        self.data = self.tmp / "data"; self.src = self.tmp / "src"; self.src.mkdir()


@unittest.skipUnless(have, "sin partidas reales")
class Real(Base):
    def test_matches_engine_and_dedup(self):
        f = self.src / CELTS_PERSIANS; shutil.copyfile(RAW / CELTS_PERSIANS, f)
        st, res = service.analyze(f, self.data)
        self.assertEqual((st, res["status"]), ("nuevo", "ok"))
        direct = compute(parse_replay(RAW / CELTS_PERSIANS))[0]  # motor sin pasar por la app
        self.assertEqual(res["tables"]["idle_tc"], direct["idle_tc"])
        self.assertEqual(res["tables"]["age_ups"], direct["age_ups"])
        # y coincide con el CSV que ya generó la CLI
        csvrows = [r for r in csv.DictReader(open(ROOT / "data/processed/idle_tc.csv", encoding="utf8")) if r["match_id"] == res["match_id"]]
        self.assertEqual(sorted(round(float(r["idle_s"]), 1) for r in csvrows), sorted(r["idle_s"] for r in res["tables"]["idle_tc"]))
        # duplicado: mismo contenido con otro nombre -> no se vuelve a analizar
        g = self.src / "otro nombre.aoe2record"; shutil.copyfile(f, g)
        st2, res2 = service.analyze(g, self.data)
        self.assertEqual((st2, res2["file"]), ("duplicado", CELTS_PERSIANS))
        self.assertEqual(len(S.history(self.data)), 1)
        self.assertEqual(len(list((self.data / "raw").glob("*.aoe2record"))), 1)  # copia en raw, sin duplicar

    def test_truncated_is_not_usable_and_has_no_metrics(self):
        f = self.src / "trunc.aoe2record"; f.write_bytes((RAW / CELTS_PERSIANS).read_bytes()[:900_000])
        st, res = service.analyze(f, self.data)
        self.assertEqual(res["status"], "no_usable"); self.assertEqual(res["tables"], {})
        self.assertFalse((self.data / "raw").exists())  # lo ilegible no se copia a raw
        self.assertEqual(S.history(self.data)[0]["status"], "no_usable")

    def test_compare_with_manual_observations(self):
        f = self.src / CELTS_PERSIANS; shutil.copyfile(RAW / CELTS_PERSIANS, f)
        _, res = service.analyze(f, self.data, my_profile_ids=())
        res["meta"]["me"] = 1  # sin config local, se fuerza solo para ejercitar la comparación
        mm = f"{res['meta']['duration_ms'] // 60000}:{res['meta']['duration_ms'] // 1000 % 60:02d}"
        obs = dict(duration=mm, idle_by_age={"Dark Age": 16}, idle_total=419)
        rows = {r[0]: r for r in compare(res, obs)}
        self.assertIn("Idle TC total (s)", rows); self.assertEqual(rows["Duración"][2], mm)


class Synthetic(Base):
    def test_garbage_file(self):
        f = self.src / "basura.aoe2record"; f.write_bytes(b"no es un replay" * 100)
        st, res = service.analyze(f, self.data)
        self.assertEqual(res["status"], "no_usable"); self.assertTrue(res["meta"]["errors"])

    def test_latest_ignores_files_still_being_written(self):
        old = self.src / "MP Replay a.aoe2record"; new = self.src / "MP Replay b.aoe2record"
        old.write_bytes(b"x"); new.write_bytes(b"y")
        t = time.time(); import os; os.utime(old, (t - 600, t - 600))
        self.assertEqual(service.latest_replay(self.src), old)  # b es reciente: aún puede escribirse
        self.assertIsNone(service.latest_replay(self.tmp / "no_existe"))

    def test_corrupt_config_gives_clear_error(self):
        from rtslab import config
        bad = self.tmp / "config.local.toml"; bad.write_text("replay_dir = " + chr(10) + "[[[", encoding="utf8")
        with mock.patch.object(config, "ROOT", self.tmp), self.assertRaisesRegex(ValueError, "TOML válido"):
            config.load()

    def test_missing_not_zero(self):
        res = dict(meta=dict(me=1, duration_ms=60000, map_name=None), players=[dict(number=1, civ="Celts")], tables={})
        rows = compare(res, dict(arrival={"Feudal Age": "9:31"}, idle_by_age={"Dark Age": 5}))
        self.assertEqual([r[2] for r in rows], [None, None])  # sin datos -> None, nunca 0


if __name__ == "__main__":
    unittest.main()
