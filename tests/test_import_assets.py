"""Pruebas del importador de iconos con un origen SINTÉTICO (sin red, sin iconos reales)."""
import base64, importlib.util, json, shutil, tempfile, unittest
from pathlib import Path
from rtslab.ui import assets as A

spec = importlib.util.spec_from_file_location("import_assets", Path(__file__).resolve().parents[1] / "scripts" / "import_assets.py")
IA = importlib.util.module_from_spec(spec); spec.loader.exec_module(IA)
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGNgYGD4DwABBAEAHnOcQAAAAABJRU5ErkJggg==")
PNG2 = PNG + b"\x00"  # contenido distinto (sigue empezando como PNG)


def node(ut, nid, name, pi, nt=None):
    return dict(use_type=ut, node_id=nid, name=name, picture_index=pi, node_type=nt)


class Import(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, self.tmp, True)
        self.src, self.dest = self.tmp / "src", self.tmp / "assets"
        (self.src / "data/trees").mkdir(parents=True)
        tree = dict(units_techs=[node("Unit", 83, "Villager", 5, "Unit"), node("Unit", 75, "Man-at-Arms", 6, "UnitUpgrade"), node("Tech", 22, "Loom", 3, "Research")],
                    buildings=[dict(building_id=109, node_id=109, use_type="Building", name="Town Center", picture_index=2, node_type="BuildingNonTech")])
        (self.src / "data/trees/X.json").write_text(json.dumps(tree), encoding="utf8")
        for rel in ("img/Unit/5.png", "img/Unit/6.png", "img/Tech/3.png", "img/Building/2.png", "img/Civs/celts.png", "img/Ages/base_dark_age.png", "img/Ages/base_feudal_age.png", "img/Ages/base_castle_age.png", "img/Ages/base_imperial_age.png", "img/food.png", "img/wood.png", "img/gold.png", "img/stone.png"):
            f = self.src / rel; f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(PNG)

    def run_import(self, **kw):
        e, amb, conf = IA.plan(self.src); return IA.apply(e, self.src, self.dest, **kw)

    def test_maps_ids_to_named_files(self):
        rows, cnt = self.run_import()
        for rel in ("units/villager.png", "units/man_at_arms.png", "techs/man_at_arms.png", "techs/loom.png", "buildings/town_center.png", "civs/celts.png", "techs/dark_age.png", "ui/food.png"):
            self.assertTrue((self.dest / rel).is_file(), rel)
        self.assertEqual(cnt["nuevo"], len(rows)); self.assertTrue(A.Assets(self.dest).exists("units", "Villager"))

    def test_rerun_does_not_duplicate_or_overwrite(self):
        self.run_import(); n = len(list(self.dest.rglob("*.png")))
        _, cnt = self.run_import(); self.assertEqual(set(cnt), {"sin_cambios"}); self.assertEqual(len(list(self.dest.rglob("*.png"))), n)
        (self.dest / "units/villager.png").write_bytes(PNG2)  # edición local del usuario
        _, cnt = self.run_import(); self.assertEqual(cnt["existe_distinto_no_sobrescrito"], 1); self.assertEqual((self.dest / "units/villager.png").read_bytes(), PNG2)
        _, cnt = self.run_import(force=True); self.assertEqual(cnt["sobrescrito"], 1)

    def test_invalid_png_and_missing_source_are_reported_not_copied(self):
        (self.src / "img/Unit/5.png").write_bytes(b"no soy un png"); (self.src / "img/Tech/3.png").unlink()
        rows, cnt = self.run_import(); st = {r["slug"]: r["status"] for r in rows}
        self.assertEqual(st["villager"], "formato_o_tamano_invalido"); self.assertEqual(st["loom"], "falta_en_origen")
        self.assertFalse((self.dest / "units/villager.png").exists())

    def test_dry_run_writes_nothing(self):
        self.run_import(dry=True); self.assertFalse(self.dest.exists())

    def test_requires_explicit_personal_use_flag(self):
        self.assertEqual(IA.main(["--dest", str(self.dest)]), 2); self.assertFalse(self.dest.exists())

    def test_alias_between_datasets(self):
        (self.dest / "civs").mkdir(parents=True); (self.dest / "civs/mayans.png").write_bytes(PNG)
        self.assertTrue(A.Assets(self.dest).exists("civs", "Maya"))


if __name__ == "__main__":
    unittest.main()
