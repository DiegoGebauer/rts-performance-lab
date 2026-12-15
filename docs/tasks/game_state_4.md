# Game State v4: hueco de cancelación por unidad (experimental)

Delegado por Claude. Plan aprobado por el usuario el 2026-12-15: este encargo es el plan, implementa directamente.
Nivel: Research & Critical. Modelo y esfuerzo: `gpt-6.2-sol` `medium`.
Skills: `aoe2-replay-analytics`, `aoe2-data-validation`.
Autorizaciones concedidas: escritura solo en el worktree y las carpetas temporales; implementación, pruebas y diagnóstico dentro del alcance de abajo. Sin commits, sin red, sin lectura de datos privados.

## Contexto (no repitas la investigación)
`SPECIAL` orden 4 cancela un ítem de la cola de un edificio y lleva un número de **hueco**. `game_state_v2._Queues._cancel` lo lee como índice de **grupo** (una tanda de unidades iguales consecutivas ocupa un hueco; los aldeanos, entre 1 y *n*, vía `_locate_slot`) y retira la **última** entrada del grupo. Contra la cola real de SAGE (build 175278, partidas públicas) esa lectura explica menos que la alternativa: **índice individual**, donde cada unidad suelta ocupa un hueco (0 = la que se produce) y una tecnología ocupa uno ([docs/game_state_engine.md](../game_state_engine.md), «Semántica del hueco de cancelación»). En 188329 no está verificado: lo decidirá la partida P1-B. Por eso v4 es **experimental**, conserva v3 como baseline y no activa ninguna puerta.

`_enqueue` ya crea **una entrada por unidad** en `pending[edificio]` (un `deque`), así que el índice individual es el índice directo en esa cola.

## Objetivo
1. `game_state_v2._Queues` admite `cancel_slots="group"` (por defecto, comportamiento actual intacto) y `"unit"`.
2. Nuevo `game_state_v4.py`: igual que v3 (mismas colas, cotas y fiabilidad) pero con `cancel_slots="unit"`; `VERSION = 4`.
3. La API de producción usa v4; los resultados antiguos piden volver a subir la grabación.
4. El byte 25 `extend` del comando se conserva como dato, **sin atribuirle significado**: un `Shift` al cancelar podría retirar varias unidades y no hay evidencia.

## Requisitos

### 1. `game_state_v2.py`
- `_build(..., cancel_slots="group")` y `_Queues(..., cancel_slots=...)`; valor distinto de `"group"`/`"unit"` → `ValueError`. Se registra en `algorithm.rules["cancel_slots"]`. `build()` público de v2 no cambia su firma.
- Modo `"unit"`, para **cada** edificio de `event["ids"]` (igual que hoy):
  - `slot >= len(pending)` → fila `status="no_pending_item"`, `item=_unknown("no_pending_item")`.
  - En otro caso retira exactamente `pending[slot]` (unidad **o** tecnología; también la activa, `slot == 0`), con `_remove(job, now, "cancelled", seq=...)`, y si era la activa arranca la siguiente (`_start(building, now)`), como ya hace el modo grupo. Fila `status="matched"`, mismo `item` de hoy (evidencia `reconstructed`). **Nunca** `ambiguous_slot`: no hay ambigüedad de aldeanos en este modo.
  - Si el comando lleva `extend` verdadero, la fila añade `multiple_unverified=True` y se retira solo esa entrada (no se presume que `Shift` retire más).
- Todas las filas de cancelación llevan `slot_semantics` (`"group"` o `"unit"`).
- El modo `"group"` debe seguir dando **exactamente** el resultado de hoy (la suite existente de v2 y v3 pasa sin cambiar ni una prueba).
- `queue_commands.py`: en `decode`, el dict `cancel` añade `extend=bool(raw[25])` (aditivo; la validación de `_valid_special` no cambia). `_event_rows` debe propagarlo al evento para que `_cancel` lo lea. Actualiza las pruebas que comparen el dict completo.

### 2. `game_state_v4.py` (nuevo, delgado)
`build(replay, catalog, initial, sync=None, *, commands=None, civs=None, duplicate_rule=False, id_order_bound=True, modifiers=True, dynamic_builders=False, calibration=None)` llama a `v2._build` con `bounds_rule=v3._bounds`, `reliability_horizon=v3._horizon` y `cancel_slots="unit"`, y fija `algorithm.version = 4`. `state_at` delega en v3. Sin copiar lógica. `scripts/game_state_report.py`: añade `4` a su tabla de motores para que pueda mostrar un estado v4 (sin cambiar el que construye por defecto).

### 3. `production_summary.py`
- Un participante con alguna cancelación `multiple_unverified` queda con `net_is_upper_bound=True` (no se suma nada a `cancelled_ambiguous`: el neto real solo podría ser menor).
- El resto del cálculo no cambia. En modo unidad `cancelled_ambiguous` sale 0.
- La fila de cancelación del resumen expone `multiple_unverified` (booleano, por defecto falso) y `slot_semantics`.

