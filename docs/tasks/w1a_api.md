Delegado por Claude. **Plan aprobado por el usuario el 2026-12-09** (W1 completo, dividido en W1-API y W1-Web; este es el primero). Contexto: `docs/tasks/w1_subir_y_ver.md` (visión del producto), `docs/web_architecture.md` §4–§5, `docs/web_w0.md`. Lee también `AGENTS.md`.

Modelo: `gpt-6.2-sol`, esfuerzo `medium`. Rama `codex/w1-api` (ya creada, desde `feature/alpha-03-p0`). El lanzador es `scripts/codex_preflight.py`.

## Objetivo
Una API local (FastAPI) que recibe un `.aoe2record` **no confiable**, lo valida, lo analiza con el motor existente **en un subproceso con límites** y sirve un análisis con el contrato de evidencia. Sin cuentas, sin Redis, sin nube.

## Entorno ya preparado (no instales nada, no hay red)
- Python de la API: `D:\Python\rts-performance-lab\.venv-web\Scripts\python.exe` (solo lectura para ti; fastapi 0.166.0, uvicorn 0.56.0, python-multipart 0.0.34, httpx 0.29.0 y el núcleo `mgz`, `aocref`, `construct`, `tabulate`). Pines en `requirements-web.lock` (**no lo edites**).
- No hay `pyproject.toml` ni instalación editable: el código se importa con `PYTHONPATH=<worktree>\src;<worktree>` (el paquete del núcleo es `rtslab`; el de la API, `api`). Decisión: el `pyproject.toml` previsto se aplaza; no lo crees.
- Pruebas de la API: `PYTHONPATH=src;. <venv-web python> -X utf8 -m unittest discover -s api/tests -t .`
- Pruebas del núcleo (no deben cambiar): `PYTHONPATH=src <repo principal>\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests`
- Tipos: `pyright --pythonpath <venv-web python> api` (sin diagnósticos nuevos en `api/`).
- No tienes grabaciones reales ni acceso a `data/`. Las pruebas son **sintéticas**.

## Archivos que puedes crear o modificar
Solo `api/**` (nuevo). Sugerencia de estructura (puedes ajustar nombres si lo justificas):
`api/main.py` (fábrica `create_app(settings)`), `settings.py`, `schemas.py` (contrato), `validation.py`, `repo.py`, `worker.py`, `sandbox.py` (límites del subproceso), `analysis_child.py`, `adapter.py`, `export_openapi.py`, `openapi.json` (generado), `README.md` (cómo ejecutar, 15 líneas), `tests/`.
**Fuera de alcance (no tocar):** `src/rtslab/**`, `tests/`, `scripts/`, `web/`, `requirements*.lock`, `.gitignore`, `docs/`. El núcleo **no importa** `api/`. No importes `rtslab.ui.*`, `rtslab.service` ni `rtslab.storage` (el análisis web no guarda en `data/app`, no copia a `data/raw` ni conserva nombres).

