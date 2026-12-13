Delegado por Claude. Plan aprobado por el usuario el 2026-12-13: este encargo es el plan, implementa directamente.
Nivel: Research & Critical. Modelo y esfuerzo: gpt-6.2-sol high (reconstrucción de estado con incertidumbre).

# Game State Engine, fase 1: reconstrucción temporal (experimental, algoritmo 1)

## Objetivo
Representar en el tiempo qué del estado de una partida se **observa**, qué se **corrobora**, qué se **estima** y qué es **desconocido**, a partir de una grabación, el catálogo y los objetos iniciales. No es un simulador del juego.

## Archivos que puedes modificar (solo estos, todos nuevos)
- `src/rtslab/analysis/game_state.py`: motor.
- `src/rtslab/ingest/sync_samples.py`: muestras periódicas de `SYNC`.
- `scripts/game_state_report.py`: herramienta de inspección.
- `scripts/validate_game_state_sage.py`: validación de las hipótesis.
- `tests/test_game_state.py`: pruebas sintéticas.

Puedes importar de cualquier módulo existente, sin modificarlo.

## Fuera de alcance
Cambiar `events/`, `metrics/`, parser, API, web, Coach, Strategy, Investment, Idle TC, catálogo o validadores existentes. Activar el catálogo esquema 4. Bajas, combate, recolección, posiciones de unidades en movimiento, ML.

## Hechos medidos (partida de desarrollo `01328`, build 175278; dados por Claude, no tienes acceso a los datos)
1. El reloj de las órdenes es el mismo que el de la referencia (ms de juego, factor 1.0). Los `time_s` del catálogo coinciden con lo medido: Villager 25, Scorpion 30, Loom 25, Feudal 130, Castle 160. Una unidad única entrenó en 13,7 s frente a 18 nominales: hay bonificaciones de civilización que **no** se aplican. Todo tiempo es nominal y `estimated`.
2. El juego asigna el ID de instancia de un edificio **al ejecutarse `BUILD`** (la cimentación ya es una entidad): los IDs crecen con el orden de los comandos, y la posición de la entidad es exactamente `(x, y)` del `BUILD`. Una cimentación rechazada o borrada también consume ID.
3. Excepción, Town Center: `BUILD` usa `building_id` 621; al terminar, esa entidad desaparece y aparecen entidades **nuevas** (109 y auxiliares) con otros IDs en la misma posición.
4. En `ORDER` y `GATHER_POINT` cuyo `target_id` es un edificio, `x, y` del comando es exactamente la posición del edificio. En unidades en movimiento no coincide.
5. `initial_objects.read(path)` devuelve `status == "ok"` en las 10 muestras; los IDs iniciales llegan hasta 4000–5000 y todo ID mayor se creó en la partida.
6. Algunos comandos (`SPECIAL`, `UNGARRISON`) traen `object_ids` ≥ 1 000 000: se ignoran como instancia.
7. `SYNC.obj_count` coincide con unidades + edificios propios al principio y se separa después sin causa conocida; el resto de campos descartados por `mgz` no tienen unidad interpretable.

## Entradas
- `replay`: salida de `events.parse.parse_replay` (`events` con `seq, t_ms, player, action, p`; `players`; `chat`; `meta`).
- `catalog`: `knowledge.catalog.load_folder(path)`. Tiempos con `catalog.fact("unit"|"building"|"tech", id, "time_s")` (puede ser desconocido). Edificio productor: unión sobre todas las civilizaciones de `catalog.data["rules"][civ]["unit"|"tech"][str(id)]["building"]`; requisitos en `...["requires"] = {"id", "kind", "relation"}`. No uses la civilización de la partida (en 67.2 no se lee). El motor debe funcionar sin catálogo: todo lo que dependa de él queda `unknown`.
- `initial`: salida de `initial_objects.read`. Sin `status == "ok"` no se puede distinguir lo inicial: enlace y cotas quedan `unknown`, con motivo.
- `sync`: de `sync_samples.read(path)` → lista de `(t_ms, {player: {"total_res", "obj_count"}})` y motivo si no hay. Usa `mgz.fast` igual que `scripts/probe_sync_sage.py`; un error devuelve lista vacía con motivo.

