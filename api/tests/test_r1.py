import base64
import hashlib
import json
import logging
import time
import unittest
import zlib
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient
from pydantic import ValidationError

from api.adapter import IDLE_NOTE, adapt
from api.findings import findings
from api.main import create_app
from api.repo import SQLiteRepository, Work
from api.schemas import MatchAnalysis, PackedAnalysis, StoredAnalysis
from api.settings import OUTPUT_LIMIT, Settings
from api.tests.fixtures import SEEDS, engine_replay, engine_tables, recording, synthetic_result
from api.transport import decode_result, encode_result
from api.version import signature
from api.views import ORDERS_NOTE


def replay_with_events(res):
    return dict(meta=res["meta"], players=res["players"],
                events=res["timeline_extra"] + [dict(player=1, t_ms=40_000, action="MOVE", p={"chat": SEEDS[4]})])


class FindingsTests(unittest.TestCase):
    def test_findings_each_applies_and_each_optional_can_be_absent(self):
        res = synthetic_result()
        analysis = adapt(replay_with_events(res), "complete", res["tables"]).analysis
        by_id = {r.id: r for r in findings(analysis)}
        self.assertEqual(set(by_id), {
            "age_arrival_feudal", "age_arrival_castle", "age_arrival_imperial", "first_military_order",
            "villagers_by_10", "houses_ordered", "commands_per_min", "idle_tc_peak", "military_composition",
            "military_techs", "market_use", "unavailable_scope",
        })
        self.assertIn("13 s antes", by_id["age_arrival_feudal"].detail)
        self.assertIn("a la vez", by_id["age_arrival_castle"].detail)
        self.assertEqual(by_id["age_arrival_imperial"].players, [2])
        self.assertIn("12 s antes", by_id["first_military_order"].detail)
        self.assertEqual(by_id["villagers_by_10"].values[1].metric.value, "2 o 4")
        self.assertEqual(by_id["houses_ordered"].values[0].metric.value, 1)
        commands = by_id["commands_per_min"]
        self.assertEqual(commands.title, "Comandos por minuto")
        self.assertRegex(commands.detail, r"^Jugador 1 \(\d+,\d+\) y Jugador 2 \(\d+,\d+\)\.$")
        self.assertIn("No es eAPM", commands.limitation or "")
        self.assertNotIn("eAPM", commands.detail)
        self.assertEqual(by_id["first_military_order"].limitation, ORDERS_NOTE)
        self.assertEqual(by_id["idle_tc_peak"].limitation,
                         IDLE_NOTE + " Las estimaciones no son comparables entre participantes.")
        self.assertEqual(by_id["idle_tc_peak"].evidence, "estimated")
        self.assertEqual(by_id["idle_tc_peak"].values[0].metric.value, 50.0)
        self.assertIn("Archer (4 o 7)", by_id["military_composition"].detail)
        self.assertIn("Compras (1) y ventas (1)", by_id["market_use"].detail)
        self.assertEqual(by_id["military_techs"].values[-1].metric.value, 1)
        self.assertEqual(by_id["unavailable_scope"].detail, "")
        self.assertTrue(by_id["unavailable_scope"].limitation)
        for finding in by_id.values():
            self.assertNotIn(finding.title.lower(), finding.detail.lower())
            if finding.limitation:
                self.assertNotIn(finding.limitation, finding.detail)
            raw = finding.model_dump_json().lower()
            self.assertNotRegex(raw, r"\b(mejor|peor|error|deberías|debes|tú|cota|mínimo)\b|subestim")
        age = analysis.age_ups[0]
        self.assertEqual((age.queue_wait_s.value, age.implied_speed.value), (2.5, .98))
        self.assertTrue(all(row.idle_s.evidence == "estimated" for row in analysis.idle_tc
                            if row.idle_s.value is not None))
        self.assertTrue(all(row.note == IDLE_NOTE for row in analysis.idle_tc))
        self.assertIn(IDLE_NOTE, [item.text for item in analysis.limitations])
        self.assertEqual({row.batch_exponent for row in analysis.technical.idle_sensitivity}, {.8})

        absent = adapt(engine_replay("complete"), "complete", {}).analysis
        self.assertEqual([r.id for r in findings(absent)], ["unavailable_scope"])
        self.assertEqual(findings(absent)[0].kind, "limitation")
        self.assertEqual(absent.age_ups, [])
        self.assertIsNone(absent.economy.market)
        self.assertFalse(absent.military.units)
        self.assertFalse(absent.activity.per_minute)
        cpm = absent.activity.commands_per_min[1]
        self.assertEqual((cpm.value, cpm.evidence), (None, "unknown"))
        self.assertTrue(cpm.note)

    def test_duel_and_single_resign_are_both_needed_for_winner(self):
        for mode, resigns, commands, winner, expected in (
            ("ranked_1v1", [1], [1], 2, 2),
            ("ranked_1v1", [], [], 2, None),
            ("ranked_1v1", [1, 2], [1, 2], 2, None),
            ("ranked_1v1", [1], [1, 1], 2, None),
            ("ranked_1v1", [1], [1], None, None),
            ("desconocido", [1], [1], 2, None),
        ):
            with self.subTest(mode=mode, resigns=resigns, commands=commands, winner=winner):
                res = synthetic_result()
                res["meta"].update(mode=mode, winner=winner, resigned=resigns, my_result=SEEDS[5])
                res["timeline_extra"] = [dict(player=n, t_ms=500_000, action="RESIGN") for n in commands]
                analysis = adapt(replay_with_events(res), "complete", res["tables"]).analysis
                self.assertEqual(analysis.result.winner, expected)
                self.assertEqual(analysis.result.evidence, "reconstructed" if expected else "unknown")
                self.assertEqual(analysis.header.duel_confirmed, mode == "ranked_1v1")
                self.assertNotIn("my_result", analysis.model_dump_json())
                if mode != "ranked_1v1":
                    self.assertFalse(any("antes que" in row.detail or "a la vez" in row.detail
                                         for row in findings(analysis)))
                self.assertEqual(analysis.economy.market, {})

    def test_optional_findings_require_their_own_data(self):
        for missing, suppressed in (
            ("age_ups", {"age_arrival_feudal", "age_arrival_castle", "age_arrival_imperial"}),
            ("production_orders", {"first_military_order", "villagers_by_10", "military_composition"}),
            ("build_order", {"houses_ordered"}),
            ("idle_tc", {"idle_tc_peak"}),
            ("research_orders", {"military_techs"}),
            ("timeline_extra", {"market_use"}),
            ("events", {"commands_per_min"}),
        ):
            with self.subTest(missing=missing):
                res = synthetic_result()
                res["tables"].pop(missing, None)
                if missing == "timeline_extra":
                    res["timeline_extra"] = []
                replay = replay_with_events(res)
                if missing == "events":
                    replay.pop("events")
                ids = {r.id for r in findings(adapt(replay, "complete", res["tables"]).analysis)}
                self.assertFalse(ids & suppressed)
                self.assertIn("unavailable_scope", ids)

    def test_extra_fields_fail_in_child_and_public_schema(self):
        analysis = adapt(engine_replay("complete"), "complete", {})
        child = analysis.model_dump(mode="json")
        child["participants"][0]["file"] = SEEDS[2]
        with self.assertRaises(ValidationError):
            decode_result(json.dumps(child).encode())
        with self.assertRaises(ValidationError):
            StoredAnalysis.model_validate({**analysis.analysis.model_dump(), "file": SEEDS[2]})

    def test_child_compression_roundtrip_and_expansion_cap(self):
        result = adapt(engine_replay("complete"), "complete", engine_tables())
        packed = encode_result(result, 5_000)
        self.assertLess(len(packed), 5_000)
        self.assertIn(b'"compressed"', packed)
        self.assertEqual(decode_result(packed), result)
        bomb = base64.b64encode(zlib.compress(b"x" * 4096)).decode("ascii")
        with patch("api.transport.MAX_UNPACKED", 1024), self.assertRaises(ValueError):
            decode_result(PackedAnalysis(compressed=bomb).model_dump_json().encode())


