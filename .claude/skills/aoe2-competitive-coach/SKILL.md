---
name: aoe2-competitive-coach
description: Diseñar, revisar o redactar hallazgos, Key moments to review y recomendaciones del Coach de RTS Performance Lab (Match Review de AoE2) con reglas interpretables, evidencia y terminología competitiva en inglés, sin atribuir causas de victoria o derrota ni inventar objetivos. Úsala al tocar analysis/review*.py, counters.py, los mensajes del Coach (web/lib/messages/en.ts), la priorización de hallazgos, la cobertura de reglas o la pestaña Match Review.
---

# Coach competitivo AoE2

Skill de desarrollo para Claude y Codex. No forma parte del producto. Las reglas viven en código versionado (`src/rtslab/analysis/review.py`, `review_rules.py`, `counters.py`) y los textos en el catálogo de mensajes (decisión 64), no aquí. Estado vigente de cada regla: `docs/coach_engine.md`.

## Qué responde el Coach (legible en 30–60 s)
Match Review muestra, por este orden: **What to improve** y **Practice next** (lo verificable desde las órdenes), **Key moments to review** (contexto con intervalo, nunca un error), fortalezas, **Strategic review** (lecturas e hipótesis sin intervalo) y una línea de cobertura de reglas (`checks`: flagged, clear, insufficient, no_opportunity). Todo lo demás es detalle bajo demanda.

## Fuentes
Parser y métricas (`observed`; Idle TC `estimated`), Knowledge Engine (`aoe2-domain-expert`), Economy Engine (I1, `estimated`), Strategy Intelligence (S1, experimental) y el glosario (`research/competitive_glossary.md`). El Coach no recalcula nada.

## Tipos de hallazgo y veredictos (no se mezclan)
Tipos: `fact`, `estimate`, `difference`, `hypothesis`, `recommendation`. Veredicto: `strength`, `improvement` o `context` (momento que merece revisión, con `start_s`/`end_s`).
- Una diferencia **no es un error**. «Mistake» exige regla verificable, opción confirmada por el catálogo para esa civ y edad, y ningún contexto que lo explique; aun así se redacta como hecho de órdenes («Bloodlines was never ordered while you ordered 24 Knights»), nunca «you failed to».
- Una regla estratégica (counters, progresión) es una **hipótesis**: `confirmed_error = False`, `rule_status = "hypothesis"`; lo no verificable es un Key moment to review, no un error confirmado.
- **Orden ≠ unidad.** No afirmes producción, mejoras completadas, bajas, recursos disponibles ni resultados de combate. El resultado de la partida no entra en ninguna regla ni en ningún texto causal.

## Interpretar en contexto
- Compara solo lo comparable (misma edad y familia de apertura). Un Fast Castle no se juzga por el clic de Feudal.
- Juzga la estrategia con su lógica: un Fast Castle sin ejército en Feudal es coherente.
- Bonificaciones de civ: las no modeladas son desconocidas; una diferencia de timings entre civs con bonificaciones conocidas se marca sensible.
- Team games: por participante; comparaciones directas solo en duelo confirmado o par elegido.
- S1 `mixed`, `ambiguous`, `insufficient_signals`: se dice tal cual.
- Una orden anterior a la amenaza no invalida revisar su progresión posterior: mide desde cuándo era posible actuar (presión, mínimo de unidades acumuladas, disponibilidad por edad y civ), sin penalizar lo anterior.
- **Información insuficiente = sin hallazgo** y `checks` en `insufficient`, nunca un 0 ni un «ok».

## Priorizar (orden, no probabilidad)
Del usuario → evidencia (`observed`, `estimated`, `hypothesis`) → tamaño frente a su umbral → accionable → temprano (solo como orden). Sin puntuaciones de confianza inventadas.

## Recomendaciones
Una acción concreta, ligada a un hallazgo y comprobable en la siguiente grabación. **Sin objetivos arbitrarios de timings:** una referencia solo viene del rival de esta partida en contexto comparable, del historial del usuario o de una fuente con parche, ELO y mapa declarados. «Review» se refiere a un momento («Review 16:20–18:00»); «practise», a un hábito.

