"""Catálogo de conocimiento con una fuente SINTÉTICA (nombres y valores inventados; sin red ni datos del juego)."""
import importlib.util, json, shutil, tempfile, unittest
from pathlib import Path
from typing import Any
from rtslab.knowledge import aoe2techtree as TT
from rtslab.knowledge import catalog as C

BUILD = 7
REG = {"7": {"source": "aoe2techtree", "commit": "abc123abc123ffff"}}
spec = importlib.util.spec_from_file_location("import_knowledge", Path(__file__).resolve().parents[1] / "scripts" / "import_knowledge.py")
assert spec and spec.loader
IK = importlib.util.module_from_spec(spec); spec.loader.exec_module(IK)


def ent(name, cost, **t):
    return dict(internal_name=name, Cost=cost, **t)


def upg(tech, name, cost, secs):
    return dict(ID=tech, internal_name=name, Cost=cost, ResearchTime=secs)


def node(use, nid, name, age):
    return dict(use_type=use, node_id=nid, name=name, age_id=age, node_status="ResearchRequired")


def make_source(root):
    data = dict(
        civs={"Aland": dict(Unit=[1, 2], Building=[10], Tech=[5]), "Mayans": dict(Unit=[1], Building=[], Tech=[])},
        data=dict(
            Unit={"1": ent("U1", {"Food": 11}, TrainTime=7), "2": ent("U2", {"Gold": 3, "Wood": 4}, TrainTime=9),
                  "3": ent("U3", {}, TrainTime=-1)},
            Building={"10": ent("B1", {"Stone": 13}, TrainTime=17)},
            Tech={"5": ent("T5", {"Food": 2}, ResearchTime=21), "9": ent("T9", {"Food": 1}, ResearchTime=1)},
            unit_upgrades={"2": upg(6, "Up", {"Food": 5}, 30), "4": upg(6, "Up", {"Food": 5}, 30),
                           "11": upg(8, "Bad", {"Food": 5}, 30), "12": upg(8, "Bad", {"Food": 6}, 30),
                           "13": upg(9, "Clash", {"Food": 2}, 1)}))
    (root / "data/trees").mkdir(parents=True)
    (root / "data/data.json").write_text(json.dumps(data), encoding="utf8")
    tree = dict(units_techs=[node("Unit", 1, "Soldier", 2), node("Unit", 2, "Veteran", 3), node("Tech", 5, "Idea", 1)],
                buildings=[node("Building", 10, "Hut", 1)])
    (root / "data/trees/ALAND.json").write_text(json.dumps(tree), encoding="utf8")
    (root / "LICENSE").write_text("synthetic", encoding="utf8")


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, self.tmp, True)
        self.src, self.data = self.tmp / "src", self.tmp / "data"
        make_source(self.src)

    def write(self):
        cat, warnings = TT.build(self.src, BUILD)
        return C.write(self.data, cat, TT.provenance(self.src, REG["7"]["commit"], warnings))

    def load(self, build: Any = BUILD, verified=None):
        return C.load(build, self.data, registry=REG, verified=verified or {})

    def catalog(self, verified=None) -> C.Catalog:
        cat, state = self.load(verified=verified)
        assert cat, state
        return cat


class Normalize(Base):
    def test_costs_times_and_absent_values(self):
        e = TT.build(self.src, BUILD)[0]["entities"]
        self.assertEqual(e["unit"]["1"]["cost"], dict(food=11, wood=0, gold=0, stone=0))
        self.assertEqual((e["unit"]["1"]["name"], e["unit"]["1"]["time_s"]), ("Soldier", 7))
        self.assertEqual((e["unit"]["3"]["cost"], e["unit"]["3"]["time_s"], e["unit"]["3"]["name"]), (None, None, None))

    def test_upgrades_merge_only_when_they_agree(self):
        cat, warnings = TT.build(self.src, BUILD); t = cat["entities"]["tech"]
        self.assertEqual((t["6"]["upgrades_units"], t["6"]["cost"]["food"], t["6"]["time_s"]), ([2, 4], 5, 30))
        self.assertEqual((t["8"]["cost"], t["8"]["time_s"], t["8"]["upgrades_units"]), (None, 30, [11, 12]))  # filas discrepantes
        self.assertEqual((t["9"]["cost"], t["9"]["time_s"], t["9"]["upgrades_units"]), (None, 1, [13]))      # choca con Tech
        self.assertEqual(len(warnings), 2)


