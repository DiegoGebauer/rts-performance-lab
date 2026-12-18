"""Admisión y transferencia de subidas sintéticas, sin servidor de red."""
import asyncio
import json
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier, Event, Lock
from unittest.mock import AsyncMock, patch

import h11
from fastapi.testclient import TestClient
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request

from api.adapter import adapt
from api.capacity import Capacity
from api.errors import ApiError, MESSAGES
from api.main import create_app
from api.repo import SQLiteRepository
from api.settings import Settings
from api.tests.fixtures import engine_replay, engine_tables, recording
from api.validation import receive_upload
from api.version import signature

URL = "/api/uploads"
TYPE = "multipart/form-data; boundary=test"
BODY = (b'--test\r\nContent-Disposition: form-data; name="file"; filename="test.aoe2record"\r\n\r\n'
        + recording() + b"\r\n--test--\r\n")


def post(client: TestClient, data: bytes = BODY):
    return client.post(URL, headers={"content-type": TYPE}, content=data)


def runner(*_):
    return adapt(engine_replay("complete"), "complete", engine_tables())


class CapacityTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.settings = Settings(data_dir=root / "web", catalog_dir=root / "catalog",
                                 start_worker=False, engines=False)

    def test_settings(self):
        config = self.settings
        self.assertEqual((config.max_concurrent_uploads, config.max_pending_jobs,
                          config.max_pending_bytes), (4, 64, 2 * 1024**3))
        self.assertEqual(config.upload_timeout_s, 120)
        for value in (0, -1, float("nan"), float("inf")):
            with self.subTest(timeout=value), self.assertRaises(ValueError):
                replace(config, upload_timeout_s=value)
        for name in ("max_concurrent_uploads", "max_pending_jobs", "max_pending_bytes"):
            for value in (0, -1, float("nan"), float("inf"), 1.5):
                with self.subTest(name=name, value=value), self.assertRaises(ValueError):
                    replace(config, **{name: value})
        with self.assertRaises(ValueError):
            replace(config, max_pending_bytes=config.max_upload_bytes - 1)
        with patch.dict(os.environ, {"RTSLAB_WEB_MAX_CONCURRENT_UPLOADS": "2",
                                     "RTSLAB_WEB_UPLOAD_TIMEOUT_S": "0.125",
                                     "RTSLAB_WEB_MAX_PENDING_JOBS": "3",
                                     "RTSLAB_WEB_MAX_UPLOAD_BYTES": "512",
                                     "RTSLAB_WEB_MAX_PENDING_BYTES": "512"}):
            env = Settings.from_env()
            self.assertEqual(env.upload_timeout_s, 0.125)
            self.assertEqual((env.max_concurrent_uploads, env.max_pending_jobs, env.max_pending_bytes),
                             (2, 3, 512))

    def test_h11_chunked_and_content_length(self):
        conn = h11.Connection(h11.SERVER)
        conn.receive_data((f"POST {URL} HTTP/1.1\r\nHost: localhost\r\nContent-Type: {TYPE}\r\n"
                           f"Transfer-Encoding: chunked\r\nContent-Length: {len(BODY)}\r\n\r\n"
                           f"{len(BODY):x}\r\n").encode() + BODY + b"\r\n0\r\n\r\n")
        head = conn.next_event()
        data = conn.next_event()
        assert isinstance(head, h11.Request) and isinstance(data, h11.Data)
        self.assertEqual(data.data, BODY)
        receive = AsyncMock(return_value=dict(type="http.request", body=bytes(data.data)))
        request = Request(dict(type="http", headers=list(head.headers)), receive)
        self.assertEqual(request.headers["transfer-encoding"], "chunked")
        self.assertEqual(request.headers["content-length"], str(len(BODY)))
        path = self.settings.data_dir.parent / "upload"
        with self.assertRaises(ApiError) as err:
            asyncio.run(receive_upload(request, path, 512))
        self.assertEqual((err.exception.status, err.exception.detail.code), (400, "bad_request"))
        receive.assert_not_called()
        self.assertFalse(path.exists())

    def test_underreported_length_never_writes_past_reservation(self):
        path = self.settings.data_dir.parent / "upload"
        request = Request(dict(type="http", headers=[(b"content-type", TYPE.encode()),
                                                      (b"content-length", b"1")]),
                          AsyncMock(return_value=dict(type="http.request", body=BODY)))
        with self.assertRaises(ApiError) as err:
            asyncio.run(receive_upload(request, path, 512))
        self.assertEqual(err.exception.status, 400)
        self.assertLessEqual(path.stat().st_size, 1)

    def test_atomic_reservations(self):
        with TestClient(app := create_app(self.settings)):
            for uploads, jobs, budget, rejection in ((2, 8, 800, 503), (8, 2, 800, 503), (8, 8, 200, 503)):
                config = replace(self.settings, max_upload_bytes=100, max_concurrent_uploads=uploads,
                                 max_pending_jobs=jobs, max_pending_bytes=budget)
                capacity = Capacity(config, app.state.repo)
                start = Barrier(8)

                def attempt(index: int):
                    start.wait()
                    try:
                        capacity.reserve(str(index), None)
                    except ApiError as exc:
                        return exc.status
                    return 202

                with self.subTest(rejection=rejection), ThreadPoolExecutor(max_workers=8) as pool:
                    self.assertCountEqual(pool.map(attempt, range(8)), [202] * 2 + [rejection] * 6)

    def test_default_batch_and_pending_limit(self):
        with TestClient(app := create_app(self.settings)) as client:
            for index in range(64):
                self.assertEqual(post(client, BODY.replace(recording(), recording(body=bytes([index]))))
                                 .status_code, 202)
                if index == 49:
                    self.assertEqual(len(app.state.repo.pending_job_ids()), 50)
            self.assertEqual(post(client).status_code, 503)

    def test_queued_running_restart_and_terminal_jobs(self):
        config = replace(self.settings, max_pending_jobs=1)
        with TestClient(create_app(config)) as client:
            self.assertEqual(post(client).status_code, 202)
            self.assertEqual(post(client).status_code, 503)
        app = create_app(replace(config), runner=runner)
        with TestClient(app) as client:
            repo: SQLiteRepository = app.state.repo
            for status in ("failed", "done"):
                self.assertEqual(post(client).status_code, 503)
                work = repo.claim_next()
                assert work is not None
                self.assertEqual(post(client).status_code, 503)
                if status == "failed":
                    with patch.object(app.state.worker, "runner", side_effect=ApiError("analysis_failed")):
                        app.state.worker.process(work)
                else:
                    app.state.worker.process(work)
                self.assertEqual(client.get("/api/jobs/" + work.job_id).json()["status"], status)
                self.assertFalse(any(config.uploads.iterdir()))
                self.assertEqual(post(client).status_code, 202 if status == "failed" else 200)
            self.assertEqual(post(client, BODY.replace(recording(), recording(body=b"new"))).status_code, 202)

    def test_retained_bytes_restart_and_duplicate(self):
        config = replace(self.settings, max_concurrent_uploads=1, max_upload_bytes=len(BODY),
                         max_pending_bytes=len(BODY) + len(recording()))
        with TestClient(create_app(config)) as client:
            job = post(client).json()["job_id"]
            self.assertEqual(post(client).json()["job_id"], job)
            self.assertEqual(len(list(config.uploads.iterdir())), 1)
        smaller = replace(config, max_pending_bytes=config.max_pending_bytes - 1)
        with TestClient(app := create_app(smaller, runner=runner)) as client:
            self.assertEqual(post(client).status_code, 503)
            app.state.worker.process(app.state.repo.claim_next())
            self.assertEqual(post(client).status_code, 200)
            self.assertEqual(post(client).status_code, 200)

    def test_no_leak_on_rejections_or_exception(self):
        config = replace(self.settings, max_concurrent_uploads=1, max_pending_jobs=1,
                         max_upload_bytes=len(BODY), max_pending_bytes=len(BODY))
        with TestClient(create_app(config)) as client:
            for _ in range(25):
                self.assertEqual(post(client, BODY[:-10]).status_code, 400)
                self.assertEqual(post(client, BODY.replace(recording(), b"bad")).status_code, 422)
            with patch("api.main.validate_header", side_effect=RuntimeError), self.assertLogs("api.main"):
                self.assertEqual(post(client).status_code, 500)
            self.assertFalse(any(config.uploads.iterdir()))
            self.assertEqual(post(client).status_code, 202)

    async def request(self, app, receive, declared: int | None = None):
        headers = [(b"content-type", TYPE.encode())]
        if declared is not None:
            headers.append((b"content-length", str(declared).encode()))
        send = AsyncMock()
        await app(dict(type="http", method="POST", path=URL, query_string=b"", headers=headers),
                  receive, send)
        return send.await_args_list[0].args[0], json.loads(send.await_args_list[1].args[0]["body"])

    def test_inflight_limits_before_body_and_disconnect(self):
        async def check(config: Settings, status: int, declared: int | None):
            app = create_app(config)
            async with app.router.lifespan_context(app):
                paused, release = asyncio.Event(), asyncio.Event()

                async def receive():
                    if not paused.is_set():
                        paused.set()
                        return dict(type="http.request", body=BODY[:-12], more_body=True)
                    await release.wait()
                    return dict(type="http.disconnect")

                task = asyncio.create_task(self.request(app, receive, declared))
                try:
                    await asyncio.wait_for(paused.wait(), 5)
                    self.assertEqual(len(list(config.uploads.iterdir())), 1)
                    rejected = AsyncMock()
                    with patch.object(Path, "open", side_effect=AssertionError) as opened:
                        head, body = await self.request(app, rejected, len(BODY))
                    rejected.assert_not_called()
                    opened.assert_not_called()
                    self.assertEqual(head["status"], status)
                    self.assertEqual(dict(head["headers"])[b"retry-after"], b"5")
                    self.assertEqual(body, {"error": {"code": "capacity_exceeded",
                                                      "message": MESSAGES["capacity_exceeded"]}})
                finally:
                    release.set()
                self.assertEqual((await task)[0]["status"], 400)
                self.assertFalse(any(config.uploads.iterdir()))
                success = AsyncMock(return_value=dict(type="http.request", body=BODY))
                self.assertEqual((await self.request(app, success, len(BODY)))[0]["status"], 202)

        for index, (options, status, declared) in enumerate((
                (dict(max_concurrent_uploads=1), 503, len(BODY)),
                (dict(max_pending_jobs=1), 503, len(BODY)),
                (dict(max_upload_bytes=2 * len(BODY), max_pending_bytes=2 * len(BODY)), 503, None),
                (dict(max_upload_bytes=len(BODY), max_pending_bytes=2 * len(BODY) - 1), 503, len(BODY)))):
            with self.subTest(options=options):
                config = replace(self.settings, data_dir=self.settings.data_dir / str(index), **options)
                asyncio.run(check(config, status, declared))

    def test_cancel_ownership(self):
        async def check(stage: str):
            config = replace(self.settings, data_dir=self.settings.data_dir / stage, max_concurrent_uploads=1)
            app = create_app(config)
            async with app.router.lifespan_context(app):
                paused, release, finished = Event(), Event(), Event()
                repo = app.state.repo
                create = repo.create_job

                def pause():
                    paused.set()
                    if not release.wait(5):
                        raise TimeoutError

                async def pool(validate):
                    def run():
                        try:
                            if stage == "before_start":
                                pause()
                            return validate()
                        finally:
                            finished.set()
                    return await run_in_threadpool(run)

                def header(*_):
                    if stage == "reading":
                        pause()

                def version():
                    if stage == "before_create":
                        pause()
                    return signature()

                def enqueue(*args, **kwargs):
                    result = create(*args, **kwargs)
                    if stage == "after_create":
                        pause()
                    return result

                async def receive():
                    if stage == "receiving":
                        paused.set()
                        await asyncio.Event().wait()
                    return dict(type="http.request", body=BODY)

                with (patch("api.main.run_in_threadpool", pool), patch("api.main.validate_header", header),
                      patch("api.main.signature", version), patch.object(repo, "create_job", enqueue)):
                    task = asyncio.create_task(self.request(app, receive))
                    try:
                        self.assertTrue(await asyncio.to_thread(paused.wait, 5))
                        task.cancel()
                        with self.assertRaises(asyncio.CancelledError):
                            await task
                        if stage not in ("receiving", "before_start"):
                            self.assertEqual((await self.request(app, AsyncMock()))[0]["status"], 503)
                    finally:
                        release.set()
                    if stage != "receiving":
                        self.assertTrue(await asyncio.to_thread(finished.wait, 5))
                self.assertEqual(len(repo.pending_job_ids()), int(stage in ("before_create", "after_create")))
                retry = AsyncMock(return_value=dict(type="http.request", body=BODY))
                self.assertEqual((await self.request(app, retry))[0]["status"], 202)

        for stage in ("receiving", "before_start", "reading", "before_create", "after_create"):
            with self.subTest(stage=stage):
                asyncio.run(check(stage))

    def test_release_error_preserves_original_rejection(self):
        config = replace(self.settings, max_concurrent_uploads=1)
        with TestClient(app := create_app(config)) as client:
            release = app.state.capacity.release
            failed = False

            def fail_once(job_id):
                nonlocal failed
                if not failed:
                    failed = True
                    raise RuntimeError
                release(job_id)

            with patch.object(app.state.capacity, "release", fail_once), self.assertLogs("api.main"):
                response = post(client, BODY.replace(recording(), b"bad"))
                self.assertEqual(response.status_code, 422)
                self.assertEqual(response.json()["error"]["code"], "invalid_header")
            self.assertEqual(post(client).status_code, 202)

    def test_exact_budget_during_commit_counts_each_upload_once(self):
        config = replace(self.settings, max_pending_jobs=2, max_upload_bytes=2 * len(BODY),
                         max_pending_bytes=2 * len(BODY))
        app = create_app(config)
        with TestClient(app) as client:
            create = app.state.repo.create_job
            committed, resume = Event(), Event()

            def hold_commit(*args, **kwargs):
                result = create(*args, **kwargs)
                committed.set()
                if not resume.wait(5):
                    raise TimeoutError
                return result

            with ThreadPoolExecutor(max_workers=1) as pool:
                with patch.object(app.state.repo, "create_job", hold_commit):
                    first = pool.submit(post, client)
                    self.assertTrue(committed.wait(5))
                try:
                    second = post(client, BODY.replace(recording(), recording(body=b"second")))
                    self.assertEqual(second.status_code, 202)
                    self.assertEqual(post(client).status_code, 503)
                finally:
                    resume.set()
                self.assertEqual(first.result().status_code, 202)
            self.assertEqual(len(app.state.repo.pending_job_ids()), 2)

    def test_lock_covers_check_and_reservation(self):
        checked, competing = Event(), Event()
        lock = Lock()

        class InstrumentedLock:
            def __enter__(self):
                if not lock.acquire(blocking=False):
                    competing.set()
                    if not lock.acquire(timeout=5):
                        raise TimeoutError

            def __exit__(self, *_):
                lock.release()

        def after_check(_):
            # Sin exclusión, ambos ya calcularon el mismo saldo antes de reservar.
            if checked.is_set():
                competing.set()
            else:
                checked.set()
                self.assertTrue(competing.wait(5))
            return iter(())

        config = replace(self.settings, max_upload_bytes=100, max_pending_bytes=100)
        with TestClient(app := create_app(config)):
            with patch("api.capacity.Lock", InstrumentedLock):
                capacity = Capacity(config, app.state.repo)
            with patch.object(Path, "iterdir", after_check), ThreadPoolExecutor(2) as pool:
                first = pool.submit(capacity.reserve, "first", None)
                self.assertTrue(checked.wait(5))
                second = pool.submit(capacity.reserve, "second", None)
                first.result(timeout=5)
                with self.assertRaises(ApiError) as error:
                    second.result(timeout=5)
                self.assertEqual(error.exception.status, 503)

    def test_restart_drops_partial_and_recovers_running(self):
        config = replace(self.settings, max_pending_jobs=2, max_concurrent_uploads=1)
        partial = config.uploads / "partial"
        with TestClient(app := create_app(config)) as client:
            job = post(client).json()["job_id"]
            self.assertEqual(app.state.repo.claim_next().job_id, job)
            # Simula el corte sin ejecutar el finally de la petición en curso.
            app.state.capacity.reserve(partial.name, None)
            partial.write_bytes(BODY[:20])
            self.assertEqual(post(client).status_code, 503)
        with TestClient(restarted := create_app(replace(config))) as client:
            self.assertEqual(list(config.uploads.iterdir()), [config.uploads / job])
            self.assertEqual(restarted.state.repo.pending_job_ids(), {job})
            self.assertEqual(client.get("/api/jobs/" + job).json()["status"], "queued")
            self.assertEqual(post(client, BODY.replace(recording(), recording(body=b"new"))).status_code, 202)
            self.assertEqual(post(client).status_code, 503)

    def test_sequential_batch_of_50_with_processing_is_never_rejected(self):
        # Lo que hace el frontend: sube una grabación, espera su trabajo y pasa a la siguiente.
        with TestClient(app := create_app(self.settings, runner=runner)) as client:
            repo = app.state.repo
            for index in range(50):
                response = post(client, BODY.replace(recording(), recording(body=index.to_bytes(2, "big"))))
                self.assertEqual(response.status_code, 202, index)
                app.state.worker.process(repo.claim_next())
                self.assertEqual(client.get("/api/jobs/" + response.json()["job_id"]).json()["status"], "done")
            self.assertEqual(repo.pending_job_ids(), set())
            self.assertFalse(any(self.settings.uploads.iterdir()))
            self.assertEqual(post(client, BODY.replace(recording(), recording(body=b"extra"))).status_code, 202)

    def test_stalled_upload_times_out_and_releases(self):
        async def check():
            config = replace(self.settings, upload_timeout_s=0.01, max_concurrent_uploads=1)
            app = create_app(config)
            async with app.router.lifespan_context(app):
                waiting = asyncio.Event()

                async def stalled():
                    if not waiting.is_set():
                        waiting.set()
                        return dict(type="http.request", body=BODY[:-12], more_body=True)
                    self.assertEqual(len(list(config.uploads.iterdir())), 1)
                    await asyncio.Event().wait()

                head, body = await asyncio.wait_for(self.request(app, stalled), 5)
                self.assertTrue(waiting.is_set())
                self.assertEqual(head["status"], 408)
                self.assertIn((b"connection", b"close"), head["headers"])
                self.assertEqual(body["error"], dict(code="upload_timeout", message="Se agotó el plazo de recepción de la subida."))
                self.assertFalse(any(config.uploads.iterdir()))
                success = AsyncMock(return_value=dict(type="http.request", body=BODY))
                self.assertEqual((await self.request(app, success))[0]["status"], 202)

        asyncio.run(check())

    def test_finish_failure_reuses_same_upload_and_releases_slot(self):
        config = replace(self.settings, max_pending_jobs=1)
        with TestClient(app := create_app(config, runner=runner)) as client:
            repo = app.state.repo
            job = post(client).json()["job_id"]
            source = config.uploads / job
            with patch.object(repo, "finish_job", side_effect=RuntimeError), self.assertLogs("api.worker"):
                app.state.worker.process(repo.claim_next())
            self.assertEqual(client.get("/api/jobs/" + job).json()["status"], "queued")
            self.assertEqual(post(client).status_code, 503)
            self.assertEqual(list(config.uploads.iterdir()), [source])
            self.assertEqual(source.read_bytes(), recording())
            retry = repo.claim_next()
            self.assertEqual((retry.job_id, retry.attempts), (job, 2))
            app.state.worker.process(retry)
            self.assertEqual(client.get("/api/jobs/" + job).json()["status"], "done")
            self.assertIsNone(repo.claim_next())
            self.assertFalse(any(config.uploads.iterdir()))
            self.assertEqual(post(client, BODY.replace(recording(), recording(body=b"next"))).status_code, 202)

    def test_exhausted_finish_failure_and_recovery(self):
        for unavailable in (False, True):
            config = replace(self.settings, max_pending_jobs=1, data_dir=self.settings.data_dir / str(unavailable))
            with self.subTest(unavailable=unavailable), TestClient(app := create_app(config)) as client:
                repo = app.state.repo
                job = post(client).json()["job_id"]
                repo.retry_job(repo.claim_next().job_id)
                work = repo.claim_next()
                self.assertEqual(work.attempts, 2)
                finish = repo.finish_job

                def persist(job_id, **kwargs):
                    if unavailable or kwargs["error"].code != "analysis_failed":
                        raise RuntimeError
                    finish(job_id, **kwargs)

                with (patch.object(app.state.worker, "runner", side_effect=ApiError("invalid_header")),
                      patch.object(repo, "finish_job", side_effect=persist), self.assertLogs("api.worker")):
                    if unavailable:
                        with self.assertRaises(RuntimeError):
                            app.state.worker.process(work)
                        self.assertEqual((config.uploads / job).read_bytes(), recording())
                    else:
                        app.state.worker.process(work)
                        self.assertEqual(client.get("/api/jobs/" + job).json()["status"], "failed")
                        self.assertFalse(repo.pending_job_ids())
                        self.assertFalse(any(config.uploads.iterdir()))
            with TestClient(restarted := create_app(replace(config))) as client:
                self.assertEqual(client.get("/api/jobs/" + job).json()["status"], "failed")
                self.assertIsNone(restarted.state.repo.claim_next())
                self.assertFalse(any(config.uploads.iterdir()))
                self.assertEqual(post(client).status_code, 202)

    def test_only_regular_files_count(self):
        config = replace(self.settings, max_upload_bytes=100, max_pending_bytes=100)
        with TestClient(app := create_app(config)):
            directory = config.uploads / "directory"
            directory.mkdir()
            target = directory / "target"
            target.write_bytes(b"x" * 101)
            (config.uploads / "regular").write_bytes(b"x")
            capacity = app.state.capacity
            stat = Path.stat

            def nonzero_directory_size(path, **kwargs):
                self.assertIs(kwargs.get("follow_symlinks"), False)
                info = stat(path, **kwargs)
                if path == directory:
                    # También en Windows, donde un directorio suele informar cero bytes.
                    return os.stat_result((*info[:6], 101, *info[7:]))
                return info

            with patch.object(Path, "stat", nonzero_directory_size):
                capacity.reserve("fits", 99)
                capacity.release("fits")
                with self.assertRaises(ApiError):
                    capacity.reserve("over", 100)
            if os.name == "nt":
                import _winapi

                with self.subTest(entry="junction"):
                    try:
                        _winapi.CreateJunction(str(directory), str(config.uploads / "junction"))
                    except OSError as exc:
                        self.skipTest(f"Windows no permite crear la unión ({exc.winerror}).")
                    capacity.reserve("junction-test", 99)
                    capacity.release("junction-test")
            with self.subTest(entry="symlink"):
                try:
                    (config.uploads / "link").symlink_to(target)
                except (NotImplementedError, OSError) as exc:
                    reason = getattr(exc, "winerror", None) or getattr(exc, "errno", None)
                    self.skipTest(f"El entorno no permite crear enlaces simbólicos ({type(exc).__name__}, {reason}).")
                capacity.reserve("linked", 99)
