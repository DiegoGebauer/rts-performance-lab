# PI-0: motores en la API (persistencia, aislamiento y gates, sin interfaz)

Delegado por Claude. Plan aprobado por el usuario el 2026-12-14: este encargo es el plan, implementa directamente.
Nivel: Research & Critical. Modelo y esfuerzo: gpt-6.2-sol high.
Diseño de partida: `docs/product_integration.md`. Donde este encargo difiera, manda el encargo.

## Objetivo
Ejecutar Spatial, Tactical y Game State durante el análisis de una subida, guardar una proyección de cada uno y servirla en tres endpoints nuevos, con capacidades deshabilitadas por defecto. El contrato 5 no cambia.

## Archivos que puedes modificar
`api/` (incluidos `api/tests/`, `api/openapi.json` y `api/README.md`); nuevo `src/rtslab/analysis/spatial_compose.py`; `scripts/spatial_report.py` solo para importar lo que se mueva allí.

## Fuera de alcance
`web/`, algoritmos de `src/rtslab/` (salvo el traslado anterior), `metrics/`, `events/`, `ingest/`, Strategy, Investment, Idle TC, Progression, Coach, catálogos, `docs/`, dependencias nuevas, PI-1.

## Ejecución
1. **Orden en el worker:** análisis principal → `save_match` (confirmado) → cada motor → `finish_job` → borrar la grabación. Un motor nunca puede impedir guardar ni hacer reintentar el trabajo. Si guardar un resultado de motor falla, se registra sin datos de la partida y el trabajo termina bien. La grabación se borra en todos los caminos; no se copia ni se guarda en la base.
2. **Un subproceso por motor**, con el mismo aislamiento que el análisis: Job Object / rlimit, sin red, memoria `analysis_memory_mb`, timeout propio `engine_timeout_s` (30 s por defecto), salida acotada como el transporte actual y el mismo protocolo de arranque. Reutiliza `api/sandbox.py` y `api/analysis_child.py`; no dupliques la lógica. El padre no importa el parser ni los motores (las versiones se leen como en `api/version.py`).
3. Fallos: `failed` con `reason` `engine_timeout`, `engine_memory`, `engine_output` o `engine_error`. Sin trazas, rutas ni datos de la grabación en la base, la respuesta o el log.
4. Si el worker se está cerrando, no inicia el siguiente motor.
5. Partida no completa (`completeness.assess`): `unsupported`, `reason="incomplete_match"`, sin ejecutar el motor.
6. **Catálogo:** el que carga el producto (`rtslab.knowledge.catalog.load(build, catalog_dir)`), y solo si es de esquema 4 y del build de la partida; si no, sin catálogo y la limitación `catalog_unavailable`. No actives ni importes catálogos.
7. Ajustes nuevos: `engines` (`RTSLAB_WEB_ENGINES`, activo por defecto; `0` deja la API como hoy), `experimental` (`RTSLAB_WEB_EXPERIMENTAL=1`; desactivado) y `engine_timeout_s` (`RTSLAB_WEB_ENGINE_TIMEOUT_S`).

## Persistencia y caché
- Tabla `engine_results` en `SCHEMA` (`CREATE TABLE IF NOT EXISTS`): clave `(match_id, engine)`; `engine_version`, `configuration`, `payload_version`, `build`, `save_version`, `catalog_id`, `start`, `status`, `reason`, `payload` (JSON comprimido, `NULL` sin resultado), `payload_bytes` (sin comprimir), `created_at`. Migración compatible: ni borra ni reescribe filas existentes. El disparador de borrado elimina los resultados cuando no queda ninguna partida con ese `match_id`.
- Identidad de un motor = (`engine_version`, `configuration`, `payload_version`): spatial (`spatial.ALGORITHM_VERSION`, `spatial/2+view/3`), tactical (`tactical.ALGORITHM_VERSION`, `hostile_target/1+review/1`), production (`game_state_v3.VERSION`, `queues/2+bounds/3`).
- Si no hay fila o la identidad guardada no es la vigente: `not_computed`, `reason="reupload_required"` (con motores desactivados y sin fila, `engines_disabled`). No se sirve nada antiguo.
- **Recalcular al volver a subir:** si la partida existe y todos sus motores están vigentes y ninguno `failed`, la subida responde como hoy (200, `duplicate`). Si no, crea un trabajo que ejecuta **solo** los motores que faltan, sin repetir el análisis principal. Con motores desactivados, como hoy.
- El tamaño sin comprimir de una proyección tiene un tope (8 MiB) → `failed`, `engine_output`.

