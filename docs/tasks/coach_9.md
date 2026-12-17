# Coach 9: Counter Progression & Timing

Delegado por Claude. Bloque autorizado por el usuario el 2026-12-17 (implementación experimental acotada, pruebas sintéticas, documentación, commit y push): este encargo es el plan, implementa directamente.
Nivel: Research & Critical (motor del Coach). Modelo y esfuerzo: gpt-6.2-sol medium.
Skills: aoe2-competitive-coach, aoe2-data-validation (solo sus `SKILL.md`).

## Objetivo
Revisar la **progresión de la línea de counter** del usuario frente a una línea rival, sin que haber ordenado el counter antes invalide la revisión posterior. Escenarios prioritarios: línea **Spearman** frente a la línea **Knight**, y línea **Skirmisher** frente a la línea **Archer**.

## Reuse Before Build: lo que ya existe y NO se toca
`docs/coach_engine.md` y `src/rtslab/analysis/review.py`:
- Estados de matchup (`already_ordered`, `composition`, `answered`, `late`, `not_ordered`, `too_short`, `unknown`) y sus hallazgos `finding.counter_check`, `counter_option`, `counter_late`.
- Mejoras de línea para la **línea dominante** del usuario por edad: `_missing_upgrade` (`line_upgrade_not_ordered`), `_on_time_upgrade` (`line_upgrade_on_time`), y `_late_upgrades` (`line_upgrade_late`, cualquier línea con unidades suficientes).
- Umbrales: `line_units_min` (6), `line_upgrade_age_min_s` (180), `upgrade_on_time_s` (90), `upgrade_late_s` (300), `counter_threat_units_min` (6), `counter_response_late_s` (180), `review_window_max_s` (600).

**Hueco que cubre este bloque:** hoy `line_upgrade_not_ordered` y `line_upgrade_on_time` solo se evalúan para la línea dominante del usuario en cada edad. Una línea de counter que no domina (p. ej. 8 Spearmen entre muchas otras unidades), o que se ordenó **antes** de que la amenaza llegara al umbral (`already_ordered`), no recibe revisión de su progresión. Esa es la única funcionalidad nueva.

## Archivos que puedes modificar
`src/rtslab/analysis/review.py`, `src/rtslab/analysis/counters.py`, `tests/test_review.py`. Si alguna prueba existente de `api/tests/` fija `REVIEW_ALGORITHM_VERSION`, ajústala solo en ese valor.

## Fuera de alcance (no tocar)
`web/` (frontend y sus mensajes), `api/` salvo lo dicho arriba, parser, `ingest/`, `events/`, `metrics/`, Capability Gates, contratos HTTP y esquemas (`api/schemas.py`, `openapi.json`), `review_rules.py` (**ni identificadores de hallazgo nuevos, ni umbrales nuevos, ni cambios de `CHECK_VERDICTS`**), dependencias, documentación (la escribe Claude), commits, cualquier grabación real o `data/`.

## Requisitos

### 1. Tabla de foco (`counters.py`)
`PROGRESSION_FOCUS = {"knight": "spear", "archer": "skirmisher"}`: línea rival → línea propia cuyo progreso se revisa (claves de `LINES`). Con comentario: hipótesis curada, `status = "hypothesis"`, ampliable por separado; solo estos dos escenarios están autorizados en este bloque.

### 2. Función `_counter_progression` (`review.py`)
Se invoca desde `_matchups` justo después de registrar el `matchup` de una línea rival `line` en `PROGRESSION_FOCUS`, solo cuando `complete` y `status in ("answered", "late", "already_ordered", "composition")`. Con `not_ordered`, `too_short` o `unknown` no hace nada (ya los cubren sus reglas; sin datos no se inventa nada).

Sea `focus = PROGRESSION_FOCUS[line]`, `techs = _tech_orders(p)` y `rows` = `_line_orders(p.orders, p.civ, catalog, require_amount=True)`:
1. Si `known` es falso, o `None in techs`, o `p.duration_s is None`: no emite nada (información insuficiente).
2. Para cada edad `a` desde la edad del matchup hasta Imperial con ventana propia `p.window(a)` no nula: `span = (max(w[0], threat), min(w[1], max(w[0], threat) + thresholds["review_window_max_s"]))`; si `span[1] <= span[0]`, se salta.
3. `amount` = unidades de la línea `focus` ordenadas **acumuladas hasta `span[1]`, incluidas las anteriores a `threat`** (esto es lo que impide que un counter ordenado antes invalide la revisión). Si `amount < thresholds["line_units_min"]`: no hay oportunidad, se salta.
4. Mejoras a revisar: `step_techs` y `keys` y `next_step` exactamente como en `_military` (`_next_upgrade`, `_key_upgrades`, las mejoras de paso del catálogo). Reutiliza esa construcción: extrae un helper común si evita duplicar código, sin cambiar el comportamiento de `_military`.
5. Llama a los helpers existentes con una instancia **desechable** de `Checks()` (la cobertura de reglas del Coach no cambia):
   - `_on_time_upgrade(p, a, focus, amount, catalog, thresholds, step_techs + keys, techs, scratch)`; si devuelve un hallazgo, se emite una vez por `focus` (`finding.line_upgrade_on_time`, veredicto `strength`).
   - `_missing_upgrade(p, a, span, focus, amount, catalog, thresholds, upgrades, techs, scratch)`; si devuelve un hallazgo se emite **una vez por `focus`** con **veredicto `context`** (no `improvement`: la relevancia en este matchup es una hipótesis; es un *Key moment to review*), `window=span`, y `start_s`, `end_s` = `span`.
