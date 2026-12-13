# Plan técnico: motor de datos y automatización (2026-12-09)

> **Revisión del 2026-12-09 (dirección web).** Este plan sigue vigente para el motor de datos, con estos ajustes: **E1 aprobado y ya implementado** (pendiente de integrar); **E2 prioritario**; **E3** pasa a ser la capa de persistencia del repositorio (compatible con PostgreSQL); **E4** (vigilancia de carpeta) sale de la ruta comercial; **E5** sube de prioridad; **E0** pospuesto; la captura visual (E8) queda fuera del MVP. El objetivo "la partida aparece sola" se reformula como carga manual (y sincronización autorizada en el futuro). Detalle en `docs/web_architecture.md` §9. Los apartados E4 y la arquitectura de vigilancia siguen como referencia del laboratorio.

**Estado: propuesta para aprobación del usuario. Nada de lo que sigue está implementado.** Sigue el flujo de `docs/agent_workflow.md`: Claude diseña y audita, Codex implementa en el worktree, el usuario aprueba el plan y la integración. Parte de `research/data_sources_briefing.md` (no se repite su investigación) y de las decisiones del 2026-12-09 (`docs/product_decisions.md`, 19–25).

## 1. Meta y principio

**Primera mejora funcional importante:** terminar una partida y que aparezca sola en el historial, sin copiar archivos ni pulsar botones de importación.

Principios (invariantes de `AGENTS.md` vigentes):
- Las grabaciones originales solo se leen (`rb`). Nada se sube, nada se modifica.
- Solo entra en el historial lo que tiene **evidencia de final**; antes está pendiente, no analizado.
- Los resultados existentes se conservan. El índice SQLite es **derivado**: se puede borrar y reconstruir desde los JSON. Sin migraciones masivas.
- Toda métrica sigue llevando su `evidence`; ningún dato ausente se presenta como 0.
- Sin dependencias nuevas (SQLite es de la biblioteca estándar). Sin servicios externos en el camino automático.

## 2. Lo que condiciona el diseño (hechos nuevos, verificados en código)

