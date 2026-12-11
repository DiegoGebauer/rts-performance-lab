# C2b.1: motor de interpretación del Coach (encargo para Codex)

Delegado por Claude.
- **Plan aprobado** por el usuario el 2026-12-11. Visión general en `docs/tasks/c2b_competitive_coach.md`; este encargo prevalece en los detalles.
- **Ejecutor:** Codex `gpt-6.2-sol` `medium`, en el worktree `D:/Python/rts-performance-lab-codex`, rama `codex/s1`, actualizada a `feature/alpha-03-p0` (`7fe0d9c`).
- **No hagas commit.**

## Lee antes de empezar
- **Skills** (todas en el worktree; no las modifiques): `aoe2-competitive-coach` es la principal; además `aoe2-strategy-analyst`, `aoe2-domain-expert`, `aoe2-replay-analytics` y `aoe2-data-validation` (solo su sección 1).
- **Criterios:** `docs/product_acceptance_criteria.md` y las decisiones 57, 64 y 72–77 de `docs/product_decisions.md`.
- **Motores que consume:** `src/rtslab/analysis/strategy.py` (S1, experimental), `src/rtslab/analysis/investment.py` (I1) y `src/rtslab/knowledge/catalog.py` (K1).
- **Coach actual (solo lectura):** `api/coach.py`, `api/coach_rules.py`, `api/findings.py` y sus pruebas en `api/tests/test_c1.py` y `api/tests/test_k1.py`.

## Objetivo
Crear un motor **puro** que interprete S1, I1, K1 y las métricas existentes y produzca **identificadores con parámetros y evidencia**, priorizados, que respondan a tres preguntas:
1. qué estrategia intentó cada jugador;
2. qué diferencias relevantes hubo;
3. qué debería revisar o practicar el usuario.

**Sin texto visible** (los mensajes irán en el catálogo en inglés de C2b.3), sin LLM y sin ML. El motor no importa `api/`, `web/` ni `ui/`.

## Archivos
| Archivo | Qué hace |
|---|---|
| `src/rtslab/analysis/review.py` | `REVIEW_ALGORITHM_VERSION` y `review(facts, *, thresholds=None) -> dict` |
| `src/rtslab/analysis/review_rules.py` | `REVIEW_RULES_VERSION`, `DEFAULT_THRESHOLDS` y la tabla declarativa de hallazgos (`id`, `type`, fuentes y condiciones) |
| `src/rtslab/analysis/counters.py` | Traslado de las tablas estratégicas de `api/coach_rules.py`, con `source` y `status` por fila (capa 2) |
| `tests/test_review.py` | Pruebas sintéticas |
| `docs/coach_engine.md` | Diseño en español, el **inventario** del Coach actual, la tabla de hallazgos, un mensaje de ejemplo **en inglés** para cada identificador y un ejemplo sintético completo |

**No toques** `api/`, `web/`, `metrics/`, `events/`, el parser, `knowledge/`, `strategy*.py`, `investment.py`, las skills ni las dependencias. **No borres** el Coach actual: su retirada corresponde a C2b.2.

## Entrada: `facts` (dict neutral; lo construirá la API en C2b.2)
`players`, `me`, `duel_confirmed`, `map_name`, `duration_s`, `ages`, `orders`, `idle_tc`, `investment`, `strategy`, `catalog` y `catalog_state`:
- **`players`:** `[{"player": int, "civ": str|None, "team": int|None}]`.
- **`me`:** `int|None`.
- **`ages`:** `{player: {age: {"click_s": float|None, "arrival_s": float|None}}}`.
- **`orders`:** las filas de `investment.summarize`.
- **`idle_tc`:** `{player: {age: seconds|None}}|None`, siempre `estimated`.
- **`investment`:** la salida de `summarize`, o `None`.
- **`strategy`:** la salida de `classify`, o `None`.

Un dato que falta desactiva las reglas que lo necesitan; nunca vale 0.

## Salida
```text
{ review_algorithm_version, review_rules_version, thresholds, state: ready|limited|insufficient,
  strategy:[{player, opening|transition|plan:{status, labels}, experimental:true}],   # pregunta 1
  findings:[{id, type: fact|estimate|difference|hypothesis|recommendation, priority:int, players,
             params:{...}, evidence:"observed"|"estimated", sources:["metrics"|"i1"|"s1"|"catalog"],
             section:"review"|"economy"|"military"|"strategy"|"performance", t_s|null}],
  headline:[≤3 ids de findings], practice:[≤2 ids de recommendation], limits:[ids] }
```
- **`priority`:** es ordinal (1 es la más alta) y sale de los criterios de la skill, por orden: participante del usuario, nivel de evidencia, tamaño frente a su umbral, si es accionable y, por último, el orden temporal. **No es una probabilidad.**
- **`headline`:** sin `me`, es `[]` en team games y en 1v1 elige con los mismos criterios, sin el primero.
- **Ningún campo** de causa ni de resultado de la partida.

