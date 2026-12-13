Delegado por Claude. Plan aprobado por el usuario el 2026-12-13: este encargo es el plan, implementa directamente.
Nivel: Research & Critical. Modelo y esfuerzo: gpt-6.2-sol high (decodificación binaria, reconstrucción con incertidumbre).

# Game State Engine, fase 2: precisión de producción y reconciliación (algoritmo 2)

## Objetivo
Reducir el sesgo y el error acumulado de la fase 1 (algoritmo 1, `analysis/game_state.py`) usando cancelaciones, tipo de productor, modificadores verificados y restricciones temporales. **La fase 1 no se modifica**: es el baseline reproducible.

## Archivos que puedes modificar (solo estos)
Nuevos:
- `src/rtslab/ingest/queue_commands.py`: decodificación de los campos que `mgz` pierde.
- `src/rtslab/analysis/game_state_v2.py`: motor, algoritmo 2 (importa de `game_state.py` lo reutilizable).
- `src/rtslab/analysis/production_modifiers.py`: registro de efectos de producción con estado y procedencia.
- `scripts/validate_game_state2_sage.py`: validación H11–H26.
- `scripts/p1_diagnose.py`: diagnóstico local de partidas de control.
- `tests/test_game_state_v2.py`.
Existente: `scripts/game_state_report.py` (ampliar).

## Fuera de alcance
`events/`, `metrics/`, parser, API, web, Coach, Strategy, Investment, Idle TC del producto, catálogo (no se activa ni se escribe), validadores existentes, `game_state.py`, ML con dependencias nuevas.

## Hechos medidos (build 175278; dados por Claude, no tienes acceso a los datos)
Medidos en la partida de desarrollo `01328`, salvo donde se dice.

### Formato de las acciones (grabaciones con cabecera de acción `<bh`: jugador, longitud; y `len(data) == longitud + 3`)
`raw` = bytes de la acción tras esos 3 bytes. Little endian. Valida la estructura de cada registro; si no cuadra, no se usa y se cuenta como `layout_mismatch`. Nunca inventes.
- `DE_QUEUE`: `selected` h@0, **`building_type` h@6** (ID maestro del edificio productor: 109 TC, 87 Archery Range, 101 Stable, 82 Castle, 49 Siege Workshop), `unit_id` h@8, `amount` h@10, `selected` IDs u32 desde @16. `len == 16 + 4·selected`. `mgz` lee y descarta `building_type`.
- `SPECIAL`: `selected` u32@0, `target` i32@4, x f32@8, y f32@12, `ffffffff`@16, `slot` u32@20, **`order` u8@24**, `00 00 01 00`@25, IDs u32 desde @29. `len == 29 + 4·selected`. **`mgz` empieza a leer los IDs un byte antes**, así que sus `object_ids` salen multiplicados por 256.
- `SPECIAL` con `order == 4` = **quitar una unidad o investigación de la cola** del edificio seleccionado, en el hueco `slot`. Verificado: 14/14 cancelaciones con hueco válido coinciden exactamente con la cola de la referencia. Otros valores de `order` (5, 8) no se interpretan.
- `UNGARRISON`: `len == 21 + 4·selected`, IDs = los últimos `4·selected` bytes (mismo desplazamiento en `mgz`).
- `DELETE` sobre una cimentación = `cancelbuild` del juego (29/29 emparejamientos con `DELETE` fueron `cancelbuild`).
- Cada acción de la grabación empareja 1:1 con un comando ejecutado por el juego; no hay un registro de «orden rechazada».

### Colas
- La cola de un edificio es una lista de **grupos** consecutivos del mismo ítem (`unitId` o `techId`, con `unitCount`). `slot` es el índice de grupo, 0 = en producción.
- El aldeano se pide como 83, pero el juego elige al azar 83 o 293 (femenino) y **no se agrupan entre sí**. Los límites de grupo de aldeanos no se pueden deducir: normaliza 293→83 y, si el índice supera los grupos, usa el último; marca la cancelación como `ambiguous_slot` cuando el grupo no sea determinable.
- Con varios edificios seleccionados, `amount` es el **total** y cada unidad va a la cola más corta.
- Entre un 30 % y un 37 % de las unidades ordenadas **no llegan a encolarse** (sin evidencia explícita; seguramente sin recursos). Señal candidata: una orden idéntica (jugador, edificios, unidad) a menos de 500 ms de la anterior se rechazó en un 82 % de los casos (22 unidades), frente a un 31 % con ≥10 s. Ninguna señal permite afirmar el rechazo.
- Las cancelaciones de investigación usan el mismo comando (se ve una `Loom` retirada de la cola).

