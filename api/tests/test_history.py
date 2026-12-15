import hashlib
import sqlite3
import struct
import time
import unittest
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from api.adapter import adapt
from api.errors import ApiError
from api.main import create_app
from api.repo import IDENTITY_VERSION, SCHEMA, SQLiteRepository, Work
from api.analysis_child import analyse
from api.schemas import ChildAnalysis
from api.settings import Settings
from api.transport import decode_result, encode_result
from api.version import engine_identities, signature

from .fixtures import SEEDS, complete_recording, engine_replay, engine_tables, recording

GAME_IDENTIFIER = bytes(range(16)).hex()


def analysis(*, owner: int | None = 1, build: int | None = 188329, other: int | None = 1002,
             identifier: str | None = GAME_IDENTIFIER, winner: int | None = 1) -> ChildAnalysis:
    replay = engine_replay("complete")
    replay["meta"].update(owner=owner, game_build=build, winner=winner, resigned=[2])
    replay["players"].append(dict(number=2, name=SEEDS[0], civ="Britons", profile_id=other))
    result = adapt(replay, "complete", engine_tables())
    result.game_identifier = identifier
    return result


class HistoryTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.db_path = self.root / "web.sqlite3"

    def settings(self, **kwargs) -> Settings:
        return Settings(data_dir=self.root, catalog_dir=self.root / "catalog", engines=False, **kwargs)

    @staticmethod
    def upload(client, replay, filename="demo.aoe2record"):
        return client.post("/api/uploads", files={"file": (filename, replay)})

    def completed(self, client, upload):
        self.assertEqual(upload.status_code, 202, upload.text)
        job_id = upload.json()["job_id"]
        for _ in range(120):
            job = client.get(f"/api/jobs/{job_id}").json()
            if job["status"] in ("done", "failed"):
                self.assertEqual(job["status"], "done", job)
                return job["match_id"]
            time.sleep(0.025)
        self.fail("El trabajo sintético no terminó.")

    def test_grouping_requires_all_three_keys(self):
        cases = (
            ("same game", analysis(owner=2), 1),
            ("other build", analysis(owner=2, build=188330), 2),
            ("missing build", analysis(owner=2, build=None), 2),
            ("other participants", analysis(owner=2, other=1003), 2),
            ("missing participant profile", analysis(owner=2, other=None), 2),
            ("missing identifier", analysis(owner=2, identifier=None), 2),
            ("other identifier", analysis(owner=2, identifier="78" * 16), 2),
        )
        for i, (case, result, total) in enumerate(cases):
            with self.subTest(case=case):
                repo = SQLiteRepository(self.root / f"grouping-{i}.sqlite3")
                repo.save_match(Work("a", "a" * 64, signature(), 1), analysis())
                repo.save_match(Work("b", "b" * 64, signature(), 1), result)
                history = repo.get_history(signature(), 0, 100)
                self.assertEqual(history.total, total)
                if total == 1:
                    self.assertEqual({file.player for file in history.games[0].files}, {1, 2})

    def test_history_api_paginates_uses_my_perspective_and_hides_private_fields(self):
        replays = [recording(body=bytes([i])) for i in range(4)]
        results = dict(zip(replays, (analysis(), analysis(owner=2), analysis(identifier=None, owner=2),
                                     analysis(identifier=None, owner=None, winner=None))))
        with TestClient(create_app(self.settings(), runner=lambda path, *_: results[path.read_bytes()])) as client:
            first = self.completed(client, self.upload(client, replays[0], "demo@2026.12.10 130000.aoe2record"))
            second = self.completed(client, self.upload(client, replays[1], "demo@2026.12.10 140000.aoe2record"))
            self.completed(client, self.upload(client, replays[2], "demo@2026.12.03 110000.aoe2record"))
            self.completed(client, self.upload(client, replays[3], "demo@2026.02.30 110000.aoe2record"))
            duplicate = self.upload(client, replays[0])
            self.assertEqual((duplicate.status_code, duplicate.json()["match_id"]), (200, first))
            self.assertTrue(duplicate.json()["duplicate"])
            self.assertEqual(client.get("/api/history?limit=101").status_code, 422)
            before_profile = client.get("/api/history").json()
            self.assertEqual((before_profile["wins"], before_profile["losses"], before_profile["unknown"]), (0, 2, 1))
            client.put(f"/api/matches/{first}/profile", json={"player": 1}).raise_for_status()
            response = client.get("/api/history?limit=1")
            page = response.json()
            self.assertEqual((page["total"], page["wins"], page["losses"], page["unknown"]), (3, 2, 0, 1))
            game, = page["games"]
            self.assertEqual((game["played_at"], game["played_at_source"]), ("2026-12-10T13:00:00", "file_name"))
            self.assertEqual((game["me"], game["my_civ"]["value"], game["opponent_civs"][0]["value"]),
                             (1, "Franks", "Britons"))
            self.assertEqual((game["result"], game["result_evidence"]), ("win", "reconstructed"))
            self.assertEqual({(f["match_id"], f["player"]) for f in game["files"]}, {(first, 1), (second, 2)})
            self.assertEqual(game["rating"]["value"], None)
            self.assertEqual(game["rating"]["evidence"], "unknown")
            remainder = client.get("/api/history?offset=1").json()["games"]
            self.assertEqual([row["played_at"] for row in remainder], ["2026-12-03T11:00:00", None])
        repo = SQLiteRepository(self.db_path)
        with repo.connect() as db:
            for table, expected in (("matches", 4), ("jobs", 4), ("games", 3), ("recordings", 4),
                                    ("external_refs", 0)):
                self.assertEqual(db.execute(f"SELECT count(*) FROM {table}").fetchone()[0], expected)
            digest = db.execute("SELECT identifier_hash FROM games WHERE identifier_hash IS NOT NULL").fetchone()[0]
            stored = [tuple(row) for row in db.execute("SELECT * FROM matches")]
            self.assertNotIn(GAME_IDENTIFIER, repr(stored))
            self.assertNotIn(GAME_IDENTIFIER, repr(results[replays[0]]))
            self.assertNotEqual(digest, GAME_IDENTIFIER)
        for secret in (*SEEDS, "Demo Azul", GAME_IDENTIFIER, digest, hashlib.sha256(replays[0]).hexdigest(),
                       "demo@2026.12.10 130000.aoe2record"):
            self.assertNotIn(secret, response.text)

    def test_signature_change_preserves_old_match_and_reuses_its_public_id(self):
        replay = recording()
        with TestClient(create_app(self.settings(), runner=lambda *_: analysis())) as client:
            mid = self.completed(client, self.upload(client, replay))
            with patch("api.main.signature", return_value="new-signature"):
                history = client.get("/api/history").json()
                self.assertEqual(history["games"][0]["files"][0]["analysis"], "outdated")
                self.assertEqual(self.completed(client, self.upload(client, replay)), mid)
                files = client.get("/api/history").json()["games"][0]["files"]
                self.assertEqual([(f["match_id"], f["analysis"]) for f in files], [(mid, "current")])
        with SQLiteRepository(self.db_path).connect() as db:
            self.assertEqual({row[0] for row in db.execute("SELECT signature FROM matches")},
                             {signature(), "new-signature"})

    def test_engine_identity_archives_exact_previous_row_and_delete_cleans_history(self):
        repo = SQLiteRepository(self.db_path)
        result = analysis()
        work = Work("a", "a" * 64, signature(), 1)
        mid = repo.save_match(work, result)
        repo.save_engine_result(mid, "spatial", result.analysis, "engine_error")
        with repo.connect() as db:
            original = tuple(db.execute("SELECT * FROM engine_results").fetchone())
        identities = engine_identities()
        identities["spatial"] = replace(identities["spatial"], engine_version=identities["spatial"].engine_version + 1)
        with patch("api.repo.engine_identities", return_value=identities):
            repo.save_engine_result(mid, "spatial", result.analysis, "engine_error")
            repo.save_engine_result(mid, "spatial", result.analysis, "engine_timeout")
            repo.save_engine_result(mid, "spatial", result.analysis, "engine_timeout")
        with repo.connect() as db:
            archived = [tuple(row) for row in db.execute("SELECT * FROM engine_results_history ORDER BY rowid")]
            self.assertEqual(len(archived), 2)
            self.assertEqual(archived[0], original)
            self.assertEqual(archived[1][10], "engine_error")
            db.execute("DELETE FROM matches WHERE match_id = ?", (mid,))
            for table in ("engine_results", "engine_results_history", "recordings", "games"):
                self.assertEqual(db.execute(f"SELECT count(*) FROM {table}").fetchone()[0], 0)

    def legacy_database(self, replay: bytes):
        sha = hashlib.sha256(replay).hexdigest()
        mid = sha[:32]
        result = analysis()
        old_tables = ("matches", "participants", "identity_overrides", "build_order", "investment_orders",
                      "engine_results")
        with closing(sqlite3.connect(self.db_path)) as db, db:
            db.executescript(SCHEMA)
            db.execute("INSERT INTO matches VALUES (?, ?, ?, ?, NULL)", (mid, sha, signature(),
                                                                        result.analysis.model_dump_json()))
            db.execute("INSERT INTO matches VALUES (?, ?, 'broken', 'invalid JSON', NULL)", (mid, sha))
            db.execute("INSERT INTO participants VALUES (?, 1, 'fixture-hmac', ?)", (mid, SEEDS[0]))
            db.execute("INSERT INTO identity_overrides VALUES (?, 1)", (mid,))
            db.execute("INSERT INTO build_order VALUES (?, ?, 0, 1, '{}')", (mid, signature()))
            db.execute("INSERT INTO investment_orders VALUES (?, ?, 0, 1, '{}')", (mid, signature()))
            db.execute("INSERT INTO engine_results VALUES "
                       "(?, 'spatial', 1, 'fixture', 1, NULL, NULL, NULL, NULL, 'ok', NULL, NULL, 0, 'old')", (mid,))
            old_rows = {table: db.execute(f"SELECT * FROM {table}").fetchall() for table in old_tables}
        return mid, old_rows

    def test_additive_migration_backup_rollback_and_idempotence(self):
        mid, legacy_rows = self.legacy_database(recording())
        with patch.object(SQLiteRepository, "_backfill_recordings", side_effect=RuntimeError("synthetic failure")):
            with self.assertRaises(RuntimeError):
                SQLiteRepository(self.db_path)
        backup = self.db_path.with_name(self.db_path.name + ".v0.bak")
        snapshot = backup.read_bytes()
        with closing(sqlite3.connect(backup)) as copy, closing(sqlite3.connect(self.db_path)) as original:
            for db in (copy, original):
                self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 0)
                for table, rows in legacy_rows.items():
                    self.assertEqual(db.execute(f"SELECT * FROM {table}").fetchall(), rows)
        repo = SQLiteRepository(self.db_path)
        with repo.connect() as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 1)
            for table, rows in legacy_rows.items():
                self.assertEqual([tuple(row) for row in db.execute(f"SELECT * FROM {table}")], rows)
            self.assertEqual(tuple(db.execute("SELECT match_id, identity_version FROM recordings").fetchone()), (mid, 0))
            self.assertIsNone(db.execute("SELECT identifier_hash FROM games").fetchone()[0])
            migrated = list(db.iterdump())
        self.assertEqual(repo.get_history(signature(), 0, 10).games[0].map.value, "Arabia")
        with SQLiteRepository(self.db_path).connect() as db:
            self.assertEqual(list(db.iterdump()), migrated)
        self.assertEqual(snapshot, backup.read_bytes())

    def test_identity_refresh_still_computes_pending_engines(self):
        replay = recording()
        mid, _ = self.legacy_database(replay)
        calls = []

        def engine_runner(engine, *_):
            calls.append(engine)
            raise RuntimeError("motor sintético")

        app = create_app(replace(self.settings(), engines=True), runner=lambda *_: analysis(),
                         engine_runner=engine_runner)
        with TestClient(app) as client:
            self.assertEqual(self.completed(client, self.upload(client, replay)), mid)
        self.assertEqual(set(calls), set(engine_identities()))

    def test_identity_only_refresh_leaves_matches_and_finishes_even_if_parser_fails(self):
        for failure in (False, True):
            with self.subTest(failure=failure), TemporaryDirectory(dir=self.root) as folder:
                self.db_path = Path(folder) / "web.sqlite3"
                replay = recording()
                mid, legacy_rows = self.legacy_database(replay)
                repo = SQLiteRepository(self.db_path)
                calls = []

                def runner(*args):
                    calls.append(args)
                    if failure:
                        raise ApiError("analysis_timeout")
                    return analysis(owner=2)

                settings = replace(self.settings(), data_dir=self.db_path.parent)
                with TestClient(create_app(settings, runner=runner)) as client:
                    first = self.upload(client, replay, "demo@2026.12.10 130000.aoe2record")
                    self.assertEqual(self.completed(client, first), mid)
                    self.assertTrue(self.upload(client, replay).json()["duplicate"])
                    game = client.get("/api/history").json()["games"][0]
                    self.assertEqual(game["files"][0]["player"], 1 if failure else 2)
                self.assertEqual(len(calls), 1)
                with repo.connect() as db:
                    for table, rows in legacy_rows.items():
                        self.assertEqual([tuple(row) for row in db.execute(f"SELECT * FROM {table}")], rows)
                    self.assertEqual(db.execute("SELECT identity_version FROM recordings").fetchone()[0], IDENTITY_VERSION)
                    self.assertEqual(db.execute("SELECT identifier_hash FROM games").fetchone()[0] is None, failure)

    def test_recordings_evaluated_before_activation_are_grouped_when_uploaded_again(self):
        replays = [recording(body=bytes([i])) for i in range(2)]
        results = dict(zip(replays, (analysis(identifier=None), analysis(identifier=None, owner=2))))
        with patch("api.repo.IDENTITY_VERSION", 1), \
                TestClient(create_app(self.settings(), runner=lambda path, *_: results[path.read_bytes()])) as client:
            ids = [self.completed(client, self.upload(client, replay)) for replay in replays]
            self.assertEqual(client.get("/api/history").json()["total"], 2)
        with SQLiteRepository(self.db_path).connect() as db:
            matches = [tuple(row) for row in db.execute("SELECT * FROM matches ORDER BY rowid")]
        results.update(zip(replays, (analysis(), analysis(owner=2))))
        with TestClient(create_app(self.settings(), runner=lambda path, *_: results[path.read_bytes()])) as client:
            self.assertEqual([self.completed(client, self.upload(client, replay)) for replay in replays], ids)
            self.assertTrue(all(self.upload(client, replay).json()["duplicate"] for replay in replays))
            history = client.get("/api/history").json()
        self.assertEqual((history["total"], len(history["games"][0]["files"])), (1, 2))
        with SQLiteRepository(self.db_path).connect() as db:
            self.assertEqual([tuple(row) for row in db.execute("SELECT * FROM matches ORDER BY rowid")], matches)
            self.assertEqual(db.execute("SELECT count(*) FROM games").fetchone()[0], 1)

    def test_child_extracts_and_transports_identifier(self):
        text = b"\x60\x0a" + struct.pack("<H", 3) + b"abc"
        suffix = bytes(12) + b"arbitrary"[:8] + bytes.fromhex(GAME_IDENTIFIER) + text + bytes(8) + text
        replay = self.root / "synthetic"
        replay.write_bytes(complete_recording(suffix))
        result = decode_result(encode_result(analyse(replay), 5 * 1024 * 1024))
        self.assertIsInstance(result, ChildAnalysis)
        assert isinstance(result, ChildAnalysis)
        self.assertEqual(result.game_identifier, GAME_IDENTIFIER)
        self.assertNotIn(GAME_IDENTIFIER, result.analysis.model_dump_json())