## Endpoints
`GET /api/matches/{match_id}/map`, `/tactical`, `/production` (motores `spatial`, `tactical`, `production`). Mismos errores que los endpoints de partida (`404`, `409 outdated_analysis`, `422`). Solo lectura. Modelos Pydantic estrictos y tipados por sección (sin `dict` libres), para generar tipos en PI-1.

Sobre común: `engine`, `engine_version`, `configuration`, `build`, `save_version`, `catalog_id`, `status` (`ok`, `unsupported`, `failed`, `not_computed`, `gated`), `reason`, `capabilities` (lista `{id, state}` con `state` `enabled`, `experimental` o `gated`), `limitations` (identificadores), `data` (un campo por capacidad; `null` si no es visible o no existe; **nunca** `[]` para decir «no disponible»). `status="gated"` cuando había resultado y ninguna capacidad es visible.

Cada elemento lleva `evidence`, y `seq`/`t_ms` de las órdenes que lo originan cuando exista. Identificadores, no texto visible. Sin nombres ni identificadores de cuenta: jugadores solo por número.

## Proyecciones (parte de la salida actual de cada motor; no recalcules)
Compón con las funciones ya validadas. Para el mapa, mueve a `spatial_compose.py`, sin cambiar su comportamiento, lo que necesites de `scripts/spatial_report.py` (`report_data`, lectura de órdenes).

| Endpoint | Capacidad | Contenido |
|---|---|---|
| map | `map.terrain` | dimensión, terreno y elevación |
| | `map.town_centers` | jugador y punto |
| | `map.constructions` | órdenes de construcción: `seq`, `t_ms`, jugador, edificio, punto |
| | `map.fortifications` | fortificaciones ordenadas y su alcance nominal (el efectivo es desconocido) |
| | `map.initial_resources` | tipo, punto y lado |
| tactical | `tactical.destinations` | órdenes militares: `seq`, `t_ms`, jugador, acción, punto, grupo. **Sin clase del objetivo** |
| | `tactical.contact` | eventos de `hostile_target/1` con sus `order_seqs` |
| | `tactical.review_suggestions` | las 5 primeras de `review/1` por `rank`, `claim="review_suggestion"` |
| | `tactical.groups` | grupos de selección y su composición conocida |
| production | `production.producers` | edificios productores y sus órdenes |
| | `production.ordered` | serie por jugador de ordenado y máximo ordenado |
| | `production.estimates` | serie de unidades estimadas con `reliability` |
| | `production.lower_bounds` | serie de cotas, siempre `guaranteed=false` |
| | `production.population_capacity` | serie de capacidad estimada |

Lo rechazado **no se guarda**: presión económica o sobre edificios, momentos amplios, lista completa de puntos, clase del objetivo, población viva, bajas, housed, órdenes rechazadas. No guardes `entities` completas ni estados internos. Reglas de entidad por defecto (1).

## Registro de capacidades (`api/capabilities.py`)
Código puro y revisable; ni la base ni la petición lo cambian.

