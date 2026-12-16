Delegado por Claude. Plan aprobado por el usuario el 2026-12-16: este encargo es el plan, implementa directamente.
Nivel: Research & Critical. Modelo y esfuerzo: gpt-6.2-sol high.

# Coach 8: cuándo se respondió, no solo si se respondió

## Objetivo
Las reglas actuales comprueban si una respuesta o tecnología fue ordenada, casi nunca cuándo. Añadir esa dimensión
reutilizando las reglas, el árbol (`_unit_access`, `_tech_requirement`, `_unlock`), las llegadas estimadas de CAL-1
y la composición existente. Sin motores nuevos, sin ML.

## Archivos
Modificables: `src/rtslab/analysis/{review.py,review_rules.py,player_performance.py}`, `api/{review.py,performance.py,
schemas.py,main.py,openapi.json}`, `scripts/coach_eval.py`, `tests/`, `api/tests/`, `web/lib/**`,
`web/components/{review.tsx,obsidian/lanes.tsx,obsidian/map.tsx,progress/*.tsx}`, `web/app/globals.css`, `web/e2e/**`,
`docs/coach_engine.md`. Puedes añadir `src/rtslab/analysis/review_timing.py` si `review.py` queda ilegible.

## Fuera de alcance
Parser, `events/`, `metrics/`, `ingest/`, Strategy, Tactical, Spatial, catálogo y datos curados de `counters.py`,
esquema de la base, dependencias, Capability Gates, rediseño del frontend.

## Reglas de interpretación (no negociables)
- Los tiempos son de **órdenes**. Que el rival ordenara algo no implica que el jugador lo supiera: ningún texto ni
  identificador puede afirmar o sugerir que lo vio, reaccionó tarde a lo que veía o «ignoró» nada.
- Órdenes no son unidades vivas ni mejoras completadas; los recuentos de órdenes no son gasto. No muestres recursos
  nominales en las reglas nuevas.
- Ante falta de datos, abstención explícita, nunca un hallazgo.
- Los umbrales son los de abajo, fijados antes de medir. No los cambies ni añadas otros que alteren cuántos hallazgos salen.

## Umbrales nuevos (en `DEFAULT_THRESHOLDS`, hipótesis)
- `counter_response_late_s = 180`
- `upgrade_late_s = 300`

## A. Momento de la respuesta a la línea rival (duelo, historial completo, catálogo, civ conocida; solo `me`)
Sustituye la lógica actual de `finding.counter_option` y el veredicto de `me` en `finding.counter_check`.

1. **Línea rival:** como hoy, línea dominante de una ventana de edad del rival, con `COUNTERS[línea]` y al menos
   `counter_threat_units_min` pedidas. Una lectura por línea rival y partida: la primera ventana que cumple.
   Para agrupar ventanas del rival sin llegada observada usa la cota inferior estimada (`arrival_est_s.lo`).
2. `threat_s`: orden con la que la línea alcanza el mínimo dentro de esa ventana.
3. `ready_s = max(threat_s, primer instante en que alguna opción de counter era accesible según árbol, edad y
   requisitos)`. Edad propia: llegada observada; si falta, la **cota superior** estimada (`arrival_est_s.hi`,
   conservadora); si no hay ninguna, desconocida. Si se usó una estimada, `params.age_basis="estimated"` y
   `evidence="estimated"`.
4. Respuesta: órdenes propias de una unidad de las opciones o de su línea (la lógica de `roots` actual).
5. Estado de la línea, en este orden:
   - `already_ordered`: hubo respuesta antes de `threat_s` → `counter_option` en contexto con `prior_orders` (como hoy).
   - `composition`: desde el inicio de la ventana la línea dominante propia es la misma o está en `ALREADY_ANSWERS`
     y no hubo respuesta de counter → sin hallazgo (comportamiento actual).
   - `answered`: primera respuesta `r` con `r - ready_s <= counter_response_late_s` → `counter_check`, `strength`.
   - `late`: `r - ready_s > counter_response_late_s` → nuevo `finding.counter_late`, `improvement`
     (tipo hypothesis, evidencia estimated, tema matchup).
   - `not_ordered`: sin respuesta y `duración - ready_s >= counter_response_late_s` → `counter_option`, `improvement`.
   - `too_short`: sin respuesta y la partida acabó antes de ese margen → sin hallazgo.
   - `unknown`: historial incompleto, sin opciones accesibles en el árbol, edad propia desconocida, o sin respuesta
     y con alguna orden de unidad propia sin identificar o sin cantidad desde `threat_s` → sin hallazgo.
