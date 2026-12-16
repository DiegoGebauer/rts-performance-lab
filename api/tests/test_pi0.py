import json
import os
import sqlite3
import zlib
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient
from rtslab.analysis import game_state_v3, tactical, threat
from rtslab.analysis.review import review
from rtslab.knowledge import catalog as knowledge
from rtslab.knowledge.catalog import Catalog
from rtslab.metrics.metrics import orders as observed_orders

from api.adapter import adapt
from api.capabilities import Checks, capabilities
from api.catalogs import engine_catalog
from api.engine_child import compute_engine, production_projection, tactical_projection
from api.engine_schemas import ENGINE_OUTPUTS, Engine, EngineOutput
from api.investment import order_rows
from api.main import create_app
from api.repo import SCHEMA, SQLiteRepository
from api.review import mark_net_unit_orders
from api.sandbox import run_engine
from api.settings import OUTPUT_LIMIT, Settings
from api.transport import MAX_ENGINE_PAYLOAD
from api.version import EngineIdentity, engine_identities, signature

from .fixtures import DEMO_BLUE, SEEDS, complete_recording, engine_replay, engine_tables, recording

ROUTES: dict[Engine, str] = {"spatial": "map", "tactical": "tactical", "production": "production"}
BUILD = 188329
CHECKS: Checks = {(BUILD, 68.9): {"E1", "E2", "P1-B", "P1-C", "P1-D"}}


def fake_engine(engine: Engine, *_args) -> EngineOutput:
    data = {
        "spatial": dict(terrain=dict(dimension=1, terrain=[8], elevation=[3], evidence="reconstructed")),
        "tactical": dict(destinations=[]),
        "production": dict(producers=[], cancel_slots="unit"),
    }
    return ENGINE_OUTPUTS[engine].model_validate(dict(status="ok", reason=None, start="town_center",
                                                     catalog_id=None, limitations=["catalog_unavailable"],
                                                     data=data[engine]))


def activate_catalog(root: Path, generation: str) -> Path:
    folder = root / "knowledge" / str(BUILD) / generation
    data = dict(schema=4, build=BUILD, entities={kind: {} for kind in knowledge.KINDS},
                objects={}, stats={}, civ_texts={}, modifiers={})
    knowledge.publish(folder, data, dict(source="synthetic", commit=generation * 40))
    active = folder.parent / "active.json"
    knowledge.atomic_json(active, knowledge.pointer(folder))
    return active


