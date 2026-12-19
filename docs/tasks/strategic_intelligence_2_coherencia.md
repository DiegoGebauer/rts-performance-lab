# Strategic Intelligence 2: Strategic Coherence Review (+ base de validación sintética de SI-3)

Delegado por Claude. **Plan aprobado por el usuario el 2026-12-19** (autorización de bloque funcional: este encargo es el plan; impleméntalo directamente). Nivel: Research & Critical. Modelo y esfuerzo: `gpt-6.3-astra` medium. Una sola delegación de desarrollo; sin subagentes. Base: `D:\Python\rts-performance-lab\docs\strategic_intelligence_1.md` (solo lectura; aún no está en tu worktree; no repitas el diagnóstico y lee solo sus secciones 3, 4 y 7). Skills a leer (solo `SKILL.md` y las referencias que necesites): `.claude/skills/aoe2-strategy-analyst`, `aoe2-competitive-coach`, `aoe2-data-validation`, `aoe2-domain-expert`.

## Objetivo
El Coach debe interpretar la **coherencia entre la estrategia identificada y las decisiones posteriores del jugador**, sin juzgar la estrategia por infrecuente, sin convertir desviaciones en errores y sin afirmar lo que una grabación (comandos, no estado) no contiene. Todo es **experimental y contextual** (`verdict="context"`).

## Invariantes (de `AGENTS.md`, aplicables)
Órdenes emitidas ≠ unidades producidas. Toda métrica con `evidence`. Lo ausente no es 0. Sin recursos, unidades vivas, resultados de combate, daño, control del mapa ni conocimiento del rival. Sin causalidad sobre el resultado. Las reglas emiten **identificadores**; el texto visible va en `web/lib/messages/en.ts` (inglés). Terminología competitiva en inglés.

## Las cuatro comprobaciones (selección por calidad de evidencia)
Todas: solo la perspectiva propia (`me`), solo si `complete` es verdadero y el catálogo está `ok`; se registran en `Checks` con `verdict="context"` (`flagged` = merece revisión, `clear` = seguimiento coherente o cambio explicable, `insufficient`, `no_opportunity`). Reutiliza los umbrales de S1 cuando existan y añade los nuevos con nombre a `DEFAULT_THRESHOLDS` (`coherence_follow_s` = 300; `coherence_units_min` = el mínimo de unidades que ya usa S1 para una transición). Reutiliza las ventanas y la evidencia que S1 ya entrega (`window`, `evidence[].t_s`, `supports`).

1. **`finding.coherence_opening`: continuidad de la apertura militar.** Hipótesis: etiqueta `opening.*` militar con estado `classified` o `mixed`, conocida en `known_at_s` = fin de su ventana. Seguimiento: los `coherence_follow_s` siguientes. Resultado (`outcome`): `continued` (la misma línea sigue ordenándose), `shifted` (otra clase militar domina; cambio posible y legítimo, se nombra la clase), `ceased` (sin órdenes militares relevantes; `flagged` solo aquí), `insufficient`.
2. **`finding.coherence_transition`: seguimiento de la transición a Castle.** Hipótesis: etiqueta `transition.*` (`classified`/`mixed`), conocida al fin de su ventana. Seguimiento: el siguiente segmento de `coherence_follow_s`. Resultado: `continued`, `changed` (cambio de clase dominante; nombra origen y destino), `ceased`, `insufficient`. Reutiliza la lógica de segmentos de S1 (`strategy._switch`) en lugar de reimplementarla; no dupliques `plan.tech_switch`: aquí el hallazgo es el seguimiento desde T, no la etiqueta del plan.
3. **`finding.coherence_economy`: coherencia de expansión económica y producción tras la transición.** Con transición `boom`: ¿siguen las órdenes de aldeanos y los TC adicionales en el seguimiento? Con una transición militar: ¿siguen o cesan las órdenes de aldeanos mientras la producción militar continúa? Resultados: `continued`, `ceased`, `insufficient`. `flagged` solo cuando una transición `boom` cesa por completo de ordenar aldeanos y TC; el cese de aldeanos junto a producción militar se informa como contexto (`clear`) con la lectura «consistente con commit/all-in o con una economía ya saturada; el registro no tiene recursos».
4. **`finding.coherence_pivot`: relación entre apertura y transición.** Con apertura (T1) y transición (T2 > T1) clasificadas, compara la línea raíz (catálogo: `line_root`) de la clase militar de la apertura con la de la transición: `same_line` (misma línea mejorada), `new_line` (cambio de línea, adaptación posible), `economic_path` (transición `boom`), `insufficient`. Es descriptivo (`clear`); nunca `flagged`.

