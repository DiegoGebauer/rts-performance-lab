"""Guardián de datos privados en las pruebas (tests/private_data.py). Solo datos sintéticos en directorios temporales."""
import importlib.util, io, json, os, re, shutil, sys, tempfile, unittest
from pathlib import Path
from unittest import mock
import private_data as P
from rtslab import config as C

TESTS = Path(__file__).resolve().parent
ROOT = TESTS.parent
OK = "# private-guard: ok"
# Accesos directos a datos privados del repositorio que solo private_data.py puede hacer.
FORBIDDEN = {
    "ruta a data/ desde ROOT": re.compile(r"ROOT\s*/\s*[\"']data\b"),
    "ruta literal a data/ privado": re.compile(r"[\"']data[/\\]+(raw|processed|validation|web)\b"),
    "research/_local": re.compile(r"research[/\\\"' ]+_local"),
    "clave privada de la configuración": re.compile(r"\[\s*[\"'](data_dir|replay_dir|my_profile_ids)[\"']\s*\]"),
    "lectura de config.local.toml": re.compile(r"rtslab\.config\s+import[^\n]*\bload\b|\bconfig\.load\("),
    "variable de autorización": re.compile(P.ENV),
}


def violations(text: str) -> list[tuple[int, str]]:
    return [(n, name) for n, line in enumerate(text.splitlines(), 1) if OK not in line
            for name, rx in FORBIDDEN.items() if rx.search(line)]


def load_module(path: Path, alias: str):
    """Carga un módulo de pruebas con otro nombre para no interferir con el que ya recogió discover."""
    spec = importlib.util.spec_from_file_location(alias, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Env(unittest.TestCase):
    """Repositorio sintético con grabación, manifiesto, resultados y config local, protegido como el real."""
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, self.tmp, True)
        data = self.tmp / "data"; self.raw = data / "raw"; self.raw.mkdir(parents=True); (data / "processed").mkdir()
        (data / "knowledge").mkdir()
        self.rec = self.raw / "synthetic.aoe2record"; self.rec.write_bytes(b"no es una grabacion real" * 50)
        (self.raw / "manifest.jsonl").write_text(json.dumps(dict(name=self.rec.name, match_id="m1", sha256="0" * 64, size=1200)) + "\n", encoding="utf8")
        (data / "processed" / "idle_tc.csv").write_text("match_id,idle_s\nm1,1.0\n", encoding="utf8")
        (self.tmp / "config.local.toml").write_text('data_dir = "data"\nmy_profile_ids = [1]\n', encoding="utf8")
        env = mock.patch.dict(os.environ, {"RTSLAB_DATA_DIR": str(data)}); env.start(); self.addCleanup(env.stop)
        os.environ.pop(P.ENV, None)
        root = mock.patch.object(C, "ROOT", self.tmp); root.start(); self.addCleanup(root.stop)
        self.addCleanup(P.protect(self.tmp))
        del P.attempts[:]


class PresenceDoesNotTriggerProcessing(Env):
    def test_helper_does_not_list_or_read_without_opt_in(self):
        self.assertEqual((P.recordings(), P.manifest()), ([], []))
        with self.assertRaises(unittest.SkipTest):
            P.config()
        self.assertEqual(P.attempts, [])

    def test_real_recording_suites_skip_and_touch_nothing(self):
        with mock.patch("rtslab.service.analyze", side_effect=AssertionError("analizó una grabación")) as analyze:
            service_mod = load_module(TESTS / "test_service.py", "_guard_test_service")
            poc_mod = load_module(TESTS / "test_poc.py", "_guard_test_poc")
            loader = unittest.defaultTestLoader
            suite = unittest.TestSuite([loader.loadTestsFromTestCase(service_mod.Real),
                                        loader.loadTestsFromTestCase(poc_mod.Integration),
                                        loader.loadTestsFromName("ResultTests.test_unreadable_or_truncated_replays_are_not_usable", poc_mod)])
            result = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(suite)
        self.assertFalse(service_mod.have)
        self.assertEqual((result.failures, result.errors), ([], []))
        self.assertEqual(len(result.skipped), suite.countTestCases())
        self.assertTrue(all(why == P.BLOCKED for _, why in result.skipped))
        analyze.assert_not_called()
        self.assertEqual(P.attempts, [])  # ni la grabación, ni el manifiesto, ni config.local.toml

    def test_only_the_exact_value_enables_access(self):
        for value in ("", "0", "true", "yes", " 1", "1 "):
            with self.subTest(value=value), mock.patch.dict(os.environ, {P.ENV: value}):
                self.assertFalse(P.allowed()); self.assertEqual(P.recordings(), [])

    def test_opt_in_is_the_only_switch(self):
        with mock.patch.dict(os.environ, {P.ENV: "1"}):
            self.assertEqual(P.recordings(), [self.rec])
            self.assertEqual([r["name"] for r in P.manifest()], [self.rec.name])
            self.assertEqual(P.profile_ids(), [1])
        self.assertEqual(P.attempts, [])


