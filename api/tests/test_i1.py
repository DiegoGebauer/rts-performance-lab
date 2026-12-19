import hashlib
import json
import sqlite3
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient
from pydantic import ValidationError
from rtslab.analysis.investment import summarize
from rtslab.knowledge import catalog

from api.analysis_child import analyse
from api.main import create_app
from api.repo import SCHEMA, SQLiteRepository, Work
from api.schemas import ChildAnalysis
from api.settings import ROOT, Settings
from api.version import signature

from .coach_fixtures import BUILD, ORIGIN, PROGRESSION_CASE, install_investment_catalog, save_investment_fixture
from .fixtures import engine_replay, recording

ARRIVAL_MS = 1001
ZERO = dict(food=0, wood=0, gold=0, stone=0)
EXPECTED_ORDERS = [
    dict(player=1, t_ms=1000, seq=1, kind="unit", id=7, amount=2, building_ids=[70, 71]),
    dict(player=1, t_ms=1001, seq=2, kind="unit", id=7, amount=1, building_ids=[70]),
    dict(player=2, t_ms=1500, seq=4, kind="tech", id=22),
    dict(player=2, t_ms=1300, seq=3, kind="building", id=10, x=3.25, y=4.5),
]


def synthetic_replay(case="complete", *, build=BUILD, player_count=2, partial=False, empty=False):
    replay = engine_replay(case)
    replay["meta"].update(game_build=build, mode="ranked_1v1" if player_count == 2 else "ranked_team")
    replay["players"] = [dict(number=n, name=f"Demo Jugador {n}", civ="Demo Civ")
                         for n in range(player_count, 0, -1)]
    replay["chat"] = [(ARRIVAL_MS, dict(player=1, message="advanced to the Feudal Age", messageAGP="demo"))]
    events = [
        (1, 1000, "DE_QUEUE", dict(unit_id=7, amount=2, object_ids=[70, 71])),
        (1, 1001, "DE_QUEUE", dict(unit_id=7, amount=1, object_ids=[70])),
        (2, 1300, "BUILD", dict(building_id=10, x=3.25, y=4.5)),
        (2, 1500, "RESEARCH", dict(technology_id=22)),
        (0, 1600, "DE_QUEUE", dict(unit_id=7, amount=1, object_ids=[72])),
    ]
    if partial:
        events.append((1, 1700, "DE_QUEUE", dict(unit_id=8, amount=9, object_ids=[70])))
    replay["events"] = [] if empty else [
        dict(seq=i, player=player, t_ms=t_ms, action=action, p=payload)
        for i, (player, t_ms, action, payload) in enumerate(events, 1)
    ]
    return replay


def analyse_synthetic(**options):
    with patch("rtslab.events.parse.parse_replay", return_value=synthetic_replay(**options)):
        result = analyse(Path("synthetic.aoe2record"))
    assert isinstance(result, ChildAnalysis)
    return result


