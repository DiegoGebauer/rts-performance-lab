# API local de RTS Performance Lab

Desde la raíz del worktree, en PowerShell, con el entorno web ya preparado:

```powershell
$pythonWeb = "..\rts-performance-lab\.venv-web\Scripts\python.exe"
$env:PYTHONPATH = "src;."
& $pythonWeb -X utf8 -m uvicorn api.main:create_app --factory --host 127.0.0.1 --port 8000 --workers 1 --no-access-log
```

Envía un único archivo en el campo multipart `file` a `POST /api/uploads`.
Consulta `GET /api/jobs/{job_id}` hasta que termine y luego `GET /api/matches/{match_id}`.

El contrato v7 incluye economía, actividad, órdenes e `investment`. Calcula `review`, `strategy` y `progression`
al leer, a partir del análisis guardado y del catálogo de la build. `review` trae versiones, umbrales,
hallazgos con identificadores, parámetros JSON, evidencia, veredicto y tema, además de los límites.
`strengths`, `improvements`, `strategic` y `practice` contienen las prioridades que identifican
entradas de `findings`. Los parámetros incluyen los nombres y tiempos que sustentan cada regla.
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
nominal (`inv-1`). El formato guardado 3 y su firma siguen vigentes y responden con el contrato 7
sin reanalizar. Los formatos guardados 1 y 2 devuelven `409 outdated_analysis`. Al actualizar la firma, la API devuelve
`409 outdated_analysis` para una partida que solo tiene análisis de una firma anterior. Reenviar la misma
grabación encola un análisis con la firma vigente. SQLite conserva los resultados bajo sus firmas originales.

### Historial local

`GET /api/history?offset=0&limit=50` devuelve `games` ordenadas por fecha jugada descendente,
con las fechas desconocidas al final. El límite máximo es 100. `total`, `wins`, `losses` y
`unknown` abarcan todas las partidas. Cada partida incluye un resumen con la evidencia del análisis
y una lista de archivos con su `match_id`, perspectiva validada, fecha de importación y estado
`current` u `outdated` según la firma del resumen. Los resultados y las civilizaciones rivales
requieren un duelo confirmado y una identidad resuelta.

El resumen usa el archivo de tu perspectiva cuando está disponible y el más reciente en los demás casos.
La fecha jugada procede de `@AAAA.MM.DD HHMMSS` en el nombre subido y se devuelve con origen
`file_name`, con la hora escrita en el nombre y sin zona horaria. Si el archivo representativo carece de fecha,
se usa el archivo fechado más reciente de la misma partida. El nombre del archivo se descarta.

Por cada SHA-256 se guarda un archivo en `recordings`. Las perspectivas se agrupan en `games` al
coincidir el HMAC del identificador de cabecera, el build y la huella de todos los participantes.
El extractor del identificador está activo solo en save 68.9 (`VALIDATED_IDENTIFIER_SAVE`); en otra versión cada archivo
forma su propia partida. Agrupar las grabaciones de dos jugadores de una partida no está comprobado. `external_refs` queda reservada
para enlaces de proveedores futuros. La respuesta expone el `match_id` público de cada archivo.
El identificador de cabecera, los HMAC, los nombres y las rutas quedan fuera del historial.

La migración de SQLite guarda `web.sqlite3.v0.bak` junto a la base si contiene datos y conserva
las filas de los análisis previos. Cada archivo anterior empieza en su propia partida con el
último resumen legible. Al subir un archivo cuyo análisis sigue vigente y cuya identidad aún está
pendiente, el trabajo actualiza la agrupación y la perspectiva conservando el análisis anterior,
incluso si la extracción falla. La siguiente subida con la misma firma devuelve `duplicate`
cuando los motores habilitados tienen resultados vigentes.

### Persistencia local

