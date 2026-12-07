# Resultados del PoC del parser (Fase 1A, 2026-12-06)

## Entorno
`.venv` local (Python 3.13.15). Instalado y fijado en `requirements.lock`: mgz 1.8.51 (MIT, sdist PyPI 2026-02-01, sha256 72c275fa…), aocref 2.0.42, construct 2.8.16, tabulate 0.10.0. Sin pyarrow (no hizo falta). aocref no declara licencia en PyPI (datos de referencia de SiegeEngineers): **pendiente de aclarar** antes de redistribuir.

## Hallazgos críticos
1. **mgz 1.8.51 no parsea la cabecera** de tus replays: `save_version` 68.9 > 66.6 (máximo soportado; master tampoco). `parse_match`/`summary`/`model` fallan.
2. **El cuerpo sí** (`mgz.fast`): órdenes, chat y postgame se leen completos en las 10 (0,3–0,8 s cada una).
3. Cabecera: parser propio mínimo (`ingest/header.py`) por ingeniería inversa de patrones: jugadores, `profile_id`, civilización. Validado cruzando con los `player_id` del cuerpo en 40/40 partidas. **Frágil ante nuevos parches**; no extrae mapa, velocidad, ni flag `rated` (mapa: desconocido).
4. Reloj: `click -> llegada` de edad = duración nominal (130/160/190 s) con error <1,5 % cuando el TC estaba libre (implied_speed mediana 1,0000): los `t_ms` equivalen a segundos nominales; 12/40 avances tardaron más por cola del TC.

## Criterios
| Criterio | Resultado |
|---|---|
| >= 9/10 partidas parseadas | **10/10** completas (sin errores; `parse_complete`, `header_ok`); además 40/40 en el escaneo de clasificación |
| <= 30 s por partida | **Cumplido**: máx. 0,78 s; 6,3 s las 10 + escritura |
| Avances: inicio vs finalización | Implementado y consistente; validación vs juego **pendiente (manual)** |
| Idle TC <= 10 s por edad | **No verificado**: estimación implementada, sin referencia. No se afirma cumplimiento |

## Clasificación local (sin servicios externos)
- Modalidad: 33/40 `ranked_1v1` y 7 `ranked_team`, inferido de `postgame.leaderboards` + nº jugadores (fiabilidad media; no hay flag `rated`).
- Resultado: en las 10 hay exactamente un `RESIGN`; ganador = el otro jugador (**inferido**, fiabilidad media; no cubre desconexión ni derrota sin rendición). Muestra: 5 victorias, 5 derrotas.
- "Yo" = `profile_id` en `config.local.toml` (inferido porque aparece en todas las partidas; confírmalo).
- Rating y rank de postgame guardados asumiendo `number = player_id - 1` (por validar).

## Métricas disponibles
| Métrica | Evidencia | Limitaciones |
|---|---|---|
| Build order (casas, edificios, investigaciones, colas) | observed | Orden emitida; sin finalización ni cancelaciones (no se identificó comando de cancelar) |
| Avance de edad: click | observed | Es inicio de investigación solicitado, puede esperar en cola |
| Avance de edad: llegada | observed (mensaje del juego) | Existe solo con `messageAGP` no vacío; mensajes en t≈0,1 s se descartan |
| Aldeanos solicitados | observed | `DE_QUEUE`; `QUEUE/MULTIQUEUE` no aparecen en esta muestra |
| Producción militar solicitada | observed | Sin bajas ni composición viva; clasificación por lista mínima `NON_MILITARY` |
| Tecnologías solicitadas | observed | IDs nuevos del parche no cubiertos por aocref 33315 (0 desconocidos en muestra) |
| Idle TC | **estimated** | Modelo de cola del TC (aldeano 25 s, Loom, edades, techs de TC); lote n^1,0 y n^0,8 (rango); no modela pausas por recursos/población, cancelaciones, bonos de civ (p. ej. Persas), ni TC nuevos (inicio = primera orden); excluye el tramo tras la última orden (cota inferior) y suma TC-segundos de varios TC |
| Intervalos sin órdenes (cualquiera/económicas, >=30 s) | reconstructed | No es inactividad: ausencia de comandos (micro de combate, etc.) |

No implementado, por diseño: daño, bajas, recursos, composición efectiva, idle real de aldeanos.

## Entregables
`src/rtslab/` (ingest, events, knowledge, metrics, storage, validation, cli) · `config.example.toml` · `docs/data_schema.md` · `docs/validation_procedure.md` · `tests/test_poc.py` (6 pruebas OK) · `data/raw` (10 copias + `manifest.jsonl` con SHA-256, coinciden con originales) · `data/processed/*.csv` · `data/validation/*.md` (4 hojas). Git: nada commiteado; `data/` y `config.local.toml` ignorados.

## Ejecutar
`PYTHONPATH=src .venv/Scripts/python -X utf8 -m rtslab.cli classify|ingest|process|sheet`; pruebas: `-m unittest discover -s tests`.

## Preguntas abiertas
¿La relación de reloj del visor coincide? ¿Cómo se registra la cancelación de cola? ¿Dónde está el mapa en la cabecera 68.9? ¿Hay `QUEUE`/`MULTIQUEUE` en otros civs/versiones? ¿Parche futuro rompe el parser de cabecera (necesita tests por versión)?

---
# Fase 1B: validación y correcciones (2026-12-06)