class InvestmentAPITests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.catalog_dir = self.root / "catalog"
        self.db_path = self.root / "web.sqlite3"

    def client(self, *, reanalyse: ChildAnalysis | None = None):
        settings = Settings(data_dir=self.root, catalog_dir=self.catalog_dir, start_worker=reanalyse is not None)
        if reanalyse is not None:
            self.app = create_app(settings, runner=lambda *_: reanalyse)
        else:
            self.app = create_app(settings)
        return TestClient(self.app)

    def install_catalog(self):
        entities = {
            "unit": {"7": dict(name="Synthetic Unit", cost=dict(ZERO, food=5)),
                     "8": dict(name="Synthetic Unit Without Cost")},
            "tech": {"22": dict(name="Synthetic Technology", cost=dict(ZERO, gold=2))},
            "building": {"10": dict(name="Synthetic Building", cost=dict(ZERO, wood=3, stone=1))},
        }
        data = dict(build=BUILD, entities=entities, civs={"Demo Civ": dict(unit=[7, 8], tech=[22], building=[10])})
        return catalog.write(self.catalog_dir, data, catalog.registry()[str(BUILD)])[0]

    def save(self, result: ChildAnalysis, *, key="demo") -> str:
        sha = hashlib.sha256(key.encode()).hexdigest()
        return "/api/matches/" + self.app.state.repo.save_match(Work("demo", sha, signature(), 1), result)

    def test_ready_duel_matches_engine_and_loads_catalog_once(self):
        self.install_catalog()
        local_catalog, state = catalog.load(BUILD, self.catalog_dir)
        expected = summarize(EXPECTED_ORDERS, local_catalog, state, civs={1: "Demo Civ", 2: "Demo Civ"},
                             age_arrivals={1: {"Feudal Age": ARRIVAL_MS}})
        participants = []
        for player, entry in expected["players"].items():
            for view in entry["views"].values():
                for timeline in (view["timeline"], *view["timeline_by_category"].values()):
                    for point in timeline:
                        point["t_s"] = point.pop("t_ms") / 1000
            participants.append(dict(player=player, **entry))
        with self.client() as client, patch("api.main.load_catalog", wraps=catalog.load) as load:
            path = self.save(analyse_synthetic())
            payload = client.get(path).raise_for_status().json()
            load.assert_called_once_with(BUILD, self.catalog_dir)
        self.assertTrue(payload["header"]["duel_confirmed"])
        self.assertEqual(payload["investment"], dict(
            status="ready", reason=None, measure="nominal_base_ordered", evidence="estimated",
            label="Nominal Investment — Estimated", provenance=expected["provenance"], participants=participants,
        ))
        by_age = payload["investment"]["participants"][0]["views"]["principal"]["by_age"]
        self.assertEqual((by_age["Dark Age"]["food"], by_age["Feudal Age"]["food"]), (10, 5))

    def test_fractional_millisecond_arrival_rounds_to_nearest_ms(self):
        self.install_catalog()
        result = analyse_synthetic()
        result.analysis.age_ups[0].arrival_s.value = 1.0005
        with self.client() as client:
            payload = client.get(self.save(result)).raise_for_status().json()
        by_age = payload["investment"]["participants"][0]["views"]["principal"]["by_age"]
        self.assertEqual((by_age["Dark Age"]["food"], by_age["Feudal Age"]["food"]), (10, 5))

    def test_partial_catalog_excludes_order_without_cost(self):
        self.install_catalog()
        with self.client() as client:
            path = self.save(analyse_synthetic(partial=True))
            result = client.get(path).raise_for_status().json()["investment"]
        self.assertEqual(result["status"], "ready")
        participant = result["participants"][0]
        coverage = participant["coverage"]
        self.assertEqual(coverage["ratio"], 2 / 3)
        self.assertTrue(coverage["partial"])
        self.assertEqual(coverage["unknown_ids"], [{"kind": "unit", "id": 8}])
        self.assertEqual(coverage["by_kind"]["unit"]["excluded"], {"unknown_field": 1})
        self.assertEqual(participant["views"]["principal"]["total"], dict(ZERO, food=15))

    def test_no_catalog_and_read_after_install(self):
        with self.client() as client:
            for build, reason in ((BUILD, "not_imported"), (1, "unsupported_build"), (None, "no_build")):
                with self.subTest(reason=reason):
                    path = self.save(analyse_synthetic(build=build), key=reason)
                    payload = client.get(path).raise_for_status().json()
                    result = payload["investment"]
                    self.assertEqual(payload["progression"], dict(
                        status="no_catalog", reason=reason, algorithm_version=2, catalog_id=None, participants=[]))
                    self.assertEqual((result["status"], result["reason"]), ("no_catalog", reason))
                    self.assertIsNone(result["provenance"]["catalog_id"])
                    for participant in result["participants"]:
                        self.assertIsNone(participant["views"])
                        self.assertEqual(participant["coverage"]["ratio"], 0.0)
                        self.assertTrue(participant["coverage"]["partial"])
                    unit = result["participants"][0]["coverage"]["by_kind"]["unit"]
                    self.assertEqual(unit, dict(orders=2, valued=0, excluded={"no_catalog": 2}))
            self.install_catalog()
            match_id = hashlib.sha256(b"not_imported").hexdigest()[:32]
            result = client.get(f"/api/matches/{match_id}").raise_for_status().json()["investment"]
            self.assertEqual(result["status"], "ready")

    def test_team_game_includes_every_participant_without_team_totals(self):
        self.install_catalog()
        with self.client() as client:
            path = self.save(analyse_synthetic(player_count=4))
            payload = client.get(path).raise_for_status().json()
        self.assertFalse(payload["header"]["duel_confirmed"])
        self.assertNotIn("coach", payload)
        self.assertNotIn("findings", payload)
        result = payload["investment"]
        self.assertEqual(result["status"], "ready")
        self.assertEqual(set(result), {"status", "reason", "measure", "evidence", "label", "provenance", "participants"})
        self.assertEqual([p["player"] for p in result["participants"]], [1, 2, 3, 4])
        for participant in result["participants"]:
            self.assertEqual(set(participant), {"player", "civ", "orders", "coverage", "views"})
        for participant in result["participants"][2:]:
            self.assertTrue(all(count == 0 for count in participant["orders"].values()))
            self.assertIsNone(participant["coverage"]["ratio"])
            self.assertEqual(participant["views"]["principal"]["total"], ZERO)

    def test_progression_projects_orders_from_storage_and_requires_schema_three(self):
        install_investment_catalog(self.catalog_dir, progression=True)
        with self.client() as client:
            path = save_investment_fixture(self.app.state.repo, PROGRESSION_CASE)
            payload = client.get(path).raise_for_status().json()
            report = payload["progression"]
            self.assertEqual(payload["contract_version"], "10")
            self.assertEqual((report["status"], report["algorithm_version"]), ("ready", 2))
            militia, = report["participants"][0]["lines"]
            self.assertEqual(militia["units_ordered"], 5)
            self.assertEqual(militia["variant_breakdown"], "not_estimated")
            self.assertEqual([span["units_ordered"] for span in militia["segments"]], [3, 0, 2, 0])
            self.assertEqual(militia["steps"][0]["ordered_s"], [640.0, 680.0])
            self.assertEqual(militia["steps"][1], dict(position=2, unit_id=77, unit="Long Swordsman",
                                                      tech_id=207, tech="Long Swordsman", age="Castle Age",
                                                      ordered_s=[2400.0], evidence="observed"))
            knowledge, _ = catalog.load(BUILD, self.catalog_dir)
            with patch("api.main.load_catalog", return_value=(knowledge, "ok")), patch.object(knowledge, "schema", 2):
                old = client.get(path).raise_for_status().json()
            self.assertEqual(old["investment"]["status"], "ready")
            self.assertEqual(old["progression"], dict(
                status="no_catalog", reason="invalid", algorithm_version=2, catalog_id=None, participants=[]))

    def test_names_are_projected_from_legacy_markers_without_rewriting(self):
        from api.tests.test_pi0 import activate_catalog
        from rtslab.knowledge.names import resolve

        self.install_catalog()
        result = analyse_synthetic()
        for row in [*result.build_order, *result.analysis.timeline]:
            if row.kind == "train":
                row.what = "unit_7 x2 (acum. 3)"
            elif row.kind == "build":
                row.what = "unit_10"
            elif row.kind == "research":
                row.what = "tech_9401"
        result.analysis.military.units[0].unit = "unit_7"
        result.analysis.military.techs[0].tech = "tech_9401"
        result.analysis.military.techs[0].is_military = False
        with self.client() as client:
            path = self.save(result)
            before = client.get(path).raise_for_status().json()
            self.assertEqual(before["military"]["units"][0]["unit"], "Synthetic Unit")
            self.assertEqual(before["military"]["techs"][0]["tech"], "tech_9401")
            active = activate_catalog(self.catalog_dir, "n")
            folder = active.parent / "named"
            entities = dict(unit={"7": {"name": "Regional Scout"}, "8": {"name": "Regional Warrior"}},
                            tech={"9401": dict(name=None, upgrades_units=[8])}, building={})
            catalog.publish(folder, dict(schema=4, build=BUILD, entities=entities, civs={}, objects={"10": {"name": "Settlement"}},
                                         stats={}, modifiers={}, civ_texts={}), dict(source="synthetic", commit="a" * 40))
            catalog.atomic_json(active, catalog.pointer(folder))
            knowledge, _ = catalog.load(BUILD, self.catalog_dir)
            self.assertEqual(resolve(knowledge, "unit", 7), ("Regional Scout", "catalog"))
            self.assertEqual(resolve(knowledge, "tech", 9401), ("Regional Warrior", "upgraded_unit"))
            self.assertEqual(resolve(knowledge, "building", 10), ("Settlement", "objects"))
            self.assertEqual(resolve(knowledge, "unit", 83), ("Villager", "refdata"))
            self.assertEqual(resolve(knowledge, "unit", 990001), (None, "unknown"))
            response = client.get(path).raise_for_status().json()
            tech = response["military"]["techs"][0]
            self.assertEqual((tech["tech"], tech["is_military"]), ("Regional Warrior", True))
            self.assertEqual(response["military"]["units"][0]["unit"], "Regional Scout")
            for rows in (response["timeline"], client.get(path + "/build-order").raise_for_status().json()["rows"]):
                self.assertTrue(any(row["what"].startswith("Regional Scout x") for row in rows))
                self.assertIn("Settlement", {row["what"] for row in rows})
                self.assertIn("Regional Warrior", {row["what"] for row in rows})
            repo = self.app.state.repo
            saved, _, builds, _ = repo.get_report_data(path.rsplit("/", 1)[1], signature())
            self.assertEqual(saved.military.units[0].unit, "unit_7")
            self.assertEqual(saved.military.techs[0].tech, "tech_9401")
            self.assertTrue(any(row.what == "unit_7 x2 (acum. 3)" for row in builds))

    def test_investment_is_independent_of_identity(self):
        self.install_catalog()
        with self.client() as client:
            path = self.save(analyse_synthetic())
            unknown = client.get(path).raise_for_status().json()
            client.put(path + "/identity", json={"player": 2}, headers=ORIGIN).raise_for_status()
            manual = client.get(path).raise_for_status().json()
        self.assertEqual((unknown["identity"]["state"], manual["identity"]["state"]), ("unknown", "manual"))
        self.assertEqual(unknown["investment"], manual["investment"])

    def test_old_signature_remains_after_reanalysis(self):
        result = analyse_synthetic()
        data = recording()
        sha = hashlib.sha256(data).hexdigest()
        match_id = sha[:32]
        path = f"/api/matches/{match_id}"
        old_signature = signature().split("/inv-", 1)[0] + "/2"
        old_payload = json.dumps(dict(result.analysis.model_dump(), contract_version="2"))
        with self.client(reanalyse=result) as client:
            repo: SQLiteRepository = self.app.state.repo
            with repo.connect() as db:
                db.execute("INSERT INTO matches (match_id, sha, signature, result_json) VALUES (?, ?, ?, ?)",
                           (match_id, sha, old_signature, old_payload))
            old = client.get(path)
            self.assertEqual((old.status_code, old.json()["error"]["code"]), (409, "outdated_analysis"))
            upload = client.post("/api/uploads", files={"file": ("synthetic.aoe2record", data)})
            self.assertEqual(upload.status_code, 202)
            job_path = "/api/jobs/" + upload.json()["job_id"]
            deadline = time.monotonic() + 10
            while True:
                job = client.get(job_path).raise_for_status().json()
                if job["status"] in ("done", "failed") or time.monotonic() >= deadline:
                    break
                time.sleep(.025)
            self.assertEqual((job["status"], job["match_id"]), ("done", match_id))
            self.assertEqual(client.get(path).raise_for_status().json()["contract_version"], "10")
            with repo.connect() as db:
                stored = dict(db.execute("SELECT signature, result_json FROM matches WHERE match_id = ?", (match_id,)))
        self.assertEqual(set(stored), {old_signature, signature()})
        self.assertEqual(stored[old_signature], old_payload)
        self.assertNotIn("investment", json.loads(stored[signature()]))

    def test_unavailable_has_no_orders_or_totals(self):
        with self.client() as client, patch("api.main.load_catalog", wraps=catalog.load) as load:
            for case, empty, reason in (("awaiting_end", False, "incomplete"),
                                        ("unvalidated", False, "header_unvalidated"),
                                        ("complete", True, "no_orders")):
                with self.subTest(reason=reason):
                    result = analyse_synthetic(case=case, empty=empty)
                    self.assertEqual(result.investment_orders, [])
                    path = self.save(result, key=case)
                    payload = client.get(path).raise_for_status().json()
                    block = payload["investment"]
                    self.assertEqual((block["status"], block["reason"]), ("unavailable", reason))
                    self.assertIsNone(block["provenance"])
                    self.assertEqual(block["participants"], [])
                    self.assertEqual(payload["progression"], dict(
                        status="unavailable", reason=reason, algorithm_version=2, catalog_id=None, participants=[]))
            load.assert_called_once_with(BUILD, self.catalog_dir)
            with self.app.state.repo.connect() as db:
                self.assertEqual(db.execute("SELECT count(*) FROM investment_orders").fetchone()[0], 0)

    def test_subprocess_projects_and_validates_raw_orders(self):
        with patch("rtslab.knowledge.catalog.load") as load:
            result = analyse_synthetic()
            load.assert_not_called()
        self.assertEqual([row.model_dump() for row in result.investment_orders], EXPECTED_ORDERS)
        for invalid in ({"player": 9}, {"t_ms": True}, {"seq": "1"}, {"amount": 2.5}, {"building_ids": [False]}):
            with self.subTest(invalid=invalid), self.assertRaises(ValidationError):
                payload = result.model_dump()
                payload["investment_orders"][0].update(invalid)
                ChildAnalysis.model_validate(payload)

    def test_persistence_and_delete_trigger_migration(self):
        db = sqlite3.connect(self.db_path)
        try:
            db.executescript(SCHEMA)
            db.execute("""CREATE TRIGGER delete_match_details BEFORE DELETE ON matches BEGIN
                          DELETE FROM build_order WHERE match_id = OLD.match_id AND signature = OLD.signature;
                          END""")
        finally:
            db.close()
        repo = SQLiteRepository(self.db_path)
        result = analyse_synthetic()
        mid = repo.save_match(Work("demo", "c" * 64, signature(), 1), result)
        repo = SQLiteRepository(self.db_path)
        report = repo.get_report_data(mid, signature())
        assert report is not None
        self.assertEqual([row.model_dump() for row in report[3]], EXPECTED_ORDERS)
        self.assertGreater(len(report[2]), 0)
        with repo.connect() as db:
            db.execute("DELETE FROM matches WHERE match_id = ? AND signature = ?", (mid, signature()))
            self.assertEqual(db.execute("SELECT count(*) FROM investment_orders").fetchone()[0], 0)
            self.assertEqual(db.execute("SELECT count(*) FROM build_order").fetchone()[0], 0)

    def test_contract_version_signature_and_openapi(self):
        self.assertEqual(analyse_synthetic().analysis.contract_version, "3")
        self.assertIn("inv-1", signature().split("/"))
        schema = json.loads((ROOT / "api" / "openapi.json").read_text(encoding="utf8"))
        definition = schema["components"]["schemas"]["MatchAnalysis"]
        self.assertIn("investment", definition["required"])
        self.assertEqual(definition["properties"]["investment"], {"$ref": "#/components/schemas/Investment"})
        self.assertIn("progression", definition["required"])
        self.assertEqual(definition["properties"]["progression"], {"$ref": "#/components/schemas/Progression"})