## Seguridad (lo más importante de este encargo)
Un `.aoe2record` es un archivo hostil hasta demostrar lo contrario.
1. **Tamaño:** límite por defecto 25 MiB (`RTSLAB_WEB_MAX_UPLOAD_BYTES`). Se aplica **leyendo por bloques** y abortando al superarlo (→ `413`, archivo parcial borrado); `Content-Length` solo sirve de rechazo anticipado, nunca como garantía. Nunca cargar el archivo entero en memoria en la API.
2. **Descompresión (hallazgo de la auditoría):** `rtslab.ingest.header.read_header` usa `zlib.decompress` **sin tope de salida**, así que una cabecera deflate pequeña puede expandirse a gigabytes. No modifiques `ingest/`. **Antes de lanzar el motor**, `api/validation.py` valida la cabecera por tu cuenta con `zlib.decompressobj(-15)` y `decompress(datos, MAX)` acotado (por defecto 16 MiB inflados, `RTSLAB_WEB_MAX_HEADER_INFLATED_BYTES`; las cabeceras reales miden 4–5 MiB): `header_len` (`struct.unpack("<II", primeros 8 bytes)[0]`, con `8 < hl <= tamaño`, igual que `ingest/header.py`), flujo deflate completo dentro del tope y marca `VER ` al inicio de lo descomprimido (≥ 64 bytes). Si no cumple → `422` con código estable. El motor solo corre sobre archivos que pasaron este filtro.
3. **Aislamiento del parser:** el análisis corre en un **subproceso** (`python -X utf8 -P -E <analysis_child.py> <entrada> <salida>`, entorno mínimo sin variables heredadas, directorio de trabajo temporal propio) con **tiempo máximo** (60 s por defecto, `RTSLAB_WEB_ANALYSIS_TIMEOUT_S`) y **memoria máxima** (1024 MiB, `RTSLAB_WEB_ANALYSIS_MEMORY_MB`). En Windows, impón la memoria con un **Job Object** vía `ctypes` (`JOB_OBJECT_LIMIT_PROCESS_MEMORY` + `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`); en otros sistemas, `resource.setrlimit`. Al expirar o exceder la memoria se mata el proceso (y sus hijos) y el trabajo queda `failed` con código `analysis_timeout` / `analysis_memory`. La API sigue respondiendo.
4. **Salida del subproceso:** un JSON (nunca pickle) con tope de tamaño (5 MiB); la API lo valida con los esquemas antes de usarlo. El subproceso **ya elimina nombres e IDs** (ver Privacidad) antes de escribirlo.
5. **Entradas:** el nombre de archivo y el tipo MIME se **ignoran** (el archivo se guarda con un identificador propio); exige extensión `.aoe2record` solo como filtro de usabilidad (→ `415`). Un solo archivo por petición. Identificadores de ruta (`job_id`, `match_id`) validados por patrón antes de consultar.
6. **Separación entre usuarios:** W1 no tiene cuentas. **No expongas un listado global** (`GET /api/matches` queda para W3): el acceso a una partida es por identificador (`match_id` = primeros 32 hex del SHA-256, no enumerable). Deja el repositorio preparado para un futuro `owner_id` (columna `owner_id TEXT NULL` en `jobs` y `matches`, sin usarla aún).
7. **Sin retención del original:** el archivo subido se borra al terminar el trabajo (éxito, fallo, tiempo, memoria o error inesperado: usa `finally`). Al arrancar, un barrido borra huérfanos de `tmp/` y `uploads/`. No se guarda el chat.
8. **Sin red saliente, sin telemetría.** CORS solo a `http://localhost:3000` (configurable por variable). Servidor enlazado a `127.0.0.1`.

## Privacidad por diseño
- La respuesta y la base de datos **no contienen nombres ni IDs de perfil** de ningún jugador. En `analysis_child.py`, descarta `name`, `profile_id` y cualquier campo no listado explícitamente (**lista blanca**, no lista negra). Los jugadores salen como `Jugador N` (`alias`) según el número de jugador del motor.
- No se guardan nombres de archivo, rutas ni fechas del equipo del usuario. `meta.me`, `my_result` y similares **no** se propagan.
- Prueba obligatoria (criterio 6) con cadenas "sembradas" en el subproceso simulado.

## Contrato de la API (v1)
Rutas: `POST /api/uploads` · `GET /api/jobs/{job_id}` · `GET /api/matches/{match_id}` · `GET /api/health` · `GET /api/version`. Respuestas JSON. Errores: `{"error": {"code": "...", "message": "<español legible>"}}` con códigos estables:
`empty_file`, `bad_extension`, `too_large`, `invalid_header`, `header_too_large`, `unreadable_recording`, `analysis_timeout`, `analysis_memory`, `analysis_failed`, `not_found`, `bad_request`.