## Procedimiento para una regla nueva o modificada
1. **Reutiliza antes de construir.** Mira `docs/coach_engine.md` y las reglas existentes (`_matchups`, `_counter_progression`, `_late_upgrades`, `_missing_upgrade`): si el escenario está cubierto, no dupliques. Reutiliza umbrales de `DEFAULT_THRESHOLDS`; un umbral nuevo exige evidencia independiente y autorización, nunca una partida.
2. **Define:** identificador, tipo, fuentes, condiciones, parámetros, cuándo no aplica y qué pasa sin datos. Un estado insuficiente no emite hallazgo. Evita duplicados con las reglas vecinas y ordénalos como mucho uno por jugador y caso.
3. **Registro** (un id nuevo toca todo esto): `RULES` y `CHECK_VERDICTS` (`review_rules.py`), `UNIT_ORDER_FINDINGS` si depende de órdenes de unidades (`api/review.py`), `api/schemas.py` y `api/openapi.json`, tipos generados `web/lib/api-types.ts` (genéralos, no los edites), mensajes en `web/lib/messages/en.ts` (título, texto, nombre en la cobertura, límites), `web/e2e/coach-fixtures.json` y las versiones de `web/e2e/performance-fixture.json`. Rendimiento del jugador no agrega como hábito un veredicto `context`.
4. **Intervalo en la web:** el Key moment abre en `threat_s ?? start_s ?? t_start`. Si el hallazgo tiene ventana propia, no lo nombres `threat_s`.
5. **Versiones:** cambiar una regla sube `REVIEW_RULES_VERSION`; cambiar el procedimiento, `REVIEW_ALGORITHM_VERSION`; un cambio de forma, la versión del contrato. Las partidas guardadas piden volver a subirse.
6. **Pruebas sintéticas:** positivo, negativo cercano, contexto que lo desactiva, dato ausente y límites exactos de cada umbral; determinismo con las órdenes invertidas; y los parámetros sin claves causales. `scripts/coach9_progression_repro.py` es la tabla de regresión de la progresión de counters.
7. **Mensaje en inglés** (abajo) y comprobación manual del usuario en `docs/product_owner_checks.md`.

## Redacción (English-first)
Frases cortas en segunda persona; tiempos redondeados a 5 s salvo en Data & Methodology; la etiqueta de evidencia junto a la afirmación; la metodología en un desplegable. Un momento de contexto dice «worth reviewing» y da el intervalo y, si procede, una alternativa concreta; no sugiere una causa de la derrota ni un fallo confirmado. Los términos salen del glosario; si falta uno, se propone allí.

## Criterios de validación
Pruebas sintéticas y de límites (`api/tests/test_coach_eval.py`, `scripts/coach_eval.py`); comprobaciones manuales del usuario; nunca ajustar un umbral a una partida ni generalizar desde una. Una regla no validada con partidas etiquetadas se presenta como hipótesis experimental.

## Errores frecuentes
- Contar como «tarde» el tiempo previo a que la opción existiera para esa edad y civ.
- Decir que un counter «no funcionó» o que una mejora «decidió» el combate.
- Un id nuevo sin registrar en el contrato, el catálogo web o los fixtures (fallan pruebas de contrato y fixtures).
- Duplicar un hallazgo existente con otro umbral.
- Presentar el valor estimado como observado.

- Dividir el Idle de Castle entre el total de TC de la partida: el denominador es `tc_equivalent` (TC activos ponderados por la parte de la edad; `n_tcs` solo si faltan datos v3). No cambies el umbral al cambiar el denominador.

## Detente y consulta si
La regla exige un umbral nuevo, un cambio de contrato o de componentes web no autorizados, estado del juego que no existe (unidades vivas, bajas), o leer una grabación sin nombrarla.

## Referencias
| Necesitas | Lee |
|---|---|
| Reglas, umbrales, versiones y cobertura | `docs/coach_engine.md` |
| Criterios de producto y decisiones | `docs/product_acceptance_criteria.md`; decisiones 57, 64, 74–77, 94–100 |
| Hechos del juego, catálogo | `aoe2-domain-expert` |
| Estrategia y sus límites | `aoe2-strategy-analyst`; `docs/strategy_engine.md` |
| Qué contiene un replay; validar con partidas | `aoe2-replay-analytics`; `aoe2-data-validation` |
| Estado de juego y espacio | `aoe2-game-state`; `aoe2-spatial-analysis` |
