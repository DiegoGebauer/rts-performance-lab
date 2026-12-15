# PI-2a: contrato táctico ampliado (API), experimental

Delegado por Claude. Plan aprobado por el usuario el 2026-12-15: este encargo es el plan, implementa directamente.
Nivel: Feature (proyección y contrato; no cambia el algoritmo táctico). Modelo y esfuerzo: `gpt-6.2-sol` `medium`.
Skills: `aoe2-replay-analytics`.
Autorizaciones concedidas: escritura solo en el worktree y las carpetas temporales; implementación, pruebas y regeneración de `api/openapi.json` y `web/lib/api-types.ts` dentro del alcance. Sin commits, sin red, sin lectura de datos privados.

## Contexto
`GET /api/matches/{id}/tactical` ya devuelve `destinations`, `contact`, `review_suggestions` y `groups` ([api/engine_child.py](../../api/engine_child.py) `tactical_projection`, esquema en [api/engine_schemas.py](../../api/engine_schemas.py)). La web solo dibuja los destinos. PI-2 lleva a la interfaz los episodios de contacto, los 5 puntos de revisión y las ventanas candidatas, y permite relacionar órdenes hostiles con un edificio. Para eso la proyección debe exponer datos que `tactical.build` **ya calcula** (`report["orders"]`, `report["events"]`, `report["variants"]`); **no se modifica `tactical.py` ni ningún algoritmo**.

Reglas del proyecto que no se relajan: una orden no es un combate, daño, baja ni posición real; cada elemento lleva `evidence`; un dato ausente no es 0 ni «ninguno»; los eventos de hipótesis nunca se presentan como hechos (`claim` y `validation` viajan siempre).

## Requisitos

### 1. Destinos (`TacticalDestination`), campos nuevos
- `target_id: int | None` (el `target_id` de la orden, ya validado como entero positivo).
- `target_class: Literal["enemy_building","enemy_villager","enemy_military","enemy_unknown","own","gaia","unknown"] | None`.
- `signals: list[Literal["hostile_target","near_enemy_building","near_enemy_economy","in_enemy_zone"]]` (las del motor, en el orden del motor).
- `near_building: TacticalNearBuilding | None`, con `seq: int | None` (la orden de construcción del edificio rival; `None` si es un TC inicial), `initial_town_center: bool`, `building_id: int | None`, `distance_tiles: float` y `evidence: "estimated"`. Solo se rellena si `nearest_enemy_building` existe **y** su distancia es ≤ 10 casillas (el radio del motor); en otro caso `None`.
- `targets_initial_town_center: bool | None`: verdadero si `target_id` es un TC inicial del rival. El motor guarda el tipo inicial en `report["entities"][target_id]["initial_type"]`; el tipo es `spatial.TC_IDS`. `None` cuando no se puede decidir (sin entidad).
- `near_building` y `targets_initial_town_center` son datos de la capacidad nueva `tactical.building_links` (sección 5): con ella cerrada valen `None`.

### 2. Contacto (`TacticalContact`), campos nuevos
- `targets: list[{id: int, target_class: <mismos literales>}]` (de `target`/`targets` del episodio; el motor los llama `classification`).
- `contradicting: list[Literal["ordered_destinations_back_home","all_selected_classes_unknown","no_identified_hostile_target"]]`.
- `supporting: list[Literal["hostile_target","near_enemy_building","near_enemy_economy","in_enemy_zone"]]`.
- `zone: Literal["home","neutral","forward"] | None` (el motor usa esos nombres; comprueba el conjunto real en `spatial._geometry` y ajusta el literal a lo que emite).

### 3. Ventanas candidatas (`TacticalWindow`), nuevo bloque `windows`
`TacticalData.windows: list[TacticalWindow] | None`. Origen: los eventos de `report["events"]` con `claim == "hypothesis"`. Campos: `id`, `type` (`early_aggression`, `defensive_response`, `counter_activity`, `reinforcement`, `target_shift`, `withdrawal`, `multi_front`), `claim: Literal["hypothesis"]`, `validation: Literal["not_validated"]`, `player`, `start_ms`, `end_ms`, `t_ms` (= `start_ms`), `seq` (= primer `order_seq`), `point`, `zone`, `order_seqs` (del evento), `related_seqs` (lista vacía si no hay), `related_player: int | None`, `supporting` y `contradicting` (listas de identificadores del motor: usa `str` y no un literal cerrado), `evidence`. Ordenadas por `start_ms`, `end_ms`, `player`, `type`. Cada ventana nace de un episodio de proximidad y objetivo (la base de `review/1`), **no** de los episodios de `hostile_target/1`: dilo en el docstring del esquema.
- Con la capacidad `tactical.windows` cerrada, `windows` es `None`.
- Si hay ventanas, añade la limitación `windows_are_hypotheses` al conjunto `Limitation` y a la lista de limitaciones del resultado.