class EngineAPITests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.analysis_calls = []
        self.engine_calls: list[Engine] = []

    def analyse(self, *_args):
        self.analysis_calls.append(True)
        return adapt(engine_replay("complete"), "complete", engine_tables())

    def engine(self, engine: Engine, *args) -> EngineOutput:
        self.engine_calls.append(engine)
        return fake_engine(engine, *args)

    def engine_with_catalog(self, engine: Engine, source: Path, folder: Path, settings: Settings) -> EngineOutput:
        result = self.engine(engine, source, folder, settings)
        catalog = engine_catalog(engine, BUILD, settings.catalog_dir)
        return result.model_copy(update={"catalog_id": catalog.id if catalog is not None else None})

    def setup_app(self, *, runner=None, engine_runner=None, folder="web", **config):
        settings = Settings(data_dir=self.root / folder, catalog_dir=self.root / "catalog",
                            start_worker=False, **config)
        app = create_app(settings, runner=runner or self.analyse, engine_runner=engine_runner or self.engine)
        return app, TestClient(app)

    def upload(self, client):
        return client.post("/api/uploads", files={"file": ("synthetic.aoe2record", recording())})

    def finish(self, app, client, response):
        self.assertEqual(response.status_code, 202)
        job_id = response.json()["job_id"]
        repo = app.state.repo
        work = repo.claim_next()
        self.assertEqual(work.job_id, job_id)
        source = app.state.worker.settings.uploads / job_id
        original = repo.finish_job

        def finish_before_delete(*args, **kwargs):
            self.assertTrue(source.is_file())
            return original(*args, **kwargs)

        with patch.object(repo, "finish_job", side_effect=finish_before_delete) as finish:
            app.state.worker.process(work)
            finish.assert_called_once()
        job = client.get(f"/api/jobs/{job_id}").raise_for_status().json()
        self.assertEqual((job["status"], job["error"]), ("done", None))
        self.assertEqual(list(source.parent.iterdir()), [])
        self.assertEqual(list(app.state.worker.settings.tmp.iterdir()), [])
        return "/api/matches/" + job["match_id"]

    def test_unit_cancellations_gates_identity_and_coach(self):
        self.assertEqual(engine_identities()["production"], EngineIdentity(4, "queues/3+bounds/3+unit-orders/2", 3))
        replay, _, _, initial, catalog = projection_fixture()
        for row in replay["events"][2:]:
            row["seq"] += 1
        cancel = dict(seq=3, t_ms=500, action="SPECIAL", player=1, p={})
        replay["events"].insert(2, cancel)
        queue = dict(status="ok", actions=len(replay["events"]), layout_mismatch={}, by_seq={
            2: dict(action="DE_QUEUE", player=1, queue=dict(unit_id=83, amount=2, building_type=109, building_ids=[90])),
            3: dict(action="SPECIAL", object_ids=[90], cancel=dict(building_ids=[90], player=1, slot=1, extend=True)),
        })
        with patch("rtslab.ingest.queue_commands.read", return_value=queue):
            production, _, _ = production_projection(self.root, replay, initial, catalog)
        self.assertEqual(production.cancel_slots, "unit")
        orders = order_rows(*observed_orders(replay), {1, 2})
        assert production.order_removals is not None
        removal, = production.order_removals
        order = next(row for row in orders if row["kind"] == "unit")
        self.assertEqual((order["seq"], order["t_ms"], order["player"], order["id"], order["amount"]),
                         (removal.seq, removal.t_ms, removal.player, removal.unit_id, removal.amount))
        self.assertEqual(removal.removed, 1)

        def analyse(*_args):
            return adapt(replay, "complete", engine_tables(), investment_orders=orders)

        def engine(engine: Engine, *_args) -> EngineOutput:
            if engine != "production":
                return fake_engine(engine)
            return ENGINE_OUTPUTS[engine].model_validate(dict(status="ok", reason=None, start="town_center",
                catalog_id=catalog.id, limitations=[], data=production))

        app, client = self.setup_app(runner=analyse, engine_runner=engine)
        _, experimental = self.setup_app(experimental=True)
        checks: Checks = {(BUILD, 68.9): {"E1", "P1-B", "P1-C"}}
        with (client, patch("api.engine_views.engine_catalog", return_value=catalog),
              patch("api.capabilities.CHECKS", {})):
            match = self.finish(app, client, self.upload(client))
            endpoint = match + "/production"
            gated = client.get(endpoint).raise_for_status().json()
            self.assertEqual(gated["status"], "gated")
            self.assertTrue(all(value is None for value in gated["data"].values()))
            baseline = client.get(match).raise_for_status().json()["review"]
        with (experimental, patch("api.engine_views.engine_catalog", return_value=catalog),
              patch("api.capabilities.CHECKS", {})):
            self.assertEqual(json.dumps(experimental.get(match).raise_for_status().json()["review"]),
                             json.dumps(baseline))
            visible = experimental.get(endpoint).raise_for_status().json()["data"]
            cancellation, = visible["unit_orders"]["cancellations"]
            self.assertEqual(cancellation["name"], "Villager")
            self.assertTrue(cancellation["multiple_unverified"])
            self.assertEqual(cancellation["slot_semantics"], "unit")
            self.assertEqual(visible["unit_estimates"][0]["estimated_produced"]["value"], 1)
            self.assertNotIn("order_removals", visible)
            self.assertNotIn("cancel_slots", visible)

        with client, patch("api.engine_views.engine_catalog", return_value=catalog):
            with patch("api.capabilities.CHECKS", checks), patch("api.review.review", wraps=review) as coach:
                enabled = client.get(endpoint).raise_for_status().json()
                states = {entry["id"]: entry["state"] for entry in enabled["capabilities"]}
                self.assertEqual(states["production.ordered"], "enabled")
                self.assertEqual(states["production.estimates"], "gated")
                self.assertEqual(enabled["data"]["unit_orders"], visible["unit_orders"])
                self.assertIsNone(enabled["data"]["unit_estimates"])
                adjusted = client.get(match).raise_for_status().json()["review"]
                self.assertIn("orders_net_of_reconstructed_cancellations", adjusted["limits"])
                assert coach.call_args is not None
                fact_orders = coach.call_args.args[0]["orders"]
                self.assertEqual(next(row["amount"] for row in fact_orders if row["seq"] == removal.seq), 1)
            with app.state.repo.connect() as db:
                db.execute("""UPDATE engine_results
                              SET engine_version = 3, configuration = 'queues/2+bounds/3+unit-orders/1', payload_version = 2
                              WHERE engine = 'production'""")
            with patch("api.capabilities.CHECKS", checks):
                self.assertEqual(client.get(match).raise_for_status().json()["review"], baseline)
        with experimental:
            stale = experimental.get(endpoint).raise_for_status().json()
            self.assertEqual((stale["status"], stale["reason"]), ("not_computed", "reupload_required"))
            self.assertIsNone(stale["data"]["unit_orders"])

    def test_cache_stale_failed_and_disabled(self):
        app, client = self.setup_app()
        with client:
            match = self.finish(app, client, self.upload(client))
            self.assertEqual(self.engine_calls, list(ROUTES))
            self.assertEqual(self.upload(client).status_code, 200)
            for route in ROUTES.values():
                endpoint = f"{match}/{route}"
                body = client.get(endpoint).raise_for_status().json()
                self.assertEqual(body["status"], "gated")
                self.assertTrue(all(value is None for value in body["data"].values()))
                self.assertEqual({c["state"] for c in body["capabilities"]}, {"gated"})
                self.assertEqual(client.post(endpoint).status_code, 405)
                self.assertEqual(client.get(f"/api/matches/{'0' * 32}/{route}").status_code, 404)
                self.assertEqual(client.get(f"/api/matches/bad_id/{route}").status_code, 422)
            with app.state.repo.connect() as db:
                db.execute("UPDATE engine_results SET payload_version = 0 WHERE engine = 'spatial'")
                db.execute("""UPDATE engine_results
                              SET configuration = 'hostile_target/1+review/1', payload_version = 1
                              WHERE engine = 'tactical'""")
                db.execute("UPDATE engine_results SET status = 'failed' WHERE engine = 'production'")
            stale = client.get(match + "/map").json()
            self.assertEqual((stale["status"], stale["reason"]), ("not_computed", "reupload_required"))
            self.assertIsNone(stale["data"]["terrain"])
            stale_tactical = client.get(match + "/tactical").raise_for_status().json()
            self.assertEqual(engine_identities()["tactical"],
                             EngineIdentity(tactical.ALGORITHM_VERSION, "hostile_target/1+review/1+pi2/1", 2))
            self.assertEqual(stale_tactical["configuration"], "hostile_target/1+review/1+pi2/1")
            self.assertEqual((stale_tactical["status"], stale_tactical["reason"]),
                             ("not_computed", "reupload_required"))
            self.assertTrue(all(value is None for value in stale_tactical["data"].values()))
            with patch("api.engine_views.signature", return_value="older-or-newer"):
                error = client.get(match + "/map")
            self.assertEqual((error.status_code, error.json()["error"]["code"]), (409, "outdated_analysis"))
            self.engine_calls.clear()
            reupload = self.upload(client)
            self.assertEqual(self.upload(client).json()["job_id"], reupload.json()["job_id"])
            self.finish(app, client, reupload)
            self.assertEqual(self.engine_calls, list(ROUTES))
            self.assertEqual(self.analysis_calls, [True])
        off_app, off_client = self.setup_app(engines=False, folder="disabled")
        with off_client:
            match = self.finish(off_app, off_client, self.upload(off_client))
            initial = off_client.get(match + "/map").json()
            self.assertEqual((initial["status"], initial["reason"]), ("not_computed", "engines_disabled"))
            self.assertEqual(self.upload(off_client).status_code, 200)
            self.assertEqual(self.engine_calls, list(ROUTES))

    def test_each_engine_failure_is_isolated_in_a_real_child(self):
        cases = {
            "exception": ("raise RuntimeError('FAILURE_SENTINEL')", "engine_error"),
            "dead": ("import os; os._exit(42)", "engine_error"),
            "timeout": ("import time; time.sleep(20)", "engine_timeout"),
            "memory": ("allocation = bytearray(256 * 1024 * 1024)", "engine_memory"),
            "invalid": ("target.write_bytes(b'{invalid output}')", "engine_output"),
            "wire_size": (f"target.write_bytes(bytes({OUTPUT_LIMIT} + 1))", "engine_output"),
            "expanded_size": (
                "import base64, json, zlib\n"
                f"encoded = base64.b64encode(zlib.compress(bytes({MAX_ENGINE_PAYLOAD} + 1))).decode()\n"
                "target.write_text(json.dumps({'compressed': encoded}), encoding='utf8')",
                "engine_output",
            ),
        }
        for engine in ROUTES:
            for mode, (body, reason) in cases.items():
                with self.subTest(engine=engine, mode=mode):
                    path = self.root / "engine_stub.py"
                    path.write_text("from pathlib import Path\nimport sys\ntarget = Path(sys.argv[2])\n" + body,
                                    encoding="utf8")

                    def runner(name, *args):
                        return run_engine(name, *args, stub=path) if name == engine else fake_engine(name)

                    app, client = self.setup_app(engine_runner=runner, folder=f"{engine}-{mode}",
                                                 experimental=True, analysis_memory_mb=160, engine_timeout_s=1.5)
                    with client:
                        match = self.finish(app, client, self.upload(client))
                        self.assertEqual(client.get(match).status_code, 200)
                        with app.state.repo.connect() as db:
                            rows = db.execute("SELECT engine, status, reason, payload FROM engine_results").fetchall()
                            self.assertEqual(db.execute("SELECT attempts FROM jobs").fetchone()[0], 1)
                        self.assertEqual(len(rows), 3)
                        self.assertEqual([(r["status"], r["reason"]) for r in rows if r["engine"] == engine],
                                         [("failed", reason)])
                        for name, route in ROUTES.items():
                            response = client.get(f"{match}/{route}").raise_for_status()
                            desired = ("failed", reason) if name == engine else ("ok", None)
                            self.assertEqual((response.json()["status"], response.json()["reason"]), desired)
                            self.assertNotIn("FAILURE_SENTINEL", response.text)
                        self.assertIsNone(next(r["payload"] for r in rows if r["engine"] == engine))

    def test_child_cannot_open_sockets(self):
        path = self.root / "network_stub.py"
        wire = fake_engine("production").model_dump_json()
        path.write_text(
            "from pathlib import Path\nfrom socket import socket\nimport sys\n"
            "try:\n    socket()\nexcept PermissionError:\n"
            f"    Path(sys.argv[2]).write_text({wire!r}, encoding='utf8')\n"
            "else:\n    raise RuntimeError('socket opened')\n", encoding="utf8",
        )
        settings = Settings(data_dir=self.root, catalog_dir=self.root / "catalog")
        self.assertEqual(run_engine("production", self.root / "synthetic", self.root, settings, stub=path).status,
                         "ok")

    def test_complete_synthetic_recording_runs_the_three_engine_entry_points(self):
        app, client = self.setup_app(engine_runner=run_engine, experimental=True)
        with client:
            upload = client.post("/api/uploads", files={"file": ("synthetic.aoe2record", complete_recording())})
            match = self.finish(app, client, upload)
            expected = {"map": "unsupported", "tactical": "unsupported", "production": "ok"}
            for route, status in expected.items():
                body = client.get(f"{match}/{route}").raise_for_status().json()
                self.assertEqual(body["status"], status, route)

    def test_old_db_delete_trigger_and_storage_failure(self):
        app, client = self.setup_app()
        data_dir = self.root / "web"
        data_dir.mkdir()
        sha = "a" * 64
        with closing(sqlite3.connect(data_dir / "web.sqlite3")) as db, db:
            db.executescript(SCHEMA.split("CREATE TABLE IF NOT EXISTS engine_results", 1)[0])
            db.execute("INSERT INTO matches(match_id,sha,signature,result_json) VALUES (?,?,?,?)",
                       (sha[:32], sha, "old", "old-payload"))
        with client:
            repo: SQLiteRepository = app.state.repo
            save = repo.save_engine_result

            def save_with_failure(match_id, engine, analysis, output):
                if engine == "spatial":
                    raise sqlite3.OperationalError("STORAGE_SENTINEL")
                return save(match_id, engine, analysis, output)

            with (patch.object(repo, "save_engine_result", side_effect=save_with_failure),
                  self.assertLogs("api.worker") as logs):
                match = self.finish(app, client, self.upload(client))
            self.assertNotIn("STORAGE_SENTINEL", str(logs.output))
            self.assertEqual(client.get(match).status_code, 200)
            with repo.connect() as db:
                self.assertEqual(db.execute("SELECT result_json FROM matches WHERE sha = ?", (sha,)).fetchone()[0],
                                 "old-payload")
                mid = match.rsplit("/", 1)[1]
                self.assertEqual(db.execute("SELECT count(*) FROM engine_results").fetchone()[0], 2)
                db.execute("INSERT INTO matches(match_id,sha,signature,result_json) VALUES (?,?,?,?)",
                           (mid, "b" * 64, "old", "old-payload"))
                db.execute("DELETE FROM matches WHERE match_id = ? AND signature = ?", (mid, signature()))
                self.assertEqual(db.execute("SELECT count(*) FROM engine_results").fetchone()[0], 2)
                db.execute("DELETE FROM matches WHERE match_id = ?", (mid,))
                self.assertEqual(db.execute("SELECT count(*) FROM engine_results").fetchone()[0], 0)

    def test_incomplete_and_shutdown(self):
        incomplete = adapt(engine_replay("awaiting_end"), "awaiting_end", {})
        app, client = self.setup_app(runner=lambda *_: incomplete)
        with client:
            match = self.finish(app, client, self.upload(client))
            self.assertEqual(self.engine_calls, [])
            for route in ROUTES.values():
                body = client.get(f"{match}/{route}").json()
                self.assertEqual((body["status"], body["reason"]), ("unsupported", "incomplete_match"))

        def stop_after_spatial(engine, *args):
            self.assertEqual(engine, "spatial")
            app.state.worker.stopped.set()
            return self.engine(engine, *args)

        app, client = self.setup_app(engine_runner=stop_after_spatial, folder="stop", experimental=True)
        with client:
            match = self.finish(app, client, self.upload(client))
            self.assertEqual(self.engine_calls, ["spatial"])
            self.assertEqual(client.get(match + "/map").json()["status"], "ok")
            self.assertEqual(client.get(match + "/production").json()["status"], "not_computed")

    def test_engine_settings(self):
        with patch.dict(os.environ, {"RTSLAB_WEB_ENGINES": "0", "RTSLAB_WEB_EXPERIMENTAL": "1",
                                    "RTSLAB_WEB_ENGINE_TIMEOUT_S": "12"}):
            config = Settings.from_env()
        self.assertEqual((config.engines, config.experimental, config.engine_timeout_s), (False, True, 12))

    def test_active_catalog_activation_replacement_and_rollback_recompute_only_engines(self):
        app, client = self.setup_app(experimental=True, engine_runner=self.engine_with_catalog)
        with client:
            match = self.finish(app, client, self.upload(client))
            match_id = match.rsplit("/", 1)[1]
            repo = app.state.repo
            with repo.connect() as db:
                before = db.execute("SELECT signature, result_json FROM matches").fetchone()
            self.assertEqual(client.get(match + "/map").json()["status"], "ok")
            self.assertEqual(self.upload(client).status_code, 200)
            tactical_before = client.get(match + "/tactical").raise_for_status().json()
            self.assertIsNone(tactical_before["catalog_id"])
            root = self.root / "catalog"
            active = root / "knowledge" / str(BUILD) / "active.json"
            for generation in ("a", "b", None):
                with self.subTest(generation=generation):
                    if generation:
                        active = activate_catalog(root, generation)
                    else:
                        active.rename(active.with_suffix(".inactive"))
                    self.assertEqual(repo.pending_engines(match_id), ["spatial", "production"])
                    self.assertEqual(client.get(match + "/tactical").raise_for_status().json(), tactical_before)
                    for route in ("map", "production"):
                        stale = client.get(f"{match}/{route}").raise_for_status().json()
                        self.assertEqual((stale["status"], stale["reason"]), ("not_computed", "catalog_changed"))
                        self.assertTrue(all(value is None for value in stale["data"].values()))
                    with patch("api.capabilities.CHECKS", CHECKS):
                        stale_production = client.get(match + "/production").raise_for_status().json()
                        self.assertNotIn("enabled", {c["state"] for c in stale_production["capabilities"]})
                    self.engine_calls.clear()
                    self.assertEqual(self.finish(app, client, self.upload(client)), match)
                    self.assertEqual(self.engine_calls, ["spatial", "production"])
                    self.assertEqual(client.get(match + "/map").json()["status"], "ok")
                    self.assertEqual(self.upload(client).status_code, 200)
            with repo.connect() as db:
                self.assertEqual(db.execute("SELECT signature, result_json FROM matches").fetchone(), before)
            self.assertEqual(self.analysis_calls, [True])

    def test_legacy_tactical_catalog_result_is_invalidated_and_recomputed(self):
        app, client = self.setup_app(experimental=True, engine_runner=self.engine_with_catalog)
        activate_catalog(self.root / "catalog", "a")
        with client:
            match = self.finish(app, client, self.upload(client))
            match_id = match.rsplit("/", 1)[1]
            repo = app.state.repo
            catalog = engine_catalog("spatial", BUILD, self.root / "catalog")
            assert catalog is not None
            with repo.connect() as db:
                db.execute("UPDATE engine_results SET catalog_id = ? WHERE engine = 'tactical'", (catalog.id,))
            self.assertEqual(repo.pending_engines(match_id), ["tactical"])
            stale = client.get(match + "/tactical").raise_for_status().json()
            self.assertEqual((stale["status"], stale["reason"], stale["catalog_id"]),
                             ("not_computed", "catalog_changed", None))
            self.engine_calls.clear()
            self.assertEqual(self.finish(app, client, self.upload(client)), match)
            self.assertEqual(self.engine_calls, ["tactical"])
            self.assertEqual(repo.pending_engines(match_id), [])
            fresh = client.get(match + "/tactical").raise_for_status().json()
            self.assertEqual((fresh["status"], fresh["reason"], fresh["catalog_id"]), ("ok", None, None))

    def test_projected_results_keep_evidence_and_exclude_private_and_rejected_fields(self):
        replay, unit, queue, initial, catalog = projection_fixture()
        towers = [dict(seq=1, t_ms=100, player=1, building_id=79, point=[75.0, 75.0], end=None,
                       evidence="observed")]
        base = adapt(replay, "complete", {})
        app, client = self.setup_app(runner=lambda *_: base, experimental=True, engine_runner=lambda engine, source,
                                     _folder, settings: compute_engine(engine, replay, source, settings.catalog_dir))
        with (client,
              patch("api.engine_child.initial_objects.read", return_value=initial),
              patch("rtslab.ingest.start_positions.read",
                    return_value=dict(status="ok", positions={1: (10, 10), 2: (90, 90)})),
              patch("rtslab.ingest.unit_commands.read", return_value=unit),
              patch("rtslab.ingest.queue_commands.read", return_value=queue),
              patch("rtslab.ingest.terrain.read", return_value=dict(status="ok", dimension=120, terrain=[1] * (120**2),
                                                                    elevation=[0] * (120**2), evidence="reconstructed"))):
            root = self.root / "catalog"
            without: dict[Engine, EngineOutput] = {
                engine: compute_engine(engine, replay, self.root, root) for engine in ROUTES
            }
            for result in without.values():
                self.assertEqual(result.status, "ok")
                self.assertIsNone(result.catalog_id)
                self.assertIn("catalog_unavailable", result.limitations)
            knowledge.write(root, dict(schema=3, build=BUILD, entities={kind: {} for kind in knowledge.KINDS}),
                            knowledge.registry()[str(BUILD)])
            schema3, reason = knowledge.load(BUILD, root)
            self.assertEqual(reason, "ok")
            assert schema3 is not None
            self.assertEqual(schema3.schema, 3)
            for engine, baseline in without.items():
                with self.subTest(engine=engine):
                    self.assertEqual(compute_engine(engine, replay, self.root, root), baseline)

            activate_catalog(root, "a")
            with patch("api.engine_child.knowledge.load", return_value=(catalog, "ok")) as load:
                self.assertEqual(compute_engine("tactical", replay, self.root, root), without["tactical"])
                load.assert_not_called()
                match = self.finish(app, client, self.upload(client))
                self.assertEqual(load.call_count, 2)
                load.assert_called_with(BUILD, root)
                public = {route: client.get(f"{match}/{route}").raise_for_status().json() for route in ROUTES.values()}
                with patch("api.capabilities.CHECKS", CHECKS):
                    enabled = client.get(match + "/map").raise_for_status().json()["capabilities"]
                    self.assertEqual({c["state"] for c in enabled if c["id"] != "map.initial_resources"}, {"enabled"})
                    tactical_gates = client.get(match + "/tactical").raise_for_status().json()["capabilities"]
                    self.assertEqual({c["id"] for c in tactical_gates if c["state"] == "enabled"},
                                     {"tactical.destinations", "tactical.contact", "tactical.review_suggestions"})
                    production_gates = client.get(match + "/production").raise_for_status().json()["capabilities"]
                    self.assertEqual({c["id"] for c in production_gates if c["state"] == "enabled"},
                                     {"production.producers", "production.ordered", "production.population_capacity"})
            with app.state.repo.connect() as db:
                stored = [zlib.decompress(row["payload"]) for row in db.execute(
                    "SELECT payload FROM engine_results WHERE status = 'ok'")]
                self.assertEqual(len(stored), 3)
                self.assertEqual(db.execute("SELECT sum(payload_bytes) FROM engine_results").fetchone()[0],
                                 sum(map(len, stored)))

        for route, section in public.items():
            self.assertEqual(section["status"], "ok")
            self.assertEqual(section["catalog_id"], None if route == "tactical" else catalog.id)
            self.assertEqual({c["state"] for c in section["capabilities"]}, {"experimental"})
        spatial_data = public["map"]["data"]
        self.assertEqual(public["map"]["buildings"], [
            dict(building_id=79, name="Watch Tower", category="fortification", name_source="refdata"),
        ])
        self.assertEqual(spatial_data["terrain"]["dimension"], 120)
        self.assertEqual([row["player"] for row in spatial_data["town_centers"]], [1, 2])
        self.assertEqual(spatial_data["constructions"], towers)
        self.assertEqual(spatial_data["fortifications"][0]["nominal"],
                         {"range": 8.0, "min_range": 1.0, "evidence": "observed"})
        self.assertIsNone(spatial_data["fortifications"][0]["effective_range"])
        self.assertEqual([(obj["type"], obj["side"]) for obj in spatial_data["initial_resources"]], [("gold", "b")])

        tactical_data = public["tactical"]["data"]
        direct_t = tactical.build(replay, unit, initial, None, threat_table=threat.load_table())
        self.assertTrue(tactical_data["destinations"])
        self.assertTrue(tactical_data["groups"])
        self.assertTrue(tactical_data["contact"])
        self.assertEqual([r["order_seqs"] for r in tactical_data["contact"]],
                         [r["order_seqs"] for r in direct_t["variants"]["hostile_target/1"]["events"]])
        self.assertEqual(tactical_data["windows"], [])
        self.assertNotIn("windows_are_hypotheses", public["tactical"]["limitations"])
        suggestions = tactical_data["review_suggestions"]
        self.assertGreater(len(direct_t["review_moments"]), 5)
        self.assertEqual([r["rank"] for r in suggestions], [1, 2, 3, 4, 5])
        self.assertTrue(all(r["claim"] == "review_suggestion" for r in suggestions))

        production = public["production"]["data"]
        self.assertEqual(production["unit_orders"]["cancellations"], [])
        self.assertEqual(production["producers"][0]["orders"][0],
                         dict(seq=2, t_ms=200, kind="unit", id=83, ordered_id=83, amount=2, evidence="observed"))
        direct_p = game_state_v3.build(replay, catalog, initial, commands=queue)
        for series in production["ordered"]:
            for row in series["points"]:
                source = next(p for p in direct_p["production"]
                              if p["t_ms"] == row["t_ms"] and p["player"] == series["player"])
                self.assertEqual(row["villager"]["ordered"]["value"], source["groups"]["villager"]["ordered"]["value"])
                self.assertEqual(row["villager"]["ordered_max"]["value"],
                                 source["groups"]["villager"]["ordered_max"]["value"])
        self.assertTrue(all(not pt[k]["guaranteed"] for series in production["lower_bounds"]
                            for pt in series["points"] for k in ("units", "villagers")))
        p1_estimates = next(s["points"] for s in production["estimates"] if s["player"] == 1)
        self.assertTrue(any(pt["t_ms"] % 1 and pt["villager"]["value"] > 0 for pt in p1_estimates))
        combined = json.dumps(public) + "".join(payload.decode("utf8") for payload in stored)
        for marker in (*SEEDS, DEMO_BLUE, '"entities"', '"moments"', '"review_moments"',
                       '"population_alive"', '"economic_pressure_candidate"'):
            self.assertNotIn(marker, combined)
        self.assertEqual({p.name for p in (self.root / "web").iterdir()},
                         {"tmp", "uploads", "worker.lock", "web.sqlite3"})
        _app, default = self.setup_app()
        with (default, patch("api.capabilities.CHECKS", CHECKS),
              patch("api.catalogs.knowledge.load", return_value=(catalog, "ok"))):
            allowed = default.get(match + "/map").raise_for_status().json()
            self.assertIsNotNone(allowed["data"]["terrain"])
            self.assertIsNone(allowed["data"]["initial_resources"])

    def test_tactical_windows_and_building_links_are_experimental(self):
        replay, unit, _queue, initial, _catalog = projection_fixture(tactical_links=True)
        direct = tactical.build(replay, unit, initial, None, threat_table=threat.load_table())
        with (patch("api.engine_child.initial_objects.read", return_value=initial),
              patch("rtslab.ingest.unit_commands.read", return_value=unit)):
            output = compute_engine("tactical", replay, self.root, self.root / "catalog")
        app, client = self.setup_app(experimental=True, engine_runner=lambda engine, *_:
                                     output if engine == "tactical" else fake_engine(engine))
        with client, patch("api.capabilities.CHECKS", CHECKS):
            match = self.finish(app, client, self.upload(client))
            public = client.get(match + "/tactical").raise_for_status().json()
        self.assertEqual(public["status"], "ok")
        self.assertIn("windows_are_hypotheses", public["limitations"])
        data = public["data"]
        orders = {r["seq"]: r for r in direct["orders"]}
        destinations = {r["seq"]: r for r in data["destinations"]}
        self.assertEqual(orders.keys(), destinations.keys())
        for seq, source in orders.items():
            for field in ("target_id", "target_class", "signals", "evidence"):
                self.assertEqual(destinations[seq][field], source[field])
        by_time = {r["t_ms"]: r for r in destinations.values()}
        tc = by_time[452_000]
        self.assertEqual((tc["target_id"], tc["target_class"], tc["targets_initial_town_center"]),
                         (91, "enemy_building", True))
        self.assertEqual(tc["near_building"], dict(seq=None, initial_town_center=True, building_id=109,
                                                   distance_tiles=0.0, evidence="estimated"))
        build_seq = next(r["seq"] for r in direct["buildings"] if r["player"] == 2)
        self.assertEqual(by_time[453_000]["near_building"],
                         dict(seq=build_seq, initial_town_center=False, building_id=70,
                              distance_tiles=10.0, evidence="estimated"))
        self.assertGreater(orders[by_time[454_000]["seq"]]["nearest_enemy_building"]["distance"], 10)
        self.assertIsNone(by_time[454_000]["near_building"])
        self.assertIsNone(by_time[454_000]["targets_initial_town_center"])
        self.assertIs(by_time[457_000]["targets_initial_town_center"], False)
        self.assertIsNone(by_time[458_000]["targets_initial_town_center"])

        contacts = direct["variants"][tactical.CONTACT_SIGNAL]["events"]
        self.assertEqual([r["id"] for r in data["contact"]], [r["id"] for r in contacts])
        for projected, source in zip(data["contact"], contacts):
            for field in ("supporting", "contradicting", "zone"):
                self.assertEqual(projected[field], source[field])
            self.assertEqual(projected["targets"], [dict(id=r["id"], target_class=r["classification"])
                                                    for r in source["target"]])
        hypotheses = sorted((r for r in direct["events"] if r["claim"] == "hypothesis"),
                            key=lambda r: (r["start_ms"], r["end_ms"], r["player"], r["type"]))
        windows = data["windows"]
        self.assertTrue(windows)
        self.assertEqual([r["id"] for r in windows], [r["id"] for r in hypotheses])
        for window, source in zip(windows, hypotheses):
            self.assertEqual((window["claim"], window["validation"]), ("hypothesis", "not_validated"))
            for field in ("type", "player", "start_ms", "end_ms", "zone", "order_seqs",
                          "supporting", "contradicting", "evidence"):
                self.assertEqual(window[field], source[field])
            self.assertEqual(window["point"], list(source["point"]))
            self.assertEqual(window["t_ms"], source["start_ms"])
            self.assertEqual(window["seq"], source["order_seqs"][0])
            self.assertEqual(window["related_seqs"], source.get("related_seqs", []))
            self.assertEqual(window["related_player"], source.get("related_player"))
            self.assertTrue(set(window["order_seqs"]) <= destinations.keys())
        self.assertTrue(any(by_time[453_000]["seq"] in w["order_seqs"] for w in windows))
        self.assertFalse(any(by_time[453_000]["seq"] in c["order_seqs"] for c in contacts))

        _, default = self.setup_app(experimental=False)
        with default:
            gated = default.get(match + "/tactical").raise_for_status().json()
            self.assertEqual(gated["status"], "gated")
            self.assertTrue(all(value is None for value in gated["data"].values()))
            with patch("api.capabilities.CHECKS", CHECKS):
                partial = default.get(match + "/tactical").raise_for_status().json()
        self.assertEqual(partial["status"], "ok")
        self.assertIsNone(partial["data"]["windows"])
        self.assertNotIn("windows_are_hypotheses", partial["limitations"])
        self.assertEqual(partial["data"]["contact"], data["contact"])
        self.assertEqual(partial["data"]["destinations"], [
            dict(row, near_building=None, targets_initial_town_center=None) for row in data["destinations"]
        ])
        for capability in ("tactical.building_links", "tactical.windows"):
            for response, state in ((public, "experimental"), (partial, "gated")):
                self.assertIn(dict(id=capability, state=state), response["capabilities"])