| Capacidad | Evidencia en origen (175278 / 67.2) | Comprobaciones exigidas en el build del jugador |
|---|---|---|
| map.terrain, map.town_centers, map.constructions, map.fortifications | independent_sample | E1 |
| map.initial_resources | not_passed | E1 |
| tactical.destinations, tactical.contact | independent_sample | E1 |
| tactical.review_suggestions | independent_sample | E1, E2 |
| tactical.groups | development | E1 |
| production.producers, production.ordered | independent_sample | E1, P1-B |
| production.estimates | experimental | P1-B, P1-C |
| production.lower_bounds | regression | E1 |
| production.population_capacity | independent_sample | P1-D |

- `enabled` solo si la evidencia en origen es `independent_sample` **y** todas las comprobaciones exigidas constan para `(build, save_version)` de la partida. **Hoy no consta ninguna**: el registro de comprobaciones está vacío.
- En otro caso: `experimental` si `settings.experimental`, si no `gated`.
- Inicio Nomad (`start="nomad"`): la evidencia en origen del mapa y de lo táctico pasa a `regression`.
- `build` desconocido (67.2) nunca habilita.
- El filtrado se hace al leer, en el servidor: una sección `gated` no sale en la respuesta.

## Criterios de aceptación (fijados antes de medir)
| Id | Criterio | Prueba |
|---|---|---|
| F1 | `openapi.json`: rutas y componentes existentes idénticos, solo adiciones; `CONTRACT_VERSION` 5 y `signature()` sin cambios; las pruebas API existentes pasan sin debilitarse (puedes inyectar un ejecutor de motores falso) | API |
| F2 | Para cada motor, con excepción, cuelgue, exceso de memoria, salida inválida o excesiva y proceso muerto: partida guardada y `GET` 200, trabajo `done`, los otros motores `ok`, el fallido `failed` con su motivo, grabación borrada y `tmp` vacío | Con subprocesos reales al menos para cuelgue, excepción y salida inválida |
| F3 | Una base anterior a la tabla se abre sin perder filas; borrar la partida borra sus resultados; un error al guardar un resultado no tumba el trabajo | Bases temporales |
| F4 | Duplicado vigente: 200 sin ejecutar motores; identidad cambiada: `not_computed`; volver a subir ejecuta solo lo pendiente y no el análisis principal; `engines=0` se comporta como hoy | API |
| F5 | Por defecto ninguna sección sale; con `experimental`, salen marcadas; `enabled` solo con un registro de comprobaciones inyectado; Nomad degrada; `guaranteed` siempre falso; lo rechazado no está en la base | API y unidad |
| F6 | Ni nombres ni identificadores de cuenta (centinelas) en `engine_results` ni en las respuestas; la grabación no queda en `data_dir` | API |
| F7 | El hijo de un motor no puede abrir sockets; los endpoints nuevos son `GET` | Prueba real |

Claude medirá después sobre muestras públicas: cada motor ≤ 15 s en el peor caso, memoria por hijo ≤ 512 MiB, proyecciones comprimidas ≤ 1 MiB por partida, respuesta ≤ 5 MiB, 0 motores `failed` y valores iguales a los del motor directo. Diseña las proyecciones para cumplirlo. Cada función de motor acepta `reference_duel=False` (como `tactical.build`) para poder medir; el producto nunca lo activa.

## Pruebas y tipos
- Núcleo: con `PYTHONPATH=src`, `<repo principal>\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests`.
- API: con `PYTHONPATH="src;."`, `<repo principal>\.venv-web\Scripts\python.exe -X utf8 -m unittest discover -s api/tests -t .` (datos temporales y sintéticos). Si el sandbox impide un caso con Job Object, dilo.
- Tipos: `pyright --pythonpath <repo principal>\.venv\Scripts\python.exe src tests scripts` (109 en la base) y `pyright --pythonpath <repo principal>\.venv-web\Scripts\python.exe api` (sin diagnósticos nuevos frente a la base).

Skills: ninguna.
Prohibido: commits, instalar dependencias, subagentes, leer datos privados, tocar `data/`.
Informa: cambios por archivo, pruebas ejecutadas, lo no verificado y desviaciones.
