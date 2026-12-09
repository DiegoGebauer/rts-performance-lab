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


class CompletionProtection(Base):
    def parsed(self, state: str) -> dict:
        meta = dict(header_ok=True, parse_complete=True, usable=True, end_confirmed=state == "complete",
                    postgame_status={"complete": "ok", "awaiting_end": "absent", "end_unverified": "unreadable", "unreadable": "absent"}[state],
                    postgame_error="bad postgame" if state == "end_unverified" else None,
                    duration_ms=1000, errors=(["body: retained"] if state == "awaiting_end" else
                                             ["postgame: bad postgame"] if state == "end_unverified" else []))
        if state == "unreadable":
            meta.update(header_ok=False, parse_complete=False, usable=False, errors=["header: bad"])
        if state == "end_unverified":
            meta.update(end_confirmed=False)
        return {"meta": meta, "players": [{"number": 1, "civ": "Celts"}], "events": []}

    def run_case(self, state: str, *, force: bool = False) -> tuple[Path, str, dict, mock.Mock]:
        f = self.src / "synthetic.aoe2record"; f.write_bytes(b"source bytes")
        parsed = self.parsed(state)
        compute = mock.Mock(return_value=({"age_ups": [], "idle_tc": [], "build_order": [], "production_orders": [], "research_orders": []}, None))
        with mock.patch.object(service, "parse_replay", return_value=parsed), mock.patch.object(service, "compute", compute):
            status, res = service.analyze(f, self.data, force=force)
        return f, status, res, compute

    def test_complete_and_non_complete_classification_copy_and_compute(self):
        f, status, res, compute = self.run_case("complete")
        self.assertEqual(status, "nuevo"); self.assertEqual(res["status"], "ok")
        self.assertEqual(res["completeness"]["state"], "complete"); self.assertEqual(res["result_schema"], 4)
        compute.assert_called_once(); self.assertTrue(res["tables"] is not None)
        copied = self.data / "raw" / f.name
        self.assertEqual(service.I.sha256(copied), res["sha256"])
        self.assertEqual(service.I.load_manifest(self.data / "raw" / "manifest.jsonl")[0]["sha256"], res["sha256"])

    def test_awaiting_end_is_saved_without_metrics_or_copy(self):
        _, _, res, compute = self.run_case("awaiting_end")
        self.assertEqual(res["status"], "incompleta"); self.assertEqual(res["tables"], {})
        compute.assert_not_called(); self.assertFalse((self.data / "raw").exists())
        saved = S.load(self.data, res["match_id"])
        self.assertIsNotNone(saved)
        if saved is not None:
            self.assertEqual(saved["meta"]["errors"], ["body: retained"])
            self.assertTrue(saved["completeness"]["reasons"])
        self.assertEqual(S.history(self.data)[0]["status"], "incompleta")

    def test_unverified_postgame_keeps_error_and_copies_source(self):
        f, _, res, compute = self.run_case("end_unverified")
        self.assertEqual(res["status"], "final_no_verificado"); self.assertEqual(res["meta"]["postgame_error"], "bad postgame")
        self.assertTrue(any(error.startswith("postgame:") for error in res["meta"]["errors"]))
        compute.assert_not_called()
        copied = self.data / "raw" / f.name
        self.assertEqual(service.I.sha256(copied), service.I.sha256(f))

    def test_unverified_duration_mismatch_has_distinct_reason(self):
        _, _, res, _ = self.run_case("end_unverified")
        postgame_reason = res["completeness"]["reasons"]
        self.assertIn("no se pudo leer", postgame_reason[0].lower())
        f = self.src / "duration-mismatch.aoe2record"; f.write_bytes(b"other source")
        meta = self.parsed("end_unverified")["meta"]
        meta.update(postgame_status="ok", postgame_error=None, end_confirmed=False)
        with mock.patch.object(service, "parse_replay", return_value={"meta": meta, "players": [], "events": []}), \
             mock.patch.object(service, "compute") as compute:
            _, mismatch_result = service.analyze(f, self.data)
            mismatch: dict = mismatch_result
        self.assertEqual(mismatch["status"], "final_no_verificado")
        self.assertIn("no confirma la duración", mismatch["completeness"]["reasons"][0])
        self.assertNotEqual(postgame_reason, mismatch["completeness"]["reasons"])
        compute.assert_not_called()

    def test_unreadable_classification_and_dedupe_force(self):
        _, _, res, compute = self.run_case("unreadable")
        self.assertEqual(res["status"], "no_usable"); self.assertEqual(res["completeness"]["state"], "unreadable")
        compute.assert_not_called()
        f = self.src / "synthetic.aoe2record"
        parsed = self.parsed("complete")
        tabs = {key: [] for key in ("age_ups", "idle_tc", "build_order", "production_orders", "research_orders")}
        with mock.patch.object(service, "parse_replay", return_value=parsed), mock.patch.object(service, "compute", return_value=(tabs, None)) as compute:
            state, duplicate = service.analyze(f, self.data)
            self.assertEqual(state, "duplicado"); self.assertEqual(duplicate["status"], "no_usable")
            _, forced = service.analyze(f, self.data, force=True)
        self.assertEqual(forced["status"], "ok"); compute.assert_called_once()


if __name__ == "__main__":
    unittest.main()