### Capacidades descartadas (documéntalo con su motivo en `docs/strategy_engine.md`)
- **Seguimiento de mejoras relevantes:** ya cubierto por `finding.line_upgrade_*` y `counter_upgrade_late`; duplicaría.
- **Respuestas alternativas ante composiciones rivales:** ya cubierto por `finding.counter_*`; además requeriría conocimiento del rival (K3) que no se demuestra.
- **Plan (`plan.*`) como hipótesis temprana, all-in y early aggression a nivel de plan:** el plan se calcula con toda la partida; usarlo para interpretar un instante anterior filtraría información posterior.
- **Hipótesis espaciales (torres, castle drop):** dependen de gates cerrados.

## Estructura del hallazgo (identificadores; sin texto)
`params` incluye, para cada comprobación:
- `hypothesis`: `{level, label, rule_id, status, known_at_s, window}` — **la hipótesis que existía en T**; solo evidencia con `t_s ≤ known_at_s`.
- `support` y `against`: evidencia a favor y en contra de la hipótesis (de S1) y, para el seguimiento, órdenes concretas del seguimiento.
- `follow`: `{from_s, to_s, outcome, observed: {…}}` — **lo posterior**, distinguido siempre de la hipótesis.
- `alternatives`: lista de identificadores de interpretaciones alternativas (p. ej. `deliberate_pivot`, `economy_focus`, `orders_not_execution`, `production_not_visible`).
- `limits`: identificadores (`orders_not_execution`, `rival_knowledge_unknown`, `outcome_not_used`, …).
- `review`: ventana `{from_s, to_s}` solo cuando `flagged`, reutilizando el mecanismo de ventanas del Coach (timeline y Tactical Map existentes; no crees uno nuevo).

## Integridad temporal (criterio central)
- **Prohibido** leer `plan` (nivel de plan de S1), el resultado, ganador o rendición, y las órdenes del rival, en estas cuatro comprobaciones.
- `known_at_s` ≤ `follow.from_s`; si el seguimiento no cabe completo antes del fin de la partida (`duration_s`) o de la última orden registrada válida, el resultado es `insufficient` con límite `follow_window_incomplete`.
- Una hipótesis `ambiguous`, `insufficient_signals` o `unsupported` no se evalúa: la comprobación queda `insufficient` (o `no_opportunity` si no hay hipótesis militar aplicable) y no emite hallazgo.

## Estabilidad de la hipótesis (hallazgo de la segunda ejecución; decisión de Claude, 2026-12-19)
S1 elige el **último** clic de Castle Age cuando conoce la llegada (`strategy.py:_castle_click`), así que el cierre de la ventana de apertura puede depender de un clic posterior a T: con las mismas llegadas, las órdenes hasta T dan `ambiguous` (`fast_castle` + `archers`) y la partida completa `classified` (`archers`). **S1 no se modifica.** SI-2 debe **abstenerse** (la comprobación queda `insufficient`, sin hallazgo, con límite `hypothesis_window_unstable`) siempre que la hipótesis emitida no sea reproducible con la información disponible hasta `known_at_s`.
- **Mecanismo preferido:** reevaluar el nivel con `strategy.classify` sobre las órdenes truncadas en `known_at_s` (mismas llegadas y duración) y comparar etiquetas y estado con los de la hipótesis emitida; si difieren, abstención. Úsalo solo si las entradas de `facts` lo permiten **sin cambiar contratos ni S1**.
- **Alternativa mínima** si lo anterior no es viable: detección conservadora de la dependencia (más de un clic de Castle Age registrado cuando la ventana de la apertura o de la transición se cierra en ese clic o en la llegada) con la misma abstención. Documenta en `docs/strategy_engine.md` qué casos cubre y cuáles no.
- **Verifica por propiedad** (sobre un conjunto de escenarios sintéticos generados de forma determinista, con semilla fija) que, cuando SI-2 **sí** emite un hallazgo, el bloque `hypothesis` coincide con el recalculado hasta T (MM2 y MM5 se exigen exactamente en esos casos) y que las órdenes añadidas después de T no lo cambian; los casos inestables deben abstenerse y probarse aparte (AC nuevo **AC19**: repetición de clic de Castle → `insufficient` con `hypothesis_window_unstable`).
- Una abstención provocada por información posterior es conservadora y se documenta como tal: no es una interpretación en T, es la negativa a interpretar.

