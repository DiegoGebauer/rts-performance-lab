"""Genera web/e2e/coherence-fixtures.json: Reviews sintéticos de SI-2 producidos por el propio motor.

Reutiliza los constructores de tests/test_strategy_coherence.py (partidas sintéticas, sin datos privados).
Uso (desde la raíz, con el intérprete del núcleo): python -X utf8 scripts/make_coherence_fixtures.py
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]

from rtslab.analysis.review import review  # noqa: E402
from tests.test_strategy import unit, tech  # noqa: E402
from tests.test_strategy_coherence import ARCHERS, BOOM, LAST, scenario  # noqa: E402
from tests.test_strategy import building  # noqa: E402

CASES = {
    # Continuidad de una apertura militar.
    "continuity": scenario([*ARCHERS, unit("Crossbowman", 1200, 4), unit("Archer", 1620, 4), unit("Villager", 1700), LAST]),
    # Cambio legítimo de composición.
    "shift": scenario([*ARCHERS, unit("Knight", 1300, 5), unit("Archer", 1700, 4), LAST]),
    # Composición híbrida: la línea de origen continúa aunque otra clase tenga más órdenes.
    "hybrid": scenario([*ARCHERS, unit("Knight", 1300, 7), unit("Archer", 1300, 4), unit("Villager", 1700), LAST]),
    # Interrupción que merece revisión.
    "interrupted": scenario([*ARCHERS, *BOOM, building("Stable", 1800), LAST]),
    # Evidencia insuficiente: pocas unidades para afirmar nada.
    "insufficient": scenario([*ARCHERS, unit("Archer", 1300, 3), LAST]),
    # Abstención: la hipótesis no se puede reproducir con lo conocido hasta T.
    "unstable": scenario([ARCHERS[0], unit("Archer", 650, 2), tech("Castle Age", 900), tech("Castle Age", 1250),
                          unit("Knight", 1300, 5), LAST], arrivals={1: {"Feudal Age": 600000, "Castle Age": 1450000}}),
}

out = {}
for name, facts in CASES.items():
    report = review(facts)
    out[name] = dict(review=report, strategy=facts["strategy"])
target = ROOT / "web" / "e2e" / "coherence-fixtures.json"
target.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
print(target, {name: [item["id"].removeprefix("finding.coherence_") + ":" + item["params"]["follow"]["outcome"]
                      for item in value["review"]["findings"] if item["theme"] == "coherence"]
               for name, value in out.items()})