**Evidencia (invariante):** todo valor numérico o de texto derivado de la partida viaja como
`Metric = {value: number|string|null, evidence: "observed"|"reconstructed"|"estimated"|"unknown", note: string|null, unit: string|null}`. **Un dato ausente es `value: null` con `evidence: "unknown"`, nunca `0`.** Normaliza la evidencia del motor tomando el texto antes del primer ` (` o `:` y comparándolo con las cuatro clases; cualquier otra cosa → `unknown` con el texto original en `note`.

`POST /api/uploads` → `202 {"job_id", "status": "queued", "match_id": null, "duplicate": false}`. Si ya existe una partida para ese SHA-256 **y esas versiones** (firma = `RESULT_SCHEMA` del motor + versión del parser mgz + versión del contrato), → `200 {"job_id": null, "status": "done", "match_id": "<id>", "duplicate": true}` sin recalcular.
`GET /api/jobs/{id}` → `{"job_id","status": "queued|running|done|failed","match_id","error": {code,message}|null,"created_at","finished_at"}`.
`GET /api/version` → `{"api","contract","engine": APP_VERSION,"result_schema","parser"}` (constantes del núcleo, importando solo lo mínimo necesario).

`GET /api/matches/{id}` (`MatchAnalysis`, `contract_version: "1"`):
- `completeness`: `{state: "complete"|"awaiting_end"|"end_unverified", label, reasons[]}` (la etiqueta en español distingue grabación incompleta / final no verificable). Una grabación **ilegible** no genera partida: el trabajo termina `failed` con `unreadable_recording` y los motivos del motor.
- `header`: `mode` (Metric texto), `map` (Metric texto; `unknown` si `map_status` no es validado), `duration_s` (Metric, unit `s`; `observed` si completa, `reconstructed` si no), `game_build` (Metric entero; `unknown` si `header_validated` es falso), `save_version`, `game_version`, `header_validated`.
- `compatibility`: `{catalog: "validated"|"unvalidated", notes[], suppressed[]}`. Si la versión de guardado no está validada (`header_validated` falso): `unvalidated`, y **se suprimen** (lista `suppressed` con nombre y motivo) civilización, mapa, build y todo lo que exija catálogo, mostrando solo lo observado. Aviso en `notes`.
- `players[]`: `{number, alias: "Jugador N", civ: Metric texto, rating: Metric}` (rating postgame del motor; `unknown` si falta).
- `age_ups[]`: `{player, age, order_s, arrival_s, effective_start_s}` con `order_s` y `arrival_s` **observed**, `effective_start_s` **reconstructed** (lo declara el motor en `metrics.py:76`). Solo filas que existan; la **ausencia de filas no se interpreta como "no avanzó"**: añade `age_ups_status: "available"|"none_detected"` y, si es `none_detected`, una nota "no se detectó la llegada a cada edad; puede ser incompatibilidad del formato, no ausencia real".
- `production[]` por jugador: `{player, villager_orders: Metric, house_orders: Metric, by_age: [{age, villager_orders, house_orders}]|null}`. `villager_orders` = suma de `amount` de `tables.production_orders` con `category == "villager"`; casas = filas de `build_order` con `kind == "build"` y `what == "House"` (misma lógica que `ui/data.py::production`, `houses`, `age_at`; **réplica la lógica sin importarla**). `by_age` solo si hay `age_ups` del jugador; si no, `null`. Evidencia **observed** y nota fija: "órdenes emitidas, no unidades producidas".
- `idle_tc[]`: `{player, age, idle_s: Metric (estimated, unit "TC-s"), n_tcs, comparable: bool, issues[]}` por la lógica de `ui/data.py::idle_by_age` e `idle_comparison_issues` (réplica sin importar). Edades no alcanzadas → `idle_s` con `null`/`unknown`, nunca 0. Usa `batch_exponent == 1.0`.
- `build_order[]`: primeros 80 eventos por jugador `{player, t_s, kind, what, evidence}` (kinds del motor) y `build_order_truncated: bool`.
- `warnings[]`: textos en español (final no confirmado, versión sin validar, etc.).