| Hecho | Dónde | Consecuencia |
|---|---|---|
| Un bloque postgame de identificador desconocido lanza `ValueError`, y uno conocido sin interpretar `RuntimeError("unparsed postgame block")`; el postgame se lee de golpe hasta el final del archivo | `mgz/fast/__init__.py`, `postgame()` | Hoy `parse_replay` registra `fail("body", …)`, deja `parse_complete=False` y la partida pasa a **no utilizable aunque todo el cuerpo ya se haya leído**. Es el punto del plan que tolera la estructura desconocida sin ocultar el error (E1) |
| Un identificador de operación desconocido **no** falla: `operation()` devuelve `Operation.SAVE` | ídem, `operation()` | Operaciones nuevas pueden desalinear la lectura en silencio; la cobertura por tipo de acción debe medirse (E6) |
| Un archivo cortado en un límite de operación termina el bucle sin error | `events/parse.py` | Una grabación **parcial** puede salir `parse_complete=True`. Lo que la distingue es `end_confirmed` (postgame presente y `world_time` igual a la duración) |
| `analyze()` guarda `status="ok"` si `usable`, sin exigir `end_confirmed`, y copia la partida a `data/raw` | `service.py` | Un parcial quedaría guardado con su propio hash, junto a la versión final (otro hash). Nada lo sustituye |
| `DE_QUEUE` entrega `amount` y `object_ids` (edificios seleccionados); `BUILD` entrega `building_id`, posición y `object_ids` con tres campos sin interpretar | `mgz/fast/actions.py` | Dos preguntas abiertas: `amount` con varios edificios (backlog #14) y la lectura de BUILD en nuestro build (aviso de un proyecto externo sobre ≥57257; sin verificar) |
| En Windows, un archivo que el juego tiene abierto puede rechazar la lectura | comportamiento del sistema; **sin comprobar con el juego** | Cualquier `OSError` se trata como "reintentar más tarde", nunca como fallo definitivo |
| `pyarrow` ya está instalado como dependencia transitiva de Streamlit (`requirements-ui.lock`) | `.venv` | El PoC con SAGE podría leer Arrow/Parquet sin instalar nada; usarlo como dependencia directa requiere aprobación (E7) |

## 3. Arquitectura objetivo

```mermaid
flowchart LR
  D["Detector (sondeo)"] --> S["Puerta de estabilidad"]
  S --> N["Instantánea verificada (staging)"]
  N --> P["parse_replay"]
  P --> C{"Completitud"}
  C -- completa --> A["compute + guardar JSON versionado"]
  C -- sin final --> W["pendiente / reintento"]
  C -- ilegible --> Q["cuarentena con motivo"]
  A --> X[("index.sqlite derivado")]
  W --> X
  Q --> X
  X --> U["UI: historial y estado"]
```

**Estados de una grabación** (`completeness`): `complete` (cabecera, cuerpo y final confirmados) · `awaiting_end` (utilizable, sin postgame: puede estar escribiéndose o haber terminado de forma anómala) · `end_unverified` (postgame presente pero ilegible o incoherente con la duración) · `unreadable` (cabecera o cuerpo no interpretables).

**Política:** solo `complete` se analiza y entra en el historial de forma automática. `awaiting_end` pasa a "sin final" tras un tiempo sin cambios y deja de reintentarse (el botón manual puede analizarla con aviso visible de final no confirmado). `end_unverified` y `unreadable` van a cuarentena con su motivo, que la UI muestra.

**Índice SQLite** (`data/app/index.sqlite`, en la carpeta ya ignorada por Git; WAL; `PRAGMA user_version`):
- `matches`: `match_id`, `sha256`, archivo, `played_at`, duración, modo, estado de completitud, `status` del resultado, `result_schema`, versiones (motor, parser, catálogo), `save_version`, `build`, `compat`, ruta del JSON.
- `candidates`: ruta, tamaño, `mtime_ns`, primera/última vez vista, sondeos estables, estado.
- `jobs`: paso (`snapshot`, `analyze`, `index`), intentos, último error, próxima vez.
- `events_log`: registro de eventos (descubierto, estable, copiado, analizado, fallido, cuarentena, recuperado) para explicar cualquier ausencia en el historial.
- `meta`: versión del índice y un contador que la UI consulta para refrescar.
- Reconstrucción: `rebuild_from_results()` lee los JSON existentes y puebla `matches` sin modificarlos. Borrar el índice nunca pierde partidas.

**Contrato de versiones** (E2). Cada resultado nuevo guarda: `result_schema`, `engine_version` (constante declarada que se sube al cambiar `events/` o `metrics/`), `parser` (mgz), `header_parser`, `refdata`, `catalog_id` (o `None` mientras ninguna métrica lo consuma) y `completeness`. Un resultado anterior se lee con los campos ausentes como "desconocido". Que un resultado esté **obsoleto** se marca en el índice (`stale`) y se avisa en pantalla; **nunca se reescribe solo**. Reanalizar conserva el resultado anterior (archivo de historial junto al JSON) en lugar de sobrescribirlo.

**Dónde corre la vigilancia.** El núcleo (`scan_once`) no depende de Streamlit. El primer anfitrión es un hilo dentro de la app (un clic, muere con ella), arrancado una sola vez con `st.cache_resource`; la UI consulta el contador del índice con `st.fragment(run_every=…)` y vuelve a ejecutar cuando cambia. Un proceso aparte (`rtslab watch`) queda como alternativa sin tocar el núcleo. Configuración en `config.local.toml`: `auto_ingest` (por defecto activada), `poll_seconds`, `settle_seconds`; interruptor de apagado inmediato.

## 4. Incrementos

Cada incremento es una rama `codex/<nombre>` desde la fase, con su especificación en `docs/tasks/`, auditoría de Claude, una sola ronda de correcciones y commit por separado. Modelos según la tabla de `docs/agent_workflow.md`; Codex nunca recibe datos privados.

| Id | Incremento | Quién | Archivos (alcance máximo) | Modelo / esfuerzo | Depende de |
|---|---|---|---|---|---|
| **E0** | Observación pasiva de cómo escribe el juego el archivo durante una partida; auditoría de solo lectura de BUILD y de `amount` sobre las grabaciones locales | Claude (sin Codex, sin tocar código) | scratchpad; informe saneado en `research/` | — | tu partida |
| **E1** | **Cierre de partida**: postgame tolerante, completitud, estabilidad e instantánea verificada | Codex | `events/parse.py`, `ingest/completeness.py`, `ingest/snapshot.py`, pruebas | `gpt-6.2-sol` high (parser) | — |
| **E2** | Versionado de parser, métricas, esquema y catálogo; reanalizar sin sobrescribir | Codex | `service.py`, `storage/results.py`, `versions.py`, pruebas | `gpt-6.2-sol` medium | E1 |
| **E3** | Índice SQLite: esquema, reconstrucción, historial desde el índice, reconciliación | Codex | `storage/index.py`, `storage/results.py`, pruebas | `gpt-6.2-sol` medium | E2 |
| **E4** | **Detección automática y UI**: detector, puerta de estabilidad, diario, recuperación, hilo y estado visible | Codex | `pipeline.py`, `config.py`, `ui/app.py`, pruebas | `gpt-6.2-sol` high | E1–E3 |
| **E5** | Matriz de compatibilidad por build, aviso en pantalla y `check_updates` de solo lectura | Claude especifica, Codex | `knowledge/`, `scripts/check_updates.py`, `ui/` | `gpt-6.2-sol` medium | E2 |
| **E6** | BUILD y órdenes múltiples: validación y, si procede, corrección | Claude audita; Codex si hay cambio | `events/`, `metrics/` (solo con validación documentada y aprobación) | `gpt-6.2-sol` high | E0 |
| **E7** | PoC acotado con SAGE | Claude (lectura y comparación); Codex solo si hace falta código | `scripts/` fuera del camino de la app, `research/` | por definir | E0, E1 |
| **E8** | Estudio de captura visual como calibración | Claude | solo documento | — | E7 |

### E0. Observaciones previas (Claude)
1. **Escritura del archivo.** Un script de sondeo pasivo (solo `stat` de tamaño y `mtime`, sin abrir el archivo) registra cada 5 s la grabación más reciente mientras juegas una partida. Responde: ¿se escribe de forma incremental?, ¿cada cuánto cambia?, ¿cuándo deja de cambiar respecto al fin de la partida?, ¿hay bloqueo? Determina `settle_seconds` por defecto y si `awaiting_end` es frecuente. Necesita que tú juegues una partida con el script en marcha (lo lanzo yo antes y lo detengo después).
2. **Auditoría BUILD (solo lectura de las grabaciones locales, sin reanalizar ni escribir):** `building_id` presentes frente al catálogo (21/25 hoy; faltan 4 puertas); órdenes de edificios de una edad no alcanzada; posiciones dentro del mapa; distribución de los tres campos sin interpretar; consistencia con las órdenes de producción en el mismo edificio. Resultado: una tabla saneada (sin nombres ni rutas) que dice si el aviso externo sobre ≥57257 se reproduce en nuestras partidas.
3. **Protocolo de partida de control (para E6):** una partida contra la IA con órdenes conocidas que anotas tú (una cola de cinco aldeanos en un solo TC; tres unidades en dos cuarteles seleccionados a la vez; una secuencia fija de edificios). Se compara con lo que extrae el motor. Cierra el backlog #14.

### E1. Cierre de partida (primer encargo; especificación en `docs/tasks/e1_cierre_partida.md`)
- Postgame tolerante: una estructura desconocida, ilegible o cortada no invalida el cuerpo ya leído; queda `postgame_status = "unreadable"`, el error se **conserva** en `errors` y `end_confirmed` es falso.
- `assess(meta)` puro → `complete | awaiting_end | end_unverified | unreadable` con motivos.
- `is_stable(observaciones, ahora, settle_s)` puro.
- `snapshot_stable(origen, destino)`: copia con hash, comprueba que el origen no cambió durante la lectura, nunca sobrescribe, deja el destino completo o ausente.
- **Aceptación:** ver la especificación (pruebas sintéticas; las existentes siguen en verde).
- **Reversión:** un único commit; no cambia esquema ni datos; los campos nuevos de `meta` son aditivos; revertir el commit restaura el comportamiento anterior.

### E2. Versionado
- Aceptación: un resultado nuevo contiene todos los campos del contrato; leer un resultado de esquema 3 (los 14 locales) no falla y no se reescribe (comparación byte a byte antes y después); `reanalyze` deja el resultado anterior archivado; `catalog_id` ausente se muestra como desconocido.
- Reversión: campos aditivos; `RESULT_SCHEMA` 4 se lee con el lector actual de esquema 3 sin errores; los archivos de historial no se leen en la app y se pueden borrar sin efecto.

### E3. Índice SQLite
- Aceptación: `rebuild_from_results()` sobre una copia de resultados da las mismas partidas y el mismo orden que `history()` actual; borrar el índice y reconstruir da el mismo contenido; una escritura interrumpida (excepción a mitad de transacción) no deja filas parciales; el historial no lee todos los JSON en cada recarga; la reconciliación detecta un JSON sin fila y una fila sin JSON; un JSON ilegible se marca como tal sin tumbar el índice.
- Reversión: la app conserva el camino de lectura por JSON detrás de un interruptor; el índice se elimina sin pérdida.

### E4. Detección automática (hito funcional)
- Aceptación de extremo a extremo (sintético, sin grabaciones privadas):
  1. Un archivo nuevo completo aparece en el historial tras `settle_seconds` + un sondeo, sin pulsar nada.
  2. Un archivo cuyo tamaño crece no aparece; aparece al terminar.
  3. Una copia con otro nombre no duplica.
  4. Un archivo corrupto va a cuarentena con su motivo visible y no bloquea los siguientes.
  5. Matar el proceso a mitad del análisis y reiniciar: sin duplicados, sin resultado a medias, el trabajo se reanuda.
  6. Borrar el índice: se reconstruye y la lista de partidas coincide.
  7. Sin `replay_dir` o con una ruta inválida: aviso claro, sin excepciones.
  8. Los originales no cambian (hash, tamaño y `mtime` antes y después).
  9. Los 14 resultados existentes quedan intactos (comparación byte a byte).
  10. `auto_ingest = false` apaga la vigilancia por completo.
- Validación de Claude con una partida real tuya en tu equipo (el único paso con datos privados; Codex no participa).
- Indicación visible mientras procesa ("Detectando", "Analizando una partida", "Última detección a las hh:mm"), reutilizando el spinner de UI.2.
- Reversión: `auto_ingest = false`; el botón manual y "Importar" siguen funcionando; revertir el commit no toca los datos.

### E5. Parches
- Dirección futura de calidad y actualización del catálogo (con E2 y K2, sin fase nueva): [knowledge_architecture.md](knowledge_architecture.md#calidad-de-datos-y-actualización-por-parche-dirección-futura).
- `compat` por build en la matriz (`desconocido → sondeado → con_catálogo → validado → degradado/bloqueado`), mostrado en la cabecera de la partida; costes y disponibilidad se suprimen si el build no tiene catálogo validado.
- `check_updates`: consulta **de solo lectura** a los commits públicos de `aoe2techtree` ("Implement DE Update N"), sin datos tuyos, ejecutada a petición. Muestra si hay un build nuevo; **no importa ni actualiza nada**. Cualquier importación sigue el procedimiento manual con `catalog.diff` y contraste.
- Aceptación: un build desconocido entra en `degradado` con aviso y sin catálogo; un build con catálogo importado pero sin validar no muestra costes como verificados; `check_updates` funciona sin red (mensaje claro) y no escribe en `data/`.

### E6. BUILD y órdenes múltiples
- Se ejecuta tras E0. Si la auditoría no reproduce el problema, se registra "contrastado en N partidas" y se añade una prueba de regresión. Si lo reproduce, se especifica el cambio de `events/` con validación documentada y se pide tu aprobación antes de delegar.
- `amount` con varios edificios: regla documentada con la partida de control y prueba antes de sumar costes; hasta entonces la UI mantiene las dos lecturas (`12 o 30`).

### E7. PoC acotado con SAGE (referencia experimental, no verdad absoluta)
**Verificado sin descargar datos** (README, listados de metadatos del repositorio): licencia `cc0-1.0` para las partes no textuales, con las cadenas y los `.aoe2record` originales bajo las reglas de contenido de Microsoft; el subconjunto `may2026` ofrece **un `.aoe2record` descargable por partida** (los 25 primeros listados pesan 1,8–6,7 MB cada uno), un `.caderec` de 34–325 MB y exports por ventana de 60 s y 1 s (tamaño por partida **sin listar**); versión del juego declarada 175278 (la nuestra es 188329); nombres anonimizados por hash. Resuelto en S2a (`research/sage_s2a.md`): versión 175278 (formato 67.2) en las diez y el cuerpo se lee en 10/10.

| Paso | Qué | Requiere |
|---|---|---|
| S0 | Registrar procedencia, licencia y términos en `research/` (sin nombres) | nada más |
| S1 | Listar tamaños de los exports de 60 s de 10 partidas (metadatos) | nada más |
| S2 | Descargar **hasta 10 partidas**: sus `.aoe2record` (≈ 40 MB) y sus exports de 60 s, en `data/external/sage/` (ignorada por Git) | **tu autorización expresa** una vez medidos los tamaños |
| S3 | Comprobar que nuestro parser lee esas grabaciones (cabecera validada o degradada, cuerpo, `end_confirmed`) | S2 |
| S4 | Derivar de los exports las series de referencia (población y recursos primero; idle TC solo cuando su definición se haya contrastado en 2 partidas) y compararlas con lo que reconstruye nuestro motor sobre el mismo `.aoe2record` | S3 |
| S5 | Informe: error de `idle_tc` y de lo reconstruido, por edad y con intervalo; límites por build y por dominio (1v1 ranked, ≥10 min, actividad continua); decisión go/no-go | S4 |

- **Criterio de parada:** si nuestro parser no lee el cuerpo de la mayoría de las grabaciones de 175278, el PoC se detiene y se informa; no se modifica el parser para acomodarlas sin tu aprobación.
- **Reglas:** nada del dataset entra en Git; sin nombres en documentos; uso local; mantener atribución y avisos; `pyarrow` solo desde el entorno ya instalado y sin añadirlo a los requisitos.
- **Qué prueba y qué no:** mide el error de nuestros estimadores frente al estado que da una fuente distinta del juego (derivado de CaptureAge según el propio dataset); no demuestra exactitud absoluta ni extrapola a otros builds, equipos o niveles.

### E8. Captura visual como calibración (solo estudio)
Documento de diseño con límites explícitos: análisis posterior sobre una reproducción local, sin asistencia competitiva en vivo, sin leer memoria ni modificar el juego, sin dependencia de la aplicación (siguen funcionando las grabaciones históricas). Posible tras E7 si el error de idle TC o housed lo justifica. Sin implementación ni instalación.

## 5. Orden y valor
1. **E1** → **E2** → **E3** → **E4** (hito funcional). E0 corre en paralelo (no bloquea E1).
2. **E7** (S0–S1 ya y S2–S5 tras tu autorización) antes de empezar el coach por reglas, como pediste.
3. **E5**, **E6** cuando E0 y E2 estén listos.
4. **Coach v0** (reglas) después de E7; su especificación se redactará al cierre del PoC.
5. UI.3 **pospuesta**; su especificación se conserva (`docs/tasks/ui3_militar.md`).

## 6. Riesgos
| Riesgo | Mitigación |
|---|---|
| El juego escribe el archivo de forma que `end_confirmed` nunca se cumple en partidas válidas | E0 antes de fijar la política; `awaiting_end` no se descarta, solo se separa |
| Un parcial queda ya guardado en el historial actual | La puerta de estabilidad y completitud lo evita en adelante; los 14 resultados existentes no se tocan |
| Bloqueo de archivo por el juego | `OSError` → reintento con espera; nunca fallo definitivo |
| Hilo dentro de Streamlit se reinicia en cada recarga | Arranque único con `st.cache_resource`; el núcleo no depende del anfitrión |
| Cambiar `events/` altera métricas | E1 no toca algoritmos de métricas; pruebas existentes en verde; comparación de métricas con la línea base antes/después (hash de `tables`) en la auditoría |
| El PoC de SAGE sale negativo (build o parser) | Criterio de parada; el coach por reglas no depende de él |
| Derechos sobre contenido del juego | Uso local; nada se versiona; ver `research/licensing.md` |

## 7. Qué necesito que apruebes
1. Este plan y el orden de §5.
2. La **especificación E1** (`docs/tasks/e1_cierre_partida.md`) y su lanzamiento: `gpt-6.2-sol`, esfuerzo `high` (fila "parser" de `docs/agent_workflow.md`, ya autorizada dentro de un plan aprobado), rama `codex/e1-cierre-partida`.
3. Que lance **E0.1** (sondeo pasivo) cuando vayas a jugar una partida, y E0.2 (auditoría BUILD de solo lectura) cuando quieras.
4. S0–S1 del PoC (solo metadatos) y, por separado y más tarde, S2 (descarga de hasta 10 partidas).