### Duraciones y unidades
- Duraciones medidas iguales a `time_s` del catálogo (±0,4 s) para aldeano, Skirmisher, Mangonel, Scorpion y otras. Excepción sin explicar: Blackwood Archer (2579) 13,7 s frente a 18 nominales.
- **Blackwood Archer (2579): cada entrada de la cola produce 2 unidades** (40 creadas, siempre en parejas o múltiplos; explica las 7 violaciones de H5 de la fase 1). 2581 (Elite) no está verificado.
- **Wei:** al terminar cada mejora económica aparece 1 aldeano gratis (6/6 mejoras: Double-Bit Axe 202, Gold Mining 55, Horse Collar 14, Heavy Plow 13, Bow Saw 203, Stone Mining 278; 0 en el rival no Wei).

### Identidad y orden
- El juego asigna IDs de instancia crecientes a unidades y edificios según se crean: **0 inversiones en 311 entidades**. Un edificio recibe su ID al ejecutarse `BUILD` (salvo Town Center, que al terminar recibe IDs nuevos).
- La civilización **no** se puede leer de la cabecera en 67.2 (`civ_id` es `None`).

### SYNC
- `total_res` coincide con la suma de existencias (comida + madera + oro + piedra) de la referencia con un desfase de ~0,5 s (la muestra de `t` se parece a las existencias de `t − 0,5 s`); 92 % dentro del rango de ±2 s con tolerancia 2.

## Requisitos

### A. `ingest/queue_commands.py`
`read(path) -> dict` con `status` (`ok` | `read_error`), `actions` (nº de acciones, debe coincidir con `parse_replay`), y por `seq` (mismo contador que `events.parse`): `queue` (building_type, unit_id, amount, building_ids), `cancel` (building_ids, slot, player), `object_ids` corregidos de `SPECIAL` y `UNGARRISON`; y contadores de `layout_mismatch` por acción. Puedes leer el cuerpo con `mgz.fast` y capturar los bytes crudos de `ACTION` por tu cuenta; no parchees `mgz` de forma global permanente. Error de lectura: sin resultados parciales.

### B. Motor v2
`build(replay, catalog, initial, sync=None, *, commands=None, civs=None, duplicate_rule=False, id_order_bound=True, modifiers=True, dynamic_builders=False, calibration=None)` y `state_at`. Mismo estilo de salida y de `evidence` que v1 (`observed`, `corroborated`, `reconstructed`, `estimated`, `unknown`; ausente nunca es 0), JSON determinista, `algorithm.version = 2` con las opciones activas. `civs` = `{player: nombre de civ}` aportado desde fuera (marcado como dato externo); sin él no se aplica ningún efecto que dependa de la civilización. Sin `commands` (o con mismatch) degrada a lo que v1 puede saber y lo avisa.