Persistencia: `sqlite3` de la biblioteca estándar detrás de un `Protocol` `Repository` (`create_job`, `get_job`, `claim_next`, `finish_job`, `save_match`, `get_match`, `find_match(sha, signature)`), esquema compatible con PostgreSQL (sin funciones propias de SQLite, claves de texto, JSON como texto). Archivo en `<data_dir>/web.sqlite3`, `data_dir` por defecto `<repo>/data/web` (**nunca `data/app`**). Cola: hilo trabajador único arrancado en el *lifespan* de la app (configurable para pruebas), estados `queued/running/done/failed`, hasta 2 intentos solo ante fallo inesperado (no ante timeout/memoria); al arrancar, los `running` huérfanos vuelven a `queued` si el archivo sigue ahí, o pasan a `failed` (`analysis_failed`, "interrumpido").

## Criterios de aceptación y pruebas (sintéticas, sin grabaciones, sin red)
1. Subida válida (cabecera sintética mínima + subproceso simulado) → `202`; el trabajo termina `done`; `GET /api/matches/{id}` devuelve el contrato con `evidence` en cada `Metric`.
2. 0 bytes, extensión distinta, cabecera truncada, deflate inválido, cabecera que se infla por encima del tope (**bomba de descompresión sintética de pocos KB**), archivo mayor al límite (incluyendo uno sin `Content-Length`) → `4xx` con código estable; sin trabajo colgado ni archivo temporal.
3. El mismo archivo dos veces → un solo análisis y el mismo `match_id` (`duplicate: true` la segunda vez).
4. `awaiting_end` / `end_unverified` → trabajo `done`, `completeness.state` correspondiente, sin tablas de métricas presentadas como completas; `unreadable` → `failed`/`unreadable_recording`.
5. Subproceso que supera el tiempo o la memoria (stubs reales que duermen / reservan memoria, con límites pequeños en la prueba) → `failed` con `analysis_timeout` / `analysis_memory`; el proceso hijo ya no existe; la API sigue respondiendo a `/api/health`.
6. Contrato: ningún `Metric` sin `evidence`; ningún dato ausente como `0`; **no aparecen cadenas sembradas** (nombres, `profile_id`, nombre de archivo, ruta) en la respuesta ni en los bytes de `web.sqlite3`.
7. Versión de guardado no validada → civilización, mapa y build `unknown`, `compatibility.catalog == "unvalidated"` con `suppressed` no vacío y aviso.
8. Al terminar cualquier trabajo no queda ningún archivo en `uploads/` ni `tmp/`; el barrido de arranque elimina huérfanos.
9. `api/openapi.json` coincide con el generado por `export_openapi.py` (prueba que lo regenera y compara) y es determinista.
10. Pruebas del núcleo (`tests/`) y Pyright: sin cambios respecto a la base. Una prueba comprueba que `rtslab` no importa `api`.

## Prohibido
Commits, instalar o actualizar dependencias, subagentes, leer `data/`, `config.local.toml`, `research/_local/`, `.env`, usar grabaciones reales, llamadas a servicios externos, modificar `src/rtslab/**` o `tests/`, copiar assets del juego.

## Informa
Cambios por archivo según los criterios, pruebas ejecutadas con sus resultados, lo no verificado, desviaciones (por ejemplo, de la estructura sugerida) y cualquier ambigüedad que hayas resuelto por tu cuenta. Si algo exige tocar un archivo fuera de alcance, detente e infórmalo.

## Auditoría de Claude (después)
Diff contra esta especificación; suites; inspección de privacidad de respuesta y base de datos con replays **públicos de SAGE** pasados por el motor real; pruebas de límites con archivos hostiles sintéticos; comprobación del proceso hijo y de los temporales. Si no cumple los criterios, no se avanza a W1-Web.

## Reversión
Todo vive en `api/` (nuevo). Borrar la carpeta o revertir el commit devuelve el estado anterior; el núcleo no cambia.

---

