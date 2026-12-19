import ast
import hashlib
import json
import os
import sqlite3
import struct
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest.mock import patch

from fastapi.testclient import TestClient

from api.adapter import adapt, idle_by_age
from api.errors import ApiError
from api.export_openapi import render_openapi
from api.main import create_app
from api.repo import SQLiteRepository
from api.sandbox import run_analysis
from api.schemas import StoredAnalysis, metric
from api.settings import ROOT, Settings
from api.tests.fixtures import DEMO_BLUE, SEEDS, complete_recording, engine_replay, engine_tables, recording
from api.version import signature, versions
from api.views import Age


class AdapterTests(unittest.TestCase):
    def test_rating_requires_a_positive_postgame_value(self):
        for value in (None, 0, -1, 1450):
            with self.subTest(value=value):
                replay = engine_replay("complete")
                player = replay["players"][0]
                if value is None:
                    player.pop("rating_postgame")
                else:
                    player["rating_postgame"] = value
                rating = adapt(replay, "complete", {}).analysis.players[0].rating
                if value == 1450:
                    self.assertEqual(rating.value, 1450)
                    self.assertEqual(rating.evidence, "observed")
                else:
                    self.assertIsNone(rating.value)
                    self.assertEqual(rating.evidence, "unknown")
                    self.assertEqual(rating.note, "El postgame no incluye rating.")

    def test_unreached_age_does_not_prevent_idle_tc_comparison(self):
        analysis = adapt(engine_replay("complete"), "complete", engine_tables()).analysis
        imperial = next(row for row in analysis.idle_tc if row.age == "Imperial Age")
        self.assertIsNone(imperial.idle_s.value)
        self.assertEqual(imperial.idle_s.evidence, "unknown")
        for row in analysis.idle_tc:
            self.assertTrue(row.comparable, row.age)
            self.assertEqual(row.issues, [], row.age)

    def test_idle_tc_projects_one_main_row_per_player_and_age(self):
        replay = engine_replay("complete")
        replay["players"].append(dict(replay["players"][0], number=2))
        tables = engine_tables()
        legacy = tables["idle_tc"]
        base = [dict(row, algorithm_version=4, multi_tc_rule="earliest_finish", n_tcs_identified=1, tc_equivalent=1.0) for row in legacy]
        alternate = [dict(row, multi_tc_rule="per_building", idle_s=14) for row in base]
        tables["idle_tc"] = [*legacy, *base, *alternate, *(dict(row, player=2) for row in base + alternate)]
        analysis = adapt(replay, "complete", tables).analysis
        self.assertEqual(len(analysis.idle_tc), 8)
        self.assertEqual(len({(row.player, row.age) for row in analysis.idle_tc}), 8)
        dark = [row for row in analysis.idle_tc if row.age == "Dark Age"]
        self.assertEqual([row.idle_s.value for row in dark], [2.5, 2.5])
        self.assertTrue(all(row.algorithm_version == 4 and not row.stale for row in analysis.idle_tc))
        self.assertEqual([(row.player, row.idle_s, row.algorithm_version) for row in analysis.technical.idle_sensitivity],
                         [(1, 99, 4), (2, 99, 4)])

    def test_idle_tc_comparability_uses_identified_tcs_by_age(self):
        arrivals: dict[int, dict[Age, int]] = {
            player: {"Feudal Age": 600_000, "Castle Age": 1_200_000} for player in (1, 2)
        }
        rows = [
            dict(player=player, age=age, batch_exponent=1.0, idle_s=0., n_tcs=player,
                 n_tcs_identified=player if age == "Castle Age" else 1,
                 tc_equivalent=1.5 if age == "Castle Age" and player == 2 else 1.0,
                 algorithm_version=4, multi_tc_rule="earliest_finish", multi_target_orders=0, unknown_tc_orders=0)
            for player in (1, 2) for age in ("Dark Age", "Feudal Age", "Castle Age")
        ]

        def project(input_rows):
            return idle_by_age({1, 2}, {"idle_tc": input_rows}, arrivals)

        different = "los participantes tienen distinto número de TC"
        missing = "falta el número de TC de algún participante"
        projected = project(rows)
        self.assertEqual({row.age for row in projected if not row.comparable}, {"Castle Age"})
        self.assertEqual({row.age for row in projected if different in row.issues}, {"Castle Age"})
        castle = next(row for row in projected if row.player == 2 and row.age == "Castle Age")
        self.assertEqual(castle.n_tcs_identified, metric(2, "reconstructed"))
        self.assertEqual(castle.tc_equivalent, metric(1.5, "reconstructed"))
        imperial = projected[-1]
        self.assertEqual(imperial.n_tcs_identified, metric(None))
        self.assertEqual(imperial.tc_equivalent, metric(None))

        del rows[0]["n_tcs_identified"]
        projected = project(rows)
        self.assertEqual(projected[0].n_tcs_identified, metric(None))
        self.assertEqual(projected[0].issues, [missing])

        legacy = [dict(row, algorithm_version=3) for row in rows]
        for row in legacy:
            row.pop("n_tcs_identified", None)
            del row["tc_equivalent"]
        projected = project(legacy)
        self.assertTrue(all(row.stale for row in projected))
        self.assertTrue(all(different in row.issues for row in projected))

        stored = projected[0].model_dump()
        del stored["n_tcs_identified"], stored["tc_equivalent"]
        stored["stale"] = False
        self.assertEqual(type(projected[0]).model_validate(stored), projected[0])

    def test_idle_tc_version_one_is_stale_in_adapter_and_saved_json(self):
        analysis = adapt(engine_replay("complete"), "complete", engine_tables()).analysis
        self.assertTrue(all(row.algorithm_version == 1 and row.stale for row in analysis.idle_tc))
        self.assertEqual(analysis.technical.idle_sensitivity[0].algorithm_version, 1)
        saved = analysis.model_dump()
        for row in saved["idle_tc"]:
            del row["algorithm_version"], row["stale"], row["n_tcs_identified"], row["tc_equivalent"]
        for row in saved["technical"]["idle_sensitivity"]:
            del row["algorithm_version"], row["n_tcs_identified"]
        self.assertEqual(StoredAnalysis.model_validate(saved), analysis)


class ApiTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.data = self.root / "web"

    def client(self, *, runner=run_analysis, **options):
        return TestClient(create_app(Settings(data_dir=self.data, catalog_dir=self.root / "catalog", **options),
                                     runner=runner))

    def upload(self, client, replay=None, filename=SEEDS[2]):
        return client.post("/api/uploads", files={"file": (filename, recording() if replay is None else replay,
                                                          "application/octet-stream")})

    def wait(self, client, job_id):
        start = time.monotonic()
        while time.monotonic() - start < 12:
            response = client.get("/api/jobs/" + job_id)
            self.assertEqual(response.status_code, 200)
            status = response.json()
            if status["status"] in ("done", "failed"):
                return status
            time.sleep(.025)
        self.fail("El trabajo no alcanzó un estado terminal.")

    def empty_temporaries(self):
        self.assertEqual(list((self.data / "uploads").iterdir()), [])
        self.assertEqual(list((self.data / "tmp").iterdir()), [])

    def attempts(self, job_id: str) -> int:
        with closing(sqlite3.connect(self.data / "web.sqlite3")) as conn:
            return conn.execute("SELECT attempts FROM jobs WHERE job_id = ?", (job_id,)).fetchone()[0]

    def stub(self, source: str):
        script = self.root / "stub.py"
        script.write_text(source, encoding="utf8")
        return partial(run_analysis, stub=script)

    def contract_stub(self, case: str):
        return self.stub(
            "import sys\n"
            "from pathlib import Path\n"
            "from unittest.mock import patch\n"
            "from api.analysis_child import analyse\n"
            "from api.tests.fixtures import engine_replay, engine_tables\n"
            f"with patch('rtslab.events.parse.parse_replay', return_value=engine_replay({case!r}, with_events=True)), "
            "patch('rtslab.metrics.metrics.compute', return_value=(engine_tables(), {})):\n"
            "    result = analyse(Path(sys.argv[1]))\n"
            "Path(sys.argv[2]).write_text(result.model_dump_json(), encoding='utf8')\n"
        )

    def test_contract_duplicate_and_private_data(self):
        with self.client(runner=self.contract_stub("complete")) as client:
            upload = self.upload(client)
            self.assertEqual(upload.status_code, 202, upload.text)
            submitted = upload.json()
            self.assertEqual(submitted, {"job_id": submitted["job_id"], "status": "queued",
                                         "match_id": None, "duplicate": False})
            job = self.wait(client, submitted["job_id"])
            self.assertEqual(job["status"], "done", job)
            mid = hashlib.sha256(recording()).hexdigest()[:32]
            self.assertEqual(job["match_id"], mid)
            result = client.get("/api/matches/" + mid)
            self.assertEqual(result.status_code, 200)
            analysis = result.json()
            self.assertEqual(analysis["contract_version"], "10")
            self.assertEqual(analysis["completeness"]["state"], "complete")
            self.assertEqual(analysis["players"][0]["alias"], "Jugador 1")
            self.assertEqual(analysis["players"][0]["name"], DEMO_BLUE)
            self.assertEqual(analysis["players"][0]["rating"], {
                "value": None, "evidence": "unknown", "note": "El postgame no incluye rating.", "unit": None,
            })
            self.assertEqual(analysis["header"]["duration_s"]["evidence"], "observed")
            self.assertEqual(analysis["age_ups"][0]["order_s"]["evidence"], "unknown")
            self.assertEqual(analysis["age_ups"][0]["arrival_s"]["evidence"], "observed")
            self.assertEqual(analysis["age_ups"][0]["effective_start_s"]["evidence"], "reconstructed")
            self.assertEqual(analysis["production"][0]["villager_orders"]["value"], 5)
            self.assertEqual(analysis["production"][0]["house_orders"]["value"], 81)
            self.assertEqual(analysis["production"][0]["by_age"][1]["villager_orders"]["value"], 2)
            self.assertIsNone(analysis["production"][0]["by_age"][2]["house_orders"]["value"])
            self.assertEqual(analysis["idle_tc"][0]["idle_s"]["value"], 2.5)
            self.assertEqual(analysis["idle_tc"][1]["idle_s"]["value"], 0)
            self.assertIsNone(analysis["idle_tc"][2]["idle_s"]["value"])
            self.assertTrue(analysis["idle_tc"][0]["comparable"])
            self.assertEqual(analysis["build_order_totals"], {"1": 81})
            self.assertNotIn("build_order", analysis)
            self.assertEqual(len(client.get(f"/api/matches/{mid}/build-order").json()["rows"]), 81)
            self.check_metrics(analysis)
            duplicate = self.upload(client)
            self.assertEqual(duplicate.status_code, 200)
            self.assertEqual(duplicate.json(), {"job_id": None, "status": "done", "match_id": mid, "duplicate": True})
            self.assertEqual(client.get("/api/matches").status_code, 404)
            self.empty_temporaries()
            db = (self.data / "web.sqlite3").read_bytes()
            for seed in SEEDS:
                self.assertNotIn(seed, result.text)
                self.assertNotIn(seed.encode(), db)
            with closing(sqlite3.connect(self.data / "web.sqlite3")) as connection:
                self.assertEqual(connection.execute("SELECT attempts FROM jobs").fetchall(), [(1,)])
            profile = client.put("/api/profile", json={"profile_id": SEEDS[1]})
            self.assertEqual(profile.json(), {"configured": True, "masked": "…" + SEEDS[1][-3:], "remembered": False})
            recognized = client.get("/api/matches/" + mid)
            self.assertEqual(recognized.json()["identity"], {"state": "profile", "me": 1, "note": None,
                                                             "recorder": None, "recorder_evidence": "observed"})
            self.assertNotIn(SEEDS[1], recognized.text)
            self.assertEqual(client.delete("/api/profile").status_code, 204)

    def test_reupload_creates_current_idle_tc_without_replacing_version_one(self):
        sha = hashlib.sha256(recording()).hexdigest()
        mid = sha[:32]
        versions_now = versions()
        previous = f"{versions_now.result_schema}/{versions_now.parser}/c1/2"
        replay = engine_replay("complete")
        tables = engine_tables()
        legacy = json.dumps(dict(adapt(replay, "complete", tables).analysis.model_dump(), contract_version="2"))
        tables["idle_tc"] = [dict(row, algorithm_version=4, multi_tc_rule="earliest_finish", n_tcs_identified=1, tc_equivalent=1.0)
                             for row in tables["idle_tc"]]
        with self.client(runner=lambda *_: adapt(replay, "complete", tables)) as client:
            repo = SQLiteRepository(self.data / "web.sqlite3")
            with repo.connect() as db:
                db.execute("INSERT INTO matches (match_id, sha, signature, result_json) VALUES (?, ?, ?, ?)",
                           (mid, sha, previous, legacy))
            route = f"/api/matches/{mid}"
            response = client.get(route)
            self.assertEqual(response.status_code, 409)
            self.assertEqual(response.json()["error"]["code"], "outdated_analysis")
            self.assertEqual(client.get(f"{route}/build-order").status_code, 409)
            upload = self.upload(client)
            self.assertEqual(upload.status_code, 202)
            self.assertEqual(self.wait(client, upload.json()["job_id"])["match_id"], mid)
            current = client.get(route)
            self.assertEqual(current.status_code, 200)
            self.assertTrue(all(row["algorithm_version"] == 4 and not row["stale"] for row in current.json()["idle_tc"]))
            self.assertEqual(self.upload(client).json()["duplicate"], True)
            with repo.connect() as db:
                stored = dict(db.execute("SELECT signature, result_json FROM matches WHERE match_id = ?", (mid,)))
            self.assertEqual(set(stored), {previous, signature()})
            self.assertEqual(stored[previous], legacy)

    def check_metrics(self, value):
        if isinstance(value, list):
            for item in value:
                self.check_metrics(item)
        elif isinstance(value, dict):
            if "value" in value:
                self.assertEqual(set(value), {"value", "evidence", "note", "unit"})
                self.assertIn(value["evidence"], ("observed", "reconstructed", "estimated", "unknown"))
                if value["value"] is None:
                    self.assertEqual(value["evidence"], "unknown")
            else:
                for item in value.values():
                    self.check_metrics(item)

    def test_invalid_uploads_and_chunked_limits(self):
        with self.client(start_worker=False, max_upload_bytes=300, max_header_inflated_bytes=1024) as client:
            invalid_cases = [
                (b"", SEEDS[2], 422, "empty_file"),
                (recording(), "test.zip", 415, "bad_extension"),
                (recording()[:9], SEEDS[2], 422, "invalid_header"),
                (struct.pack("<II", 12, 0) + b"\xff" * 4, SEEDS[2], 422, "invalid_header"),
                (recording(b"VER " + b"A" * 16_384), SEEDS[2], 422, "header_too_large"),
                (recording() + b"x" * 300, SEEDS[2], 413, "too_large"),
                (recording(b"BAD " + b"\x00" * 60), SEEDS[2], 422, "invalid_header"),
            ]
            for replay, name, status, code in invalid_cases:
                with self.subTest(code=code):
                    response = self.upload(client, replay, name)
                    self.assertEqual(response.status_code, status, response.text)
                    self.assertEqual(response.json()["error"]["code"], code)
                    self.empty_temporaries()

            def send_chunks(payload: bytes):
                yield b'--test\r\nContent-Disposition: form-data; name="file"; filename="test.aoe2record"\r\n\r\n'
                for i in range(0, len(payload), 13):
                    yield payload[i:i + 13]
                yield b"\r\n--test--\r\n"

            headers = {"Content-Type": "multipart/form-data; boundary=test"}
            rejected = client.post("/api/uploads", headers=headers, content=send_chunks(recording() + b"x" * 300))
            self.assertNotIn("content-length", rejected.request.headers)
            self.assertEqual(rejected.status_code, 413)
            self.assertEqual(rejected.json()["error"]["code"], "too_large")
            underreported = client.post("/api/uploads", headers={**headers, "Content-Length": "1"},
                                        content=send_chunks(recording() + b"x" * 300))
            self.assertEqual(underreported.status_code, 413)
            multi = client.post("/api/uploads", files=[("file", ("a.aoe2record", recording())),
                                                       ("file", ("b.aoe2record", recording()))])
            self.assertEqual(multi.status_code, 400)
            self.empty_temporaries()
            exact = recording(b"VER " + b"a" * 1020)
            exact += b"x" * (300 - len(exact))
            accepted = client.post("/api/uploads", headers=headers, content=send_chunks(exact))
            self.assertEqual(accepted.status_code, 202, accepted.text)

    def test_default_inflated_header_limit(self):
        limit = 64 * 1024 * 1024
        self.assertEqual(Settings(data_dir=self.data).max_header_inflated_bytes, limit)
        with self.client(start_worker=False) as client:
            rejected = self.upload(client, recording(b"VER ".ljust(limit + 1, b"A")))
            self.assertEqual(rejected.status_code, 422, rejected.text)
            self.assertEqual(rejected.json()["error"]["code"], "header_too_large")
            self.empty_temporaries()
            accepted = self.upload(client, recording(b"VER ".ljust(limit, b"A")))
            self.assertEqual(accepted.status_code, 202, accepted.text)

    def test_incomplete_unreadable_and_unvalidated(self):
        for case in ("awaiting_end", "end_unverified", "unreadable", "unvalidated"):
            with self.subTest(case=case), self.client(runner=self.contract_stub(case)) as client:
                upload = self.upload(client, recording(body=case.encode()))
                self.assertEqual(upload.status_code, 202, upload.text)
                job = self.wait(client, upload.json()["job_id"])
                self.empty_temporaries()
                if case == "unreadable":
                    self.assertEqual(job["status"], "failed")
                    self.assertIsNone(job["match_id"])
                    self.assertEqual(job["error"]["code"], "unreadable_recording")
                    self.assertIn("cuerpo", job["error"]["message"])
                    self.assertNotIn(SEEDS[3].encode(), (self.data / "web.sqlite3").read_bytes())
                    continue
                self.assertEqual(job["status"], "done", job)
                analysis = client.get("/api/matches/" + job["match_id"]).json()
                if case == "unvalidated":
                    self.assertEqual(analysis["compatibility"]["catalog"], "unvalidated")
                    self.assertTrue(analysis["compatibility"]["suppressed"])
                    for item in (analysis["players"][0]["civ"], analysis["header"]["map"],
                                 analysis["header"]["game_build"]):
                        self.assertEqual((item["value"], item["evidence"]), (None, "unknown"))
                else:
                    self.assertEqual(analysis["completeness"]["state"], case)
                    self.assertEqual(analysis["header"]["duration_s"]["evidence"], "reconstructed")
                self.assertFalse(analysis["production"])
                self.assertFalse(analysis["idle_tc"])
                self.assertFalse(analysis["build_order_totals"])
                self.assertTrue(analysis["warnings"])

    def test_recover_and_sweep(self):
        self.data.mkdir()
        uploads, tmp = self.data / "uploads", self.data / "tmp"
        uploads.mkdir()
        tmp.mkdir()
        (tmp / "orphan").mkdir()
        (tmp / "orphan" / "old.json").write_bytes(b"old")
        (uploads / "orphan").write_bytes(b"old")
        repo = SQLiteRepository(self.data / "web.sqlite3")
        queued, missing = "1" * 32, "2" * 32
        for job_id in (queued, missing):
            repo.create_job(job_id, job_id * 2, signature())
            self.assertIsNotNone(repo.claim_next())
        (uploads / queued).write_bytes(recording())
        with self.client(runner=self.contract_stub("complete")) as client:
            self.assertEqual(self.wait(client, queued)["status"], "done")
            failed = self.wait(client, missing)
            self.assertEqual(failed["error"]["code"], "analysis_failed")
            self.assertIn("interrumpió", failed["error"]["message"])
            self.empty_temporaries()

    def test_concurrent_duplicates_share_queued_work(self):
        started, release = Event(), Event()
        calls = []

        def runner(source, _folder, _settings):
            calls.append(source)
            started.set()
            if not release.wait(6):
                raise RuntimeError
            return adapt(engine_replay("complete"), "complete", engine_tables())

        with self.client(runner=runner) as client:
            try:
                first = self.upload(client).json()
                self.assertTrue(started.wait(3))
                with ThreadPoolExecutor(max_workers=4) as pool:
                    simultaneous = list(pool.map(lambda _: self.upload(client), range(4)))
                for response in simultaneous:
                    self.assertEqual(response.status_code, 202)
                    self.assertEqual(response.json()["job_id"], first["job_id"])
            finally:
                release.set()
            self.assertEqual(self.wait(client, first["job_id"])["status"], "done")
            self.assertEqual(len(calls), 1)
            self.empty_temporaries()

    def test_retry_unexpected_failure_only_twice(self):
        calls = []

        def runner(source, _folder, _settings):
            calls.append(source)
            raise RuntimeError(SEEDS[3])

        with self.client(runner=runner) as client:
            first = self.upload(client)
            job = self.wait(client, first.json()["job_id"])
            self.assertEqual(job["status"], "failed")
            self.assertEqual(job["error"]["code"], "analysis_failed")
            self.assertNotIn(SEEDS[3], str(job))
            self.assertEqual(len(calls), 2)
            self.empty_temporaries()

    def test_timeout_and_memory_with_real_process(self):
        pid_file = self.root / "pid"
        for code, action, options in (
            ("analysis_timeout", "time.sleep(60)", {"analysis_timeout_s": 2}),
            ("analysis_memory", "blocks = []\nwhile True:\n    blocks.append(bytearray(4 * 1024 * 1024))",
             {"analysis_memory_mb": 48, "analysis_timeout_s": 6}),
        ):
            with self.subTest(code=code):
                pid_file.unlink(missing_ok=True)
                runner = self.stub(
                    "import os, time\nfrom pathlib import Path\n"
                    f"Path({str(pid_file)!r}).write_text(str(os.getpid()), encoding='ascii')\n"
                    + action + "\n"
                )
                with self.client(runner=runner, **options) as client:
                    submitted = self.upload(client, recording(body=code.encode()))
                    if code == "analysis_timeout":
                        self.wait_for_pid(pid_file)
                        self.assertEqual(client.get("/api/health").json(), {"status": "ok"})
                        self.assertEqual(client.get("/api/jobs/" + submitted.json()["job_id"]).json()["status"],
                                         "running")
                    job = self.wait(client, submitted.json()["job_id"])
                    self.assertEqual(job["status"], "failed", job)
                    self.assertEqual(job["error"]["code"], code, job)
                    self.assertEqual(client.get("/api/health").json(), {"status": "ok"})
                    self.empty_temporaries()
                self.assertTrue(pid_file.is_file())
                self.assert_process_exited(int(pid_file.read_text(encoding="ascii")))

    def test_short_timeout_with_real_analysis_does_not_retry(self):
        replay = complete_recording()
        with self.client(analysis_timeout_s=0.05) as client:
            for iteration in range(5):
                with self.subTest(iteration=iteration):
                    upload = self.upload(client, replay)
                    self.assertEqual(upload.status_code, 202, upload.text)
                    job_id = upload.json()["job_id"]
                    job = self.wait(client, job_id)
                    self.assertEqual(job["status"], "failed", job)
                    self.assertEqual(job["error"]["code"], "analysis_timeout", job)
                    self.assertEqual(self.attempts(job_id), 1)
        with self.client(start_worker=False):
            self.empty_temporaries()

    def test_temporary_cleanup_failure_preserves_analysis_error(self):
        original = ApiError("unreadable_recording", "El cuerpo sintético no se pudo leer.")

        def runner(_source, folder, _settings):
            (folder / "analysis.json").write_bytes(b"partial")
            raise original

        with self.client(runner=runner) as client, patch("api.worker.shutil.rmtree", side_effect=PermissionError) as remove:
            upload = self.upload(client)
            self.assertEqual(upload.status_code, 202, upload.text)
            job_id = upload.json()["job_id"]
            job = self.wait(client, job_id)
            self.assertEqual(job["status"], "failed", job)
            self.assertEqual(job["error"], original.detail.model_dump())
            self.assertEqual(self.attempts(job_id), 1)
            self.assertEqual(remove.call_count, 2)
            self.assertEqual(len(list((self.data / "tmp").iterdir())), 1)
        with self.client(start_worker=False):
            self.empty_temporaries()

    def wait_for_pid(self, path: Path) -> int:
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            if path.is_file():
                value = path.read_text(encoding="ascii")
                if value:
                    return int(value)
            time.sleep(.025)
        self.fail("El subproceso no escribió su identificador.")

    @unittest.skipUnless(os.name == "nt", "En Windows se comprueba también la terminación de un proceso nieto")
    def test_timeout_terminates_windows_job_tree(self):
        pid_file = self.root / "grandchild_pid"
        runner = self.stub(
            "import subprocess, sys, time\nfrom pathlib import Path\n"
            "p = subprocess.Popen([sys.executable, '-X', 'utf8', '-c', 'import time; time.sleep(60)'])\n"
            f"Path({str(pid_file)!r}).write_text(str(p.pid), encoding='ascii')\n"
            "time.sleep(60)\n"
        )
        with self.client(runner=runner, analysis_timeout_s=2) as client:
            job_id = self.upload(client).json()["job_id"]
            pid = self.wait_for_pid(pid_file)
            self.assertEqual(self.wait(client, job_id)["error"]["code"], "analysis_timeout")
            self.assert_process_exited(pid)
            self.empty_temporaries()

    def assert_process_exited(self, pid: int):
        if os.name != "nt":
            with self.assertRaises(ProcessLookupError):
                os.kill(pid, 0)
            return
        from ctypes import byref, wintypes

        from api.windows_job import kernel32

        kernel = kernel32()
        kernel.GetExitCodeProcess.argtypes = [wintypes.HANDLE, wintypes.LPDWORD]
        kernel.GetExitCodeProcess.restype = wintypes.BOOL
        handle = kernel.OpenProcess(0x1000, False, pid)
        if handle:
            try:
                exit_code = wintypes.DWORD()
                self.assertTrue(kernel.GetExitCodeProcess(handle, byref(exit_code)))
                self.assertNotEqual(exit_code.value, 259)
            finally:
                kernel.CloseHandle(handle)

    def test_invalid_or_oversized_child_output_is_not_persisted(self):
        for source in (
            "import sys\nfrom pathlib import Path\nPath(sys.argv[2]).write_bytes(b'x' * (5 * 1024 * 1024 + 1))\n",
            f"import sys\nfrom pathlib import Path\nPath(sys.argv[2]).write_text({SEEDS[0]!r}, encoding='utf8')\n",
        ):
            with self.subTest(source=source), self.client(runner=self.stub(source)) as client:
                result = self.upload(client)
                job = self.wait(client, result.json()["job_id"])
                self.assertEqual(job["status"], "failed")
                self.assertEqual(job["error"]["code"], "analysis_failed")
                self.assertNotIn(SEEDS[0].encode(), (self.data / "web.sqlite3").read_bytes())
                self.empty_temporaries()

    def test_real_parser_rejects_synthetic_body(self):
        with self.client() as client:
            upload = self.upload(client)
            job = self.wait(client, upload.json()["job_id"])
            self.assertEqual(job["error"]["code"], "unreadable_recording", job)
            self.empty_temporaries()

    def test_real_parser_completes_a_synthetic_recording(self):
        with self.client() as client:
            upload = self.upload(client, complete_recording())
            job = self.wait(client, upload.json()["job_id"])
            self.assertEqual(job["status"], "done", job)
            result = client.get("/api/matches/" + job["match_id"])
            self.assertEqual(result.json()["completeness"]["state"], "complete")
            self.assertEqual(result.json()["header"]["duration_s"]["value"], 60)
            self.assertEqual(result.json()["players"][0]["alias"], "Jugador 1")
            self.assertEqual(result.json()["players"][0]["name"], DEMO_BLUE)
            self.assertNotIn(SEEDS[0], result.text)
            self.empty_temporaries()

    def test_routes_version_and_cors(self):
        with self.client(start_worker=False) as client:
            self.assertEqual(client.get("/api/version").json(), versions().model_dump())
            self.assertEqual(client.get("/api/jobs/id").json()["error"]["code"], "bad_request")
            self.assertEqual(client.get("/api/matches/" + "0" * 32).status_code, 404)
            for origin, allowed in (("http://localhost:3000", True), ("http://example.invalid", False)):
                response = client.get("/api/health", headers={"Origin": origin})
                self.assertEqual("access-control-allow-origin" in response.headers, allowed)
            foreign = client.post("/api/uploads", headers={"Origin": "http://example.invalid"},
                                  files={"file": ("test.aoe2record", recording())})
            self.assertEqual(foreign.json()["error"]["code"], "bad_request")
            self.empty_temporaries()

    def test_versioned_deduplication(self):
        with self.client(runner=self.contract_stub("complete")) as client:
            first = self.wait(client, self.upload(client).json()["job_id"])
        with patch("api.main.signature", return_value="changed"), self.client(
                runner=self.contract_stub("complete")) as client:
            upload = self.upload(client)
            self.assertEqual(upload.status_code, 202)
            second = self.wait(client, upload.json()["job_id"])
            self.assertEqual(first["match_id"], second["match_id"])
            self.assertEqual(self.upload(client).status_code, 200)
            self.empty_temporaries()

    def test_openapi_and_import_boundary(self):
        expected = (ROOT / "api" / "openapi.json").read_text(encoding="utf8").encode("utf8")
        self.assertEqual(render_openapi(), expected)
        self.assertEqual(render_openapi(), expected)
        for path in (ROOT / "src" / "rtslab").rglob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf8"))):
                if isinstance(node, ast.Import):
                    self.assertTrue(all(alias.name.split(".")[0] != "api" for alias in node.names), path.name)
                if isinstance(node, ast.ImportFrom) and node.level == 0:
                    self.assertNotEqual((node.module or "").split(".")[0], "api", path.name)

    def test_evidence_normalization(self):
        cases = {"observed (comando)": "observed", "reconstructed: reloj": "reconstructed",
                 "estimated (cola)": "estimated", "unknown: detalle": "unknown", "otra evidencia": "unknown"}
        for text, evidence in cases.items():
            self.assertEqual(metric(3, text).evidence, evidence)
        self.assertEqual(metric(3, "otra evidencia").note, "otra evidencia")
        self.assertEqual(metric(None, "estimated").evidence, "unknown")
