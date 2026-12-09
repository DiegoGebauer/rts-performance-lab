import unittest

from rtslab.ingest.completeness import assess, is_stable


class CompletenessTests(unittest.TestCase):
    def test_invalid_parser_result_uses_first_error(self):
        for meta in (
            {"header_ok": False, "parse_complete": True},
            {"header_ok": True, "parse_complete": False},
        ):
            with self.subTest(meta=meta):
                result = assess(dict(meta, end_confirmed=True, errors=["primer error", "otro error"]))
                self.assertEqual(result, ("unreadable", ("primer error",)))

    def test_missing_keys(self):
        with self.subTest(state="unreadable"):
            result = assess({})
            self.assertEqual(result.state, "unreadable")
            self.assertTrue(result.reasons)
        with self.subTest(state="awaiting_end"):
            result = assess({"header_ok": True, "parse_complete": True})
            self.assertEqual(result.state, "awaiting_end")
            self.assertTrue(result.reasons)

    def test_usable_parser_result(self):
        cases = (
            ({"end_confirmed": True, "postgame_status": "ok"}, "complete", "coincide"),
            ({"postgame_status": "absent"}, "awaiting_end", "no se encontró"),
            ({"postgame_status": "ok"}, "end_unverified", "duración"),
            ({"postgame_status": "unreadable"}, "end_unverified", "No se pudo leer"),
            ({"postgame_status": "unreadable", "postgame_error": "EOFError: "}, "end_unverified", "EOFError:"),
        )
        for evidence, state, reason in cases:
            with self.subTest(evidence=evidence):
                result = assess(dict(evidence, header_ok=True, parse_complete=True))
                self.assertEqual(result.state, state)
                self.assertIn(reason, result.reasons[0])


class StabilityTests(unittest.TestCase):
    def test_final_run_of_observations(self):
        cases = (
            ("vacía", [], 60, False),
            ("única", [(0, 4, 10)], 60, False),
            ("espera insuficiente", [(0, 4, 10), (20, 4, 10)], 29, False),
            ("espera cumplida", [(0, 4, 10), (20, 4, 10)], 30, True),
            ("tamaño nuevo", [(0, 4, 10), (10, 4, 10), (20, 8, 10)], 60, False),
            ("mtime nuevo", [(0, 4, 10), (10, 4, 10), (20, 4, 11)], 60, False),
            ("tamaño cero", [(0, 0, 10), (30, 0, 10)], 60, False),
            ("reloj anterior al tramo", [(20, 4, 10), (30, 4, 10)], 19, False),
            ("estable tras cambios", [(0, 4, 10), (5, 2, 9), (10, 4, 10), (30, 4, 10)], 40, True),
            ("tiempo contado desde el último cambio", [(0, 4, 10), (5, 2, 9), (10, 4, 10), (30, 4, 10)], 39, False),
        )
        for label, observations, now, expected in cases:
            with self.subTest(label=label):
                self.assertIs(is_stable(observations, now), expected)

    def test_custom_thresholds(self):
        observations = [(10, 4, 10), (15, 4, 10)]
        self.assertTrue(is_stable(observations, 15, settle_s=5))
        self.assertFalse(is_stable(observations, 15, settle_s=5, min_observations=3))
        self.assertFalse(is_stable(observations, 9, settle_s=-5))
