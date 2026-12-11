import ast
import re
import unittest

from rtslab.analysis.counters import COUNTERS
from api.settings import ROOT


class CatalogBoundaryTests(unittest.TestCase):
    def test_game_rule_tables_stay_out_of_the_api(self):
        banned = {"TECH_AGE", "TECH_PREREQUISITES", "BASE_BUTTON"}
        for path in (ROOT / "api").glob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf8"), filename=path.name)
            bindings = {node.id for node in ast.walk(tree)
                        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)}
            self.assertFalse(banned & bindings, path.name)
        self.assertTrue(all(type(ident) is int for matchup in COUNTERS.values()
                            for option in matchup.options for ident in option.unit_ids))

    def test_text_attributes_extraction_limits_to_the_current_engine(self):
        paths = list((ROOT / "api").glob("*.py"))
        web = ROOT / "web"
        for folder in ("app", "components", "lib", "e2e"):
            paths.extend(path for path in (web / folder).rglob("*")
                         if path.suffix in (".ts", ".tsx", ".mjs", ".json"))
        categorical = re.compile(r"(?:grabación|replay)\s+no\s+(?:permite|confirma|muestra|indica)\b",
                                 re.IGNORECASE)
        for path in paths:
            self.assertNotRegex(path.read_text(encoding="utf8"), categorical, str(path.relative_to(ROOT)))

    def test_unavailable_metrics_explain_the_limit(self):
        from api.adapter import LIMITATIONS

        limits = dict(LIMITATIONS)
        for code in ("housed", "resources", "population", "army_alive", "damage", "casualties"):
            with self.subTest(code=code):
                message = limits[code]
                self.assertIn("Nuestro motor actual no puede", message)
                self.assertIn("de forma fiable a partir de la grabación", message)
        messages = (ROOT / "web/lib/messages/en.ts").read_text(encoding="utf8")
        for code in limits:
            self.assertRegex(messages, rf"\b{code}:")