### 4. Puntos de revisión
Sin cambios de contrato salvo añadir `contradicting`: no, no hace falta. Comprueba y fija con una prueba que `review_suggestions` sigue teniendo como máximo 5 elementos y `rank` 1 a 5.

### 5. Capacidades y puertas
- `CapabilityId` y `api/capabilities.ORIGIN`: `"tactical.windows": ("experimental", ("E2",))` y `"tactical.building_links": ("experimental", ("E2",))`. Con origen `experimental` nunca quedan `enabled`: solo `experimental` con `RTSLAB_WEB_EXPERIMENTAL=1` y `gated` sin él. **No se toca `CHECKS`.**
- `engine_views` filtra al leer: `windows` solo con `tactical.windows` visible; los campos de enlace solo con `tactical.building_links` visible. Los campos nuevos de destinos y contacto que no son de esas dos capacidades (`target_id`, `target_class`, `signals`, `targets`, `contradicting`, `supporting`, `zone`) siguen la puerta de su capacidad existente (`tactical.destinations`, `tactical.contact`).
- Identidad: `api/version.py`, `tactical` pasa a `hostile_target/1+review/1+pi2/1` y `payload_version` 2. Una fila guardada con la identidad anterior queda `reupload_required` (extiende la prueba de `api/tests/test_pi0.py` que fabrica una antigua).

### 6. Documentación y contratos generados
Regenera `api/openapi.json` (`PYTHONPATH=src <repo principal>\.venv-web\Scripts\python.exe -X utf8 -m api.export_openapi`, ejecutado en el worktree) y `web/lib/api-types.ts` (`npm run gen:api` en `web/`). No edites la documentación de `docs/` (la actualiza Claude).

## Fuera de alcance
`src/rtslab/analysis/tactical.py`, `tactical_review.py`, `military.py`, `spatial.py` y cualquier algoritmo; `api/capabilities.CHECKS`; la interfaz web (la hace la tarea siguiente); el Coach; dependencias.

## Criterios de aceptación y pruebas (fixtures sintéticos; no uses `data/`)
1. Destinos: una orden con `target_id` de un TC inicial rival marca `targets_initial_town_center=True`; una orden a ≤ 10 casillas de una construcción rival rellena `near_building` con su `seq` y distancia; una a más de 10 casillas, `None`; con `tactical.building_links` cerrada ambos valen `None` aunque el motor los tenga.
2. Contacto: `targets`, `contradicting`, `supporting` y `zone` coinciden con el evento del motor; un episodio sin objetivo identificado lleva `no_identified_hostile_target`.
3. Ventanas: aparecen solo con la capacidad visible; cada una tiene `claim="hypothesis"` y `validation="not_validated"`; sus `order_seqs` existen en `destinations`; con la capacidad cerrada son `None`, no una lista vacía; `windows_are_hypotheses` se emite solo si hay ventanas.
4. `review_suggestions`: máximo 5, `rank` 1–5.
5. Identidad nueva y `reupload_required` para la anterior; `/tactical` sin modo experimental sigue `gated` con datos nulos.
6. `api/tests` completa en `.venv-web`, suite del núcleo en el worktree, Pyright sin errores nuevos en los archivos tocados, `npm run typecheck` y `npm run lint` en `web/`. `openapi.json` y `api-types.ts` coherentes con el esquema.

Archivos que puedes modificar: `api/engine_child.py`, `api/engine_schemas.py`, `api/engine_views.py`, `api/capabilities.py`, `api/version.py`, `api/openapi.json`, `web/lib/api-types.ts`, y las pruebas de `api/tests/` y los fixtures sintéticos que necesiten (por ejemplo `api/tests/coach_fixtures.py` o los de `web/e2e` solo si un tipo generado obliga a completar un campo; sin cambios visuales).

Pruebas: con `PYTHONPATH=src`, `.venv-web` del repositorio principal para la API y `.venv` para el núcleo.
Tipos: `pyright --pythonpath <repo principal>\.venv\Scripts\python.exe`.
Prohibido: commits, instalar dependencias, subagentes, leer datos privados.
Informa: cambios por archivo, pruebas ejecutadas con resultados, lo no verificado y desviaciones.