- `settings(key, value)` guarda la clave local de 32 bytes y el perfil recordado (`profile_hash`) o el ID configurado manualmente.
- `participants(match_id, number, id_hash, name)` guarda el nombre local y un HMAC-SHA256 cuando hay ID disponible. Se borra al eliminar la partida.
- `identity_overrides(match_id, player)` guarda la selección manual.
- `build_order(match_id, signature, position, player, row_json)` guarda las filas completas y ordenadas por instante.
- `investment_orders(match_id, signature, position, player, row_json)` guarda las órdenes de unidad, tecnología y edificio. Se guardan en la transacción del análisis y se borran con la partida.
- `engine_results(match_id, engine)` guarda una proyección JSON comprimida por motor, con su identidad
  `(engine_version, configuration, payload_version)`. Se elimina al borrar la última versión de la partida.
- `engine_results_history` conserva el resultado anterior al cambiar la identidad, el catálogo o el estado
  del motor. El borrado de la última versión del archivo también elimina su historial de motores.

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

### Motores de mapa, táctica y producción

`GET /api/matches/{match_id}/map`, `/tactical` y `/production` sirven las proyecciones guardadas
con evidencia y números de jugador. Las capacidades ocultas o sin datos aparecen como `null`.
El mapa contiene terreno, centros urbanos iniciales, construcciones, fortificaciones y recursos iniciales.
El alcance de fortificaciones es nominal. Tactical expone destinos de órdenes, contacto `hostile_target/1`,
hasta cinco sugerencias `review/1` y grupos. Las series de producción usan los instantes de cambio del motor
por jugador. Las cotas inferiores llevan `guaranteed: false`.

Los motores se ejecutan por defecto. Con `RTSLAB_WEB_ENGINES=0` la subida vuelve a deduplicar solo
por el análisis principal. Cada motor usa un subproceso sin red, con el límite de memoria del análisis y
un timeout propio de 30 s (`RTSLAB_WEB_ENGINE_TIMEOUT_S`). La API confirma primero el análisis principal,
finaliza el trabajo después de los motores y elimina el archivo temporal. Cada proyección tiene un tope
de 8 MiB sin comprimir. Spatial y Production usan el catálogo activo de esquema 4 si coincide con la
build de la grabación. Tactical siempre se calcula sin catálogo y devuelve `catalog_id: null`.
Una grabación incompleta queda en `unsupported` con motivo `incomplete_match`.

La publicación requiere evidencia independiente y las comprobaciones registradas para el build y la
versión de guardado, y el mismo uso de catálogo con el que se evaluó la capacidad (las sugerencias de
revisión sin él; la producción con él). El registro empieza vacío. Con `RTSLAB_WEB_EXPERIMENTAL=1` las capacidades pendientes
se pueden consultar como `experimental`. El servidor aplica este filtro al leer.

En `/production`, `production.ordered` gobierna `unit_orders` (entradas por participante y unidad,
comandos de cancelación y enlaces reconstruidos) y `production.estimates` gobierna `unit_estimates`
(unidades estimadas a partir de trabajos completados). Los nombres se resuelven al leer. La identidad
`queues/2+bounds/3+unit-orders/1`, con payload 2, deja los resultados anteriores de Production en
`not_computed` con motivo `reupload_required`.

Con `production.ordered` en `enabled`, el Coach verifica la identidad de cada orden retirada contra
las órdenes guardadas y ajusta las cantidades de unidad de la revisión. El límite
`orders_net_of_reconstructed_cancellations` registra que se aplicó ese ajuste. Los hallazgos que
dependen de las órdenes ajustadas llevan evidencia reconstruida. La inversión nominal
y la lectura estratégica conservan sus propias magnitudes.

Una proyección ausente u obsoleta devuelve `not_computed`. Reenviar la grabación recalcula únicamente
los motores ausentes, obsoletos o con `failed` si el análisis principal sigue vigente. Un resultado
`unsupported` se reutiliza mientras conserve su identidad. La vigencia depende del catálogo efectivo
del motor. Si cambia el catálogo activo, solo quedan obsoletos los resultados de Spatial y Production
calculados con otro identificador. Los resultados anteriores de Tactical con un identificador de
catálogo también quedan obsoletos. Los motores registran los fallos como
`engine_timeout`, `engine_memory`, `engine_output` o `engine_error`.

