"""scripts/codex_preflight.py: pares admitidos y registro de uso al delegar. Sin llamar a Codex ni a ningún modelo."""
import contextlib, importlib.util, io, json, tempfile, unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "codex_preflight.py"
_spec = importlib.util.spec_from_file_location("codex_preflight", SCRIPT)
assert _spec is not None and _spec.loader is not None
L = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(L)


class AllowedPairsTests(unittest.TestCase):
    def test_astra_63_only_medium_and_high(self):
        self.assertEqual(L.ALLOWED["gpt-6.3-astra"], ("medium", "high"))

    def test_previous_models_are_unchanged_and_nothing_stronger_is_allowed(self):
        self.assertEqual(L.ALLOWED["gpt-6-luna"], ("low", "medium"))
        self.assertEqual(L.ALLOWED["gpt-6.2-sol"], ("medium", "high"))
        for efforts in L.ALLOWED.values():
            self.assertFalse({"xhigh", "max", "ultra", "persistent"} & set(efforts))

    def test_exec_args_add_json_only_on_request(self):
        self.assertNotIn("--json", L.exec_args([], "gpt-6.3-astra", "medium"))
        args = L.exec_args(["-c", "x"], "gpt-6.3-astra", "medium", events=True)
        self.assertIn("--json", args)
        self.assertEqual(args[-1], "-")  # el encargo sigue llegando por stdin, tras todas las restricciones


class DelegateTests(unittest.TestCase):
    def run_delegate(self, events, facts, model="gpt-6.3-astra", effort="medium", code=0):
        with tempfile.TemporaryDirectory() as tmp:
            spec = Path(tmp) / "t.md"
            spec.write_text("plan aprobado")
            out = io.StringIO()
            with mock.patch.object(L.subprocess, "run", return_value=SimpleNamespace(stdout=events.encode(), returncode=code)), \
                    mock.patch.object(L, "codex_cmd", return_value=["x"]), mock.patch.object(L, "session_facts", return_value=facts), \
                    contextlib.redirect_stdout(out):
                L.delegate([], model, effort, spec)
        return out.getvalue(), json.loads(out.getvalue().splitlines()[-1].removeprefix("REGISTRO "))

    def test_cumulative_turn_completed_events_are_not_summed(self):
        events = "\n".join([
            '{"type":"thread.started","thread_id":"abc"}',
            '{"type":"turn.completed","usage":{"input_tokens":10,"output_tokens":2}}',
            "linea que no es JSON",
            '{"type":"turn.completed","usage":{"input_tokens":15,"output_tokens":5}}',
        ])
        out, record = self.run_delegate(events, None)
        self.assertEqual(record["uso_informado_por_codex"], {"input_tokens": 15, "output_tokens": 5})  # el último, no 25 ni 7
        self.assertEqual(record["turnos_completados"], 2)
        self.assertIn("linea que no es JSON", out)

    def test_effective_model_is_reported_separately_from_the_requested_one(self):
        events = '{"type":"turn.completed","usage":{"input_tokens":5}}'
        _, same = self.run_delegate(events, {"efectivos": [("gpt-6.3-astra", "medium")], "total": {"input_tokens": 5}})
        self.assertTrue(same["efectivo_coincide_con_lo_solicitado"])
        self.assertTrue(same["uso_coincide_con_el_registro_de_codex"])
        _, other = self.run_delegate(events, {"efectivos": [("gpt-6.2-sol", "high")], "total": {"input_tokens": 9}})
        self.assertFalse(other["efectivo_coincide_con_lo_solicitado"])
        self.assertFalse(other["uso_coincide_con_el_registro_de_codex"])
        self.assertEqual(other["modelo_solicitado"], "gpt-6.3-astra")

    def test_non_ascii_output_in_either_encoding_does_not_crash_and_is_kept(self):
        for raw in ('{"type":"turn.completed","usage":{"input_tokens":1},"x":"guardián"}'.encode("utf8"),
                    '{"type":"turn.completed","usage":{"input_tokens":1},"x":"guardián"}'.encode("cp1252")):
            out, record = self.run_delegate(raw.decode("latin-1"), None)
            self.assertEqual(record["uso_informado_por_codex"], {"input_tokens": 1})
        self.assertEqual(L.decode("guardián".encode("utf8")), "guardián")
        self.assertEqual(L.decode("guardián".encode("cp1252")), "guardián")

    def test_unobservable_data_is_not_invented(self):
        _, record = self.run_delegate("", None, "gpt-6-luna", "low", code=3)
        self.assertEqual(record["uso_informado_por_codex"], "no informado")
        self.assertEqual(record["efectivo"], "no observable")
        self.assertNotIn("efectivo_coincide_con_lo_solicitado", record)


class SessionFactsTests(unittest.TestCase):
    def test_reads_only_model_effort_and_last_cumulative_total(self):
        lines = [
            {"type": "turn_context", "payload": {"model": "gpt-6.3-astra", "effort": "medium", "cwd": "no se lee"}},
            {"type": "event_msg", "payload": {"type": "token_count", "info": {"total_token_usage": {"input_tokens": 3}}}},
            {"type": "event_msg", "payload": {"type": "token_count", "info": {"total_token_usage": {"input_tokens": 8}}}},
        ]
        with tempfile.TemporaryDirectory() as home:
            folder = Path(home) / ".codex" / "sessions" / "2026" / "12" / "18"
            folder.mkdir(parents=True)
            (folder / "rollout-2026-12-18T00-00-00-abc.jsonl").write_text("\n".join(map(json.dumps, lines)), encoding="utf8")
            with mock.patch.object(L.Path, "home", return_value=Path(home)):
                facts = L.session_facts("abc")
                self.assertEqual(facts, {"efectivos": [("gpt-6.3-astra", "medium")], "total": {"input_tokens": 8}})
                self.assertIsNone(L.session_facts("otro"))
                self.assertIsNone(L.session_facts(None))


class CatalogTests(unittest.TestCase):
    ALL_OK = {"gpt-6-luna": [], "gpt-6.2-sol": [], "gpt-6.3-astra": []}

    def test_all_available_has_no_warnings(self):
        self.assertEqual(L.catalog_results(self.ALL_OK, "gpt-6.3-astra", "medium"),
                         ({"gpt-6.3-astra medium existe en el catálogo de Codex": True}, []))

    def test_optional_model_unavailable_does_not_block_other_models(self):
        status = {**self.ALL_OK, "gpt-6.3-astra": ["medium", "high"]}
        results, warnings = L.catalog_results(status, "gpt-6.2-sol", "high")
        self.assertTrue(all(results.values()))
        self.assertEqual(len(warnings), 1)
        self.assertIn("gpt-6.3-astra", warnings[0])
        results, _ = L.catalog_results(status, None, None)  # solo comprobar: nunca falla por eso
        self.assertEqual(results, {})

    def test_the_requested_model_unavailable_does_block_it(self):
        status = {**self.ALL_OK, "gpt-6.3-astra": ["medium", "high"]}
        results, _ = L.catalog_results(status, "gpt-6.3-astra", "medium")
        self.assertEqual(list(results.values()), [False])

    def test_unreadable_catalog_blocks_only_when_delegating(self):
        self.assertEqual(list(L.catalog_results(None, "gpt-6-luna", "low")[0].values()), [False])
        self.assertEqual(L.catalog_results(None)[0], {})


if __name__ == "__main__":
    unittest.main()
