---
name: aoe2-replay-analytics
description: Interpretar lo que contiene una grabación .aoe2record de AoE2 DE en RTS Performance Lab (comandos, no estado) y derivar métricas sin inventar datos: órdenes frente a producción, amount y órdenes a varios edificios, avances de edad, Idle TC, límites del parser. Úsala al diseñar o revisar una métrica en src/rtslab/metrics o events, al depurar un resultado extraño o al analizar la partida de control P1.
---

# Analítica de grabaciones AoE2

Skill de desarrollo para Claude y Codex. No forma parte del producto, del Knowledge Engine ni del recomendador. Antes de abrir cualquier grabación, aplica la sección 1 de `aoe2-data-validation`.

## Invariantes
- El cuerpo de una grabación registra sobre todo **comandos de los jugadores**, no un estado del juego que podamos leer directamente. No afirmes que un dato «no está» o que una métrica es «imposible» sin evidencia documentada: clasifícalo antes (siguiente sección).
- Una orden de cola no es una unidad: puede cancelarse, rechazarse por falta de recursos o quedarse bloqueada por población. Hasta validarlo, lo que dependa de eso es `estimated` o desconocido, nunca `observed`.
- Los algoritmos de `src/rtslab/metrics/` y `src/rtslab/events/` no cambian sin validación documentada y aprobación.

## Clasifica cada dato antes de usarlo
| Categoría | Significa | Ejemplos actuales |
|---|---|---|
| Lo obtiene nuestro parser | Hay código y pruebas en `events/` | Acciones del cuerpo (órdenes de cola con `amount` y edificios, investigaciones, `RESIGN`), llegadas de edad por mensaje del chat, `world_time` y leaderboards del postgame |
| Aún no sabemos extraerlo | Puede estar en el archivo, pero no lo leemos ni lo hemos buscado | Otros campos de operaciones o del postgame no decodificados |
| Requiere reconstruir el estado | No es un campo: saldría de simular el juego sobre los comandos | Recursos, población, unidades producidas: skill `aoe2-game-state` |
| Viabilidad pendiente | Hipótesis que decide un experimento | Cancelaciones, órdenes rechazadas y housed: P1 (partidas B, C y D) |

Una hipótesis pasa de categoría solo con evidencia registrada (`aoe2-data-validation`).

## Trampas conocidas (comprueba cada una al tocar una métrica)
| Situación | Qué ocurre | Dónde está resuelto o documentado |
|---|---|---|
| `amount > 1` con varios edificios seleccionados | El total se reparte entre los edificios; no es `amount` por edificio | `idle_tc` v2 en `metrics.py`; `research/sage_s2c.md` §3 |
| Varios TC y Shift+clic | El reparto exacto sigue siendo una hipótesis | P1, pasos A1–A7 |
| Clic de avance de edad frente a llegada | La llegada sale del mensaje del juego (`age_arrivals`); el clic no la garantiza | `events/parse.py`; `metrics.age_ups` |
| Cancelaciones, rechazos, housed | Las cancelaciones (`SPECIAL` orden 4) se decodifican en `ingest/queue_commands.py` y se interpretan en Game State; rechazos y housed no se obtienen | `aoe2-game-state`; P1; `research/housed_time.md` |
| Bonificaciones de civ sobre tiempos | El modelo usa tiempos base (`refdata.TC_SECONDS`) | Pendiente; decláralo como límite |
| Versión de guardado nueva | Cabecera con parser propio; cuerpo con `mgz` fast | `research/data_sources_briefing.md` §2.3; `ARCHITECTURE.md` |
| Grabación incompleta | `usable = header_ok and parse_complete`; sin eso no hay métricas. `usable` no implica partida terminada: un archivo cortado puede dar `parse_complete=True`. El final lo prueba `end_confirmed` (postgame presente y `world_time` igual a la duración); E1 clasifica `complete`, `awaiting_end`, `end_unverified` o `unreadable` | `ARCHITECTURE.md` "Procedencia y calidad"; `ingest/completeness.py` (E1) |

## Procedimiento para una métrica nueva o modificada
1. Clasifica el dato (tabla anterior y `research/game_state_engine.md`). Si su viabilidad no está demostrada, no lo construyas: propón cómo validarla.
2. Escribe una función pura sobre `r["events"]` en `metrics/`, con su `evidence`, y versiona el algoritmo si cambia un resultado guardado.
3. Pruébala con datos sintéticos (constructores de `tests/test_poc.py`), nunca con grabaciones privadas.
4. Valídala contra una verdad de campo con `aoe2-data-validation` antes de mostrarla como fiable.
5. En la UI, lo estimado se ve como estimado y lo ausente como ausente, nunca como 0.

## Análisis de P1
Lee `docs/p1_protocolo.md`. Para cada paso, compara las órdenes del archivo (tiempo, `amount`, edificios) con la hoja de observación del usuario: comida antes y después, y cola de cada TC. Registra qué regla de reparto explica lo observado y qué queda sin explicar. Solo lees los archivos que el usuario nombre.

## Referencias (lee solo la que necesites)
| Necesitas | Lee |
|---|---|
| Flujo y módulos | `ARCHITECTURE.md` (Flujo, Estructura) |
| Qué se puede obtener de cada dato | `research/game_state_engine.md` |
| Magnitudes económicas que no se mezclan | `docs/economy_engine_proposal.md` |
| Inversión nominal (I1) | `docs/investment_engine.md` |
| Historia y estado de cada métrica | `docs/metrics_history_audit.md` |
| Idle TC: validación con sesiones controladas | `docs/idle_tc_validation.md`, `scripts/idle_tc_eval.py` |
| Estado reconstruido; posiciones y mapa | `aoe2-game-state`; `aoe2-spatial-analysis` |
| Órdenes frente a producción efectiva | `research/sage_s2c.md` §5 |

## Errores frecuentes
- Llamar «unidad producida» a una orden de cola, o sumar `amount` como si fuera por edificio.
- Fiar la llegada de edad del clic, o dar un archivo cortado por completo.
- Presentar Idle TC como observado (es `estimated`) o descontar cancelaciones que el archivo no prueba.
- Mostrar `n_tcs` de Idle TC por edad: es el total de TC con órdenes de aldeanos **en toda la partida**, repetido en cada fila (`docs/tasks/macro_dq_1_diagnostico.md`). Por edad usa `n_tcs_identified` / `tc_equivalent` (Idle TC v4: TC con primera orden anterior al fin de la edad; son órdenes, no edificios activos) y, aparte, las órdenes de construcción de TC (cronología, `observed`). Antes de mostrar un campo repetido en varias filas, comprueba si varía por fila.

## Detente y consulta si
Piden un dato que requiere el estado del juego, abrir una grabación sin nombrarla, o cambiar el parser o `metrics/` sin validación documentada y aprobación.