`GET /api/icons/status` comunica la disponibilidad y la atribución. `GET /api/icons/{category}?name=…`
sirve PNG, WebP o JPEG del directorio local `RTSLAB_ASSETS_DIR` o `assets_dir`, hasta 300 KB. Ambos endpoints
aceptan únicamente conexiones de loopback.

La cabecera descomprimida tiene un límite de 64 MiB por defecto (`RTSLAB_WEB_MAX_HEADER_INFLATED_BYTES`).
A partir de 5 MiB de JSON, el subproceso intenta comprimir la salida. El archivo de intercambio tiene
un tope de 5 MiB. El JSON del análisis principal tiene un tope de expansión de 32 MiB. Si el análisis
principal excede sus límites, falla el trabajo.
En POSIX el subproceso fija además `RLIMIT_CPU` (el plazo de pared más 2 s de margen blando y 3 s duro; una terminación por `SIGXCPU` se informa como `analysis_timeout`, sin reintento) y `RLIMIT_CORE=0`; en Linux desactiva los volcados (`PR_SET_DUMPABLE`) y pide la señal de muerte del padre (`PR_SET_PDEATHSIG`, asociada al hilo del worker). En Windows el Job Object termina el árbol si el servidor muere. `run_web.bat` y este comando arrancan Uvicorn con `--no-access-log`.
`RTSLAB_WEB_MAX_CONCURRENT_UPLOADS` = 4 · `RTSLAB_WEB_MAX_PENDING_JOBS` = 64 · `RTSLAB_WEB_MAX_PENDING_BYTES` = 2147483648 (2 GiB).

`RTSLAB_WEB_UPLOAD_TIMEOUT_S` limita la recepción completa de cada cuerpo a 120 s por defecto (valor positivo y finito). Al vencer, la API devuelve 408 (`upload_timeout`, con `Connection: close`) y libera la reserva.
Las pestañas comparten la cuota. La deduplicación ocurre después de la admisión, por lo que un duplicado o reintento puede recibir 503 (`capacity_exceeded`, con `Retry-After: 5`) al alcanzar el límite. Los tres topes son globales del servidor, no por usuario; 429 queda reservado para una limitación individual futura y hoy no se emite.

Si falla el guardado del estado final, el worker conserva la subida y reencola el trabajo una vez. En el segundo intento trata de registrar el fallo. Si SQLite tampoco permite guardar esa transición o el reencolado, el archivo y la cuota quedan retenidos hasta reiniciar. Al arrancar, `recover` reconoce resultados ya guardados, reencola trabajos con archivo e intentos disponibles y marca los demás como fallidos. El barrido elimina los archivos que ya no se necesitan.

Ajusta los demás límites con `RTSLAB_WEB_MAX_UPLOAD_BYTES`, `RTSLAB_WEB_ANALYSIS_TIMEOUT_S` y `RTSLAB_WEB_ANALYSIS_MEMORY_MB`.
Usa `RTSLAB_WEB_CORS_ORIGIN` para cambiar el único origen permitido. El valor inicial es `http://localhost:3000`.
Regenera el contrato con `& $pythonWeb -m api.export_openapi`.
Regenera los tipos de la web con `npm run gen:api` desde `web/`.
Regenera las respuestas sintéticas para Playwright con
`& $pythonWeb -m api.tests.coach_fixtures web/e2e/coach-fixtures.json`.

## Contrato 10 · Strategic coherence

`MatchAnalysis.contract_version` pasa a `"10"`. `Review.coherence` contiene hasta tres prioridades de `Review.findings` y se inicializa como lista vacía al validar una lectura anterior sin ese campo. `ReviewFinding.theme` admite `coherence`. El formato almacenado sigue en 3 y no cambia SQLite.

Las cuatro comprobaciones de Review 12 y reglas 11 tienen veredicto `context`. Sus parámetros separan `hypothesis` y `follow`, aportan `support`, `against`, `alternatives` y `limits`, y solo incluyen `review` para una ventana marcada. Detalles y ejemplos en [SI-2](../docs/strategy_coherence.md).