6. `counter_check` del rival sigue igual (contexto). Para `me`, un `counter_check` que no corresponda a `answered`
   queda en `context` (p. ej. la línea rival nunca alcanzó el mínimo).
7. Parámetros de `counter_late` y `counter_option` (no ordenada): conserva los actuales de `counter_option`
   (`age`, `opposing_line`, `opposing_units`, `options`, `threat_s`, `prior_orders`) y añade `ready_s`,
   `response_s`, `delay_s`, `response_unit_name`, `end_s` (la respuesta, o `ready_s + review_window_max_s` acotado a la
   duración) e `instead`: qué ordenó `me` entre `ready_s` y `end_s` (`units`: hasta 4 nombres con cantidad,
   aldeanos incluidos; `techs`: hasta 4 nombres; `town_centers`: número). Solo recuentos.

## B. Mejora de línea tardía: `finding.line_upgrade_late` (solo `me`, historial completo)
Tipo fact, `improvement`, tema upgrades, sección military. Candidatas: las mismas tecnologías que ya usan
`line_upgrade_not_ordered`/`on_time` para la línea (siguiente paso y mejoras clave), **ordenadas**.
- `relevant_s = max(instante en que la línea acumula line_units_min pedidas, edad de desbloqueo (observada o cota
  superior estimada), primera orden de la tecnología requisito)`. Requisito de tecnología sin orden registrada o
  edad desconocida → no evaluable.
- Tardía si `orden - relevant_s > upgrade_late_s` **y** entre ambos se pidieron al menos `line_units_min` unidades
  más de la línea (la línea seguía en uso). Una por línea: la que tenga más unidades pedidas mientras faltaba.
- Parámetros: `line`, `tech_id`, `tech_name`, `age`, `relevant_s`, `ordered_s`, `delay_s`, `units_meanwhile`,
  `start_s`, `end_s`, `techs_meanwhile` (hasta 4 nombres de otras tecnologías ordenadas en el intervalo), `age_basis`.
- Se añade a `UNIT_ORDER_FINDINGS`. Recomendación: hábito `match_upgrade_with_line` y ventana de revisión.

`finding.age_window` con `verdict=improvement` añade también `instead` para su ventana.

## C. Comprobaciones por regla (`checks`) y estados (`matchups`)
`review()` devuelve además:
- `checks`: para `me`, una entrada por cada par `(id, verdict)` que puede ser `strength` o `improvement`:
  `{id, verdict, status}` con `status` en `flagged` (salió), `clear` (se pudo evaluar y no salió),
  `no_opportunity` (los datos están y la situación no se dio) o `insufficient` (faltan datos para juzgar).
  Con varias edades o líneas: `flagged` > `clear` > `insufficient` > `no_opportunity`. Sin `me`, lista vacía.
  Invariante: `flagged` si y solo si hay un hallazgo de `me` con ese id y veredicto.
  La condición de evaluable de cada regla es la de la propia regla: léela en el código, no la aproximes.
- `matchups`: por línea rival evaluada, `{opposing_line, status, threat_s, ready_s, response_s, age_basis}` con los
  estados de A.5.
Añádelos al esquema `Review` de la API siguiendo la convención vigente de versión del contrato (informa qué hiciste).
`REVIEW_ALGORITHM_VERSION` y `REVIEW_RULES_VERSION` pasan a 8.

## D. Player Performance: denominador por regla (`ALGORITHM_VERSION` 2)
- `ReviewSignals` guarda el estado de cada `(id, verdict)` además de `flags`.
- Nuevo `rules`: por `(id, verdict)` con alguna partida revisada: `evaluable` (flagged+clear), `flagged`,
  `insufficient`, `no_opportunity`.
