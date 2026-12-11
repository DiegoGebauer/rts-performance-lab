import base64
import logging
import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient

from api.main import create_app
from api.repo import SQLiteRepository
from api.settings import Settings
from api.tests.coach_fixtures import DEMO_BLUE, DEMO_RED, ORIGIN, PROFILE, fixture_profile, save_fixture

PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aH9sAAAAASUVORK5CYII=")


class IdentityApiTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.catalog_dir = self.root / "catalog"
        self.app = create_app(Settings(data_dir=self.root / "web", catalog_dir=self.catalog_dir, start_worker=False))
        self.client = self.enterContext(TestClient(self.app))

    def load(self, case):
        route = save_fixture(self.app.state.repo, case)
        fixture_profile(self.client, case)
        return self.client.get(route).raise_for_status().json()

    def test_profile_victory_and_result_independent_of_identity(self):
        for case, state, me in (("victory", "profile", 1), ("recorder", "recorder", 2), ("absent", "unknown", None)):
            with self.subTest(case=case):
                self.client.delete("/api/profile").raise_for_status()
                match = self.load(case)
                self.assertEqual((match["identity"]["state"], match["identity"]["me"]), (state, me))
                self.assertEqual(match["identity"]["recorder"], 2)
                self.assertEqual(match["identity"]["recorder_evidence"], "observed")
                self.assertEqual(match["result"]["winner"], 1)
                self.assertEqual(match["result"]["resigned"], [2])
                self.assertEqual([p["name"] for p in match["players"]], [DEMO_BLUE, DEMO_RED])
                resource, = match["economy"]["market"]["1"]["resources"]
                self.assertEqual((resource["resource"], resource["kind"], resource["orders"]["value"]), ("wood", "buys", 1))

    def test_no_resign(self):
        match = self.load("noResign")
        self.assertIsNone(match["result"]["winner"])
        self.assertEqual(match["result"]["evidence"], "unknown")
        self.assertEqual(match["review"]["practice"], [])

    def test_remember_profile_only_keeps_hash_and_recognizes_other_match(self):
        repo = self.app.state.repo
        route = save_fixture(repo, "recorder")
        another = save_fixture(repo, "victory")
        foreign = self.client.put(route + "/profile", json={"player": 1}, headers={"Origin": "https://other.invalid"})
        self.assertEqual(foreign.status_code, 400)
        identity = self.client.put(route + "/profile", json={"player": 1}, headers=ORIGIN).raise_for_status().json()
        self.assertEqual((identity["state"], identity["me"]), ("manual", 1))
        self.assertEqual(self.client.get("/api/profile").json(), {"configured": True, "masked": None, "remembered": True})
        self.assertEqual(self.client.get(another).json()["identity"]["state"], "profile")
        with repo.connect() as db:
            values = dict(db.execute("SELECT key, value FROM settings"))
            self.assertNotIn("profile_id", values)
            self.assertNotIn(str(PROFILE), values.values())
            self.assertRegex(values["profile_hash"], r"^[0-9a-f]{64}$")
            self.assertEqual(values["profile_hash"], db.execute("SELECT id_hash FROM participants WHERE number=1 LIMIT 1").fetchone()[0])
        self.client.delete("/api/profile").raise_for_status()
        self.assertEqual(self.client.get(another).json()["identity"]["state"], "recorder")
        with repo.connect() as db:
            self.assertEqual([r[0] for r in db.execute("SELECT key FROM settings")], ["participant_salt"])

    def test_names_only_in_local_participants_and_successful_payload(self):
        repo = self.app.state.repo
        route = save_fixture(repo, "recorder")
        logger = logging.getLogger()
        old_level = logger.level
        messages = []

        class Capture(logging.Handler):
            def emit(self, record):
                messages.append(record.getMessage())

        capture = Capture()
        logger.setLevel(logging.INFO)
        logger.addHandler(capture)
        self.addCleanup(logger.removeHandler, capture)
        self.addCleanup(logger.setLevel, old_level)
        ok = self.client.get(route)
        self.assertEqual(ok.status_code, 200)
        bad = self.client.put(route + "/profile", json={"player": DEMO_BLUE}, headers=ORIGIN)
        self.assertEqual(bad.status_code, 422)
        for name in (DEMO_BLUE, DEMO_RED):
            self.assertNotIn(name, bad.text)
            self.assertFalse(any(name in message for message in messages))
        with repo.connect() as db:
            stored = db.execute("SELECT result_json FROM matches").fetchone()[0]
            self.assertNotIn(DEMO_BLUE, stored)
            self.assertNotIn(DEMO_RED, stored)
            self.assertEqual([r[0] for r in db.execute("SELECT name FROM participants ORDER BY number")], [DEMO_BLUE, DEMO_RED])
            db.execute("DELETE FROM matches WHERE match_id=?", (route.rsplit("/", 1)[1],))
            self.assertIsNone(db.execute("SELECT name FROM participants").fetchone())

    def test_migration_keeps_existing_participant(self):
        base = self.root / "legacy.sqlite3"
        with closing(sqlite3.connect(base)) as db, db:
            db.execute("CREATE TABLE participants (match_id TEXT, number INTEGER, id_hash TEXT, PRIMARY KEY (match_id, number))")
            db.execute("INSERT INTO participants VALUES ('synthetic', 2, 'hash')")
        with SQLiteRepository(base).connect() as db:
            self.assertEqual(tuple(db.execute("SELECT number, id_hash, name FROM participants").fetchone()), (2, "hash", None))


class IconRouteTests(unittest.TestCase):
    def test_private_raster_only_with_fallback_attribution(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            icons = root / "synthetic-icons"
            app = create_app(Settings(data_dir=root, start_worker=False, assets_dir=icons))
            with TestClient(app, client=("127.0.0.1", 12345)) as client:
                self.assertEqual(client.get("/api/icons/status").json(), {"enabled": False, "attribution": None})
                category = icons / "civs"
                category.mkdir(parents=True)
                (category / "mayans.png").write_bytes(PNG)
                (category / "svg.svg").write_text("<svg/>", encoding="utf8")
                (category / "renamed.png").write_text("<svg/>", encoding="utf8")
                (category / "large.webp").write_bytes(b"X" * 300_001)
                self.assertIn("Microsoft", client.get("/api/icons/status").json()["attribution"])
                (icons / "ATTRIBUTION.txt").write_text("Atribución sintética de Microsoft", encoding="utf8")
                self.assertEqual(client.get("/api/icons/status").json()["attribution"], "Atribución sintética de Microsoft")
                reply = client.get("/api/icons/civs", params={"name": "Maya"})
                self.assertEqual(reply.content, PNG)
                self.assertEqual(reply.headers["Content-Type"], "image/png")
                self.assertEqual(reply.headers["X-Content-Type-Options"], "nosniff")
                self.assertEqual(reply.headers["Content-Security-Policy"], "default-src 'none'")
                for bad in ("..", "../maya", "/tmp/maya", r"D:\maya", "svg", "renamed", "large"):
                    self.assertIn(client.get("/api/icons/civs", params={"name": bad}).status_code, (400, 404))
                self.assertEqual(client.get("/api/icons/not-a-category", params={"name": "maya"}).status_code, 404)
            with TestClient(app, client=("::1", 12345)) as client:
                self.assertEqual(client.get("/api/icons/civs", params={"name": "Maya"}).status_code, 200)
            with TestClient(app, client=("192.0.2.1", 12345)) as client:
                self.assertEqual(client.get("/api/icons/civs", params={"name": "Maya"}).status_code, 403)
                self.assertEqual(client.get("/api/icons/status").status_code, 403)
