"""Regresiones de recepción y aislamiento con datos exclusivamente sintéticos."""
import asyncio
import os
import sys
import traceback
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest.mock import AsyncMock, Mock, patch

from fastapi.testclient import TestClient
from starlette.concurrency import run_in_threadpool

from api import analysis_child
from api.errors import ApiError
from api.main import create_app
from api.sandbox import EngineFailure, run_analysis, run_engine
from api.settings import ROOT, Settings
from api.tests.fixtures import SEEDS, recording
from api.validation import MULTIPART_OVERHEAD, validate_header
from api.version import signature

TYPE = "multipart/form-data; boundary=test"
BODY = (b'--test\r\nContent-Disposition: form-data; name="file"; filename="../../'
        + SEEDS[2].encode() + b'"\r\n\r\n' + recording() + b"\r\n--test--\r\n")


class SecurityTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.settings = Settings(data_dir=self.root / "web", catalog_dir=self.root / "catalog",
                                 start_worker=False, engines=False)
        self.app = create_app(self.settings)

    def test_launcher_disables_access_log(self):
        command, = (line for line in (ROOT / "run_web.bat").read_text(encoding="utf8").splitlines()
                    if "-m uvicorn" in line)
        self.assertIn("--no-access-log", command.split())

    def test_overhead_independent_of_file_size(self):
        with TestClient(self.app) as client:
            response = client.post("/api/uploads", headers={"content-type": TYPE},
                                   content=iter([BODY, b"x" * MULTIPART_OVERHEAD]))
            self.assertEqual(response.status_code, 413)
            self.assertFalse(any(self.settings.uploads.iterdir()))

    def test_truncated_multipart_and_length_mismatch(self):
        with TestClient(self.app) as client:
            for data, length in ((BODY[:-7], len(BODY)-7), (BODY, len(BODY)+1), (BODY, 1)):
                with self.subTest(length=length):
                    response = client.post("/api/uploads", content=data, headers={
                        "content-type": TYPE, "content-length": str(length)})
                    self.assertEqual(response.status_code, 400)
                    self.assertNotIn(SEEDS[2], response.text)
                    self.assertFalse(any(self.settings.uploads.iterdir()))

    def test_invalid_boundary_is_not_logged(self):
        with TestClient(self.app) as client, self.assertNoLogs(level="WARNING"):
            response = client.post("/api/uploads", headers={"content-type": TYPE}, content=b"--Xest\r\n")
            self.assertEqual(response.status_code, 400)

    def test_locked_file_aborts_startup_without_path(self):
        self.settings.uploads.mkdir(parents=True)
        locked = self.settings.uploads / "synthetic-locked"
        locked.touch()
        with patch.object(Path, "unlink", side_effect=PermissionError(str(locked))):
            try:
                with TestClient(self.app):
                    self.fail("El arranque debía fallar")
            except RuntimeError as exc:
                self.assertEqual(str(exc), "No se pudo limpiar el almacenamiento temporal.")
                self.assertNotIn(str(locked), traceback.format_exc())

    def test_failure_does_not_propagate_to_server(self):
        with TestClient(self.app) as client:
            for error in (OSError, RuntimeError):
                with self.subTest(error=error), patch("api.main.validate_header", side_effect=error(SEEDS[3])):
                    with self.assertLogs(level="WARNING") as logs:
                        response = client.post("/api/uploads", headers={"content-type": TYPE}, content=BODY)
                    self.assertEqual(logs.output, ["ERROR:api.main:Falló la preparación de una subida."])
                    self.assertIsNone(logs.records[0].exc_info)
                    self.assertEqual(response.status_code, 500)
                    self.assertEqual(response.json()["error"]["code"], "analysis_failed")
                    self.assertNotIn(SEEDS[3], response.text)
                    self.assertFalse(any(self.settings.uploads.iterdir()))

    def test_shutdown_finishes_active_and_recovers_only_queued(self):
        started, release = Event(), Event()

        def runner(source, folder, settings):
            (folder / "partial").write_bytes(b"x")
            started.set()
            release.wait(4)
            raise ApiError("analysis_timeout")

        app = create_app(replace(self.settings, start_worker=True), runner=runner)
        with TestClient(app) as client:
            try:
                first = client.post("/api/uploads", headers={"content-type": TYPE}, content=BODY).json()
                self.assertTrue(started.wait(3))
                second = client.post("/api/uploads", files={"file": (SEEDS[2], recording(body=b"other"))}).json()
                app.state.worker.stopped.set()
            finally:
                release.set()
        self.assertFalse(any(self.settings.tmp.iterdir()))
        self.assertEqual([p.name for p in self.settings.uploads.iterdir()], [second["job_id"]])
        with TestClient(self.app) as client:
            for result, state in ((first, "failed"), (second, "queued")):
                self.assertEqual(client.get("/api/jobs/" + result["job_id"]).json()["status"], state)

    def test_transient_lock_does_not_replace_rejection(self):
        unlink = Path.unlink
        locked = True

        def once(path, **kwargs):
            nonlocal locked
            if locked and path.parent == self.settings.uploads:
                locked = False
                raise PermissionError(SEEDS[3])
            unlink(path, **kwargs)

        with TestClient(self.app) as client, patch.object(Path, "unlink", once):
            response = client.post("/api/uploads", files={"file": ("bad.bin", b"x")})
            self.assertEqual(response.status_code, 415)
            self.assertFalse(any(self.settings.uploads.iterdir()))

    async def request(self, receive, send):
        scope = dict(type="http", method="POST", path="/api/uploads", query_string=b"",
                     headers=[(b"content-type", TYPE.encode())])
        await self.app(scope, receive, send)

    def test_disconnect(self):
        async def check():
            async with self.app.router.lifespan_context(self.app):
                receive = AsyncMock(side_effect=[dict(type="http.request", body=BODY[:-8], more_body=True),
                                                 dict(type="http.disconnect")])
                send = AsyncMock()
                await self.request(receive, send)
                self.assertEqual(send.await_args_list[0].args[0]["status"], 400)
                self.assertFalse(any(self.settings.uploads.iterdir()))
        asyncio.run(check())

    def test_cancel_during_upload_handoff(self):
        async def check(stage):
            async with self.app.router.lifespan_context(self.app):
                previous = {p.name for p in self.settings.uploads.iterdir()}
                repo = self.app.state.repo
                create = repo.create_job
                paused, release, done = Event(), Event(), Event()

                def pause():
                    paused.set()
                    if not release.wait(5):
                        raise TimeoutError

                async def tracked_pool(validate_and_queue):
                    def run():
                        try:
                            if stage == "before_start":
                                pause()
                            return validate_and_queue()
                        finally:
                            done.set()
                    return await run_in_threadpool(run)

                def reading(source, *_):
                    with source.open("rb"):
                        pause()

                def before_create():
                    # signature() se evalúa tras el último control de cancelación.
                    pause()
                    return signature()

                def after_create(*args, **kwargs):
                    result = create(*args, **kwargs)
                    pause()
                    return result

                with (patch("api.main.run_in_threadpool", tracked_pool),
                      patch("api.main.validate_header", reading if stage == "reading" else validate_header),
                      patch("api.main.signature", before_create if stage == "before_create" else signature),
                      patch.object(repo, "create_job", after_create if stage == "after_create" else create)):
                    body = BODY.replace(recording(), recording(body=stage.encode()))
                    receive = AsyncMock(return_value=dict(type="http.request", body=body))
                    task = asyncio.create_task(self.request(receive, AsyncMock()))
                    try:
                        self.assertTrue(await asyncio.to_thread(paused.wait, 3))
                        source, = (p for p in self.settings.uploads.iterdir() if p.name not in previous)
                        self.assertRegex(source.name, "^[a-f0-9]{32}$")
                        task.cancel()
                        with self.assertRaises(asyncio.CancelledError):
                            await task
                        self.assertEqual(source.exists(), stage != "before_start")
                        self.assertEqual(repo.get_job(source.name) is not None, stage == "after_create")
                    finally:
                        release.set()
                    self.assertTrue(await asyncio.to_thread(done.wait, 3))
                    retained = stage in ("before_create", "after_create")
                    self.assertEqual(source.exists(), retained)
                    self.assertEqual(repo.get_job(source.name) is not None, retained)

        for stage in ("before_start", "reading", "before_create", "after_create"):
            with self.subTest(stage=stage):
                asyncio.run(check(stage))

    def test_cpu_signal_is_terminal_for_analysis_and_engines(self):
        with TestClient(self.app) as client:
            job_id = client.post("/api/uploads", headers={"content-type": TYPE}, content=BODY).json()["job_id"]
            repo = self.app.state.repo
            work = repo.claim_next()
            self.assertEqual(work.attempts, 1)
            with (patch("api.sandbox.CPU_LIMIT_SIGNAL", 24),
                  patch("api.sandbox.WindowsJob") as job, patch("api.sandbox.stop_tree"),
                  patch("api.sandbox.subprocess.Popen") as popen, patch.object(repo, "retry_job") as retry):
                job.return_value.memory_exceeded.return_value = False
                popen.return_value.__enter__.return_value.poll.return_value = -24
                with self.subTest(stage="analysis"):
                    self.app.state.worker.process(work)
                    retry.assert_not_called()
                    result = repo.get_job(job_id)
                    self.assertEqual(result.status, "failed")
                    self.assertEqual(result.error.code, "analysis_timeout")
                    self.assertFalse((self.settings.uploads / job_id).exists())
                with self.subTest(stage="engine"), self.assertRaises(EngineFailure) as failure:
                    run_engine("spatial", self.root / "unused", self.root, self.settings)
                self.assertEqual(failure.exception.reason, "engine_timeout")

    def test_posix_limits_and_parent_guard(self):
        resource = Mock()
        resource.getrlimit.return_value = (-1, -1)
        resource.RLIM_INFINITY = -1
        libc = Mock()
        libc.prctl.return_value = 0
        with (patch.dict(sys.modules, resource=resource), patch.object(os, "name", "posix"),
              patch.object(sys, "platform", "linux"), patch("sys.addaudithook"),
              patch("ctypes.CDLL", return_value=libc), patch("signal.SIGKILL", 9, create=True),
              patch.object(os, "getppid", return_value=42)):
            analysis_child.restrict_child(1024, 512, 3, 42)
            for key, value in ((resource.RLIMIT_CORE, 0),
                               (resource.RLIMIT_AS, 1024), (resource.RLIMIT_FSIZE, 512)):
                resource.setrlimit.assert_any_call(key, (value, value))
            with self.subTest(limit="cpu"):
                resource.setrlimit.assert_any_call(resource.RLIMIT_CPU, (5, 6))
            libc.prctl.assert_any_call(1, 9, 0, 0, 0)
            with self.subTest(limit="dumpable"):
                libc.prctl.assert_any_call(4, 0, 0, 0, 0)
            resource.getrlimit.return_value = (1, 2)
            with self.assertRaises(RuntimeError):
                analysis_child.restrict_child(1024, 512, 3, 41)
            with self.subTest(limit="inherited"):
                resource.setrlimit.assert_any_call(resource.RLIMIT_CPU, (1, 2))
            for option in (1, 4):
                libc.prctl.side_effect = lambda op, *_: -1 if op == option else 0
                with self.subTest(option=option), self.assertRaises(RuntimeError):
                    analysis_child.restrict_child(1024, 512, 3, 42)

    @unittest.skipUnless(sys.platform == "linux", "Requiere límites reales de Linux")
    def test_real_linux_limits(self):
        stub = self.root / "limits.py"
        stub.write_text(
            "import ctypes, resource, signal, sys\n"
            "from pathlib import Path\n"
            "from api.tests.fixtures import engine_replay, engine_tables\n"
            "from api.adapter import adapt\n"
            "assert resource.getrlimit(resource.RLIMIT_CORE) == (0, 0)\n"
            "soft, hard = resource.getrlimit(resource.RLIMIT_CPU)\n"
            "assert 0 < soft <= 59 and soft <= hard <= 60\n"
            "assert ctypes.CDLL(None).prctl(3, 0, 0, 0, 0) == 0\n"
            "sig = ctypes.c_int()\n"
            "assert ctypes.CDLL(None).prctl(2, ctypes.byref(sig), 0, 0, 0) == 0\n"
            "assert sig.value == signal.SIGKILL\n"
            "result = adapt(engine_replay('complete'), 'complete', engine_tables())\n"
            "Path(sys.argv[2]).write_text(result.model_dump_json(), encoding='utf8')\n", encoding="utf8")
        settings = replace(self.settings, analysis_timeout_s=57)
        run_analysis(self.root / "unused", self.root, settings, stub=stub)