class RuntimeBlock(Env):
    def test_open_and_listing_fail_without_opt_in(self):
        for attempt in (lambda: open(self.rec, "rb"), lambda: self.rec.read_bytes(), lambda: os.listdir(self.raw),
                        lambda: list(self.raw.glob("*.aoe2record")), lambda: (self.tmp / "config.local.toml").read_text(),
                        lambda: C.load()):
            with self.subTest(attempt=attempt), self.assertRaises(PermissionError):
                attempt()
        cwd = os.getcwd(); os.chdir(self.tmp); self.addCleanup(os.chdir, cwd)
        with self.assertRaises(PermissionError):
            open(Path("data") / "raw" / self.rec.name, "rb")  # ruta relativa
        self.assertTrue(P.attempts)
        self.assertTrue(all(label in ("data", "config.local.toml") for _, label in P.attempts))

    def test_public_folders_and_opt_in_are_not_blocked(self):
        public = self.tmp / "data" / "knowledge" / "catalog.json"; public.write_text("{}", encoding="utf8")
        self.assertEqual(public.read_text(encoding="utf8"), "{}")
        with mock.patch.dict(os.environ, {P.ENV: "1"}):
            self.assertEqual(self.rec.read_bytes()[:5], b"no es")
        self.assertEqual(P.attempts, [])

    def test_unprotect_restores_normal_access(self):
        other = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, other, True)
        (other / "data").mkdir(); f = other / "data" / "x.bin"; f.write_bytes(b"x")
        undo = P.protect(other)
        with self.assertRaises(PermissionError):
            f.read_bytes()
        undo()
        self.assertEqual(f.read_bytes(), b"x")