## Resultado y auditoría de Claude (2026-12-09)
**Ejecución:** Codex `gpt-6.2-sol` medium, una entrega y **una ronda de correcciones** (`docs/tasks/w1a_correccion.md`, mismo modelo y esfuerzo). Cambios solo en `api/**` (23 archivos nuevos); el índice de Git contiene además lo que preparó Claude (`.gitignore`, `requirements-web.lock`, `web/package*.json`). Veredicto: **supera los criterios de aceptación; se puede pasar a W1-Web.**

**Verificado por Claude (no solo informado por Codex):**
| Comprobación | Resultado |
|---|---|
| Pruebas de la API | **18/18**, 3 ejecuciones seguidas sin intermitencias tras la corrección (antes fallaba 1 de 3) |
| Pruebas del núcleo | 133 OK (5 omitidas por requerir grabaciones) |
| Pyright sobre `api/` | 0 errores, 0 avisos |
| Servidor real (`uvicorn`, 127.0.0.1) con `curl` | subida → `202`; el mismo archivo con otro nombre → `200 duplicate`; **origen ajeno rechazado**; CORS solo a `http://localhost:3000`; `/docs` y `/openapi.json` desactivados; id con formato inválido → `422` |
| 10 grabaciones públicas de SAGE por el motor real | 10/10 procesadas: 9 `complete` + 1 `awaiting_end` (la sin postgame); `compatibility: unvalidated` (guardado 67.2), civilización/mapa/build `unknown`, `age_ups_status: none_detected` con la nota de incompatibilidad; ~0,6–0,9 s cada una |
| Privacidad | Ninguna de las 36 cadenas sembradas (nombres de jugador, nombre y ruta del archivo) aparece en la respuesta ni en los **bytes** de `web.sqlite3`; sin rutas personales; solo quedan `web.sqlite3` y `worker.lock` en el directorio de datos |
| Archivos hostiles | bomba deflate de 1 GiB (1 MB comprimida) → `422 header_too_large` en < 0,1 s; vacío → `empty_file`; 3 bytes → `invalid_header`; `.txt` → `415`; 26 MB → `413`; cabecera válida + cuerpo aleatorio → `analysis_memory` (el límite mata el proceso); 24 MB de ceros y truncado → `unreadable_recording`; timeout de 0,05 s → `analysis_timeout`; **ningún archivo temporal sobrante y ningún proceso Python huérfano** |

**Defectos encontrados por la auditoría y corregidos:** (1) un timeout se informaba como `analysis_failed` y se reintentaba (la limpieza del directorio temporal fallaba en Windows y sustituía al `ApiError`) y una prueba era intermitente; (2) el límite de cabecera descomprimida de 16 MiB era demasiado ajustado frente a cabeceras reales de hasta 14,9 MiB (medido en S2b): ahora **64 MiB**.

**No verificado / límites conocidos:**
- La rama con cabecera **validada** (guardado 68.9: producción, Idle TC, build order, edades con orden y arranque efectivo) solo se probó con el fixture sintético de Codex, **no con una grabación real de build 188329** (requiere tu permiso para que Claude ejecute una de tus grabaciones por la API local).
- El aislamiento POSIX (`setrlimit`) no se ejecutó (solo Windows).
- `api/version.py` lee `APP_VERSION` y `RESULT_SCHEMA` **leyendo el código de `service.py`** (sin importarlo, porque arrastraría el almacenamiento del laboratorio). Funciona, pero acopla la API al aspecto de ese archivo; mover esas constantes a un módulo propio del núcleo (cambio mínimo en `src/`) lo evitaría.
- Una subida es una petición larga a la API: no hay límite de peticiones por cliente ni cuotas (W3).
- `rating` de cada jugador se devuelve como `Metric` (no es un identificador, pero junto con civilización y duración podría ayudar a reidentificar una partida; decisión de producto pendiente).
- Un archivo cortado exactamente en un límite de operación puede salir como `complete` solo si el postgame lo confirma (E1): se mantiene.