Línea base recuperable: `data/baseline_phase1a/{src,tests,processed}` + `SHA256SUMS.txt` (ignorado por Git). Observaciones manuales: `data/validation/manual_observations.json` (no se sobrescribe). Informe antes/después regenerable: `python -m rtslab.validation.evaluate` -> `data/validation/eval_phase1b.md`.

## Causas identificadas
| Error | Causa (verificada con datos) |
|---|---|
| Idle TC subestimado (0 s frente a lo observado) | El modelo **excluía por diseño** el tramo posterior a la última cola hasta el fin de partida. Además creía tener cola pendiente al clicar Castillos que el juego no tenía (ver "cola fantasma") |
| Rival "desconocido" | `_civ` asumía que la lista de civs personalizadas contiene la civ elegida. No es así (ejemplo: civ 24, lista `[52]`). Layout real: `[ANCLA][flag][civ][nº custom][custom…]` con ancla constante |
| Orden y llegada de edad difieren unos segundos | **No es un error de reloj**: la *orden* y el *inicio efectivo* (llegada − 130 s) son dos eventos distintos cuando el TC tenía cola (ejemplo sintético: orden 7:00, inicio efectivo 7:05) |
| Idle TC estimado por debajo del observado en una partida | **No resuelto**. Hipótesis (sin verificar): órdenes de aldeano registradas que no se ejecutaron (rechazadas/canceladas sin comando visible) ocultan huecos |

**Cola fantasma:** en 20 jugadores, los avances de edad demuestran (cola FIFO vacía al inicio efectivo) que el modelo sobreestimaba la cola en 0–1736 s (mediana ≈ 100 s). Es la limitación principal: las órdenes registradas **no** equivalen a unidades producidas. Solo se corrige en los puntos de avance de edad.

## Correcciones (archivos)
`ingest/header.py` (HeaderError, ancla de civ, mapa, números únicos, versión validada) · `events/parse.py` (errores por etapa, `usable`, `end_confirmed`, `infer_winner`, mapeo de rating validado, versión real de mgz) · `metrics/metrics.py` (cola con resincronización en avances de edad, tramo final hasta el fin de partida, reparto por edades, orden por (t,seq), factor de reloj fijo 1,0 con comprobación) · `ingest/ingest.py` (copia atómica `.part`+`os.replace`, lock, manifiesto atómico, `verify`, recopia de dañadas) · `cli.py` (solo partidas `usable` generan métricas, selección por nombre+hash, guardas N<1/manifiesto vacío) · `knowledge/refdata.py` · `validation/{sheet,evaluate}.py` · `tests/test_poc.py` (6 -> 25).

## Antes / después (solo 2 partidas validadas; idle TC primario = lote n^1,0)
| Métrica | Antes | Después |
|---|---|---|
| MAE idle TC total | 44,0 s | **4,5 s** (2 partidas de validación) |
| Civs correctas | 3/4 | **4/4** (20/20 jugadores de las 10 partidas con civ resuelta) |
| Eventos de edad ±2 s | 5/6 | **6/6** (inicio = efectivo) |
| Mapa | desconocido | Correcto en el único contraste manual |
Detalle por partida y edad: solo en local (`research/_local/`).
**Cautela:** una de las dos partidas se usó para diagnosticar; su error bajo no es validación independiente. La mejora de método es genérica (cola resincronizada con un hecho observado + tramo final), no un factor ajustado; la prueba real son las partidas reservadas, sin tocar. El criterio de 10 s por edad se cumple en estas 2 partidas, sin evidencia de que se cumpla en general.

## Regresión sobre las 10 partidas
10/10 usables, máx 0,73 s; resultado, modalidad, duración, nº de acciones, órdenes (2051/290/3626) y llegadas/órdenes de edad idénticos a la Fase 1A; `end_confirmed` 10/10. Pruebas: 25 OK.

## Mapa
Hallado en la cabecera (mgz `rms_map_id`): dos campos iguales tras la lista de DLC. Contraste manual: 1 partida. `MegaRandom` (3 partidas) es el selector, no el mapa resuelto. Si los dos campos difieren o falta la lista -> desconocido.

## Hallazgos de Codex
Resueltos: 1, 2 (parcial: `end_confirmed` informativo), 4, 6, 8, 11, 12, 13, 15. Parciales: 3 (`profile_id` sin validar como identidad), 7 (versión validada solo 68.9; refdata no por versión), 9 (rating/`number = player_id-1` sin contrastar), 10 (cancelaciones, población/recursos, bonos de civ, inicio de TC construidos), 14 (sin pruebas con replays DE de otras versiones). Pendiente: 5 (semántica de `amount` con varios `object_ids`; solo se contabiliza en `multi_target_orders`).

## Limitaciones vigentes
Idle TC = tiempo sin cola **estimado**, sensible a órdenes no ejecutadas; no medido. Sin identificación de cancelaciones. Parser de cabecera validado solo en save_version 68.9. Mapa con 1 contraste. Resultado por `RESIGN` (fiabilidad media).

---
# Evaluación independiente (partida nueva, motor sin modificar)
Detalle y script de reproducción: solo en local (`research/_local/`). Metadatos 5/5, llegadas a edad ±0,4 s. Idle TC (sin cola, n^1,0): error medio por edad **34,2 s** (error total ≈ 24 %). **El criterio de 10 s por edad no se cumple en validación independiente.** Housed: `research/housed_time.md`.