## Requisitos del motor
API: `build(replay, catalog, initial, sync=None) -> dict` (serializable a JSON, determinista, sin rutas ni nombres de jugador) y `state_at(state, t_ms) -> dict`. Incluye `algorithm` (versión 1, id de catálogo, reglas activas) y `evidence` en cada valor o transición: `observed`, `corroborated`, `reconstructed`, `estimated`, `unknown`. Lo ausente es `None` con motivo, nunca 0.

### A. Registro de entidades
- Iniciales (`observed` en t=0) y cada ID referenciado por comandos: primera y última referencia, jugador que lo selecciona, papel (`building`, `unit`, `unknown`). La desaparición de referencias **no** se interpreta como baja.
- **Enlace por posición (L1):** un comando con `target_id` = T (T mayor que el máximo inicial) cuyo `(x, y)` es igual (tolerancia 0,01) al de un `BUILD` anterior, sea del jugador que sea, enlaza T con el último `BUILD` en esa posición anterior al comando. Un ID enlaza con una sola orden y una orden con un solo ID (salvo Town Center, hecho 3). Si los enlaces rompen el orden «ID creciente ↔ `BUILD` posterior», se descartan los incoherentes como `conflict`.
- **Enlace por tipo y orden (L2):** un ID sin enlazar que recibe `DE_QUEUE`/`QUEUE`/`MULTIQUEUE`/`RESEARCH` pertenece a las familias productoras de ese pedido. Candidatos: `BUILD` de ese jugador, de esas familias, anteriores al comando y sin enlazar, acotados por los enlaces vecinos (ID menor enlazado → `BUILD` posterior a él; ID mayor → anterior). Se enlaza solo si queda **exactamente uno**. Familia Town Center: `start_positions.TC_IDS` más 621.
- L2 se puede desactivar con un parámetro y cada enlace dice qué regla lo creó.

### B. Edificios
Por cada `BUILD` (no `WALL`): `ordered` (`observed`); instancia enlazada si la hay; finalización estimada = orden + `time_s`·3/(n+2) con n = constructores seleccionados (mínimo 1) (`estimated`, y guarda también la nominal `time_s`); uso funcional = primer `DE_QUEUE/QUEUE/MULTIQUEUE/RESEARCH/BUY/SELL` sobre su ID (`corroborated`: estaba terminado entonces); `DELETE` sobre su ID (`observed`: orden de borrado). Estado en t: `ordered`, `estimated_complete`, `corroborated_complete` o `delete_ordered`. Nada se da por terminado sin una de esas bases, y `estimated_complete` nunca se presenta como corroborado.

### C. Colas de producción e investigación
- Una cola FIFO por edificio (`object_ids`), compartida por unidades e investigaciones, con duración nominal. Orden a varios edificios: `amount` es el total y cada unidad va a la cola que antes termina (la misma regla que `idle_tc` v2). Sin duración en el catálogo: el pedido queda sin estimación y se cuenta en `unknown_orders`.
- Investigación repetida `(jugador, tech)`: solo cuenta la **última** orden.
- Si el chat trae la llegada a una edad (`events.parse.age_arrivals`), esa edad queda `corroborated` en ese instante y sustituye a la estimación.
- Técnica implícita: ordenar una tecnología cuyo requisito es otra tecnología (o una unidad mejorada con su `upgrade_tech`) ordenada antes la marca `implied_by_successor` en ese instante. Es informativa hasta validarse.

### D. Producción por grupos (`villager`, `military` = cualquier otra unidad entrenada)
En cualquier t y por jugador:
- `ordered`: suma de `amount` hasta t (`observed`).
- `simulated`: unidades que la cola habría terminado en t (`estimated`).
- `lower_bound_units`: IDs distintos mayores que el máximo inicial, < 1 000 000, seleccionados hasta t en `MOVE, ORDER, FOLLOW, PATROL, STANCE, FORMATION, STOP, ATTACK_GROUND, BUILD, WALL`, que nunca aparecen seleccionados en `DE_QUEUE, QUEUE, MULTIQUEUE, RESEARCH, GATHER_POINT, DE_MULTI_GATHERPOINT, BUY, SELL, TOWN_BELL, UNGARRISON, BACK_TO_WORK` ni están enlazados a un edificio (`corroborated`). Usa la partida completa para excluir edificios, no solo hasta t.
- `lower_bound_villagers`: de esos, los seleccionados en `BUILD` o `WALL`, más 0 iniciales (todo se refiere a **creadas en la partida**).
- `estimated`: aldeanos = `simulated` acotado a `[lower_bound_villagers, ordered]`; militares = `simulated` acotado a `[0, ordered]`. Si la cota inferior supera lo ordenado, se conserva la inferior y se marca `conflict`.
- Ordenado, estimado y cota nunca se mezclan en un solo número sin etiqueta.

