"""Pruebas de la capa de iconos opcionales. Sin red y sin assets reales: se crean PNG mínimos en un directorio temporal."""
import base64, os, shutil, tempfile, unittest
from pathlib import Path
import private_data as P
from rtslab.ui import assets as A, data as D
from test_ui import MID, synth
from rtslab.storage import results as S

PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGNgYGD4DwABBAEAHnOcQAAAAABJRU5ErkJggg==")


class Resolve(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, self.tmp, True)
        for rel in ("civs/celts.png", "buildings/town_center.webp", "techs/man_at_arms.png", "units/83.png"):
            f = self.tmp / rel; f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(PNG)
        self.a = A.Assets(self.tmp)

    def test_slug_normalization(self):
        self.assertEqual([A.slug(x) for x in ("Town Center", "Man-at-Arms", "  Hei Guang Cavalry ", "Cañón", 83)], ["town_center", "man_at_arms", "hei_guang_cavalry", "canon", "83"])

    def test_resolves_by_name_alt_id_and_extension(self):
        self.assertEqual(self.a.path("civs", "Celts").name, "celts.png")
        self.assertEqual(self.a.path("buildings", "Town Center").name, "town_center.webp")
        self.assertEqual(self.a.path("techs", "Man-at-Arms").name, "man_at_arms.png")
        self.assertEqual(self.a.path("units", "Villager", alt=83).name, "83.png")  # nombre ausente -> id

    def test_missing_gives_none_and_data_uri_when_present(self):
        self.assertIsNone(self.a.path("civs", "Persians")); self.assertFalse(self.a.exists("units", "Militia"))
        self.assertTrue(self.a.data_uri("civs", "Celts").startswith("data:image/png;base64,"))
        self.assertIsNone(self.a.data_uri("civs", "Persians"))

    def test_invalid_category_traversal_and_oversize(self):
        self.assertIsNone(self.a.path("secrets", "celts")); self.assertEqual(self.a.path("civs", "../../celts").parent, (self.tmp / "civs").resolve())  # el slug elimina los separadores: nunca sale de la categoría
        (self.tmp / "civs" / "big.png").write_bytes(b"0" * (A.MAX_BYTES + 1)); self.assertIsNone(self.a.path("civs", "big"))

    def test_missing_root_does_not_fail(self):
        self.assertIsNone(A.Assets(self.tmp / "no_existe").path("civs", "celts"))

    def test_icon_key_for_events(self):
        self.assertEqual(D.icon_key("train", "Militia x5"), ("units", "Militia")); self.assertEqual(D.icon_key("train", "Aldeanos pedidos 1–4 (2 órdenes, hasta 0:30)"), ("units", "Villager"))
        self.assertEqual(D.icon_key("build", "Casas ×2 (hasta 0:04)"), ("buildings", "House")); self.assertEqual(D.icon_key("age", "Llegada a Feudal", "Feudal Age"), ("techs", "Feudal Age"))
        self.assertIsNone(D.icon_key("other", "Rendición"))


class UI(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, self.tmp, True)
        self.saved = {k: os.environ.get(k) for k in ("RTSLAB_DATA_DIR", "RTSLAB_ASSETS_DIR")}
        os.environ["RTSLAB_DATA_DIR"] = str(self.tmp / "data"); S.save(self.tmp / "data", synth())
        self.addCleanup(self._restore)
        P.isolate_local_config(self.tmp, self.addCleanup)  # la app no lee config.local.toml ni la carpeta de grabaciones

    def _restore(self):
        for k, v in self.saved.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)

    def _sections(self, assets_dir):
        from streamlit.testing.v1 import AppTest
        os.environ["RTSLAB_ASSETS_DIR"] = str(assets_dir)
        at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "src/rtslab/ui/app.py"), default_timeout=60).run(); bad = {}; html = ""
        for s in ["Resumen", "Economía", "Militar", "Build order", "Timeline"]:
            at.segmented_control(key="nav").set_value(s).run()
            if at.exception: bad[s] = str(at.exception[0].value)[:200]
            html += " ".join(str(m.value) for m in at.markdown)
        return bad, html

    def test_app_works_without_assets_dir(self):
        bad, html = self._sections(self.tmp / "no_hay_assets")
        self.assertEqual(bad, {}); self.assertNotIn("data:image", html); self.assertIn('class="mono"', html)  # monograma de fallback

    def test_app_uses_icons_when_present(self):
        for rel in ("civs/franks.png", "units/villager.png", "buildings/house.png"):
            f = self.tmp / "assets" / rel; f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(PNG)
        bad, html = self._sections(self.tmp / "assets")
        self.assertEqual(bad, {}); self.assertIn("data:image/png;base64", html); self.assertIn('class="emblem"', html)


if __name__ == "__main__":
    unittest.main()