def projection_fixture(*, tactical_links=False):
    replay = engine_replay("complete", with_events=True)
    replay["players"].append(dict(number=2, name=SEEDS[0], profile_id=None, civ="Britons"))
    tower = dict(building_id=79, x=75, y=75)
    queued = dict(unit_id=83, amount=2, building_type=109)
    rows = [
        dict(action="BUILD", t_ms=100, ids=[33], **tower),
        dict(action="DE_QUEUE", t_ms=200, ids=[90], **queued),
        *[dict(action="ORDER", t_ms=t, ids=[10], x=88, y=89, target_id=21) for t in range(30_000, 450_001, 60_000)],
    ]
    if tactical_links:
        rows.extend([
            dict(action="BUILD", t_ms=451_000, ids=[31], building_id=70, x=50, y=50, player=2),
            dict(action="ORDER", t_ms=452_000, ids=[10], x=90, y=90, target_id=91),
            dict(action="MOVE", t_ms=453_000, ids=[10], x=56, y=58),
            dict(action="MOVE", t_ms=454_000, ids=[10], x=56, y=59),
            dict(action="MOVE", t_ms=455_000, ids=[10], x=56, y=58),
            dict(action="MOVE", t_ms=456_000, ids=[10], x=10, y=10),
            dict(action="ORDER", t_ms=457_000, ids=[10], x=10, y=10, target_id=90),
            dict(action="ORDER", t_ms=458_000, ids=[10], x=10, y=10, target_id=999),
        ])
    replay["meta"]["duration_ms"] = 480_000
    events = replay["events"]
    full = {}
    for seq, row in enumerate(rows, 1):
        player = row.get("player", 1)
        payload = {k: v for k, v in row.items() if k not in ("action", "t_ms", "ids", "player")}
        payload["object_ids"] = row["ids"]
        events.append(dict(seq=seq, t_ms=row["t_ms"], action=row["action"], player=player, p=payload))
        full[seq] = dict(row, seq=seq, player=player, ids_source="explicit")
    unit = dict(status="ok", actions=len(rows), by_seq=full, layout_mismatch={})
    raw_queue = dict(queued, building_ids=[90])
    queue = dict(status="ok", actions=len(rows),
                 by_seq={2: dict(action="DE_QUEUE", player=1, queue=raw_queue)}, layout_mismatch={})
    full[2]["queue"] = raw_queue

    def obj(instance_id, owner, object_id, class_id, category, x, y):
        return dict(instance_id=instance_id, object_id=object_id, owner=owner, class_id=class_id,
                    category=category, x=x, y=y)

    initial = dict(status="ok", map_size=120, start="town_center", validation="synthetic", objects=[
        obj(90, 1, 109, 80, "town_center", 10, 10), obj(91, 2, 109, 80, "town_center", 90, 90),
        obj(10, 1, 448, 70, "unknown", 10, 10), obj(21, 2, 83, 70, "villager", 88, 89),
        obj(22, 0, 66, 30, "gold", 87, 90),
    ])
    catalog = Catalog(
        dict(build=BUILD, entities={"unit": {"83": {"time_s": 25.0005}}, "tech": {}, "building": {"79": {}, "109": {}}},
             objects={}, stats={"building": {"79": {"range": 8, "min_range": 1}}}),
        dict(source="fixture", commit="1" * 40, schema=4, catalog_sha256="2" * 64), {},
    )
    return replay, unit, queue, initial, catalog