### 4. API
- `api/engine_child.production_projection` usa `game_state_v4`. `api/version.py`: la versión de producción sale de `analysis/game_state_v4.py` y la identidad pasa a `queues/3+bounds/3+unit-orders/2`, `payload_version` 3. Una fila guardada con la identidad anterior queda `reupload_required` (extiende la prueba de `test_pi0.py` que fabrica una antigua).
- `engine_schemas.Cancellation`: campos `multiple_unverified: bool = False` y `slot_semantics: Literal["group","unit"]`; `StoredProductionData` registra `cancel_slots` del motor. Si los tipos web duplican el esquema (`web/lib`), añade el campo opcional; **sin cambios de interfaz** (el panel actual no cambia) y sin tocar `capabilities.py`.
- `engine_views` sigue resolviendo nombres al leer y respetando las puertas (`production.ordered`, `production.estimates`) igual que ahora.

### 5. Diagnóstico P1
`scripts/p1_diagnose.py`: en la columna «Notas» de las filas `SPECIAL` indica `extend=1` cuando corresponda, y la cabecera cuenta cuántas cancelaciones lo llevan. La tabla usa hoy la cola nominal de v2; añade una columna «Hueco individual» con el resultado del modo `"unit"` (ítem y estado) junto a la actual, para que el Product Owner compare las dos lecturas con las capturas de P1-B.

## Fuera de alcance
`metrics/`, `events/`, Idle TC, Strategy, Coach, `capabilities.py` (`CHECKS` sigue vacío), la interfaz web visible, dependencias, documentación (la actualiza Claude), validadores de SAGE (`scripts/validate_*`; los ejecuta Claude: `data/` no es legible para ti).

## Criterios de aceptación y pruebas
Pruebas nuevas, con fixtures sintéticos (no uses datos reales ni `data/`), en `tests/test_game_state_v4.py` y en las suites de `queue_commands`, `production_summary` y API:
1. **Cola de 10 de P1-B:** 5 Militia (una orden con amount 5), 3 Spearman (3 órdenes), 2 Militia, en un cuartel. Hueco 9 retira la última Militia; hueco 6, la segunda Spearman; hueco 0, la activa (la siguiente arranca en ese instante); modo `"group"` con los mismos huecos da los resultados anteriores (hueco 9 → `no_pending_item`; hueco 6 → `no_pending_item`; hueco 2 → la última Militia).
2. **Cola mixta con tecnología:** unidad, unidad, tecnología, unidad: el hueco 2 retira la tecnología (`kind="tech"`), que deja de estar pendiente y no se completa; el hueco 4 → `no_pending_item`.
3. **Aldeanos:** cola de 5 aldeanos; huecos 4 y luego 3 retiran los dos últimos; jamás `ambiguous_slot` en modo unidad; en modo grupo el comportamiento actual no cambia.
4. **Cancelaciones consecutivas** en el hueco 1 de una cola de 6 retiran entradas sucesivas y la cola resultante conserva el orden.
5. **`extend`:** una cancelación con `extend` verdadero retira una sola entrada, marca `multiple_unverified` y deja `net_is_upper_bound=True`; sin `extend`, `multiple_unverified` es falso.
6. **Regresión de baseline:** `v3.build` sin cambios; `v4.build` con una grabación sin cancelaciones da producción idéntica a v3 salvo `algorithm.version` y `rules["cancel_slots"]`.
7. **Edificio eliminado, orden rechazada y tecnología duplicada** siguen igual (pruebas existentes).
8. API: la identidad nueva, `reupload_required` para la anterior, el campo `multiple_unverified` en la respuesta y que con `RTSLAB_WEB_EXPERIMENTAL` desactivado la respuesta de `/production` siga `gated` sin datos.
9. Suite completa de `unittest` del núcleo en el worktree (`PYTHONPATH=src`) y de la API, y Pyright sin errores nuevos en los archivos tocados.

Archivos que puedes modificar: `src/rtslab/analysis/game_state_v2.py`, `game_state_v4.py` (nuevo), `production_summary.py`, `src/rtslab/ingest/queue_commands.py`, `scripts/p1_diagnose.py`, `scripts/game_state_report.py`, `api/engine_child.py`, `api/engine_schemas.py`, `api/engine_views.py`, `api/version.py`, `web/lib/*` (solo tipos), y las pruebas correspondientes.

Pruebas: con `PYTHONPATH=src`, `<repo principal>\.venv\Scripts\python.exe -X utf8 -m unittest <módulo>`; API en `.venv-web`. Tipos: `pyright --pythonpath <repo principal>\.venv\Scripts\python.exe`.
Prohibido: commits, instalar dependencias, subagentes, leer datos privados.
Informa: cambios por archivo, pruebas ejecutadas con resultados, lo no verificado y desviaciones.
