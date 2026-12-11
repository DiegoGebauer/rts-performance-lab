# C2b.1: ronda de corrección (encargo para Codex)

Delegado por Claude tras la auditoría del 2026-12-11. Es la única ronda autorizada.
- **Ejecutor:** Codex `gpt-6.2-sol` `medium`, en el mismo worktree y la misma rama (`codex/s1`), sobre los archivos sin commit de C2b.1.
- **Base:** `docs/tasks/c2b_1_motor_coach.md` sigue vigente, salvo en lo que cambia este encargo.
- **No hagas commit.**

## Alcance
- **Puedes tocar:** `src/rtslab/analysis/review.py`, `review_rules.py`, `tests/test_review.py` y `docs/coach_engine.md`.
- **No toques nada más:** ni `counters.py`, salvo que lo exija D4, ni S1, I1, K1, `api/`, `web/` o las skills.
- **Versiones:** sube `REVIEW_RULES_VERSION` a 2. `REVIEW_ALGORITHM_VERSION` también sube a 2 porque cambia la selección.

## Defectos confirmados (ejemplo sintético de `docs/coach_engine.md`)
**D1. Las recomendaciones ignoran el sentido de la diferencia.**
- **Qué pasa:** el usuario hizo clic a Castle 80 s **antes** que el rival y el motor le recomienda revisar ese tramo (prioridad 2, y además entra en `practice`). Lo mismo ocurre en Feudal. `counter_check` también genera `scout_then_respond` cuando el usuario **sí** respondió.
- **Corrección:** cada regla declara en `review_rules.py` qué recomendación puede generar y en qué condición:

  | Hallazgo | Recomendación permitida | Condición |
  |---|---|---|
  | `age_click_gap` | `review_window` | Solo si el clic del usuario es el posterior. Añade `params.user_side: "earlier" \| "later"` al hallazgo |
  | `villager_production_gap` | `review_window` y `practice_habit` (`keep_tc_queue`) | Siempre, pues es el Idle TC del usuario |
  | `line_upgrade_not_ordered` | `practice_habit` (`match_upgrade_with_line`) | Solo si el jugador es el usuario |
  | `feudal_military_investment_gap` | `review_window` | Neutral: «compare», sin hábito. Una inversión militar distinta no es mejor ni peor |
  | `counter_check` | ninguna | Es una respuesta ya ordenada |

  El resto de hallazgos no genera recomendaciones.

**D2. El hecho de contexto ocupa el `headline`.**
- **Qué pasa:** `finding.age_timing` (un clic o una llegada sin comparación) entra en el titular y desplaza al gap de Idle TC.
- **Corrección:** cada regla declara `headline: bool`. Son `false` `strategy_read`, que ya responde la pregunta 1 en el bloque `strategy`, `age_timing` e `investment_overview`, que son contexto. Las recomendaciones van solo a `practice`.

**D3. `investment_gap_min = 1` infla la prioridad.**
- **Qué pasa:** una diferencia de 830 de oro da un tamaño de 830 y supera a hallazgos más accionables del mismo nivel.
- **Corrección:** el valor por defecto pasa a 200, el mismo criterio que `feudal_military_amount_gap_min`. Además, `size` se limita a 3 en **todas** las reglas, para que el tamaño ordene sin anular el resto de criterios.

**D4. `headline` y `practice` apuntan a identificadores que se repiten.**
- **Qué pasa:** dos `age_click_gap` (Feudal y Castle) son indistinguibles en la selección, y `practice` deduplica por id en lugar de elegir las dos mejores recomendaciones.
- **Corrección:** `headline` y `practice` pasan a ser listas de `priority` (enteros únicos) de hallazgos concretos, ≤3 y ≤2. Se eligen por orden de prioridad entre los elegibles, sin deduplicar por id. Para que haya variedad, `practice` no repite el mismo `finding_id` de origen.

## Criterios de aceptación adicionales (pruebas sintéticas)
| # | Criterio |
|---|---|
| B1 | Si el usuario hace clic antes → hay `age_click_gap` con `user_side: "earlier"` y ninguna recomendación asociada. Si hace clic después → `review_window` con `user_side: "later"` |
| B2 | `counter_check` nunca genera recomendaciones |
| B3 | En el ejemplo documentado, `headline` no contiene `age_timing`, `strategy_read` ni `investment_overview`, y `practice` contiene la recomendación `keep_tc_queue` o la `review_window` de Idle TC |
| B4 | Con `size` limitado a 3, una diferencia de inversión muy grande no supera a un hallazgo `observed` ni rompe el orden de los criterios de la skill |
| B5 | `headline` y `practice` contienen `priority` únicos que existen en `findings`; ≤3 y ≤2 |
| B6 | Las pruebas A1–A12 siguen pasando, adaptadas al nuevo formato de selección |

Actualiza en `docs/coach_engine.md` la tabla de hallazgos, la columna de recomendaciones, el ejemplo con su nueva prioridad y su selección, y las versiones.

## Comandos (en el worktree)
```powershell
$env:PYTHONPATH="src"; D:\Python\rts-performance-lab\.venv\Scripts\python.exe -X utf8 -m unittest tests.test_review -v
$env:PYTHONPATH="src"; D:\Python\rts-performance-lab\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests
pyright.cmd --venvpath D:\Python\rts-performance-lab src/rtslab/analysis tests/test_review.py
```
- **Línea base:** 219 pruebas, 214 OK y 5 omitidas.
- No definas `RTSLAB_ALLOW_PRIVATE_RECORDINGS`.

## Restricciones
Sin commits, instalaciones, red ni subagentes. Sin datos privados.

## Informe final
Cambios por defecto (D1–D4) y por criterio (B1–B6), comandos con resultados, la nueva tabla del ejemplo y las desviaciones.