class ProjectionTests(TestCase):
    def test_tactical_contact_preserves_missing_hostile_target_signal(self):
        replay, unit, _queue, initial, _catalog = projection_fixture(tactical_links=True)
        report = tactical.build(replay, unit, initial)
        source = next(r for r in report["events"] if r["type"] == "contact_candidate"
                      and "no_identified_hostile_target" in r["contradicting"])
        report["variants"][tactical.CONTACT_SIGNAL]["events"] = [source]
        with (patch("rtslab.analysis.tactical.build", return_value=report),
              patch("rtslab.ingest.unit_commands.read", return_value=unit)):
            data, reason, _limitations = tactical_projection(Path("synthetic"), replay, initial, None)
        self.assertIsNone(reason)
        assert data.contact is not None
        self.assertEqual(len(data.contact), 1)
        contact = data.contact[0]
        self.assertEqual(contact.targets, [])
        self.assertEqual(contact.contradicting, source["contradicting"])
        self.assertEqual(contact.supporting, source["supporting"])
        self.assertEqual(contact.zone, "intermediate")

    def test_coach_unit_order_findings_and_linked_recommendations_are_reconstructed(self):
        report = dict(limits=[], findings=[
            dict(id="finding.line_upgrade_on_time", params={}, evidence="observed"),
            dict(id="recommendation.review_window", params={"finding_id": "finding.age_window"}, evidence="observed"),
            dict(id="finding.age_timing", params={}, evidence="observed"),
        ])
        mark_net_unit_orders(report, entries_removed=True)
        self.assertEqual([finding["evidence"] for finding in report["findings"]],
                         ["reconstructed", "reconstructed", "observed"])

    def test_check_registry_and_nomad(self):
        for engine in ROUTES:
            with self.subTest(engine=engine):
                catalog = engine == "production"
                default = capabilities(engine, BUILD, 68.9, None, catalog=catalog, experimental=False)
                self.assertEqual({gate.state for gate in default}, {"gated"})
                registered = capabilities(engine, BUILD, 68.9, None, catalog=catalog, experimental=True,
                                          checks=CHECKS)
                self.assertIn("enabled", {gate.state for gate in registered})
                self.assertIn("experimental", {gate.state for gate in registered})
                unknown = capabilities(engine, None, 67.2, None, catalog=catalog, experimental=False, checks=CHECKS)
                self.assertEqual({gate.state for gate in unknown}, {"gated"})
                nomad = capabilities(engine, BUILD, 68.9, "nomad", catalog=catalog, experimental=False,
                                     checks=CHECKS)
                self.assertEqual("enabled" in {gate.state for gate in nomad}, engine == "production")
        gates = capabilities("tactical", BUILD, 68.9, None, catalog=False, experimental=False,
                             checks={(BUILD, 68.9): {"E1"}})
        self.assertEqual({gate.id for gate in gates if gate.state == "enabled"},
                         {"tactical.destinations", "tactical.contact"})

    def test_evidence_does_not_transfer_to_another_catalog_configuration(self):
        def enabled(engine, catalog):
            gates = capabilities(engine, BUILD, 68.9, None, catalog=catalog, experimental=False, checks=CHECKS)
            return {gate.id for gate in gates if gate.state == "enabled"}

        self.assertIn("tactical.review_suggestions", enabled("tactical", False))
        self.assertEqual(enabled("tactical", False), enabled("tactical", True))
        self.assertEqual(enabled("production", False), set())
        self.assertEqual(enabled("production", True),
                         {"production.producers", "production.ordered", "production.population_capacity"})
        self.assertEqual(enabled("spatial", False), enabled("spatial", True))

    def test_unidentified_producers_are_null_and_not_an_empty_list(self):
        replay = dict(engine_replay("complete"), events=[])
        no_queue = dict(status="ok", actions=0, by_seq={}, layout_mismatch={})
        with patch("rtslab.ingest.queue_commands.read", return_value=no_queue):
            data, _reason, _limitations = production_projection(Path("synthetic"), replay,
                                                                dict(status="unavailable"), None)
        self.assertIsNone(data.producers)

    def test_catalog_must_match_build_and_schema_and_incomplete_replay_skips_readers(self):
        replay, _unit, _queue, initial, catalog = projection_fixture()
        path = Path(self.enterContext(TemporaryDirectory()))
        with patch("api.engine_child.knowledge.load") as load, patch("api.engine_child.initial_objects.read") as read:
            result = compute_engine("spatial", engine_replay("awaiting_end"), path, path)
            self.assertEqual((result.status, result.reason), ("unsupported", "incomplete_match"))
            load.assert_not_called()
            read.assert_not_called()
        with patch("api.engine_child.knowledge.load") as load, patch("api.engine_child.initial_objects.read"), (
            patch("api.engine_child.spatial_projection", return_value=(None, "map_unavailable", []))
        ):
            self.assertIsNone(compute_engine("spatial", replay, path, path).catalog_id)
            load.assert_not_called()
        activate_catalog(path, "a")
        for build, schema in ((BUILD, 3), (BUILD - 1, 4)):
            with self.subTest(build=build, schema=schema):
                catalog.data["build"] = build
                catalog.schema = schema
                with (patch("api.engine_child.knowledge.load", return_value=(catalog, "ok")),
                      patch("api.engine_child.initial_objects.read", return_value=initial),
                      patch("api.engine_child.spatial_projection", return_value=(None, "map_unavailable", [])) as engine):
                    response = compute_engine("spatial", replay, path, path)
                self.assertIsNone(engine.call_args.args[3])
                self.assertIsNone(response.catalog_id)
                self.assertEqual(response.limitations, ["catalog_unavailable"])