1. **Colas por ítem** (FIFO por edificio, unidades e investigaciones): cancelación por `slot` sobre los grupos pendientes en ese instante (quita la última entrada del grupo; si era la que estaba en producción, la siguiente empieza en el instante de la cancelación; los tiempos posteriores se recalculan). `DELETE` de un edificio vacía su cola. Cada cancelación queda `observed`, con el ítem afectado `reconstructed` (o `ambiguous_slot`/`no_pending_item`).
2. **Unidades por entrada** (registro): la cola cuenta entradas; la producción cuenta unidades.
3. **Cota superior** `ordered_max` = unidades pedidas·unidades_por_entrada + gratis verificadas − canceladas. `ordered` (observado, sin ajustar) se conserva aparte.
4. **Enlaces:** como v1, más: `building_type` como tipo explícito del productor para L2 (igualdad, familia TC, o ambos productores del mismo ítem según el catálogo); propagar hasta punto fijo; los comandos de cancelación también cuentan como uso funcional del edificio; corrige las selecciones de `SPECIAL`/`UNGARRISON` con los IDs buenos.
5. **Cota inferior por orden de IDs** (`id_order_bound`): una unidad con ID `u` existe desde `min(primera selección, tb)` para todo edificio enlazado (no TC) con ID > `u` y `BUILD` en `tb`. Indica en la salida que usa evidencia posterior (retrospectivo).
6. **Regla de duplicados** (`duplicate_rule`, escenario candidato): la orden idéntica a < 500 ms de la anterior se marca `likely_rejected` y no entra en la cola. Nunca se presenta como observado.
7. **Calibración** (`calibration={"villager": α, "military": α}`): estimado = cota_inferior + α·(simulado − cota_inferior), como serie aparte `calibrated` (`estimated`). Sin α no aparece. La función que ajusta α por mínimos cuadrados sobre puntos de control va en el validador.
8. **Construcción:** `DELETE` sobre un edificio enlazado antes de su uso funcional y antes de su finalización estimada ⇒ estado `cancelled` (`reconstructed`), sin `estimated_complete`. Primer uso funcional: límite superior de la finalización (`finish_window`), nunca la hora exacta; si la estimación lo supera, se recorta y se marca. Con `dynamic_builders`, finalización por integración del trabajo con constructores que entran (órdenes sobre la posición exacta de la cimentación, `REPAIR` sobre ella) y salen (cualquier otra orden que los seleccione), velocidad `(n+2)/3`; con 0 constructores se detiene; si no puede terminar, `unknown`. Documenta el efecto de órdenes encadenadas.
9. **Capacidad de población** (`estimated`): Town Center iniciales + edificios enlazados o no con finalización estimada, no cancelados ni borrados: House 5, TC 5, Castle 20, tope 200 (ids: House 70 y variantes por edad que encuentres en el catálogo; TC familia; Castle 82). Población viva y housed siguen `unknown`. No declares bloqueo.
10. **SYNC:** `total_res` como serie observada de existencias totales con `status` según la validación (por defecto `experimental_signal`); no corrige nada. `obj_count` igual que v1.
11. **Idle TC experimental:** `tc_idle(state)` por jugador y edad (mismas edades y llegadas que `metrics.idle_tc`, mismo umbral mínimo que su validador): tiempo de producción, de investigación, sin órdenes en cola, desconocido e ocioso estimado, desde las colas v2 de los TC. «Potencialmente bloqueado» = `unknown`. No toca el Idle TC del producto.

### C. `production_modifiers.py`
Lista de efectos: `id`, tipo (`units_per_entry`, `train_rate`, `research_rate`, `build_rate`, `free_unit_on_research`), condición (ids de ítem o edificio, civilización, tecnología investigada y terminada), valor, `status` (`verified_reference` | `candidate`), fuente (build y medida). **El motor solo aplica `verified_reference`.** Estado inicial: verificados `units_per_entry` 2579 ×2 y Wei aldeano gratis por mejora económica (las 6 medidas; las demás mejoras económicas, `candidate`); candidatos: Conscription (315, ×1,33 en Barracks, Archery Range, Stable, Castle), bonos de equipo de `work_rate_percent` sobre edificios que el catálogo trae con `target_resolution == "exact"` (léelos de `catalog.data["modifiers"]`, no los copies), 2581 ×2. El validador mide cada candidato y **no** cambia el estado: lo decide Claude.

