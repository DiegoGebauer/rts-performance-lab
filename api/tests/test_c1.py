import base64
import logging
import os
import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient
from rtslab.knowledge import catalog

from api.main import create_app
from api.repo import SQLiteRepository
from api.settings import ROOT, Settings
from api.tests.coach_fixtures import BUILD, DEMO_BLUE, DEMO_RED, ORIGIN, PROFILE, fixture_profile, install_catalog, save_fixture

PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aH9sAAAAASUVORK5CYII=")


class CoachApiTests(unittest.TestCase):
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
                self.assertEqual(match["coach"]["summary"][0]["detail"],
                                 f"Ganó {DEMO_BLUE} (Franks). {DEMO_RED} se rindió en el 35:00.")
                self.assertEqual([p["name"] for p in match["players"]], [DEMO_BLUE, DEMO_RED])
                resource, = match["economy"]["market"]["1"]["resources"]
                self.assertEqual((resource["resource"], resource["kind"], resource["orders"]["value"]), ("wood", "buys", 1))

    def test_no_resign(self):
        match = self.load("noResign")
        self.assertIsNone(match["result"]["winner"])
        self.assertEqual(match["coach"]["summary"][0]["title"], "Ganador no determinado")
        self.assertEqual(match["coach"]["summary"][0]["detail"], match["result"]["note"])
        self.assertEqual(match["coach"]["practice"], [])

    def test_unvalidated_and_missing_data_do_not_create_entry_values(self):
        match = self.load("unvalidated")
        report = match["coach"]
        self.assertEqual(report["state"], "insufficient")
        self.assertNotIn("Franks", str(report))
        self.assertTrue(all(entry["type"] == "fact" for entry in report["summary"]))
        for key in ("strengths", "improvements", "moments", "practice", "hypotheses"):
            self.assertEqual(report[key], [])
        limited = self.load("limitedData")["coach"]
        self.assertEqual(limited["state"], "limited")
        self.assertEqual(limited["practice"], [])
        self.assertFalse(any(entry["type"] == "verified_error" for entry in limited["improvements"]))
        self.assertNotIn("Llegada a", str(limited))
        self.assertNotIn("0 órdenes", str(limited))
        self.assertNotIn("tú", str(limited).lower())
        self.assertTrue(any(DEMO_RED in entry["detail"] and "sin lectura clara" in entry["detail"]
                            for entry in limited["summary"]))

    def test_fast_castle_suppresses_feudal_comparison_only(self):
        install_catalog(self.catalog_dir, fast_castle=True)
        report = self.load("fastCastle")["coach"]
        self.assertTrue(any("Fast Castle" in item["detail"] for item in report["summary"]))
        self.assertNotIn("Llegada a Feudal", str(report))
        self.assertIn("Llegada a Castillos", str(report))
        self.assertIn("Centros urbanos adicionales", str(report))
        self.assertIn(("Primera orden compatible", 760), [(entry["title"], entry["t_s"]) for entry in report["moments"]])
        self.assertNotIn("Camellos frente a órdenes de Caballeros", str(report))

    def test_wheelbarrow_verified_with_local_catalog(self):
        install_catalog(self.catalog_dir)
        report = self.load("wheelbarrow")["coach"]
        # Una omisión es un hecho contextual, nunca un error demostrado (decisión del usuario, 2026-12-10).
        self.assertEqual(report["improvements"][0]["type"], "fact")
        self.assertEqual(report["improvements"][0]["title"], "Sin orden de Wheelbarrow")
        self.assertIn("Puede ser una oportunidad de mejora", report["improvements"][0]["detail"])
        self.assertFalse(any(entry["type"] == "verified_error" for key in ("improvements", "strengths")
                             for entry in report[key]))
        self.assertEqual(report["practice"][0]["type"], "recommendation")
        self.assertIn("Si fue así, incluye Wheelbarrow durante Feudal", report["practice"][0]["detail"])
        reply = next(entry for entry in report["hypotheses"] if entry["title"] == "Escaramuzadores frente a órdenes de Arqueros")
        self.assertEqual(reply["t_s"], 845)
        self.assertIn("disponible para Franks en la build 188329", reply["detail"])
        self.assertIn("14:05", reply["detail"])
        self.assertFalse(any("Mangoneles" in entry["title"] for entry in report["hypotheses"]))
        times = [entry["t_s"] for entry in report["moments"]]
        self.assertEqual(times, sorted(times))
        self.assertEqual(len(times), 5)
        self.assertIn("Llegada a Feudal", [entry["title"] for entry in report["moments"]])
        self.assertNotIn("Rendición", [entry["title"] for entry in report["moments"]])

    def test_catalog_directory_from_environment_is_read_only_and_independent(self):
        self.assertEqual(Settings().catalog_dir, ROOT / "data")  # private-guard: ok (solo compara la ruta)
        directory = install_catalog(self.catalog_dir)
        original = {path.name: path.read_bytes() for path in directory.iterdir()}
        with patch.dict(os.environ, {"RTSLAB_WEB_CATALOG_DIR": str(self.catalog_dir),
                                     "RTSLAB_WEB_DATA_DIR": str(self.root / "other-web")}):
            settings = Settings.from_env()
        self.assertEqual(settings.catalog_dir, self.catalog_dir)
        self.assertNotEqual(settings.data_dir, settings.catalog_dir)
        app = create_app(Settings(data_dir=settings.data_dir, catalog_dir=settings.catalog_dir, start_worker=False))
        with TestClient(app) as client:
            case = "wheelbarrow"
            route = save_fixture(app.state.repo, case)
            fixture_profile(client, case)
            coach = client.get(route).raise_for_status().json()["coach"]
        self.assertIn("disponible para Franks en la build 188329", coach["improvements"][0]["detail"])
        self.assertEqual({path.name: path.read_bytes() for path in directory.iterdir()}, original)

    def test_real_shape_orders_and_coach_priorities(self):
        install_catalog(self.catalog_dir, real_shape=True)
        report = self.load("realShape")["coach"]
        self.assertNotIn("Villager", str(report))
        self.assertNotIn("Monk", str(report))
        self.assertNotIn("Hand Cart", str(report))
        self.assertNotIn("Llegada a", str(report))
        self.assertIn(f"{DEMO_RED}: Arqueros.", [entry["detail"] for entry in report["summary"]])
        unique, = [entry for entry in report["summary"] if "Throwing Axeman" in entry["detail"]]
        self.assertEqual(unique["type"], "fact")
        self.assertIn("sin clasificar en la tabla genérica", unique["detail"])
        self.assertNotIn("Throwing Axeman", str(report["hypotheses"]))
        # Ordenar una mejora que el rival no ordenó es una diferencia neutra, no un acierto automático.
        self.assertEqual(report["strengths"], [])
        contrast = next(entry for entry in report["summary"] if entry["title"] == "Orden de Wheelbarrow")
        self.assertEqual(contrast["type"], "difference")
        self.assertIn(f"Ordenaste Wheelbarrow en el 13:00; {DEMO_RED} no la ordenó.", contrast["detail"])
        # Bow Saw se desbloquea en Castillos: la omisión se mide en esa edad y es contextual.
        omission, = report["improvements"]
        self.assertEqual((omission["title"], omission["type"]), ("Sin orden de Bow Saw", "fact"))
        self.assertIn("13 min en Castillos", omission["detail"])
        self.assertNotIn("Feudal", omission["detail"])
        self.assertEqual([entry["title"] for entry in report["practice"]], ["Revisa Bow Saw en tu plan de Castillos"])
        # Ninguna alternativa de Castillos frente a una línea que dominó en Feudal.
        self.assertFalse(any("Mangonel" in entry["detail"] for entry in report["hypotheses"]))
        pikes = next(entry for entry in report["hypotheses"] if entry["title"] == "Piqueros frente a órdenes de Caballeros")
        self.assertIn("requiere investigar Pikeman", pikes["detail"])
        self.assertIn("Primera orden de esa línea", pikes["detail"])
        self.assertEqual((pikes["t_s"], pikes["icon"]["name"]), (1380, "Spearman"))
        self.assertEqual([entry["title"] for entry in report["moments"]], [
            "Primera orden militar", "Cambio de clase dominante", "Primera orden compatible",
            "Cambio de clase dominante", "Primera orden compatible",
        ])
        self.assertIn("Primera orden de Escaramuzadores frente a Arqueros. Ver hipótesis.",
                      [entry["detail"] for entry in report["moments"]])
        # La línea de milicia nunca se presenta como Hombres de armas confirmados.
        self.assertNotIn("Hombres de armas", str(report))
        self.assertFalse({entry["detail"] for entry in report["moments"]} &
                         {entry["detail"] for entry in report["hypotheses"]})

        path = save_fixture(self.app.state.repo, "realShape")
        self.client.put(path + "/identity", json={"player": 2}, headers=ORIGIN).raise_for_status()
        flipped = self.client.get(path).raise_for_status().json()["coach"]
        self.assertNotIn("frente a órdenes de Lanceros", str(flipped["hypotheses"]))
        self.client.put(path + "/identity", json={"player": None}, headers=ORIGIN).raise_for_status()
        self.client.put("/api/profile", json={"profile_id": "1003"}).raise_for_status()
        limited = self.client.get(path).raise_for_status().json()["coach"]
        self.assertEqual(limited["state"], "limited")
        self.assertTrue(any(f"{DEMO_BLUE} ordenó Wheelbarrow en el 13:00; {DEMO_RED} no la ordenó." in entry["detail"]
                            for entry in limited["summary"]))
        self.assertEqual(limited["strengths"], [])
        self.assertNotIn("Hand Cart", str(limited))

    def test_no_catalog_omits_rules_and_explains_why(self):
        report = self.load("noCatalog")["coach"]
        for key in ("practice", "improvements", "hypotheses"):
            self.assertEqual(report[key], [])
        self.assertTrue(any("sin verificar" in note for note in report["notes"]))

    def test_legacy_catalogs_omit_tree_rules_and_explain_why(self):
        entities = dict(unit={"7": {}}, tech={"213": {}}, building={})
        registry_entry = catalog.registry()[str(BUILD)]
        for schema in (1, 2):
            with self.subTest(schema=schema):
                legacy = dict(schema=schema, build=BUILD, entities=entities, civs={})
                if schema == 2:
                    legacy["rules"] = {"Franks": {
                        "unit": {"7": dict(age="Feudal Age", status="available",
                                           requires=dict(kind="building", id=12, relation="BuildingNonTech"))},
                        "tech": {"213": dict(age="Feudal Age", status="available",
                                             requires=dict(kind="building", id=109, relation="BuildingTech"))},
                    }}
                catalog.write(self.catalog_dir, legacy, registry_entry)
                report = self.load("wheelbarrow")["coach"]
                for key in ("practice", "improvements", "hypotheses"):
                    self.assertEqual(report[key], [])
                self.assertEqual(len([note for note in report["notes"] if "sin verificar" in note]), 1)

    def test_incomplete_catalog_leaves_unlocks_and_requirements_unverified(self):
        catalog.write(self.catalog_dir, dict(
            schema=catalog.SCHEMA, build=BUILD, entities=dict(unit={"7": {}}, tech={"213": {}}, building={}), civs={},
            rules={"Franks": {"unit": {"7": {"status": "available"}},
                              "tech": {"213": {"age": "Feudal Age", "status": "available"}}}},
        ), catalog.registry()[str(BUILD)])
        report = self.load("wheelbarrow")["coach"]
        self.assertEqual(report["improvements"], [])
        self.assertEqual(report["hypotheses"], [])
        self.assertEqual(len([note for note in report["notes"] if "sin verificar" in note]), 1)

    def test_base_button_orders_count_as_replies_for_upgraded_counters(self):
        install_catalog(self.catalog_dir, upgraded_counters=True)
        militia = "Línea de milicia mejorada frente a órdenes de Lanceros"
        for case, title, button, seconds, research in (
            ("militiaFeudal", militia, "Militia", 730, "Man-at-Arms"),
            ("militiaCastle", militia, "Militia", 1380, "Man-at-Arms o Long Swordsman"),
            ("lightCavalry", "Caballería ligera frente a órdenes de Monjes", "Scout Cavalry", 1380, "Light Cavalry"),
        ):
            with self.subTest(case=case):
                report = self.load(case)["coach"]
                reply, = [entry for entry in report["hypotheses"] if entry["title"] == title]
                self.assertEqual((reply["t_s"], reply["icon"]["name"]), (seconds, button))
                self.assertIn("Primera orden de esa línea", reply["detail"])
                self.assertIn(f"requiere investigar {research}).", reply["detail"])

    def test_omission_and_counter_use_the_civ_at_the_time_of_the_order(self):
        install_catalog(self.catalog_dir, real_shape=True)
        standard = self.load("standardRules")["coach"]
        self.assertNotIn("Sin orden de Bow Saw", str(standard))
        self.assertNotIn("Piqueros frente a órdenes de Caballeros", str(standard))

        exception = self.load("earlyRules")["coach"]
        bow, = [entry for entry in exception["improvements"] if entry["title"] == "Sin orden de Bow Saw"]
        self.assertIn("11 min en Feudal sin ordenar Bow Saw", bow["detail"])
        self.assertEqual(bow["t_s"], 600)
        pike, = [entry for entry in exception["hypotheses"] if entry["title"] == "Piqueros frente a órdenes de Caballeros"]
        self.assertIn("requiere investigar Pikeman", pike["detail"])
        self.assertEqual((pike["t_s"], pike["icon"]["name"]), (1180, "Spearman"))

        path = save_fixture(self.app.state.repo, "earlyRules")
        self.client.put(path + "/identity", json={"player": 2}, headers=ORIGIN).raise_for_status()
        contrast = self.client.get(path).raise_for_status().json()["coach"]
        bow, = [entry for entry in contrast["summary"] if entry["title"] == "Orden de Bow Saw"]
        self.assertIn("al menos 10 min en Feudal", bow["calculation"])

        without_prerequisite = self.load("noPrerequisite")["coach"]
        self.assertNotIn("Sin orden de Bow Saw", str(without_prerequisite))

    def test_unavailable_counter_is_omitted(self):
        install_catalog(self.catalog_dir, missing_counter=True)
        report = self.load("missingCounter")["coach"]
        self.assertFalse(any("Escaramuzadores frente a órdenes de Arqueros" == entry["title"]
                             for entry in report["hypotheses"]))
        moments = {entry["title"]: entry for entry in report["moments"]}
        self.assertEqual(moments["Idle TC estimado en Feudal"]["evidence"], "estimated")
        self.assertNotIn("Idle TC estimado en Oscura", moments)
        self.assertNotIn("Rendición", moments)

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