- `habits`: `share = flagged / evaluable` de esa regla (no partidas revisadas); exige `flagged >= MIN_FLAGGED`,
  `share >= MIN_FLAG_SHARE` y `evaluable >= MIN_EXPLORATORY`. El campo `reviewed` pasa a `evaluable` y se añade
  `insufficient`. La tendencia reciente/anterior se calcula sobre las partidas evaluables de cada regla.
- Web: cada hábito dice «x de y partidas donde se pudo comprobar» y, si hay, cuántas no se pudieron por falta de
  datos. Bajo los hábitos, un desplegable «What could be checked» con la tabla por regla, que distinga no evaluable
  por datos de situación que no se dio. No escribas «no problems» cuando no hay evidencia.

## E. Match Review (web, sin rediseño)
- Textos en inglés en `lib/messages/en.ts` para los ids y parámetros nuevos, concretos: qué revisar, a qué hora y
  por qué. Ejemplo de tono: «Their Knight orders reached 6 at 18:40. Your first Pikeman order came at 24:10,
  5:30 after you could train it. Meanwhile you ordered 9 Archers and Wheelbarrow. The recording does not show when
  you saw their army.» Con edad estimada, dilo.
- En «Strategic review», una lista compacta de `matchups` con su estado legible (answered, late, not ordered,
  already ordered, unclear…).
- Cada hallazgo o hábito con `start_s`/`threat_s` y `end_s` tiene un botón «Show mm:ss–mm:ss» que resalta ese
  intervalo en «Key moments» (prop nueva de `Lanes`), lleva la vista allí y, **si el mapa está visible**, mueve su
  deslizador al inicio. Accesible por teclado y sin depender solo del color. Sin mapa (modo sin experimental) funciona igual.

## F. Evaluación (`scripts/coach_eval.py`)
`run` guarda además `checks`, `matchups` y, en los hallazgos con veredicto, `t_s` y `params`. Nuevos invariantes:
`checks` coherente con los hallazgos; ningún `counter_late` con `delay_s <= counter_response_late_s`; ningún
`line_upgrade_late` sin las dos condiciones. `report` resume `checks` por regla y `matchups` por estado.
`PROCEDURE_VERSION` 3; `compare` sigue funcionando contra ejecuciones de la versión 2 (avisando).

## Pruebas (sintéticas)
Cada estado de A.5 (incluidos bordes exactos de 180 s y la cota superior estimada), B (dos condiciones, requisito,
intervalo corto), invariante de C, denominadores de D, API/contrato, textos web y e2e de Match Review y Performance.
Comprueba que ningún texto nuevo atribuye visión al jugador.

Skills: `aoe2-competitive-coach`, `aoe2-domain-expert` (`.claude/skills/<nombre>/SKILL.md`).
Pruebas: suite completa obligatoria. Con `PYTHONPATH=src`, `<repo principal>\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests`;
API con `PYTHONPATH=src;.` y `.venv-web`: `-m unittest discover -s api/tests -t .`; web `npm run typecheck`, `lint`,
`test:unit` y e2e. Regenera `openapi.json`, `api-types.ts` y los fixtures sintéticos.
Tipos: pyright --pythonpath <repo principal>\.venv-web\Scripts\python.exe
Prohibido: commits, instalar dependencias, subagentes, red, leer datos privados.
Informa: cambios por archivo, pruebas ejecutadas, lo no verificado y desviaciones. Si una condición del encargo es
ambigua o contradice el código, elige la opción más conservadora (menos hallazgos) y dilo.
## Cierre (2026-12-16)
Implementado por Codex y auditado por Claude, que corrigió:
- Un counter con mejora solo contaba como accesible si la mejora ya estaba ordenada (contrario a A.3).
- Una composición que ya respondía podía acabar como respuesta tardía.
- Los denominadores de «respondida a tiempo» y «mejora a tiempo» excluían las oportunidades perdidas.
- La mejora de una unidad contaba como uso otras unidades de la misma línea (asedio).
- «Habían llegado a N» usaba el total de la ventana; el recuento es por edad y el texto lo dice.
- «Ya ordenada» muestra cuántas unidades había.

Los resultados sobre datos propios quedan fuera de Git, en `data/private_eval/`.