class Store(Base):
    def test_import_is_idempotent_and_never_overwrites(self):
        path, state = self.write(); manifest = (path / "manifest.json").read_bytes()
        self.assertEqual(state, "nuevo")
        self.assertEqual(self.write(), (path, "sin_cambios")); self.assertEqual((path / "manifest.json").read_bytes(), manifest)
        (self.src / "data/data.json").write_text((self.src / "data/data.json").read_text().replace('"Food": 11', '"Food": 12'))
        with self.assertRaises(C.CatalogExists):
            self.write()
        self.assertEqual(self.catalog().fact("unit", 1, "cost").value["food"], 11)

    def test_manifest_records_provenance(self):
        m = json.loads((self.write()[0] / "manifest.json").read_text(encoding="utf8"))
        for k in ("schema", "build", "source", "commit", "imported_at", "catalog_sha256", "files", "license_note"):
            self.assertIn(k, m)
        self.assertIn("data/data.json", m["files"])

    def test_missing_unsupported_or_damaged_catalog_never_raises_or_falls_back(self):
        self.assertEqual(self.load(), (None, "not_imported"))
        path, _ = self.write()
        for build in (8, None, "x"):
            self.assertEqual(self.load(build), (None, "unsupported_build"))
        self.assertEqual(self.load()[1], "ok")
        (path / "catalog.json").write_text("{}")
        self.assertEqual(self.load(), (None, "invalid"))
        (path / "manifest.json").write_text("no-json")
        self.assertEqual(self.load(), (None, "invalid"))


class Queries(Base):
    def setUp(self):
        super().setUp(); self.write(); self.cat = self.catalog()

    def test_facts_declare_their_status(self):
        self.assertEqual(self.cat.fact("unit", 1, "time_s"), C.Fact(7, "source"))
        self.assertEqual(self.cat.fact("unit", 999, "cost"), C.Fact(None, "unknown_id"))  # sin alias ni sustitutos
        self.assertEqual(self.cat.fact("unit", 3, "cost"), C.Fact(None, "unknown_field"))
        self.assertEqual(self.cat.fact("tech", 8, "cost"), C.Fact(None, "conflict"))
        self.assertIn("aoe2techtree@abc123abc123", self.cat.id)

    def test_own_verification_is_separate_and_keeps_source_value(self):
        v = {"facts": [dict(kind="unit", id=1, field="time_s", value=8, status="verified_game")]}
        cat = self.catalog(v)
        self.assertEqual(cat.fact("unit", 1, "time_s"), C.Fact(8, "verified_game", source_value=7))
        self.assertEqual(cat.data["entities"]["unit"]["1"]["time_s"], 7)  # el dato de origen no se toca

    def test_availability_never_claims_unavailable(self):
        a = lambda civ, kind, i: self.cat.available(civ, kind, i)
        self.assertEqual(a("Aland", "unit", 1), "available")
        self.assertEqual(a("Aland", "tech", 6), "available")      # mejora derivada de la unidad que mejora
        self.assertEqual(a("Mayans", "unit", 2), "not_listed")
        self.assertEqual(a("Nowhere", "unit", 1), "unknown")
        self.assertEqual(a("Aland", "unit", 999), "unknown")
        self.assertEqual(self.catalog({"civ_names": {"Maya": "Mayans"}}).available("Maya", "unit", 1), "available")

    def test_diff_between_patches(self):
        new = json.loads(json.dumps(self.cat.data))
        new["entities"]["unit"]["1"]["time_s"] = 99; del new["entities"]["unit"]["3"]
        new["civs"]["Newland"] = {"unit": {}, "building": {}, "tech": {}}
        d = C.diff(self.cat.data, new)
        self.assertEqual((d["unit"]["changed"], d["unit"]["removed"], d["civ"]["added"]), (["1"], ["3"], ["Newland"]))


class Repo(unittest.TestCase):
    def test_versioned_registry_and_verifications_are_well_formed(self):
        reg = C.registry()
        self.assertEqual(len(reg["188329"]["commit"]), 40)
        for build in reg:
            for f in C.verifications(build).get("facts", []):
                self.assertIn(f["status"], ("verified_replay", "verified_game"))
                self.assertTrue(f["method"] and f["date"])

    def test_importer_requires_explicit_personal_use_flag(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(IK.main(["--dest", d]), 2); self.assertEqual(list(Path(d).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