class RelativePaths(unittest.TestCase):
    def setUp(self):
        self.scratch = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        (self.root / "data" / "raw").mkdir(parents=True)
        (self.root / "data" / "raw" / "x").write_text("sintético", encoding="utf8")
        (self.root / "config.local.toml").write_text("synthetic = true", encoding="utf8")
        (self.root / "research" / "_local").mkdir(parents=True)
        self.enterContext(mock.patch.object(P, "attempts", []))
        self.addCleanup(P.protect(self.root))
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(self.root)

    def test_temporary_tree_cleanup_in_protected_cwd(self):
        with tempfile.TemporaryDirectory(dir=self.scratch) as name:
            tree = Path(name)
            (tree / "data" / "raw").mkdir(parents=True)
            (tree / "data" / "raw" / "x").write_text("sintético", encoding="utf8")
            (tree / "config.local.toml").mkdir()
            (tree / "research" / "_local").mkdir(parents=True)
        self.assertFalse(tree.exists())
        self.assertEqual(P.attempts, [])

    def test_private_open_list_and_glob_stay_blocked(self):
        for relative in (Path("data"), Path("config.local.toml"), Path("research", "_local")):
            for path in (relative, self.root / relative):
                with self.subTest(path=path):
                    with self.assertRaisesRegex(PermissionError, P.BLOCKED):
                        path.read_bytes()
                    with self.assertRaisesRegex(PermissionError, P.BLOCKED):
                        os.listdir(path)
                    with self.assertRaisesRegex(PermissionError, P.BLOCKED):
                        list(path.glob("*"))
        with self.assertRaisesRegex(PermissionError, P.BLOCKED):
            Path("data", "raw", "x").read_bytes()
        with self.assertRaisesRegex(PermissionError, P.BLOCKED):
            os.close(os.open("data", os.O_RDONLY))

    def test_rmtree_blocks_private_paths_and_ancestors(self):
        for relative in (Path("data"), Path("config.local.toml"), Path("research", "_local"),
                         Path("research"), Path(".")):
            for path in (relative, self.root / relative):
                with self.subTest(path=path), self.assertRaisesRegex(PermissionError, P.BLOCKED):
                    shutil.rmtree(path)
        self.assertTrue((self.root / "config.local.toml").is_file())

    @unittest.skipIf(shutil.rmtree.avoids_symlink_attacks, "rmtree ya usa descriptores en esta plataforma")
    def test_simulated_fd_open_from_real_shutil_frame(self):
        safe_rmtree = getattr(shutil, "_rmtree_safe_fd", None)
        assert safe_rmtree is not None
        with tempfile.TemporaryDirectory(dir=self.scratch) as name:
            tree = Path(name)
            child = tree / "data"
            child.mkdir()
            parent_stat = tree.stat()
            with os.scandir(tree) as entries:
                entry = next(entries)

            def simulate_open(path: str, flags: int, *, dir_fd: int):
                self.assertEqual((path, dir_fd), ("data", 42))
                caller = sys._getframe(1)
                # En POSIX el evento se emite desde C y el llamador visible es shutil.
                with mock.patch.object(P.sys, "_getframe", lambda _: caller):
                    P._hook("open", (path, None, flags))
                raise StopIteration

            def propagate_error(_func, _path, error):
                raise error

            with (mock.patch.object(os, "open", simulate_open),
                  mock.patch.object(os, "O_NONBLOCK", 0, create=True),
                  mock.patch.object(os, "fstat", return_value=parent_stat)):
                with self.assertRaises(StopIteration):
                    safe_rmtree([(os.lstat, 42, str(child), entry)], propagate_error)
        self.assertEqual(P.attempts, [])


class StaticAccessCheck(unittest.TestCase):
    def test_no_direct_private_access_outside_the_helper(self):
        files = [*TESTS.glob("*.py"), *(ROOT / "api" / "tests").glob("*.py")]
        files = [f for f in files if f.name not in ("private_data.py", "test_private_guard.py")]
        self.assertTrue(files)
        found = {str(f.relative_to(ROOT)): v for f in files if (v := violations(f.read_text(encoding="utf8")))}
        self.assertEqual(found, {})

    def test_scripts_and_launchers_never_set_the_opt_in(self):
        # Los scripts sí manejan rutas de data/ (importadores, preflight); aquí solo se vigila la autorización.
        files = [*(ROOT / "scripts").glob("*.py"), *ROOT.glob("*.bat")]
        self.assertTrue(files)
        setting = re.compile(rf"{P.ENV}[ \t]*=[ \t]*\S|environ\[[\"']{P.ENV}")  # «set X=» vacío borra
        found = [f.name for f in files if setting.search(f.read_text(encoding="utf8", errors="replace"))]
        self.assertEqual(found, [])

    def test_detector_catches_each_pattern(self):
        bad = ['p = ROOT / "data" / "raw"', 'open("data/processed/idle_tc.csv")', 'Path("research/_local/x")',
               'cfg["data_dir"]', "from rtslab.config import ROOT, load", "config.load()", f'os.environ["{P.ENV}"] = "1"']
        for line in bad:
            with self.subTest(line=line):
                self.assertTrue(violations(line))
        self.assertEqual(violations(f"config.load()  {OK} (ROOT temporal)"), [])
        self.assertEqual(violations('raw = self.tmp / "raw"; d = Settings(data_dir=tmp)'), [])

    def test_run_tests_never_authorizes(self):
        bat = (ROOT / "run_tests.bat").read_text(encoding="utf8")
        self.assertIn(f"set {P.ENV}=\n", bat.replace("\r\n", "\n"))
        self.assertNotRegex(bat, rf"{P.ENV}=\s*1")


if __name__ == "__main__":
    unittest.main()
