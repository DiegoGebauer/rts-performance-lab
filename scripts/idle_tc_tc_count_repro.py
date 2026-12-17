"""Reproducción sintética del diagnóstico de Macro & Data Quality 1 (docs/tasks/macro_dq_1_diagnostico.md).

Pregunta: ¿qué es `n_tcs` en las filas de Idle TC por edad y a qué afecta?
Solo usa constructores sintéticos de tests/test_poc.py: no lee grabaciones ni datos privados, no ejecuta pruebas
y no modifica ningún algoritmo. Uso (desde la raíz, con el entorno de la API):
    PYTHONPATH=src;tests;. python scripts/idle_tc_tc_count_repro.py
"""
from api.adapter import idle_issues
from rtslab.metrics.metrics import idle_tc
from test_poc import age_row, vq

FEUDAL, CASTLE, IMPERIAL = "Feudal Age", "Castle Age", "Imperial Age"
AGES = [age_row(1, FEUDAL, 480_000, 600_000), age_row(1, CASTLE, 1_060_000, 1_200_000),
        age_row(1, IMPERIAL, 1_700_000, 1_800_000)]
DURATION_MS = 2_000_000
ONE_TC = [vq(t, tc=1) for t in range(0, DURATION_MS, 25_000)]  # TC 1 con aldeanos durante toda la partida
SECOND_TC = [vq(1_300_000, tc=2)]                              # el TC 2 recibe su primera orden en Castle


def rows_for(prod):
    rows, _ = idle_tc(prod, [], AGES, DURATION_MS, 1.0)
    return [r for r in rows if r["batch_exponent"] == 1.0 and r["multi_tc_rule"] == "earliest_finish"]


def show(label, rows):
    print(label)
    for r in rows:
        print(f"  {r['age']:<13} n_tcs={r['n_tcs']}  idle_s={r['idle_s']}  idle_bound_s={r['idle_bound_s']}")


if __name__ == "__main__":
    a, b = rows_for(ONE_TC), rows_for(ONE_TC + SECOND_TC)
    show("A. Un solo TC con aldeanos en toda la partida", a)
    show("B. Igual, y un 2.º TC recibe su primera orden de aldeanos en Castle (1300 s)", b)
    print("\nidle_s de Dark y Feudal con y sin el 2.º TC:",
          [(x["age"], x["idle_s"], y["idle_s"]) for x, y in zip(a, b) if x["age"] in ("Dark Age", "Feudal Age")])
    players = [dict(player=1, multi_target_orders=0, unknown_tc_orders=0, n_tcs=a[0]["n_tcs"]),
               dict(player=2, multi_target_orders=0, unknown_tc_orders=0, n_tcs=b[0]["n_tcs"])]
    print("Comparabilidad entre A y B (adapter.idle_issues):", idle_issues({1, 2}, players))
