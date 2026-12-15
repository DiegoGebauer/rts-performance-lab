Delegado por Claude. Plan aprobado por el usuario el 2026-12-14 (bloque R2a con el mínimo de E2): este encargo es el plan, implementa directamente.
Nivel: Research & Critical. Modelo y esfuerzo: gpt-6.2-sol medium.

# R2a (datos y API): identidad de partida e historial local versionado

## Objetivo
Extraer de la cabecera el identificador de partida, guardar un historial local que separe **partida**, **perspectiva**, **archivo** y **versión del análisis**, y exponerlo por la API. Sin red. La interfaz web va en otro encargo.

## Archivos que puedes modificar
`src/rtslab/ingest/header.py`, `api/*.py`, `api/openapi.json`, `api/README.md`, `api/tests/**`, `tests/test_header_identifier.py` (nuevo).

## Fuera de alcance
`src/rtslab/metrics/`, `events/`, `storage/`, `service.py`, `web/`, dependencias, proveedores online o código de red, retención de la grabación original, cambios en `signature()` o en `CONTRACT_VERSION` del análisis.

## Requisitos

### 1. Identificador (`header.py`)
- `VALIDATED_IDENTIFIER_SAVE = {68.9}`. `parse_game_identifier(raw, save) -> str | None` (32 hex). Para cualquier otra versión, `None`.
- Disposición (orden de bytes): `u32 0` · `u64 0` · 8 bytes cualesquiera · **16 bytes del identificador** · `de_string` · 8 bytes · `de_string`.
- Busca después del último bloque de jugador y dentro de los primeros 40 000 bytes. Exige **exactamente una** coincidencia con ambas cadenas completas dentro de la cabecera. Cero o varias: `None`. 16 bytes iguales entre sí (incluye todo ceros, como en muestras anonimizadas): `None`.
- Nunca lanza excepciones ni devuelve las cadenas. Deja la localización estructural en una función aparte que devuelva el desplazamiento o `None` sin mirar la versión, para auditarla con otras versiones.

### 2. Transporte
- El subproceso (`analysis_child.py`) calcula el identificador; no cambies `events/`. Viaja en `ChildAnalysis` con `repr=False`. No se guarda en `result_json`.
- La base guarda solo su HMAC con la sal local existente. Ni el identificador ni el HMAC salen por la API ni por los logs.

### 3. Modelo de datos (`repo.py`), solo aditivo
- Migraciones ordenadas con `PRAGMA user_version`, transaccionales e idempotentes. Antes de migrar una base con datos, copia de seguridad con la API `backup` de SQLite (no sobrescribir una copia existente). No se borra ni reescribe ninguna fila existente de `matches`, `participants`, `identity_overrides`, `build_order`, `investment_orders` ni `engine_results`.
- `games`: identidad de partida (id interno aleatorio, HMAC del identificador, build, huella del conjunto de participantes).
- `recordings`: identidad de archivo (`sha` clave; `match_id` actual, que sigue siendo el id público del archivo), partida a la que pertenece, perspectiva (jugador propietario solo si está validado), fecha jugada y su origen, fecha de importación, resumen del último análisis con su versión, y versión de extracción de identidad (0 = nunca evaluada).
- `external_refs(game_id, provider, external_id)`: preparada para proveedores futuros; nadie escribe en ella todavía.
- Agrupar dos archivos en una partida **solo** si coinciden HMAC del identificador, build y conjunto completo de participantes (todos con HMAC). Ante cualquier ausencia o discrepancia, partidas separadas.
- Versionado: las filas de `matches` de firmas anteriores se conservan. `engine_results` sigue guardando el último resultado; antes de sobrescribirlo con otra versión, configuración, catálogo o estado, la fila anterior se archiva en `engine_results_history`. El disparador de borrado de partida limpia también lo nuevo.
- Relleno de bases existentes: una `recording` por `sha` de `matches`, con el resumen del análisis más reciente legible y partida propia sin identificador.

### 4. Archivos ya analizados sin identidad
Si se vuelve a subir un archivo cuyo `recording` tiene la versión de identidad antigua, el trabajo se encola, el worker ejecuta el subproceso y guarda **solo** la identidad, el resumen que falte y la agrupación. No toca `matches`. Si falla, el trabajo termina bien con el análisis existente. Comprueba que la subida posterior vuelve a responder `duplicate` sin trabajo nuevo.

### 5. API
- `GET /api/history?offset&limit` (limit ≤ 100): total, totales de victorias, derrotas y desconocidos, y partidas ordenadas por fecha jugada descendente (sin fecha al final). Cada partida: fecha y origen, mapa, modo, duración, build, mi jugador (o nulo), mi civilización, civilizaciones rivales, rating, resultado (`win`/`loss`/`unknown`) y la lista de archivos (`match_id`, jugador de esa perspectiva o nulo, análisis `current`/`outdated`, fecha de importación).
- Los datos usan `Metric` con la evidencia que ya tienen en el análisis; un dato ausente nunca es 0. La identidad («yo») se resuelve con la lógica actual de `_identity`. El archivo representativo es el de mi perspectiva; si no, el más reciente.
- Sin nombres de jugadores, identificadores, hashes ni rutas en la respuesta.
- Fecha jugada: solo del patrón `@AAAA.MM.DD HHMMSS` del nombre subido, validado (origen `file_name`); si no, desconocida. El nombre del archivo no se guarda.
- Un análisis de una firma anterior sigue apareciendo en el historial, marcado `outdated`.

## Criterios de aceptación (pruebas sintéticas)
1. Extractor: caso positivo 68.9; otra versión, ceros, dos candidatos, ninguno y cabecera truncada dan `None`.
2. Dos archivos distintos de la misma partida forman una partida con dos perspectivas; participantes o build distintos, o sin identificador, forman dos.
3. El mismo archivo dos veces no crea filas.
4. Cambio de firma y nueva subida conserva la fila anterior; sin resubir, aparece como `outdated`.
5. Cambio de identidad de un motor archiva el resultado anterior.
6. Una base creada con el esquema actual y con datos migra sin perder ni alterar filas, deja copia de seguridad y abrirla dos veces no cambia nada.
7. El relleno de identidad no modifica `matches`.
8. La respuesta del historial no contiene nombres, identificadores ni hashes.

Skills: aoe2-replay-analytics, aoe2-data-validation.
Pruebas: suite completa. Desde el worktree, con `PYTHONPATH=src;.`: `<repo principal>\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests` y `<repo principal>\.venv-web\Scripts\python.exe -X utf8 -m unittest discover -s api/tests -t .`. Regenera `api/openapi.json` con `-m api.export_openapi`.
Tipos: `pyright --pythonpath <repo principal>\.venv-web\Scripts\python.exe` y compara con la base.
Prohibido: commits, instalar dependencias, subagentes, leer datos privados.
Informa: cambios por archivo, pruebas ejecutadas, lo no verificado y desviaciones.