## Contrato, versiones, selección
- Hallazgos nuevos con `theme="coherence"` (amplía el `Literal` de `ReviewFinding.theme`) y reglas en `review_rules.RULES` con `verdict="context"` y fuente `s1`/`catalog`/`metrics` según corresponda.
- Selección propia: `Review.coherence: list[int]` (prioridades; máximo 3, por prioridad y diversidad de comprobación). **No** se mezclan con `strategic`, `improvements`, `strengths` ni `practice`, y **no generan** `recommendation.*`. Un análisis almacenado sin el campo se lee con `coherence=[]` (compatibilidad hacia atrás, comprobada con una prueba).
- Versiones: `REVIEW_ALGORITHM_VERSION` 11 → 12, `REVIEW_RULES_VERSION` 10 → 11, `CONTRACT_VERSION` "9" → "10" **solo si** el esquema cambia (lo hace). `strategy.py`/`strategy_rules.py` no cambian (`ALGORITHM_VERSION` sigue en 5). Regenera `api/openapi.json` y `web/lib/api-types.ts`; documenta el cambio en `api/README.md` y `docs/coach_engine.md`.

## Frontend mínimo (Match Review; sin rediseño)
Un panel «Strategic coherence» en `web/components/review.tsx` con el diseño y los componentes vigentes (`Panel`, `FindingList`), lectura breve y detalle desplegable con exactamente: **Strategic interpretation**, **What happened next**, **Why it matters**, **What you could consider**, **Evidence**. Mensajes en `web/lib/messages/en.ts`. Enlaces al timeline y al Tactical Map solo cuando exista `review` con evidencia compatible, con la navegación existente. Lista de palabras prohibidas en los mensajes de coherencia (prueba automática): *mistake, error, wrong, fault, failed, bad, should have, caused, because you lost, cost you*. Siempre lenguaje de hipótesis («the record shows orders…», «may», «consider»), y nunca una frase que dé por buena o mala una estrategia por ser inusual.

## Criterios de aceptación y pruebas (registrados antes de implementar)
**Validación funcional** (determinista, sintética) frente a **precisión estratégica** (no medida; pendiente de SI-3 con expertos y partidas independientes). Documenta esa distinción en `docs/strategy_engine.md`.

Escenarios sintéticos en `tests/test_strategy_coherence.py` (constructores de órdenes y catálogo sintético, sin datos privados), cada uno con su `outcome`, `status` de la comprobación y límites esperados:
- **AC1 Seguimiento coherente:** apertura militar y producción continuada → `continued`, `clear`.
- **AC2 Cambio legítimo:** la línea cambia → `shifted`/`changed`/`new_line`, `clear`, con la alternativa `deliberate_pivot`; nunca `flagged`.
- **AC3 Evidencia contradictoria:** órdenes que contradicen la hipótesis en el seguimiento aparecen en `against`; hipótesis `ambiguous` → sin hallazgo y `insufficient`.
- **AC4 Evidencia insuficiente:** menos unidades que el mínimo → `insufficient`, sin hallazgo; el dato ausente no se trata como 0.
- **AC5 Estrategia no soportada:** mapa de agua o civilización desconocida (S1 `unsupported`) → sin hallazgos.
- **AC6 Partida truncada:** el seguimiento no cabe → `insufficient` con `follow_window_incomplete`; `complete` falso → `insufficient`.
- **AC7 Tecnología no disponible para la civilización:** la clase de seguimiento esperada no existe para la civ (catálogo) → no se reprocha su ausencia (`insufficient`/`clear` con límite), sin `flagged`.
- **AC8 Órdenes rivales desconocidas para el jugador:** añadir, quitar o cambiar órdenes rivales **no cambia** ningún hallazgo de coherencia.
- **AC9 Ausencia de información posterior suficiente:** igual que AC6 pero con órdenes escasas; sin hallazgo afirmativo.
- **AC10 Infrecuente no es error:** una apertura y transición poco habituales con seguimiento coherente → `clear`; ningún hallazgo usa frecuencia ni población.

