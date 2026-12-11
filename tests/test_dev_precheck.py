"""scripts/dev_precheck.py: comprobación previa de solo lectura. Solo carpetas temporales y datos sintéticos."""
import importlib.util, re, socket, subprocess, tempfile, unittest
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "dev_precheck.py"
_spec = importlib.util.spec_from_file_location("dev_precheck", SCRIPT)
P = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(P)

GIT = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid"]


def statuses(rows):
    return [status for status, _ in rows]


class PortTests(unittest.TestCase):
    def test_listening_port_is_busy_and_closed_port_is_free(self):
        with socket.socket() as server:
            server.bind(("127.0.0.1", 0))
            server.listen()
            busy = server.getsockname()[1]
            with mock.patch.object(P, "port_owner", return_value=""):
                self.assertEqual(statuses(P.check_ports([busy])), [P.FAIL])
        self.assertEqual(statuses(P.check_ports([busy])), [P.OK])


class GitTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)
        subprocess.run([*GIT, "-C", str(self.repo), "commit", "-q", "--allow-empty", "-m", "x"], check=True)

    def tearDown(self):
        self.tmp.cleanup()

    def test_clean_repo_passes(self):
        self.assertEqual(statuses(P.check_git(self.repo, "wt", must_be_clean=True)), [P.OK, P.OK])

    def test_dirty_worktree_fails_but_dirty_main_only_warns(self):
        (self.repo / "nuevo.txt").write_text("x")
        self.assertIn(P.FAIL, statuses(P.check_git(self.repo, "wt", must_be_clean=True)))
        self.assertIn(P.WARN, statuses(P.check_git(self.repo, "main", must_be_clean=False)))

    def test_missing_or_non_git_folder_fails(self):
        self.assertEqual(statuses(P.check_git(self.repo / "no-existe", "wt", True)), [P.FAIL])
        with tempfile.TemporaryDirectory() as plain:
            self.assertEqual(statuses(P.check_git(Path(plain), "wt", True)), [P.FAIL])


class EnvTests(unittest.TestCase):
    def test_reports_each_missing_environment_and_nothing_unrequested(self):
        with tempfile.TemporaryDirectory() as tmp:
            main = Path(tmp)
            self.assertEqual(P.check_envs(main, main, core=False, web=False), [])
            self.assertEqual(statuses(P.check_envs(main, main, core=True, web=True)), [P.FAIL] * 3)
            (main / ".venv" / "Scripts").mkdir(parents=True)
            (main / ".venv" / "Scripts" / "python.exe").write_text("")
            self.assertEqual(statuses(P.check_envs(main, main, core=True, web=False)), [P.OK])


class SpecTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.main = Path(self.tmp.name)
        (self.main / "docs" / "tasks").mkdir(parents=True)

    def tearDown(self):
        self.tmp.cleanup()

    def spec(self, text, name="t.md"):
        path = self.main / "docs" / "tasks" / name
        path.write_text(text, encoding="utf8")
        return path

    def test_approved_plan_is_required(self):
        ok = self.spec("Este encargo es el plan ya aprobado. Autorizaciones y límites. Criterios de aceptación.")
        self.assertNotIn(P.FAIL, statuses(P.check_spec(self.main, ok, None, None)))
        bad = self.spec("Autorizaciones. Alcance. Criterios de aceptación.", "b.md")
        self.assertIn(P.FAIL, statuses(P.check_spec(self.main, bad, None, None)))

    def test_missing_sections_only_warn(self):
        rows = P.check_spec(self.main, self.spec("Plan aprobado."), None, None)
        self.assertNotIn(P.FAIL, statuses(rows))
        self.assertIn(P.WARN, statuses(rows))

    def test_spec_outside_tasks_or_empty_is_rejected(self):
        outside = self.main / "otro.md"
        outside.write_text("plan aprobado")
        self.assertEqual(statuses(P.check_spec(self.main, outside, None, None)), [P.FAIL])
        self.assertEqual(statuses(P.check_spec(self.main, self.spec(""), None, None)), [P.FAIL])

    def test_model_pair_is_checked_against_preflight_list(self):
        spec = self.spec("Plan aprobado. Autorizaciones. Alcance. Criterios de aceptación.")
        with mock.patch.object(P, "allowed_pairs", return_value={"gpt-6.2-sol": ("medium", "high")}):
            self.assertNotIn(P.FAIL, statuses(P.check_spec(self.main, spec, "gpt-6.2-sol", "medium")))
            self.assertIn(P.FAIL, statuses(P.check_spec(self.main, spec, "gpt-6.2-sol", "low")))
            self.assertIn(P.FAIL, statuses(P.check_spec(self.main, spec, "otro", "medium")))

    def test_allowed_pairs_come_from_the_real_preflight(self):
        pairs = P.allowed_pairs(P.MAIN)
        self.assertIn("medium", pairs["gpt-6-luna"])


class ReadOnlyTests(unittest.TestCase):
    def test_script_has_no_write_or_process_control(self):
        source = SCRIPT.read_text(encoding="utf8")
        for pattern in (r"taskkill", r"\.kill\(", r"terminate\(", r"write_text", r"write_bytes", r"unlink", r"rmtree",
                        r"\bopen\(", r"pip\s+install", r"npm\s+install"):
            self.assertIsNone(re.search(pattern, source), pattern)


if __name__ == "__main__":
    unittest.main()
