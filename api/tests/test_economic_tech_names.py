import re
import unittest
from pathlib import Path

from rtslab.analysis.production_modifiers import OTHER_ECONOMY, WEI_VERIFIED
from rtslab.knowledge import refdata


class EconomicTechnologyNamesTest(unittest.TestCase):
    def test_frontend_names_match_engine_classification(self):
        source = (Path(__file__).resolve().parents[2] / "web/lib/economic-timings.ts").read_text(encoding="utf-8")
        block = re.search(r"ECONOMIC_TECHS\s*=\s*\[(.*?)\]\s+as const", source, re.S)
        self.assertIsNotNone(block, "ECONOMIC_TECHS list was not found")
        frontend = set(re.findall(r'"([^"]+)"', block.group(1)))
        engine = set(OTHER_ECONOMY)
        engine.update(refdata.tech(tech_id) for tech_id in WEI_VERIFIED)
        self.assertEqual(frontend, engine)


if __name__ == "__main__":
    unittest.main()