Pruebas **metamórficas**:
- **MM1** Cambiar solo el resultado final (ganador, rendición, `my_result`, `duel_confirmed` de resultado) deja idénticos los hallazgos de coherencia.
- **MM2** Añadir órdenes posteriores a `follow.to_s` o a T no modifica el bloque `hypothesis` ni su evidencia cuando SI-2 emite hallazgo; sí puede cambiar `follow` solo si las órdenes caen dentro de su ventana. Si la hipótesis no es reproducible hasta T, la salida es la abstención `hypothesis_window_unstable` (ver «Estabilidad de la hipótesis»), nunca un hallazgo distinto.
- **MM3** Reordenar órdenes simultáneas independientes (mismo `t_ms`) no cambia el resultado.
- **MM4** Sustituir el nivel `plan` de S1 por cualquier contenido no cambia los hallazgos de coherencia.
- **MM5** Para cada escenario en el que SI-2 emite hallazgo, `strategy.classify` sobre las órdenes truncadas en T (misma duración y llegadas) produce el mismo `opening`/`transition` (etiquetas y estado) que sobre toda la partida; los escenarios donde difieren producen abstención, no hallazgo.
- **MM6** Las salidas de coherencia no dependen de la identidad del jugador (cambiar `me` en una partida simétrica produce hallazgos simétricos).

Integración y regresión (en `tests/test_review.py` y `api/tests/test_review.py`; añadir pruebas nuevas y, **solo** para el cambio de versión, actualizar las aserciones literales indicadas en «Ampliación autorizada»):
- **AC11** Los fixtures existentes del Coach (`api/tests/coach_fixtures.py`, `test_coach_eval.py`) producen las mismas `improvements`, `strengths`, `practice` y `strategic`; las únicas diferencias son los hallazgos y `checks` nuevos.
- **AC12** Player Performance (`player_performance.aggregate`) produce resultados **idénticos** con y sin los `checks` de coherencia (no se modifica).
- **AC13** Ningún hallazgo de coherencia entra en `improvements`, `strengths`, `practice` ni genera `recommendation.*`.
- **AC14** Un análisis almacenado con `review` sin `coherence` se lee con `coherence=[]`.
- **AC15** Contrato: `api/openapi.json` y `web/lib/api-types.ts` regenerados en paridad exacta.
- **AC16** Mensajes: cada comprobación y cada `outcome` tiene mensaje en inglés con las cinco partes; ninguna palabra prohibida; los identificadores desconocidos degradan sin fallar.
- **AC17** Frontend: prueba unitaria de selección (`coach-review.ts`) y de que el panel no aparece sin `coherence`.
- **AC18** Sin dependencias nuevas; sin cambios en `src/rtslab/metrics`, `events`, `ingest`, `strategy*.py`, `player_performance.py`, `api/performance.py`, `api/capabilities.py`, gates, esquema SQLite ni CI.

## Ampliación autorizada (2026-12-19, Claude, dentro del bloque aprobado; detectada por una primera ejecución que se detuvo correctamente)
Versionar el contrato y el algoritmo obliga a estos ajustes mínimos, que **no** cambian el comportamiento de lo existente:
1. Actualizar **solo** las aserciones literales de versión: `tests/test_review.py:1431` `(11, 10)` → `(12, 11)`; `api/tests/test_review.py:128,130,136` (`"9"` → `"10"` y `(11, 10)` → `(12, 11)`); `api/tests/test_api.py:200`, `api/tests/test_i1.py:188,288`, `api/tests/test_r1.py:238` (`"9"` → `"10"`). Ninguna otra modificación de pruebas existentes.
2. `scripts/coach_eval.py::_checks_incoherent`: que la correspondencia entre comprobaciones `flagged` y hallazgos incluya también los hallazgos cuyo `id` empieza por `finding.coherence_` (veredicto `context`). Conserva sin cambios el resto de la invariante.
3. Regenerar los fixtures web versionados (`web/e2e/coach-fixtures.json` u otros) **solo si** una prueba de paridad del contrato lo exige; informa de cuáles.