class R1RoutesTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.path = self.root / "web.sqlite3"
        self.repo = SQLiteRepository(self.path)

    def client(self, *, runner=None, start_worker=False):
        options = {"runner": runner} if runner else {}
        return TestClient(create_app(Settings(data_dir=self.root, catalog_dir=self.root / "catalog",
                                             start_worker=start_worker), **options))

    def save(self, replay, tables, *, suffix=""):
        result = adapt(replay, "complete", tables)
        sha = hashlib.sha256(("synthetic" + suffix).encode()).hexdigest()
        mid = self.repo.save_match(Work("test", sha, signature(), 1), result)
        return f"/api/matches/{mid}"

    def test_profile_recognition_manual_override_and_privacy(self):
        own = SEEDS[1]
        other = str(int(own) - 1)
        replay = engine_replay("complete")
        replay["players"].append(dict(replay["players"][0], number=2, profile_id=int(other)))
        single = self.save(replay, engine_tables())
        replay["players"][1]["profile_id"] = int(own)
        double = self.save(replay, engine_tables(), suffix="double")
        replay["players"][0]["profile_id"] = int(other)
        replay["players"][1]["profile_id"] = int(other)
        no_match = self.save(replay, engine_tables(), suffix="no-match")

        records = []
        class Capture(logging.Handler):
            def emit(self, record):
                records.append(record.getMessage())
        handler = Capture()
        logger = logging.getLogger()
        logger.addHandler(handler)
        self.addCleanup(logger.removeHandler, handler)

        with self.client() as client:
            def request(method, route, **kwargs):
                r = client.request(method, route, **kwargs)
                self.assertNotIn(own, r.text)
                self.assertNotIn(other, r.text)
                return r

            def identity(path):
                payload = request("GET", path).json()["identity"]
                self.assertIsNone(payload.pop("recorder"))
                self.assertEqual(payload.pop("recorder_evidence"), "observed")
                return payload

            self.assertEqual(request("GET", "/api/profile").json(), {"configured": False, "masked": None, "remembered": False})
            self.assertEqual(identity(single), {
                "state": "unknown", "me": None, "note": "Elige tu participante.",
            })
            self.assertNotIn(own.encode(), self.path.read_bytes())
            self.assertEqual(request("PUT", "/api/profile", json={"profile_id": own}).json(),
                             {"configured": True, "masked": "…" + own[-3:], "remembered": False})
            with self.repo.connect() as db:
                self.assertEqual(db.execute("SELECT key FROM settings WHERE value = ?", (own,)).fetchone()[0],
                                 "profile_id")
                for table in ("participants", "matches", "build_order", "identity_overrides"):
                    table_rows = [dict(r) for r in db.execute(f"SELECT * FROM {table}")]
                    self.assertNotIn(own, str(table_rows))
                    self.assertNotIn(other, str(table_rows))
            self.assertEqual(identity(single), {"state": "profile", "me": 1, "note": None})
            self.assertEqual(identity(double),
                             {"state": "unknown", "me": None, "note": "Más de un participante coincide."})
            self.assertEqual(identity(no_match),
                             {"state": "unknown", "me": None, "note": "Tu perfil no aparece en esta partida."})
            route = single + "/identity"
            self.assertEqual(request("PUT", route, json={"player": 2}).json()["state"], "manual")
            self.assertEqual(identity(single), {"state": "manual", "me": 2, "note": None})
            self.assertEqual(request("PUT", route, json={"player": None}).json()["state"], "profile")
            for value in (3, "1", True):
                invalid = request("PUT", route, json={"player": value})
                self.assertEqual((invalid.status_code, invalid.json()["error"]["code"]), (422, "bad_request"))
            for value in ("", "1234567890123", "１２３", "123\n", int(own), own + " "):
                invalid = request("PUT", "/api/profile", json={"profile_id": value})
                self.assertEqual(invalid.status_code, 422)
            self.assertEqual(request("DELETE", "/api/profile").status_code, 204)
            self.assertEqual(request("GET", single).json()["identity"]["state"], "unknown")
            self.assertEqual(request("PUT", "/api/profile", json={"profile_id": "1"}).json()["masked"], "…")
            self.assertEqual(request("DELETE", "/api/profile").status_code, 204)

        self.assertNotIn(own.encode(), self.path.read_bytes())
        self.assertNotIn(other.encode(), self.path.read_bytes())
        self.assertNotIn(own, "\n".join(records))
        self.assertNotIn(other, "\n".join(records))
        with self.repo.connect() as db:
            rows = db.execute("SELECT number, id_hash FROM participants ORDER BY match_id, number").fetchall()
            stored_salt = db.execute("SELECT value FROM settings WHERE key = 'participant_salt'").fetchone()[0]
            self.assertEqual(len(bytes.fromhex(stored_salt)), 32)
            self.assertEqual(len(rows), 6)
            self.assertEqual(len({row[1] for row in rows}), 2)
            for row in rows:
                self.assertRegex(row[1], r"^[0-9a-f]{64}$")

    def test_mutating_routes_check_origin_and_allow_cors_preflight(self):
        path = self.save(engine_replay("complete"), engine_tables())
        with self.client() as client:
            for method, route, data in (
                ("PUT", "/api/profile", {"profile_id": "1"}),
                ("DELETE", "/api/profile", None),
                ("PUT", path + "/identity", {"player": 1}),
            ):
                foreign = client.request(method, route, json=data, headers={"Origin": "https://other.invalid"})
                self.assertEqual(foreign.status_code, 400)
                self.assertNotIn("access-control-allow-origin", foreign.headers)
                preflight = client.options(route, headers={
                    "Origin": "http://localhost:3000", "Access-Control-Request-Method": method,
                })
                self.assertEqual(preflight.status_code, 200)
                self.assertEqual(preflight.headers["access-control-allow-origin"], "http://localhost:3000")
            self.assertFalse(client.get("/api/profile").json()["configured"])
            self.assertEqual(client.get(path).json()["identity"]["state"], "unknown")

    def test_v1_is_outdated_and_reupload_can_be_served(self):
        replay = recording()
        sha = hashlib.sha256(replay).hexdigest()
        mid = sha[:32]
        with self.repo.connect() as db:
            db.execute("INSERT INTO matches (match_id, sha, signature, result_json) VALUES (?, ?, ?, ?)",
                       (mid, sha, signature().split("/inv-", 1)[0] + "/1", '{"contract_version":"1"}'))
        calls = []
        def runner(*_args):
            calls.append(1)
            return adapt(engine_replay("complete"), "complete", engine_tables())
        route = "/api/matches/" + mid
        with self.client(runner=runner, start_worker=True) as client:
            legacy = client.get(route)
            self.assertEqual((legacy.status_code, legacy.json()["error"]["code"]), (409, "outdated_analysis"))
            self.assertEqual(client.get(route + "/build-order").status_code, 409)
            upload = client.post("/api/uploads", files={"file": ("synthetic.aoe2record", replay)})
            self.assertEqual(upload.status_code, 202)
            job_route = "/api/jobs/" + upload.json()["job_id"]
            job = {}
            for _ in range(100):
                job = client.get(job_route).json()
                if job["status"] in ("done", "failed"):
                    break
                time.sleep(.02)
            self.assertEqual(job["status"], "done", job)
            self.assertEqual(job["match_id"], mid)
            self.assertEqual(len(calls), 1)
            self.assertEqual(client.get(route).json()["contract_version"], "3")

    def test_pagination_and_response_budget(self):
        res = synthetic_result()
        res["meta"]["duration_ms"] = 2_700_000
        tables = res["tables"]
        for player in (1, 2):
            for seq in range(3_000):
                t_ms = seq * 880
                action = dict(player=player, seq=100 + seq, t_ms=t_ms)
                if seq % 3:
                    tables["production_orders"].append(dict(action, category="military_or_other", unit="Archer",
                                                             amount=2, building_ids=[100, 101]))
                    kind, label = "train", "Archer x2"
                else:
                    kind, label = "build", "House"
                tables["build_order"].append(dict(action, kind=kind, what=label, evidence="observed"))
        replay = replay_with_events(res)
        self.assertLess(len(encode_result(adapt(replay, "complete", tables), OUTPUT_LIMIT)), OUTPUT_LIMIT)
        route = self.save(replay, tables)
        with self.client() as client:
            start = time.perf_counter()
            response = client.get(route)
            elapsed = time.perf_counter() - start
            self.assertEqual(response.status_code, 200)
            self.assertLess(len(response.content), 2 * 1024 * 1024)
            self.assertLess(elapsed, .3, f"GET tardó {elapsed * 1000:.0f} ms")
            match = MatchAnalysis.model_validate_json(response.content)
            self.assertEqual(match.build_order_totals, {1: 3007, 2: 3005})
            self.assertNotIn("build_order", response.json())
            page = client.get(route + "/build-order", params={"player": 1, "offset": 500, "limit": 500}).json()
            self.assertEqual((page["total"], page["offset"], page["limit"], len(page["rows"])), (3007, 500, 500, 500))
            self.assertTrue(all(r["player"] == 1 for r in page["rows"]))
            self.assertEqual([r["t_s"] for r in page["rows"]], sorted(r["t_s"] for r in page["rows"]))
            quantities = {(r["qty_total"], r["qty_per_building"]) for r in page["rows"]}
            self.assertEqual(quantities, {(1, 1), (2, 4), (None, None)})
            empty = client.get(route + "/build-order", params={"player": 9}).json()
            self.assertEqual((empty["total"], empty["rows"]), (0, []))
            tail = client.get(route + "/build-order", params={"offset": 6011}).json()
            self.assertEqual((tail["total"], len(tail["rows"])), (6012, 1))
            self.assertEqual(client.get(route + "/build-order", params={"limit": 501}).status_code, 422)