### E. Población y recursos
`population_alive`, capacidad, bloqueo por población y existencias por recurso: `unknown` con motivo (no hay bajas, capacidades verificadas ni recolección). `SYNC` se entrega crudo y marcado `experimental_signal`; no se usa para corregir nada.

## Herramienta de inspección
`scripts/game_state_report.py <grabacion> --catalog <carpeta> [--until m:ss] [--json ruta] [--html ruta] [--reference <export_parquet.zip>]`.
- Mismas reglas de rutas de salida y de grabación utilizable y con final confirmado que `scripts/spatial_report.py` (reutiliza `output_path` y `write_new`). La grabación solo se lee.
- Texto en consola (en español): por jugador, ordenado / estimado / cota inferior por grupo, edificios por estado, tecnologías por estado, lista de desconocidos.
- HTML autónomo sin recursos externos, con todo texto escapado: lo anterior más la línea de tiempo de transiciones filtrable por jugador y tipo, un control de instante que use los datos ya calculados, las colas por edificio, las señales `SYNC` y, con `--reference`, la diferencia estimado − referencia. Priorizar que se detecten errores del modelo, no el diseño.

## Validación
`scripts/validate_game_state_sage.py <carpeta_sage> <carpeta_catalogo> <salida.json>`. Sigue las rutas y el estilo de `scripts/validate_threat_sage.py`. Sin rutas ni nombres en la salida. **No ajusta nada.**
Desarrollo: `01328`. Evaluación: `00804, 01509, 01864, 01892, 02117, 02280, 02298, 02314, 02684` (muestras conocidas por incrementos anteriores; no usadas para ajustar estas reglas). Informa desarrollo y evaluación por separado, por partida y agregado.

Referencia (Parquet dentro del zip; `export60/<id>/export60_parquet.zip` para las 10, una ventana cada 60 s; `export1s/<id>/export1s_parquet.zip` solo `01328, 01864, 02280`, cada ~1 s; grabaciones `aoe2rec/*<id>*.aoe2record`):
- `entities`: `sage:modelType` (`BuildingEntity, CombatEntity, DoppleEntity, Entity, MissileEntity`), `sage:windowId`, `sage:creationTime` (ms exactos: edificio = instante de la orden; unidad = instante en que sale), `id`, `masterId`, `refMasterId`, `ownerId`, `worldX`, `worldY`, `type` (70 unidad, 80 edificio), `built`, `state`. Una fila por ventana y entidad.
- `world`: `sage:windowId`, `time`.
- `players`: `sage:windowId`, `id`, `food, wood, stone, gold`.
- `research-states`: `sage:windowId`, `playerId`, `researchId`, `state` (0 no disponible, 1 disponible, 4 en cola, 2 en curso, 3 hecha). Unos 3 M de filas a 1 s: filtra al leer.

Verdad de unidades creadas por jugador: IDs con `type` 70, `sage:creationTime` > 0, ID mayor que el máximo inicial y `ownerId` > 0 en su primera fila. Aldeano si `masterId` o `refMasterId` de su primera fila está en `refdata.villager_ids()`; el resto, `military`. Puntos de control cada 60 000 ms hasta el final.