## Archivos
**Se pueden tocar:** `scripts/coach_eval.py` (solo el punto 2 de la ampliación) y las pruebas listadas en la ampliación (solo las aserciones de versión), además de `src/rtslab/analysis/strategy_coherence.py` (nuevo, lógica pura que devuelve los hallazgos), `review.py` (integración y versión), `review_rules.py`, `api/schemas.py`, `api/review.py` si hace falta, `api/openapi.json` y `web/lib/api-types.ts` (generados), `web/lib/messages/en.ts`, `web/lib/coach-review.ts`, `web/components/review.tsx` (y CSS solo si es imprescindible), pruebas nuevas y adiciones en `tests/`, `api/tests/`, `web/lib/*.test.ts`, `docs/strategy_engine.md`, `docs/coach_engine.md`, `api/README.md`, y un documento nuevo `docs/strategy_coherence.md` con la tabla de escenarios sintéticos (entrada → hallazgo → mensaje renderizado) para mostrar el antes y el después.
**Fuera:** todo lo del AC18, `docs/TECHNICAL_STATE.md` y `docs/quota_log.md` (los actualiza Claude), Player Performance, plan declarado, ML, poblaciones externas, rediseño visual, grabaciones privadas.

## Verificación y límites
Worktree, `PYTHONPATH=src`. Suite del núcleo **solo en el worktree**: `<repo principal>\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests`; API: `<repo principal>\.venv-web\Scripts\python.exe -X utf8 -m unittest discover -s api/tests -t .`; web: typecheck, lint y `npm run test:unit` (sin Playwright salvo que un fixture existente lo exija: dilo). Pyright (`--pythonpath <repo principal>\.venv-web\Scripts\python.exe`) sin errores en los archivos Python cambiados; `git diff --check`. No definas `RTSLAB_ALLOW_PRIVATE_RECORDINGS`; sin grabaciones, red, instalaciones ni subagentes; sin commits.
Si algún criterio no se puede cumplir tal cual (p. ej. una ventana de S1 no expone `known_at_s` con la precisión necesaria), **detente en ese punto, no lo fuerces** e infórmalo con la alternativa mínima.
Informa: cambios por archivo según los criterios, pruebas y resultados, qué capacidades implementaste y cuáles descartaste (con motivo), lo no verificado y desviaciones.

## Resultado (2026-12-19)
**Implementado** por Codex (`gpt-6.3-astra` medium, efectivo medium) tras dos paradas correctas de la especificación (ver abajo), con revisión independiente acotada (`gpt-6.2-sol` medium, solo lectura, worktree sin cambios antes y después) y **una** ronda de corrección. Estado: integrado en el árbol de trabajo, sin commit. Todo experimental y contextual (`verdict="context"`); versiones: Review algoritmo 12, reglas 11, contrato "10"; S1 sigue en 5.

**Capacidades implementadas (4):** `finding.coherence_opening`, `finding.coherence_transition`, `finding.coherence_economy`, `finding.coherence_pivot`, con lista propia `Review.coherence` (máx. 3), panel «Strategic coherence» y cinco apartados.
**Descartadas, con motivo:** seguimiento de mejoras (duplica `line_upgrade_*`), respuestas alternativas a composiciones rivales (duplica `counter_*` y exige conocimiento del rival), plan/all-in/early aggression como hipótesis temprana (el plan se calcula con toda la partida: fuga temporal) e hipótesis espaciales (gates cerrados). Mínimo del encargo (4) cumplido; no se forzó ninguna categoría sin evidencia.