6. A los `params` de ambos añade: `scope="counter_progression"`, `opposing_line=line`, `matchup_status=status`, `focus_line=focus`. Conserva `confirmed_error=False` y `rule_status="hypothesis"`.
7. Evidencia y base de edad: si alguna edad usada procede de una cota estimada (`p.with_age_bounds("hi")`, como hace `_matchups` con `timed`), el hallazgo lleva `evidence="estimated"` y `age_basis="estimated"`; si no, `observed`. Usa la participante con cotas (`timed`) para las llegadas, igual que `_matchups`.

### 3. Sin duplicados con la línea dominante
Si el mismo `id`, jugador y `params["line"]` ya fue emitido por `_military` (línea dominante), el candidato con `scope == "counter_progression"` se descarta en `review()` antes de seleccionar y numerar. Prevalece siempre el hallazgo de `_military`.

### 4. Estados diferenciados (cómo se leen, sin contrato nuevo)
- Counter seleccionado: `counter_check`/`already_ordered`/`composition` (existente).
- Counter a tiempo o tarde: `counter_check` fortaleza / `counter_late` (existente).
- Mejora tecnológica ordenada: `line_upgrade_on_time` con `scope = "counter_progression"` (fortaleza, existente en forma).
- Ventana que merece revisión: `line_upgrade_not_ordered` con veredicto `context` y `scope = "counter_progression"` (Key moment to review).
- Información insuficiente: sin hallazgo; el matchup queda `unknown` o la función se abstiene (pasos 1-3).
Ningún texto ni parámetro afirma producción, mejoras completadas, bajas, recursos o resultados de combate; solo órdenes registradas.

### 5. Versión
`REVIEW_ALGORITHM_VERSION` pasa de 8 a 9. `REVIEW_RULES_VERSION` no cambia. Ningún umbral nuevo en `DEFAULT_THRESHOLDS`.

## Criterios de aceptación y pruebas (`tests/test_review.py`, nueva clase `CoachNineTests`, catálogo y órdenes sintéticos; reutiliza `synthetic_catalog`, `synthetic_facts`, `unit`, `order`, `entries`)
1. **Knight → Spear, counter ordenado antes de la amenaza (`already_ordered`):** el rival (jugador 2) pide ≥ 6 Knights en Castle; el usuario ya tenía ≥ 6 Spearmen ordenados antes de `threat_s` y no ordena la mejora Pikeman. Resultado: un `line_upgrade_not_ordered` con `verdict == "context"`, `scope == "counter_progression"`, `matchup_status == "already_ordered"`, `start_s >= threat_s`, y su ventana no supera `review_window_max_s`. El counter previo no lo suprime.
2. **Mejora ordenada a tiempo:** igual, pero con la orden de Pikeman dentro de `upgrade_on_time_s` desde la llegada del usuario a Castle: `line_upgrade_on_time`, `strength`, `scope == "counter_progression"`, y ningún `not_ordered` para esa línea.
3. **Sin oportunidad:** con menos de `line_units_min` unidades de la línea de counter, no hay hallazgo; con rival que no alcanza el umbral, no hay matchup ni hallazgo.
4. **Estados excluidos:** con `not_ordered` y con `unknown` (historial de órdenes con `amount` desconocido, o `tech` con `id None`) no se emite nada de progresión; los hallazgos existentes no cambian.
5. **Sin duplicado con la línea dominante:** si la línea de counter es la dominante del usuario, solo existe el hallazgo de `_military` (`improvement` o `strength`), ninguno con `scope == "counter_progression"`.
6. **Skirmisher → Archer:** el rival pide ≥ 6 Archers en Feudal; el usuario ordena ≥ 6 Skirmishers y no investiga Fletching: `line_upgrade_not_ordered`, `context`, `scope == "counter_progression"`, con `Fletching` en `missing`. Con Fletching ordenado a tiempo: `line_upgrade_on_time`.
7. **Cobertura intacta:** `report["checks"]` (identificadores, veredictos y estados) es idéntico con y sin las órdenes de progresión añadidas cuando solo difieren en esa progresión; las claves de `DEFAULT_THRESHOLDS` y `CHECK_VERDICTS` no cambian.
8. **Determinismo y límites:** dos llamadas dan el mismo informe; ningún `params` contiene `hits`, `dps`, `win`, `kills`, `casualties`; con la participante estimada (cota de edad), el hallazgo lleva `evidence == "estimated"`.
9. `REVIEW_ALGORITHM_VERSION == 9` y la prueba existente que lo compruebe sigue en pie.
10. Suite completa en el worktree (`PYTHONPATH=src;tests;.`) y `api/tests` pasan; Pyright sin errores nuevos en los archivos tocados; `git diff --check` limpio.

## Informe final
Por archivo según estos criterios, pruebas y resultados, lo no verificado, desviaciones y dudas. No hagas commit.

## Resultado (2026-12-17)
Implementado por Codex `gpt-6.2-sol` `medium` en el worktree y auditado por Claude sin defectos. Ajuste de Claude, consecuencia directa de la versión: `web/e2e/performance-fixture.json` (fixture generado que comprueba `api/tests/test_performance.py`) pasa `review_algorithm` de 8 a 9 en sus 10 apariciones; el frontend no se toca.

Verificación en el worktree: núcleo 559 pruebas OK (5 omitidas), API 103 OK (4 omitidas, con `.venv-web`), Pyright 0 errores en los archivos tocados, `git diff --check` limpio. Las diez pruebas nuevas son sintéticas: comprueban el comportamiento del motor, no la precisión competitiva. No se leyó ninguna grabación.