### Hipótesis y criterios (fijados antes de medir)
| Id | Hipótesis | Criterio para integrarla como válida |
|---|---|---|
| H1 | L1 enlaza bien ID ↔ `BUILD` | Precisión ≥ 0,98 agregada y ≥ 0,95 en cada partida. Acierto: la entidad T es un edificio de la familia ordenada en esa posición. Informa cobertura (edificios creados enlazados / total) |
| H2 | Los enlaces añadidos por L2 son fiables | Misma precisión ≥ 0,95 agregada sobre los enlaces que añade; si no, L2 queda desactivada por defecto |
| H3 | El uso funcional implica edificio terminado | Precisión ≥ 0,99 en `01864` y `02280` (1 s): `built` verdadero en la primera ventana ≥ t |
| H4 | `lower_bound_units` y `lower_bound_villagers` son cotas | Violaciones (cota > verdad) ≤ 0,5 % de los puntos de control jugador-instante, para cada una. Informa ajuste (mediana cota/verdad) |
| H5 | `ordered` es cota superior de lo creado | Violaciones ≤ 0,5 % por grupo |
| H6 | La cola estima las unidades creadas mejor que un baseline | Por grupo: MAE de `estimated` ≤ 0,9 × el mejor baseline (B0 = `ordered`; B1 = orden + duración sin cola) y mejor en ≥ 6 de las 9 partidas. Informa MAE, sesgo y error final de `simulated` y `estimated`, y por tramos de 10 min |
| H7 | La finalización estimada de construcción es útil | En `01864` y `02280`: mediana del error absoluto ≤ 10 s y ≥ 80 % a ≤ 20 s (primera ventana `built`; Town Center: creación de su entidad 109). Compara con la nominal sin constructores |
| H8 | La finalización estimada de tecnologías es útil | En `01864` y `02280`: mediana ≤ 5 s, ≥ 80 % a ≤ 15 s y MAE menor que orden + duración. Primera ventana con `state` 3 |
| H9 | El sucesor ordenado implica el requisito terminado | Precisión ≥ 0,99 con n ≥ 10 en partidas con 1 s; si n < 10, «sin evidencia suficiente» |
| H10 | `obj_count` = unidades + edificios + `DoppleEntity` propios; `total_res` = suma de existencias | Para cada uno y cada tercio de partida: mediana del error absoluto ≤ 1 (`obj_count`) o ≤ 2 (`total_res`) y ≥ 90 % a ≤ 5. Muestra contra ventana solo si distan ≤ 1,1 s |

Cada hipótesis sale en el JSON con métricas, n, `pass` (`true`/`false`/`null` sin datos). Una hipótesis que falla se conserva como negativo: el motor sigue mostrando ese valor solo como experimental.

## Pruebas
`tests/test_game_state.py`, solo sintéticas (órdenes, catálogo mínimo y objetos iniciales construidos en la prueba): enlace L1 y L2 y sus rechazos (ambigüedad, conflicto de orden), reemplazo de Town Center sin suponer su ID, estados de edificio en t, cola compartida y orden a varios edificios, investigación repetida, cotas y conflicto, `unknown` sin catálogo y sin objetos iniciales, HTML escapado y sin URL externa, salida determinista.
Suite completa obligatoria en el worktree (`PYTHONPATH=src`, `<repo principal>\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests`) y Pyright sin diagnósticos nuevos (`pyright --pythonpath <repo principal>\.venv\Scripts\python.exe`).

Skills: aoe2-replay-analytics, aoe2-data-validation.
Prohibido: commits, instalar dependencias, subagentes, red, leer `data/` o grabaciones.
Informa: cambios por archivo, decisiones de diseño, pruebas y resultados, lo no verificado y desviaciones.

## Adenda tras la partida de desarrollo y antes de evaluar (2026-12-13)
Fijada habiendo visto solo `01328`; los umbrales no cambian.
- **Oráculo de H1/H2/H7:** la referencia usa maestros por edad (herrería, monasterio), así que comparar familias marcaba como erróneos enlaces correctos. Un edificio que no sea Town Center es el de la orden si coincide posición, jugador y `sage:creationTime` = instante de la orden (más estricto que antes).
- **H8b (nueva):** `orden + duración nominal`, sin cola, es una estimación útil de la finalización de una tecnología. Criterio: mediana ≤ 5 s y ≥ 80 % a ≤ 15 s en `01864` y `02280`. Motivo: en desarrollo la cola acumula pedidos que nunca se produjeron y retrasa la investigación hasta 196 s.
- **Regla de decisión:** si H8 falla y H8b pasa, el motor publica `orden + duración` como estimación de tecnología y conserva la de cola como escenario sin validar. Si fallan ambas, la finalización queda experimental.