## Hallazgos de la versión 1
| id | Tipo | Regla y contexto |
|---|---|---|
| `finding.strategy_read` | hypothesis | Uno por jugador con el resumen de S1 (estado y etiquetas). `mixed`, `ambiguous` e `insufficient_signals` se transmiten tal cual. Siempre `experimental`. |
| `finding.age_timing` | fact | Clic y llegada de cada edad del usuario (o de cada jugador, si no hay `me`). |
| `finding.age_click_gap` | difference | Solo en un duelo confirmado (o un 1v1 con `me`) y con **aperturas comparables**. Una función documentada lo decide: la misma familia de S1, y nunca Fast Castle frente a una apertura militar en el clic de Castle. Diferencia ≥ `age_gap_min_s`. |
| `finding.feudal_military_investment_gap` | difference, estimated | Duelo. Proporción o importe militar de Feudal de I1 (escenario principal) con una diferencia ≥ umbral. Si la cobertura es parcial, aparece el límite. |
| `finding.line_upgrade_not_ordered` | fact | Una mejora clave de la línea dominante del jugador (por ejemplo, Bloodlines con Knights o Fletching con Archers) **no se ordenó**. Requiere: el catálogo confirma la disponibilidad para la civ, la edad alcanzada y suficiente tiempo en esa edad, y al menos `line_units_min` órdenes de la línea. **Es un hecho de órdenes, no un error confirmado:** su `type` nunca es `verified_error`, y `params` lleva `confirmed_error: false`. La mejora pudo venir por otra vía, como una bonificación de civ desconocida (K2). La recomendación asociada es «review», no «you failed». |
| `finding.counter_check` | hypothesis | Contra la línea dominante del rival en un duelo, si se ordenó alguna línea contraria según `counters.py`. Sin juicio de error. Se desactiva si el rival no tiene línea dominante clara. |
| `finding.villager_production_gap` | estimate | Idle TC por edad del usuario por encima de `idle_tc_high_s` o claramente mayor que el del rival en un duelo. Siempre `estimated`. |
| `finding.investment_overview` | estimate | En un duelo, el recurso con mayor diferencia de inversión nominal; se omite si la cobertura es parcial. |
| `recommendation.review_window` | recommendation | Revisar un tramo `t_start`–`t_end` ligado a un hallazgo de diferencia o de producción. |
| `recommendation.practice_habit` | recommendation | Un hábito concreto ligado a un hallazgo, como `keep_tc_queue`, `match_upgrade_with_line` o `scout_then_respond`. **Sin un tiempo objetivo**, salvo el del rival en contexto comparable, citado como `reference: "opponent_same_opening"`. |

**Inventario del Coach actual** (en `docs/coach_engine.md`): una tabla con cada regla de `api/coach.py` y `api/findings.py` (resumen, comparaciones, contrastes de tecnologías, omisiones, Town Centers, respuestas y momentos), con su destino:
- se conserva, con el identificador nuevo;
- se cambia, con el motivo;
- se retira, con el motivo.

Se retiran las recomendaciones con objetivos de timing sin fuente y la detección de aperturas propia, que sustituye S1. No se pierde ninguna capacidad sin justificarlo.

## Criterios de aceptación y pruebas (`tests/test_review.py`, solo sintéticas)
| # | Criterio |
|---|---|
| A1 | Cada hallazgo tiene un caso positivo, un negativo cercano, un contexto que lo desactiva y un caso con el dato ausente (sin hallazgo; nunca 0) |
| A2 | `finding.line_upgrade_not_ordered` nunca es un error: `confirmed_error: false`. Sin catálogo, o con la mejora no disponible para la civ, no hay hallazgo |
| A3 | Fast Castle frente a Scouts → no hay `age_click_gap` en Feudal ni en Castle |
| A4 | Team game sin `me` ni duelo → sin diferencias entre jugadores; solo `strategy_read` y hechos por participante |
| A5 | `headline` ≤ 3, `practice` ≤ 2, y `priority` determinista y documentada |
| A6 | Ninguna recomendación lleva un tiempo objetivo salvo con `reference: "opponent_same_opening"` |
| A7 | S1 `mixed`, `ambiguous` o `insufficient_signals` se transmite sin elegir etiqueta; `experimental: true` |
| A8 | Ninguna clave de resultado ni de causa en la salida (prueba recursiva) |
| A9 | `thresholds` se puede sustituir; una clave desconocida da `ValueError`; los umbrales efectivos van en la salida |
| A10 | Determinismo y versiones presentes |
| A11 | `review.py`, `review_rules.py` y `counters.py` no importan `api`, `web` ni `ui` (prueba sobre el AST) |
| A12 | `state`: `insufficient` sin edades ni órdenes; `limited` si falta S1, I1 o el catálogo |

## Comandos (en el worktree)
```powershell
$env:PYTHONPATH="src"; D:\Python\rts-performance-lab\.venv\Scripts\python.exe -X utf8 -m unittest tests.test_review -v
$env:PYTHONPATH="src"; D:\Python\rts-performance-lab\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests
pyright.cmd --venvpath D:\Python\rts-performance-lab src/rtslab/analysis tests/test_review.py
```
- **Línea base del núcleo:** 198 pruebas, 193 OK y 5 omitidas.
- No definas `RTSLAB_ALLOW_PRIVATE_RECORDINGS`.

## Restricciones
Sin commits, instalaciones, red ni subagentes. No leas `data/` (salvo `data/knowledge`, que no necesitas), `config.local.toml` ni `research/_local/`. Solo datos sintéticos.

## Informe final
Cambios por archivo según A1–A12, el inventario, comandos con resultados, el ejemplo sintético, lo no verificado y las desviaciones.