### D. `game_state_report.py`
Por defecto usa v2 con `queue_commands`; `--civ 1=Franks` repetible. Debe mostrar, en HTML autónomo sin recursos externos (SVG propio, todo texto escapado): series temporales de ordenado, máximo tras cancelaciones, estimado v2, estimado v1 y cota corroborada por jugador y grupo; Gantt de producción por edificio con cancelaciones; períodos nominales sin producción; timeline de construcción e investigación; filtros por jugador, edificio y tipo de unidad; series `SYNC`; capacidad estimada; indicadores de cobertura (enlaces, órdenes sin estimación, cancelaciones ambiguas, mismatches, modificadores aplicados); Idle TC experimental. Estados observado, reconstruido, corroborado, estimado y desconocido distinguibles a simple vista (color **y** forma o trazo). La consola resume v1 frente a v2. Mantén `--until`, `--json`, `--reference` y las reglas de rutas.

### E. `p1_diagnose.py`
`<grabacion> [--out ruta.md]`: cronología con reloj de juego (m:ss.d) de `DE_QUEUE` (tipo de productor, unidad, amount, nº de edificios e IDs), cancelaciones (edificio, hueco, ítem que el modelo cree afectado), `RESEARCH`, `BUILD`, `DELETE`; resumen de estructura (acciones leídas, mismatches por tipo, acciones no decodificadas) para comprobar un formato nuevo como 68.9; columnas vacías para anotar la observación manual. Sin nombres de jugador, SteamID, rutas ni chat. Mismas reglas de salida que el informe; la grabación solo se lee.

## Validación
`scripts/validate_game_state2_sage.py <carpeta_sage> <carpeta_catalogo> <salida.json>`, al estilo del validador de fase 1 (reutiliza sus funciones). Sin rutas ni nombres en la salida. No ajusta nada salvo α (solo con desarrollo).
Desarrollo: `01328`. Evaluación: `00804, 01509, 01864, 01892, 02117, 02280, 02298, 02314, 02684`. Con 1 s: `01864, 02280` (además de `01328`). Declarado: al investigar el formato se miraron los listados de cancelaciones de `01864` y `02280`, y las violaciones de `02684` se conocían.

Referencia (Parquet en el zip):
- `entities`: `sage:windowId, id, type` (70 unidad, 80 edificio), `sage:modelType, sage:creationTime, masterId, refMasterId, ownerId, worldX, worldY, built, productionQueue` (lista de struct `unitId, refUnitId, techId, unitCount`; −1 = no aplica), `currentProductionQueueAction` (struct con `workDone` en segundos).
- `world`: `sage:windowId, time`. `players`: `sage:windowId, id, civilization` (ID numérico, `refdata.civ`), `food, wood, stone, gold, population, maxPop` (hueco libre; **capacidad = population + maxPop**), `civilianPop, militaryPop, currentAge`.
- `commands` (también en export60): `sage:modelType` (`multiqueue, research, build, cancelbuild, …`), `worldTime, issuer, unitIds, objId, techId`.
- `research-states`: como en fase 1.
`ownerId`/`issuer` = número de jugador de la grabación. Aldeano: `masterId` o `refMasterId` en `refdata.villager_ids()` (la referencia usa maestros de tarea). La validación pasa las civilizaciones de la referencia al motor como `civs`.

