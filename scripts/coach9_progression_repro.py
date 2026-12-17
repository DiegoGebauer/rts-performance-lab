"""Reproducción sintética del diagnóstico de Coach 9 (docs/tasks/coach_9_diagnostico.md).

Pregunta: con Spearmen ordenados antes, presión posterior de Knights y una orden de Pikeman posterior, ¿cuándo
aparece un momento de revisión sobre la progresión tecnológica?

Solo usa los fixtures sintéticos de tests/test_review.py: no lee grabaciones, datos privados ni la base de datos.
No ejecuta pruebas ni modifica el algoritmo. Uso (desde la raíz, con PYTHONPATH=src;.):
    python scripts/coach9_progression_repro.py
"""
from rtslab.analysis.review_rules import DEFAULT_THRESHOLDS
from tests.test_review import CASTLE, KNIGHT, PIKEMAN, SCOUT, SPEAR, order, review, synthetic_facts, unit


def run(label, *extra, knights=6, spears=8, facts_mod=None):
    facts = dict(synthetic_facts(), duration_s=2150, strategy={}, investment={})
    if facts_mod:
        facts_mod(facts)
    orders = (unit(KNIGHT, 1350, knights, player=2), unit(SPEAR, 900, spears),
              unit(SCOUT, 700, 12), unit(KNIGHT, 1240, 12), *extra)
    report = review(dict(facts, orders=orders))
    found = [f"{f['id'].split('.')[-1]}/{f['verdict']}/{f['params'].get('scope', 'late-rule')}"
             for f in report["findings"]
             if f["id"].startswith(("finding.line_upgrade", "finding.counter_upgrade")) and f["params"].get("line") == "spear"]
    status = [m["status"] for m in report["matchups"]] or "no matchup"
    print(f"{label:<62} {status!s:<20} {found or '-'}")


def pike(seconds):
    return order("tech", PIKEMAN, seconds * 1000)


def no_castle(facts):
    facts["ages"][1].pop(CASTLE)


if __name__ == "__main__":
    keys = ("line_units_min", "upgrade_on_time_s", "upgrade_late_s", "counter_response_late_s", "review_window_max_s")
    print("Umbrales:", {key: DEFAULT_THRESHOLDS[key] for key in keys})
    print("Llegada a Castle del jugador: 1230 s (desbloquea Pikeman). Amenaza de Knights: 1350 s.\n")
    run("A. Sin Pikeman")
    run("B. Pikeman +50 s tras la llegada (a tiempo, antes de la amenaza)", pike(1280))
    run("C. Pikeman +150 s (entre 90 s y 300 s, tras la amenaza)", pike(1380))
    run("D. Pikeman +470 s, sin más Spearmen  -> counter_upgrade_late", pike(1700))
    run("E. Pikeman +470 s, con 8 Spearmen más durante la espera", pike(1700), unit(SPEAR, 1500, 8))
    run("F. Pikeman +470 s, con 5 Spearmen extra -> counter_upgrade_late", pike(1700), unit(SPEAR, 1500, 5))
    run("G. Pikeman a 2000 s (fuera de la ventana de 600 s), sin Spearmen extra -> counter_upgrade_late", pike(2000))
    run("H. Knights bajo el mínimo (5), Pikeman +470 s", pike(1700), knights=5)
    run("I. Sin Pikeman, exactamente 6 Spearmen", spears=6)
    run("J. Sin Pikeman, solo 5 Spearmen", spears=5)
    run("K. Pikeman +470 s, sin llegada a Castle conocida", pike(1700), facts_mod=no_castle)
    run("L. Pikeman +470 s, con una orden de tecnología sin identificar", pike(1700), order("tech", None, 1500000))