**Paradas de la especificación (no son rondas de corrección: sin código escrito).** (1) Mi encargo exigía subir versiones y limitaba las pruebas a «solo añadir»: ampliación mínima autorizada (aserciones de versión, `coach_eval._checks_incoherent`). (2) S1 elige el **último** clic de Castle: la ventana de apertura puede depender de un clic posterior a T. Decisión: S1 no cambia; SI-2 reevalúa `strategy.classify` truncado en T y **se abstiene** (`hypothesis_window_unstable`) si la hipótesis no es reproducible.

**Defectos de la revisión independiente (todos corregidos en la ronda única).** (1, alta) la guarda conservaba las llegadas de toda la partida: ahora también reconstruye llegadas observadas y estimaciones conocidas en T y se abstiene si cambia la evidencia; redondeo `ROUND_HALF_UP`; prueba por el camino real de la API con hallazgo positivo. (2, media) el destino de un cambio no se verificaba contra el árbol de la civilización, y un origen que continúa se describía como cambio: ahora se verifica y `continued` prevalece. (3, media) el detalle ignoraba alternativas y límites y no distinguía evidencia a favor y en contra: traducidos dentro de los cinco apartados.

**Validación.** Funcional (determinista, sintética; **no** mide precisión estratégica): AC1–AC19 y MM1–MM6 cubiertos (17 pruebas de coherencia; propiedad generativa con semilla `20261219`, 60 secuencias, 57 emitían hallazgo antes de la corrección). Suites finales en Windows sobre el estado integrado: núcleo 611 (5 omitidas), API 140 (6 omitidas), paridad 4, web 89, typecheck y lint sin errores, Pyright sin errores; OpenAPI y tipos en paridad exacta. **Pendiente de SI-3:** precisión por etiqueta, falsos positivos, acuerdo entre expertos, partidas independientes.

**Riesgos residuales:** la guarda de estabilidad es conservadora (puede abstenerse sin necesidad si el contexto de llamada difiere; no se probó con partidas reales); `_dominant` se abstiene en empates; el módulo importa funciones privadas de S1 (`_resolve_orders`, `_switch`), acoplamiento a vigilar; `ceased` con `flagged` es una invitación a revisar, no un juicio; el límite global `hypothesis_window_unstable` se muestra a nivel de revisión; sin Playwright ni revisión visual (solo pruebas unitarias del panel); sin CI Ubuntu hasta publicar.
**Skill delta:** ninguno aplicado. Propuestas reforzadas por este bloque: `aoe2-strategy-analyst` (una hipótesis solo es «conocida en T» si es reproducible con la información de hasta T; S1 depende del último clic de Castle) y `aoe2-competitive-coach` (patrón de comprobaciones de contexto con abstención).

**Cierre (2026-12-19, autorización de finalización).** *Límite de tres tarjetas:* `Review.coherence` ordena primero las oportunidades de revisión (`review` en `params`) y después las observaciones de continuidad antes de recortar a tres; prueba nueva `test_card_limit_keeps_review_opportunities_over_continuity` (el máximo de marcadas posible es 3, porque `pivot` nunca se marca). *Validación visual* (Playwright, solo fixtures sintéticos del motor, escritorio y móvil, 12 pruebas): continuidad, cambio legítimo, composición híbrida, interrupción con ventana de revisión, evidencia insuficiente y abstención; detalle desplegable con teclado, intervalo igual en la línea de tiempo y en el mapa (`from=1200&to=1500`), una sola aparición del texto y sin vocabulario de culpa. *Defectos menores corregidos dentro de SI-2:* (1) una abstención no dejaba ninguna señal y podía leerse como «todo bien»: nota neutra `coherenceNotEvaluated` en la lectura de estrategia (+1 prueba unitaria); (2) texto «Consider where» → «Consider whether». *Ajeno a SI-2:* `web/e2e/review.spec.ts:27` espera 15 comprobaciones y 5 «no opportunity» y el fixture `strategySignals` (sin cambios) trae 16 y 6; no está en CI y no se corrige aquí. *Pruebas finales sobre el estado publicado:* núcleo 612 (5 omitidas, en worktree), API 140 (6 omitidas), paridad 4, web unitarias 90, typecheck y lint 0, Pyright 0 errores, OpenAPI idéntico, e2e de coherencia 12/12.
