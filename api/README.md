# API local de RTS Performance Lab

Desde la raíz del worktree, en PowerShell, con el entorno web ya preparado:

```powershell
$pythonWeb = "..\rts-performance-lab\.venv-web\Scripts\python.exe"
$env:PYTHONPATH = "src;."
& $pythonWeb -X utf8 -m uvicorn api.main:create_app --factory --host 127.0.0.1 --port 8000 --workers 1 --no-access-log
```

Envía un único archivo en el campo multipart `file` a `POST /api/uploads`.
Consulta `GET /api/jobs/{job_id}` hasta que termine y luego `GET /api/matches/{match_id}`.

El contrato v5 incluye economía, actividad, órdenes e `investment`. Calcula `review`, `strategy` y `progression`
al leer, a partir del análisis guardado y del catálogo de la build. `review` trae versiones, umbrales,
hallazgos con identificadores y parámetros JSON, prioridades de resumen y práctica, y límites.
`strategy` incluye el informe experimental por participante y la evidencia a favor y en contra de
cada etiqueta. Los hallazgos y las recomendaciones están en `review`, con identificadores de mensajes y evidencia.
`GET /api/matches/{match_id}/build-order` devuelve el build order paginado con `offset` y `limit`
(200 por defecto, hasta 500) y un filtro opcional `player`.

`GET /api/profile` devuelve el estado del perfil local. `PUT /api/matches/{match_id}/profile` toma
`{"player":n}`, fija la selección manual y recuerda el hash del perfil de ese participante.
`PUT /api/profile` conserva la opción de configurar el ID manualmente. `DELETE /api/profile` borra el perfil recordado o configurado.
`PUT /api/matches/{match_id}/identity` acepta `{"player":n}` o `{"player":null}` para borrar la selección.
La selección manual prevalece sobre el reconocimiento por perfil. Sin perfil, `identity.recorder` indica
la perspectiva observada de una cabecera validada y se usa como identidad provisional. El ganador se
infiere de la rendición en un duelo confirmado, con independencia de la identidad.

SQLite guarda trabajos y análisis en `data/web`. `RTSLAB_WEB_DATA_DIR` permite cambiar esa carpeta.
La firma de análisis incluye la versión del formato guardado y las versiones de Idle TC e inversión
nominal (`inv-1`). El formato guardado 3 y su firma siguen vigentes y responden con el contrato 5
sin reanalizar. Los formatos guardados 1 y 2 devuelven `409 outdated_analysis`. Al actualizar la firma, la API devuelve
`409 outdated_analysis` para una partida que solo tiene análisis de una firma anterior. Reenviar la misma
grabación encola un análisis con la firma vigente. SQLite conserva los resultados bajo sus firmas originales.

### Persistencia local

- `settings(key, value)` guarda la clave local de 32 bytes y el perfil recordado (`profile_hash`) o el ID configurado manualmente.
- `participants(match_id, number, id_hash, name)` guarda el nombre local y un HMAC-SHA256 cuando hay ID disponible. Se borra al eliminar la partida.
- `identity_overrides(match_id, player)` guarda la selección manual.
- `build_order(match_id, signature, position, player, row_json)` guarda las filas completas y ordenadas por instante.
- `investment_orders(match_id, signature, position, player, row_json)` guarda las órdenes de unidad, tecnología y edificio. Se guardan en la transacción del análisis y se borran con la partida.

El Informe se calcula en cada lectura. Para comprobar las reglas del árbol, usa el catálogo de esquema 3 o
superior de la misma build en `data/knowledge/`.
`RTSLAB_WEB_CATALOG_DIR` permite cambiar la carpeta que contiene `knowledge/`.
Las comparaciones usan llegadas observadas y órdenes emitidas. El catálogo permite comprobar la disponibilidad.
Las alternativas militares siguen siendo hipótesis. Puedes volver a subir una grabación para registrar
el nombre y la perspectiva que contiene.

### Inversión nominal

`GET /api/matches/{match_id}` calcula `investment` en cada lectura con el catálogo de la misma build.
La etiqueta `Nominal Investment — Estimated` indica una estimación de los costes base de las órdenes emitidas.
Cada participante tiene sus propios recuentos, cobertura y, si hay catálogo (`ready`), vistas por recurso,
edad y categoría, con una serie acumulada en segundos. La procedencia incluye las versiones del algoritmo
y de la clasificación, el catálogo y los supuestos de valoración. Con `no_catalog` se conservan los recuentos
y la cobertura, con `views: null`. Cuando faltan órdenes, la partida está incompleta o la cabecera está sin
validar, `unavailable` devuelve el motivo, una lista de participantes vacía y procedencia nula.

### Progresión por línea militar

`progression` agrupa órdenes guardadas por participante, línea y paso con el catálogo de esquema 3
o superior de la misma build. Incluye la versión del algoritmo y el identificador del catálogo.
La línea tiene evidencia `reconstructed`. Cada paso con órdenes lista todos sus tiempos en segundos,
incluidas las órdenes repetidas, con evidencia `observed`. Un paso sin órdenes tiene evidencia `unknown`.
`units_ordered` suma el campo `amount` de las órdenes de unidad de la línea. El resultado describe órdenes emitidas.

Las condiciones de `unavailable` y `no_catalog` siguen las de inversión. Un catálogo de esquema anterior
devuelve `no_catalog` con motivo `invalid`. Si el catálogo omite la civilización, su participante recibe
`unknown_civ` y una lista de líneas vacía.

`GET /api/icons/status` comunica la disponibilidad y la atribución. `GET /api/icons/{category}?name=…`
sirve PNG, WebP o JPEG del directorio local `RTSLAB_ASSETS_DIR` o `assets_dir`, hasta 300 KB. Ambos endpoints
aceptan únicamente conexiones de loopback.

La cabecera descomprimida tiene un límite de 64 MiB por defecto (`RTSLAB_WEB_MAX_HEADER_INFLATED_BYTES`).
A partir de 5 MiB de JSON, el subproceso intenta comprimir la salida. El archivo de intercambio tiene
un tope de 5 MiB y la expansión de JSON tiene un tope de 32 MiB. Si se exceden los límites, falla el trabajo.
Ajusta los demás límites con `RTSLAB_WEB_MAX_UPLOAD_BYTES`, `RTSLAB_WEB_ANALYSIS_TIMEOUT_S` y `RTSLAB_WEB_ANALYSIS_MEMORY_MB`.
Usa `RTSLAB_WEB_CORS_ORIGIN` para cambiar el único origen permitido. El valor inicial es `http://localhost:3000`.
Regenera el contrato con `& $pythonWeb -m api.export_openapi`.
Regenera los tipos de la web con `npm run gen:api` desde `web/`.
Regenera las respuestas sintéticas para Playwright con
`& $pythonWeb -m api.tests.coach_fixtures web/e2e/coach-fixtures.json`.