### Hipótesis y criterios (fijados antes de evaluar; partidas de evaluación)
| Id | Hipótesis | Criterio |
|---|---|---|
| H11 | Las cancelaciones decodificadas son reales (1 s) | Precisión ≥ 0,95: en la ventana del comando la cola del edificio pierde un ítem (teniendo en cuenta altas en la misma ventana). Recall ≥ 0,90 sobre los descensos de grupos que no están al frente |
| H12 | `building_type` es el tipo del productor | Coincide con `masterId`/`refMasterId` o familia en ≥ 0,99 |
| H13 | Enlaces v2 | Precisión ≥ 0,98 (mismo oráculo que la fase 1, incluida su adenda) y cobertura mayor que v1 |
| H14 | Cota inferior por orden de IDs | Violaciones ≤ 0,5 % en unidades y aldeanos; adoptar solo si además sube la mediana cota/verdad frente a v1 |
| H15 | v2 sin reglas candidatas mejora v1 | MAE de aldeanos ≤ 0,9·v1 y militares ≤ 1,0·v1; aldeanos mejor en ≥ 6 de 9 |
| H16 | Regla de duplicados | Adoptar solo si el MAE de cada grupo ≤ 0,95·H15 y el MAE total mejora en ≥ 6 de 9 |
| H17 | Calibración α (ajustada solo en `01328`) | Útil si MAE ≤ 0,9·(mejor determinista adoptado) en cada grupo y mejora en ≥ 6 de 9 |
| H18 | Unidades por entrada de Blackwood | En las partidas con 2579, MAE militar con ×2 menor que sin él |
| H19 | `ordered_max` es cota superior | Violaciones ≤ 0,5 % por grupo (puntos de control de 60 s) |
| H20 | Cada modificador candidato | Con él aplicado: ningún `workDone` muestreado de un ítem afectado supera la duración modificada + 0,6 s en ≥ 99 % (n ≥ 10); en 1 s, la finalización medida además a ±1 s. Informa n y el resultado sin el modificador |
| H21 | Constructores dinámicos (1 s) | MAE ≤ 0,9·v1 y mediana no peor |
| H22 | Construcción cancelada | Precisión ≥ 0,95 contra `commands.cancelbuild` sobre ese ID |
| H23 | Tecnología con cancelaciones (1 s) | Una investigación cancelada y no reordenada no llega a `state` 3 (precisión ≥ 0,95, informa n) y el MAE de finalización no empeora frente a v1 |
| H24 | Capacidad estimada | Error absoluto frente a `population + maxPop` en puntos de 60 s: mediana ≤ 5 y ≥ 80 % ≤ 10 |
| H25 | `total_res` = existencias | ≥ 90 % de muestras dentro de [mín, máx] de las existencias en [t−1,5 s, t+0,5 s] ± 5, en cada tercio |
| H26 | Idle TC experimental | En las 4 jugador-partidas con 1 s de evaluación, mismas ventanas, edades y llegadas que Idle TC v2 y la verdad de `validate_idle_tc_sage.truth_idle`: MAE ≤ 0,8·v2 y menor sesgo absoluto |

Cada hipótesis sale en el JSON con n, métricas y `pass` (`true`/`false`/`null`), desarrollo y evaluación separados, por partida y agregado, y por jugador/edad donde aplique. Informa además: precisión/recall de la regla de duplicados contra las no encoladas (1 s), sensibilidad de H15 sin modificadores, sin cancelaciones y sin orden de IDs (ablación), proporción de desconocidos y tiempo de cómputo v1 y v2.

## Pruebas
`tests/test_game_state_v2.py`, solo sintéticas, con bytes construidos en la prueba: decodificación y rechazo de estructuras; cancelación en frente, en medio, investigación, hueco ambiguo y fuera de rango; recálculo de tiempos; unidades por entrada; aldeano gratis; cota por IDs; construcción cancelada y recorte por uso funcional; constructores dinámicos; capacidad; regla de duplicados desactivada por defecto; degradación sin `commands`; `unknown` sin catálogo; HTML escapado y sin URL externa; salida determinista; `p1_diagnose` sin datos personales. `tests/test_game_state.py` debe seguir pasando sin cambios de comportamiento.
Suite completa obligatoria en el worktree (`PYTHONPATH=src`, `<repo principal>\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests`) y Pyright sin diagnósticos nuevos (`pyright --pythonpath <repo principal>\.venv\Scripts\python.exe`).

Skills: aoe2-replay-analytics, aoe2-data-validation, aoe2-domain-expert.
Prohibido: commits, instalar dependencias, subagentes, red, leer `data/` o grabaciones.
Informa: cambios por archivo, decisiones de diseño, pruebas y resultados, lo no verificado y desviaciones.

## Adenda: cambios posteriores a la evaluación (Claude, 2026-12-13)
Tras la primera ejecución de la evaluación se cambió, sin mover ningún umbral: la interpretación del hueco de aldeanos (B.1 decía recortar al último grupo; ahora se cuenta el número esperado de grupos), el fechado de tecnologías (orden más duración, como decidió la fase 1; este encargo lo omitió) y el oráculo de H12 (maestros por edad). Resultados antes y después en [game_state_engine.md](../game_state_engine.md). El código de la primera ejecución no se versionó.