class CoachRulesTests(unittest.TestCase):
    """Tablas de reglas del Coach: identificadores, edades de desbloqueo y redacción de mejoras."""

    def test_rule_ids_match_reference_dataset(self):
        from rtslab.knowledge import refdata
        from api.coach_rules import COUNTER_UNITS, TECH_IDS
        for ident in {ident for options in COUNTER_UNITS.values() for ident in options}:
            self.assertIsInstance(ident, int)
            self.assertNotEqual(refdata.obj(ident), f"unit_{ident}")
        for name, ident in TECH_IDS.items():
            self.assertEqual(refdata.tech_id(name), ident)

    def test_militia_upgrade_is_an_order_not_a_confirmation(self):
        from api.coach import Orders
        p = Orders(1, "Demo Azul", "Franks")
        p.techs["Man-at-Arms"] = SimpleNamespace(t_s=700.0)  # type: ignore[assignment]
        note = p.upgrade_note("Línea de milicia", 800.0)
        self.assertIn("Man-at-Arms en el 11:40", note)
        self.assertIn("Nuestro motor actual no puede confirmar de forma fiable si estaban activas", note)
        self.assertEqual(p.upgrade_note("Línea de milicia", 600.0), "")
        self.assertEqual(p.upgrade_note("Arqueros", 800.0), "")
