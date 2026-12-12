# C2b.5b · Estabilización de Strategy Engine y Coach (#2, #3, #6, #7)

Delegado por Claude. Plan aprobado por el usuario el 2026-12-12: este encargo es el plan, implementa directamente.
Nivel: Feature (motores). Modelo y esfuerzo: `gpt-6.2-sol` `medium`.
Skills: lee `.claude/skills/aoe2-strategy-analyst/SKILL.md` y `.claude/skills/aoe2-competitive-coach/SKILL.md`. Nada más.

No audites el proyecto. Lee solo los archivos del alcance y lo que importen. Origen: `docs/tasks/c2b_5_estabilizacion_backlog.md` (#2, #3, #6, #7).

## Archivos que puedes modificar
- `src/rtslab/analysis/strategy.py`, `strategy_rules.py`, `review.py`, `review_rules.py`
- `api/review.py` (solo pasar la duración a `classify`)
- `web/lib/messages/en.ts`, `web/lib/messages/en.test.ts`, `web/components/review.tsx`, `web/components/obsidian/strategy.tsx`
- `tests/test_strategy.py`, `tests/test_review.py`, `api/tests/test_review.py`
- `web/e2e/coach-fixtures.json` (solo regenerado con el generador) y `web/e2e/*.spec.ts` (solo expectativas que cambien por este encargo)
- `docs/strategy_engine.md`, `docs/coach_engine.md`

## Fuera de alcance
`api/schemas.py`, `api/openapi.json` (el contrato público **no cambia**: si algo lo exige, detente e infórmalo), `metrics/`, `events/`, `ingest/`, `knowledge/`, `counters.py`, `ui/`, progresión tecnológica (#13, #14), gráficos, rediseño y los demás puntos del backlog.

## #2 · Ventanas dentro de la duración real
- `classify` recibe `duration_s: float | None = None` (solo por nombre). `api/review.py` pasa la duración de la cabecera.
- Con duración conocida y positiva: apertura termina en `min(feudal + ventana, clic de Castle, llegada a Castle, duración)`; transición en `min(castle + ventana, duración)`; la ventana del plan termina en la duración. Ninguna `window.to_s` la supera.
- Una orden en el instante exacto del final cuenta cuando la ventana se ha recortado por el final de la grabación (el límite nominal sigue siendo exclusivo).
- Órdenes y llegadas posteriores a la duración se ignoran: no se inventa nada tras el final.
- Sin duración, el comportamiento no cambia.
- Sin llegada a Feudal o a Castle, el nivel correspondiente sigue en `insufficient_signals` con `window: null`.
- Añade a `participants[].signals` los booleanos `opening_window_truncated` y `transition_window_truncated`: `true` solo si el final de la grabación cortó la ventana antes de su límite nominal (fin por tiempo, clic o llegada). No añadas estados ni campos de esquema.
- Web: en Strategy y en la lectura de Match Review, un nivel `insufficient_signals` con su booleano en `true` se lee «Insufficient signals · recording ended before the window closed».

## #3 · Militia no es un Drush confirmado
Una orden de Militia es una orden. El replay no permite verificar un ataque (`execution` sigue `not_evaluated`).
- Los ids `opening.drush` y `opening.drush_fc` se conservan. Sus textos pasan a «Militia ordered in Dark Age» y «Militia ordered in Dark Age + Fast Castle». Ningún texto de la web muestra «Drush».
- `opening.maa`: exige una orden de Man-at-Arms en la ventana de Feudal y `maa_min` órdenes de Militia **desde el inicio hasta el final de la ventana de apertura** (Dark y Feudal; señal `opening_militia`). Así se reconoce la mejora de las Militia pedidas en Dark. Si además se cumple `opening.drush`, quedan las dos etiquetas (`mixed`).
- `opening.militia_line` no cambia.
- `plan.early_aggression`: `opening.drush` y `opening.drush_fc` **no** cuentan como apertura militar (como ya ocurre con `opening.fast_castle`): pedir Militia en Dark no basta para inferir agresión. Otra apertura militar presente sí cuenta.
- Sin reglas por civilización ni umbrales nuevos.

## #6 · Counter repetido por edad
- El motor de revisión une los `finding.counter_check` con los mismos `players`, `opposing_line`, `ordered_line`, `ordered_root_id` y `counter` en un solo hallazgo.
- `params.ages`: lista de las edades afectadas, en orden (también cuando hay una sola). `params.age` y `t_s` son los de la primera. `params.options`: unión sin duplicados.
- Si cambia cualquiera de esos campos (otra línea, otro counter, otro participante), siguen separados. No toques otras reglas ni la selección de recomendaciones.
- El mensaje web cita todas las edades («... in Feudal Age and Castle Age») y usa `age` si falta `ages`.

## #7 · Explicar la ausencia de recomendaciones (solo web)
- El bloque «Practise next» se muestra siempre; sin elementos, una sola línea, por este orden:
  1. `review.state == "insufficient"`: «Not enough recorded data to evaluate practice items.»
  2. Participante no identificado (la identidad no es `manual` ni `profile`, igual que `api/review.py`): «Confirm which participant you are to get practice items.»
  3. `review.state == "limited"`: «No practice item from the available data. Some sources were unavailable, so not every rule was evaluated.»
  4. En otro caso: «No finding met the conditions for a practice item.»
- «What stood out» vacío con `limited`: «No headline findings from the available data. Not every rule was evaluated.» Los otros estados no cambian.
- La elección del texto es una función pura en `en.ts`, con prueba unitaria. No añadas recomendaciones ni cambies el motor para producirlas.

## Versiones
`strategy.ALGORITHM_VERSION` 1→2, `RULES_VERSION` 2→3, `REVIEW_ALGORITHM_VERSION` 2→3, `REVIEW_RULES_VERSION` 2→3. Actualiza `docs/strategy_engine.md` (incluido su ejemplo reproducible, que debe seguir ejecutándose, y la limitación de duración) y `docs/coach_engine.md`.

## Criterios de aceptación y pruebas sintéticas
- #2: fin antes del límite de apertura; fin en Dark Age (sin Feudal); Feudal sin Castle y fin temprano; fin a mitad de la transición, con una orden en el instante final; sin duración; duración posterior a la ventana (booleanos `false`); orden o llegada posterior al final ignorada; ninguna `to_s` mayor que la duración.
- #3: Militia en Dark sin más señales → `opening.drush` y **sin** `plan.early_aggression`, con y sin proporción militar conocida; 2 Militia en Dark + Man-at-Arms en Feudal → `opening.maa`; 3 en Dark + Man-at-Arms → ambas etiquetas; Man-at-Arms sin Militia → sin `opening.maa`; Militia en Dark + Archers → la agresión la sostienen los Archers.
- #6: mismo par de líneas en Feudal y Castle → un hallazgo con las dos edades; counter o línea distintos → dos.
- #7: las cuatro ramas del texto; el motor sin `me` no emite recomendaciones.
- Regresión: las pruebas existentes siguen en verde salvo las expectativas que este encargo cambia, que debes señalar una a una.
- `python -m api.export_openapi` no produce cambios en `api/openapi.json`.
- Las pruebas sintéticas validan reglas, no precisión estratégica: no lo afirmes en ningún texto.

## Pruebas a ejecutar (filtradas; Claude ejecuta después la suite completa, e2e y Pyright)
- Con `PYTHONPATH=src`: `<repo principal>\.venv\Scripts\python.exe -X utf8 -m unittest tests.test_strategy tests.test_review`
- Con `PYTHONPATH=src;.`: `<repo principal>\.venv-web\Scripts\python.exe -X utf8 -m unittest discover -s api/tests`
- Fixtures: `<repo principal>\.venv-web\Scripts\python.exe -m api.tests.coach_fixtures web/e2e/coach-fixtures.json`
- En `web/`: `npm.cmd run typecheck`, `npm.cmd run lint`, `npm.cmd run test:unit`
- No ejecutes Playwright.

Prohibido: commits, instalar dependencias, subagentes, leer datos privados.
Informa de forma breve: cambios por archivo, expectativas de pruebas que cambiaste, pruebas ejecutadas con su resultado, lo no verificado y desviaciones.
