# Briefing técnico: arquitectura y fuentes de datos (2026-12-09)

Solo investigación y diseño. No se modificó código, grabaciones ni resultados; no se reanalizó ninguna partida; no se instaló nada; no se descargó ningún dataset; no se envió ningún identificador personal. Nada de lo propuesto está implementado ni aprobado. Modelo: Claude Sonnet 5.5 (sin Codex).

Reutiliza, sin repetir: `research/technical_feasibility.md`, `research/future_state_reconstruction.md` (fases 1C–1E: gRPC, postgame, Squire, AOE2TCIdleTime, TownBell, visión), `research/knowledge_base.md`, `research/licensing.md`, `research/housed_time.md`, `docs/knowledge_architecture.md`, `docs/architecture_review.md`, `docs/backlog_issues.md`.

**Grado de certeza** de cada afirmación:
- **[C] Confirmado**: leído en código o archivo del proyecto, o en la página/repositorio primario durante esta sesión.
- **[D] Declarado**: lo afirma el autor de la fuente o un catálogo secundario; no lo verifiqué de forma independiente.
- **[H] Hipótesis**: inferencia mía o dato que la fuente no declara.

Las páginas externas se leyeron mediante un agente de lectura web, una sola copia, sin contraste. El PDF del artículo SAGE no se pudo extraer: del artículo solo conozco el resumen.

---

## 0. Resumen ejecutivo

1. **Estado interno.** Hoy no hay detección automática: todo parte de un botón. El "final de partida" es una heurística de tiempo (60 s sin modificar), no una comprobación; `end_confirmed` se calcula pero no condiciona el guardado. Un archivo parcial puede quedar guardado con su propio hash y convivir con la versión final. Los resultados no guardan versión de motor ni de catálogo. [C]
2. **UI.2 "no detecta tus partidas"** por construcción del entorno, no por un fallo del detector. El worktree no tiene `config.local.toml`, ni `data/`, ni `.venv`; las pruebas sintéticas nunca pasan por `replay_dir`. En la app real sí existe la configuración. Ver §1.7.
3. **SAGE es la fuente más valiosa que aparece**: un corpus abierto (CC0 en sus partes no textuales) con **estado completo del motor** a 60 s y 1 s, eventos y comandos, y —en el subconjunto de 2026— el `.aoe2record` original de cada partida ranked 1v1. Es la primera vez que podemos medir el error de nuestras reconstrucciones contra una verdad de campo sin automatizar CaptureAge ni usar el gRPC. Límites relevantes: build 175278 (el nuestro es 188329), 1v1 ranked, Elo redondeado, partidas ≥10 min con actividad continua, y 1,35 TB en total. [C/D, §2.1]
4. **AoE2 Squire** (MIT, v0.2.0, publicada hoy) confirma el diseño "captura de pantalla durante la partida + replay después" y su procedimiento de actualización por parche es una buena plantilla. Pero se ejecuta mientras se juega y solo da aldeanos ociosos, housing y recursos flotantes; no resuelve idle TC. Recomiendo **ideas, no código ni dependencia**. [C, §2.2]
5. **Parsers**: `mgz` sigue sin soportar el cuerpo completo de DE > 26.21 y tiene abierto un fallo de cabecera de la actualización de febrero 2026; `aoe2rec` (Rust, MIT) y su fork `liouh/aoe2rec` declaran arreglos para "recs version 68.9 y superiores". Nuestro parser de cabecera propio, validado solo en save 68.9, sigue siendo la decisión correcta. Hay un aviso a comprobar: un proyecto pequeño afirma que `mgz` lee mal las acciones BUILD de ciertos edificios desde la versión 57257, que es la nuestra [D, §2.3].
6. **Recomendación** (detalle en §8): (a) endurecer el cierre de partida y versionar resultados; (b) automatizar la detección con una cola local, sin dependencias nuevas; (c) construir un arnés de validación contra SAGE antes de prometer idle TC o housed; (d) lanzar en paralelo un primer entrenador por reglas que use solo métricas ya observadas o reconstruidas; (e) dejar el proveedor de metadatos online como interfaz vacía hasta que lo autorices.

---

## 1. Estado actual del proyecto

### 1.1 De dónde sale cada dato [C]
| Dato | Origen en el código | Evidencia |
|---|---|---|
| Versión de guardado, build (u32 en el byte 16), jugadores, `profile_id`, civ, mapa | `ingest/header.py`, parser propio de cabecera; solo se interpreta en `save_version ∈ {68.9}` (`VALIDATED_SAVE`); en otras versiones civ, mapa y build quedan `None` | observed |
| Comandos con tiempo (`t_ms`), build order, investigaciones, colas | `events/parse.py` con `mgz.fast` sobre el cuerpo | observed (órdenes emitidas, no ejecutadas) |
| Llegada a edad | mensajes de chat del juego (`advanced to the X Age`, con `messageAGP`) | observed |
| Inicio efectivo de edad | llegada − duración nominal del TC (`knowledge/refdata.TC_SECONDS`) | reconstructed |
| Modo (ranked 1v1/equipos), rating, rank | `postgame.leaderboards` (78 B: duración, leaderboards) | inferido; el mapeo jugador↔rating **no está contrastado** (`rating_mapping_validated=False`) |
| Resultado | un único `RESIGN` en un 1v1 ranked confirmado | inferido (fiabilidad media) |
| Idle TC | `metrics.idle_tc`, modelo de cola FIFO con duraciones nominales | **estimated** (error medio ~34 s/edad en una partida independiente) |
| Nombres | `aocref` (dataset 33315, anterior al parche) y catálogo local de `aoe2techtree` (build 188329) | catálogo sin consumidores todavía |
| Costes y tiempos base | catálogo local; solo 3 tiempos `verified_replay`, el resto `source` | sin bonos de civ ni efectos |

### 1.2 Detección, final de partida, deduplicación e historial [C]
- **Detección.** No hay vigilancia. `app.py` llama a `service.latest_replay(replay_dir)` en cada recarga de Streamlit y ofrece el botón "Analizar última partida". Filtra por nombre `MP Replay*` (descarta el autoguardado `rec.aoe2record`), exige `mtime` ≥ 60 s y toma la última por fecha de modificación.
- **Partida finalizada.** No se comprueba, se infiere por inactividad del archivo (`SETTLE_S = 60`). Existe una señal mejor, `end_confirmed` (el `world_time` del postgame coincide con la duración del cuerpo), pero `usable = header_ok y parse_complete` no la exige y `analyze()` guarda `status="ok"` sin ella. Es el hardening pendiente "final confirmado antes de guardar métricas" (`ROADMAP.md`, P0.4).
- **Deduplicación.** SHA-256 del archivo completo; `match_id` = 16 primeros hex. Si ya existe un resultado con ese id se devuelve ("duplicado"). Es exacta por contenido.
- **Consecuencia [H sobre el comportamiento del juego, C sobre el código].** Si el juego escribe el `.aoe2record` de forma incremental y el archivo queda quieto más de 60 s (pausa larga, partida detenida), un archivo parcial que termine en un límite de operación daría `usable=True`, se guardaría con su hash y se copiaría a `data/raw`. La versión final tendría otro hash y otro resultado, y **no hay lógica que sustituya al parcial**. Si DE escribe incrementalmente es lo que debe comprobarse con una partida real antes de afirmarlo.
- **Historial.** `storage/results.py`: un JSON por partida en `data/app/results/<match_id>.json`; `history()` lee todos los JSON en cada recarga y ordena por `played_at` (fecha de modificación del original, o la del manifiesto). Sin índice: coste lineal en el número de partidas.
- **Flujo existente.** `analyze` → hash → ¿duplicado? → `parse_replay` → `compute` → guardar JSON → copia verificada a `data/raw` solo si la partida es utilizable → manifiesto con lock. Las partidas ilegibles se guardan con `status="no_usable"` y no se copian. Importar por lotes solo cubre lo ya ingerido (`import_raw`); el histórico del directorio original no se procesa por diseño.
- **Originales intactos.** Se leen con `rb` y la copia pasa por un temporal `.part` con verificación de hash y `os.replace` (atómica); nunca se sobrescribe un nombre existente con otro contenido. [C]

### 1.3 Observado, reconstruido, estimado, desconocido [C, resumen de `README.md` y `docs/data_schema.md`]
| Clase | Qué contiene hoy |
|---|---|
| **observed** | civs, mapa (si el id es único), duración, comandos, build order como **órdenes emitidas**, llegada a edad, `RESIGN`, comandos por minuto, borrados, mercado, campana |
| **reconstructed** | inicio efectivo de edad, huecos sin órdenes (≥30 s; no es inactividad) |
| **estimated** | idle TC, "cola fantasma" (`queue_resync_phantom_s`) |
| **inferido** (resultado, modo) | ganador por rendición, modalidad por leaderboards |
| **desconocido** (no se muestra como 0) | housed, idle de aldeanos, recursos, población real, bajas, daño, edificios destruidos, composición viva, valor del ejército, cancelaciones (0 en 11 partidas, sin demostrar que no existan), órdenes rechazadas |

### 1.4 Almacenamiento y versionado
- Resultados: `RESULT_SCHEMA = 3` y `APP_VERSION = "alpha-0.2"` en cada JSON, más `meta` con `parser` (mgz), `header_parser`, `refdata`, `save_version`, `header_validated`, `game_build`, estados de parseo y errores. [C]
- **No guardan** la versión del motor de métricas, ni `catalog.id`, ni la versión de las verificaciones (la documentación dice que se guardarán "cuando una métrica consuma el catálogo"). Un cambio de algoritmo deja resultados antiguos sin marca; `reanalyze()` existe pero no hay política que lo dispare. [C]
- Dos caminos de persistencia conviven (CSV por lotes y JSON de la app); la decisión de persistencia canónica está sin tomar (`docs/architecture_review.md`). [C]
- Catálogo: inmutable por build y fuente, con manifiesto (commit, SHA-256 de cada archivo, esquema, licencia), nunca se sobrescribe y no hay *fallback* entre parches. [C]

### 1.5 Respuesta actual ante un parche nuevo [C]
1. La cabecera declara el build; solo se lee si `save_version` está en `VALIDATED_SAVE`. En otra versión, civ, mapa y `game_build` son `None` y no se usa ningún catálogo (`state = unsupported_build`).
2. El cuerpo se intenta leer igualmente con `mgz.fast`. Un bloque postgame con id desconocido **lanza error** en `mgz.fast` (fase 1E): el parseo completo falla en lugar de degradar.
3. Los ids ausentes de `aocref` aparecen como `unit_<id>`/`tech_<id>`.
4. Procedimiento manual documentado (`docs/knowledge_architecture.md`, "Un parche nuevo"): revisar notas oficiales, añadir el commit en `builds.json`, importar, `catalog.diff`, crear `overrides/<build>.json` sin copiar verificaciones del build anterior.
5. No hay aviso en pantalla ni comprobación automática de compatibilidad más allá de los indicadores `header_validated`/`usable`. [H: no se revisó cómo los presenta la UI actual en builds no validados]

### 1.6 Fragilidades relevantes (por orden de impacto)
1. Cierre de partida por tiempo, no por evidencia (§1.2).
2. Sin versión de motor/catálogo en el resultado → no se puede decidir qué reprocesar.
3. Parcheo: la cabecera depende de un patrón y de una ancla constante (`CIV_ANCHOR`); cualquier parche con nuevo layout lo rompe, como le pasó a `mgz` en febrero de 2026 (§2.3).
4. Parser: un postgame nuevo tumba el parseo del cuerpo.
5. La detección y el análisis corren dentro del ciclo de Streamlit; no hay proceso en segundo plano.

### 1.7 Por qué el entorno sintético de UI.2 no detecta tus partidas
**Método:** lectura de código y comprobaciones de existencia de archivos (sin leer `config.local.toml` ni `data/`, sin ejecutar la app, sin reanalizar nada). La explicación sale de ahí; no la contrasté arrancando la app del worktree.

| | App real (repo principal) | Entorno UI.2 (worktree `…-codex`, rama `codex/ui2-estructura`) |
|---|---|---|
| `config.local.toml` | existe | **no existe** (está ignorado por Git, así que `git worktree` no lo trae) |
| `replay_dir` | lo da la configuración | `config.load()` devuelve `None` |
| Qué muestra la barra superior | última grabación y botón activos | "No detectada. Revisa `replay_dir`" y botón desactivado |
| `data_dir` | `<repo>/data` con tus resultados | `<worktree>/data`, que **no existe**: `history()` devuelve `[]` y la app dice "Aún no hay partidas analizadas" |
| `.venv` | existe | **no existe**: `iniciar_alpha.bat` se detiene con "Primero ejecuta setup.bat" |
| `my_profile_ids` | de la configuración | `[]`: sin override por variable de entorno, así que "tú/rival" y el resultado propio quedan desconocidos aunque se apunte a las grabaciones |
| Variables `RTSLAB_*` | no definidas en esta sesión | no definidas |

Además `tests/test_ui.py` (AppTest) aísla los datos con `RTSLAB_DATA_DIR` apuntando a una carpeta temporal y guarda resultados sintéticos con `S.save(...)`: **nunca ejerce `replay_dir`, `latest_replay` ni `service.analyze`**. Es coherente con el diseño del flujo de agentes (`docs/agent_workflow.md`): el sandbox de Codex tiene denegada la lectura de `data/` y `config.local.toml`, y el worktree no hereda archivos ignorados.

**Diferencia con la app real.** En la real, `load()` lee `config.local.toml` de su propia raíz → `latest_replay()` escanea el `replay_dir` → el botón analiza → el resultado se guarda en `<repo>/data/app/results/` y el original verificado se copia a `data/raw`. En el entorno sintético solo existen los resultados que inyectan las pruebas. No es un defecto de UI.2: es la consecuencia de que la detección depende de un archivo privado que el aislamiento excluye a propósito.

**Para ver tus partidas con la UI de UI.2 (no hecho, requiere tu decisión)**: ejecutar la rama UI.2 con el `.venv` del repo principal, `RTSLAB_REPLAY_DIR` y un `RTSLAB_DATA_DIR` propio (mejor una carpeta nueva y vacía que tu `data/`, para no escribir en ella), y pulsar "Analizar última partida", que solo procesa esa partida. Falta una variable para `my_profile_ids`; añadirla es un cambio de `config.py`, fuera de este encargo. [H: no probado]

---

## 2. Investigación de fuentes externas

### 2.1 SAGE (prioridad 1)
**Qué es** [C: README del dataset en Hugging Face; resumen del artículo]. Dataset de investigación "Siewart/sage" con dos conjuntos de partidas de AoE2:DE, acompañando al artículo *From Full Game State to Live Commentary: A Data-to-Text Pipeline and Corpus for Age of Empires II* (INLG 2026, 19.º Conferencia Internacional de Generación de Lenguaje Natural, pp. 50–58). El resumen dice que el corpus tiene "continuous full game-state snapshots for 3,100 ladder and 176 tournament AoE2 matches (142 with paired professional commentary video)". El pipeline combina selección de contenido por reglas con un LLM que redacta, y un estudio preliminar con 33 espectadores.

| Aspecto | Dato | Grado |
|---|---|---|
| Subconjuntos | `kotd4` (torneo, 179 partidas, versión 56005, nov–dic 2021, sin anonimizar) y `may2026` (ladder 1v1 Random Map, mayo 2026, versión **175278**, "Total TBD (still processing)", ~3,1 k filas) | C |
| Tamaño | repositorio 1,53 TB; `may2026` 1,35 TB; la muestra `sample-unzipped` (una partida) 1,87 GB | C |
| Estado del juego | **sí**: instantáneas a 60 s y 1 s. Jugadores: `food, wood, stone, gold, population, civilianPop, militaryPop, maxPop, currentAge`, totales acumulados, `rmElo`, `resigned`, `gameStatus`. Entidades: posición, `hp`, `ownerId`, `masterId`, `state`, `currentAction`, `workerNum`, colas de producción. Eventos con ms exactos: `damage`, `death`, `marketTransaction`, `techStatus`, `monkConversion`, `garrison`, `tribute`. Comandos con ms exactos | C |
| Campos que **no** existen | idle de aldeanos, housed, bajas y estrategia como columnas: hay que derivarlos de `state`/`currentAction`, `population ≥ maxPop` o los eventos `death`. El README no da reglas ni etiquetas de estrategia/build | C |
| Origen | `.aoe2record` obtenido "via the official AoE2 match history API" → `.caderec` (formato de CaptureAge) → Arrow/Parquet. Declaran permiso por escrito de CaptureAge y verbal de un representante de Microsoft | D |
| Archivos por partida (`may2026`) | rutas en `index.json`: `caderec`, `aoe2rec`, `export.<ventana>.arrow/.parquet`. El `.aoe2record` original va junto a los exports (campo `paths.aoe2rec`) | C el campo; H que cada partida lo tenga |
| Selección | "semi-randomly selected", sesgo por mapa; solo partidas con ganador declarado, ≥10 min, y con **al menos un comando humano de cada jugador en cada minuto completo** | C |
| Conversión | éxito ~80–90 % de `.aoe2record`→`.caderec`→Arrow; mecánicas nuevas pueden quedar fuera de los exports | C |
| Anonimización | `may2026`: nombres → `Player<hash>`, `profileId` a cero, chat reemplazado; Elo redondeado (≥2500 → 2500; 2200–2499 a la centena; <2200 al 50) | C |
| Etiquetas | ganador por jugador y `gameStatus`; `quality_flags` en `index.json` (valores no documentados); particiones train/val/test 80/10/10 por hash del nombre | C |
| Limitaciones declaradas | la API oficial no conserva todas las partidas; atribución de emisor de comandos "no siempre consistente" en `kotd4`; niebla de guerra sin validar más allá de inspección visual; README escrito a mano y "limpiado con LLM" | C |
| Licencia | metadatos `cc0-1.0`; las partes Arrow/Parquet/`.caderec` no textuales en CC0; **las cadenas y los `.aoe2record` originales siguen sujetos a las reglas de contenido de Microsoft**; se pide mantener avisos y atribución. Nada declarado sobre uso comercial ni entrenamiento de modelos | C |
| Cita | van Wingerden, Theune y Gatti (2026), DOI 10.57967/hf/10202 | C |

**No verificado** [H]: método detallado del artículo (cómo se obtiene el estado, resultados, limitaciones propias); si **todas** las partidas de `may2026` están en la versión 175278; tamaño medio por partida; si el `.aoe2record` está presente en cada una; si el estado que da CaptureAge coincide con las definiciones de idle/housed del juego.

**¿Sirve SAGE para validar nuestras reconstrucciones?** Sí, con límites, y es el uso de mayor valor:
- Por partida podemos tener los **comandos originales** (los que parsea nuestro motor) y el **estado real** (verdad de campo): idle TC derivado de colas y `currentAction` del TC, housed como `population ≥ maxPop` con cola no vacía, población, recursos, ejército vivo, bajas, edificios. Es exactamente el hueco de `research/housed_time.md` y de la fase 1E.
- Permite medir el error de `idle_tc` con decenas o cientos de partidas en vez de una, y detectar si la "cola fantasma" se debe a órdenes rechazadas (el estado muestra si la cola se llenó).
- **Límites**: (1) build 175278 ≠ 188329: nuestro parser de cabecera marcaría `header_validated=False`; para esta validación basta el cuerpo (comandos) y el estado, pero hay que comprobarlo; (2) las duraciones, costes y bonos pueden diferir entre builds, así que el error medido es una cota del estimador, no una garantía para 188329; (3) solo ranked 1v1 de ladder: no valida partidas de equipo; (4) el filtro de actividad por minuto **excluye precisamente partidas con largas pausas de atención**, sesgando a favor de jugadores activos; (5) Elo redondeado.
- **Condición de licencia**: usar los exports CC0 y las grabaciones solo en local, sin redistribuir las cadenas ni los originales. El invariante del proyecto prohíbe "CaptureAge como fuente automatizada"; SAGE es un dataset publicado por terceros, distinto de automatizar CaptureAge, pero **es una decisión tuya** (D-1, §8).
- **Coste**: 1,35 TB impide el dataset completo (restricción tuya). Primero medir tamaños por partida con los metadatos del repositorio (sin descargar) y luego, con tu autorización, bajar **una** partida y, si procede, un puñado.

**¿Sirve para desarrollar características estratégicas?** Con una regla de paridad: **solo las características que se puedan calcular a partir de comandos en inferencia**. Usando el `.aoe2rec` de SAGE y nuestro parser, se pueden calcular las mismas características que tendremos de tus partidas (tiempos de edad, aldeanos pedidos al minuto 10, primera orden militar, apertura) y construir **cohortes de referencia por Elo aproximado** y por mapa. Las características que salen del estado (ejército vivo, recursos) sirven para **explicar y validar**, no como entrada del entrenador, o estaríamos entrenando con datos que no tendremos en producción (separación entrenamiento/inferencia).

**¿Sirve para evaluar recomendaciones?** Parcialmente. No hay etiquetas de recomendación ni de estrategia (según el README). Sí hay resultado de la partida, Elo y estado completo. Permite: (a) comprobar que una regla se dispara con una frecuencia plausible por cohorte; (b) estudiar si una característica se asocia con ganar, **como asociación, no causalidad**, con un baseline obligatorio (diferencia de Elo) y particiones por partida/jugador sin fuga (SAGE trae particiones por hash; los jugadores anonimizados por hash permiten agrupar). La evaluación real de recomendaciones exige jugadores experimentados (`ROADMAP.md`, Entrenador, etapa 5).

**Patrón de diseño aprovechable** (solo del resumen): "selección de contenido por reglas + LLM que redacta". Coincide con nuestra regla de que ningún agente cite métricas sin etiqueta: las reglas deciden qué decir y con qué evidencia; el LLM solo lo formula.

**Actualización (2026-12-09, solo metadatos del repositorio, sin descargar datos).** En `may2026` cada partida tiene su `.aoe2record` como archivo individual y descargable (los 25 primeros listados pesan 1,8–6,7 MB; mediana ~3,5 MB), un `.caderec` de 34–325 MB y exports por ventana (`export/60000` y `export/1000`, es decir 60 s y 1 s) cuyo tamaño por partida no está listado. Los nombres de archivo no revelan la versión del juego. Esto abarata el PoC: **no hace falta tocar los 1,35 TB**; con diez partidas bastan unas decenas de MB de grabaciones más sus exports de 60 s. Ver `docs/plan_motor_datos.md`, E7. Decisiones del usuario sobre este briefing: `docs/product_decisions.md`, 19–25.

### 2.2 AoE2 Squire (prioridad 1) [C salvo indicación]
- **Qué es**: analizador "zero-install" para DE, Rust, solo Windows 10/11, licencia MIT, v0.2.0 publicada el 9 de diciembre de 2026 (anteriores 0.1.0–0.1.2 entre mayo y junio), 117 commits, 7 estrellas, 0 issues abiertas.
- **Fuente de datos**: **híbrida**. *Captura de pantalla pasiva* (DXGI) durante la partida para recursos, población y aldeanos ociosos (lectura de dígitos por plantillas, ahora "learned digit matcher"); *replay* tras la partida para el "máximo teórico" (tiempos de unidades y tecnologías). Compara "verdad de campo" (pantalla) con el replay.
- **Métricas**: aldeanos ociosos (segundos-aldeano por edad), housing (porcentaje), recursos flotantes, gráfica de aldeanos. No analiza idle TC.
- **Parser**: tras el commit "Move to aoe2rec's typed API and upstream liouh/aoe2rec" (11 nov 2026) usa el crate `aoe2rec` de `liouh`; no `mgz`. [D, por el título del commit; no leí `Cargo.toml`]
- **Sincronización reloj real↔partida**: alineación por tramos lineales entre los **gastos del replay** y las **caídas de recursos en pantalla**; detecta pausas; funciona a cualquier velocidad de juego (v0.2.0). Si el replay no se puede analizar tras un parche, degrada a solo telemetría con factor de velocidad 1,7.
- **Parches**: `data/SOURCES.md` documenta el procedimiento: localizar el commit "Implement DE Update N" en `aoe2techtree` y en `halfon`, fijar ambos commits en `tools/update_game_data.py`, regenerar `game_data.csv`, revisar `git diff`, `cargo test` y commit conjunto. Versión actual declarada: **DE Update 188329**, igual que nuestro build. El build se averigua con `--parse-replay` ("Build: …"); no hay detección automática. Ids desconocidos: "Unknown unit 1234", coste 0 y aviso (lo contrario de nuestra regla "desconocido → `None`, nunca 0").
- **Datos**: `game_data.csv` (aoe2techtree + halfon, MIT), `civilizations.csv`/`maps.csv` (aoc-reference-data, MIT). Mismo caso de contenido de juego que ya tratamos en `research/licensing.md`.
- **Límites declarados**: pausas tardías pueden desalinear; alt-tab o minimizar interrumpe; un único mod de interfaz soportado; ≥1366×768 y monitor principal; resoluciones >1080p "untested". "Cero riesgo de baneo" es afirmación propia, sin respaldo de Microsoft. [D]
- **Encaje con nuestros invariantes**: captura **mientras se juega** (nosotros: solo partidas terminadas y análisis posterior); depende de la interfaz del juego (frágil ante cambios de UI, no solo de formato); no escala fuera del equipo del jugador.
- **Conclusión**: ideas reutilizables (alineación gasto↔pantalla; procedimiento de datos por parche; informe de "máximo teórico vs observado"). Código y arquitectura, no. Su dato más útil para nosotros es indirecto: confirma que el build 188329 sigue siendo el vigente a 2026-12-09 [H, porque lo declara una fuente que se actualizó ese día], coherente con el commit de `aoe2techtree` del 27 de octubre.

### 2.3 Parsers y herramientas (incluye novedades)
| Proyecto | Licencia | Última actividad visible | Soporte de versiones recientes | Notas |
|---|---|---|---|---|
| `happyleavesaoc/aoc-mgz` (el que usamos) | MIT | commit 19 oct 2026 | Tabla del README: DE > 26.21 con `fast` header/body y `full header`; **`full body` en blanco** | Issue #138 (abierta desde feb 2026): fallo de `de_string()` en cabecera tras la actualización del 17 feb 2026 y `KeyError` de civ nueva por `aocref` antiguo; hay PR #139/#142 y un fork con "Support save version 67.0+"; el mantenedor planteó retirar el parser completo. [D, estado de los PR no leído] Nuestro parser de cabecera propio evita esa dependencia |
| `aoe2ct/aoe2rec` (Rust) | MIT | commit 3 dic 2026; 12★ | Commits "Fix parsing of recs version 68.9 and higher" (22 sep 2026), "Improve handling of Last Chieftains recs" (feb 2026); README sin ejemplo de uso (`<TODO>`); CHANGELOG sin versión posterior a 0.1.0 (ene 2025) | Adaptación de `mgz`. Issues abiertas #37/#38: fallos con partidas con trampas y contra IA extrema; #34 "fallar con elegancia ante operaciones desconocidas" |
| `liouh/aoe2rec` | MIT | commit 11 nov 2026 | Fork de `aoe2ct`: añade IA y partidas de un jugador, parseo más tolerante, datos extra (unidades iniciales, recursos iniciales, uso de trampas), salida tipada | Es el que usa Squire. Ante la duda, el canónico es `aoe2ct/aoe2rec` |
| `ozansahal/aoe2-record-viewer` | MIT | 21 nov 2026 | "DE save 67.2 and save 68 are verified" sobre 132 archivos | Parser propio en TypeScript; muestra postgame con `leaderboards` y `world_time` sin pantalla de puntuaciones |
| `sk8erlucas/aoe2-replays` | MIT | 9 dic 2026 | `mgz` "patched for recent game versions" (sin detallar) | Visor web: reproducción isométrica, build orders, APM |
| `ulysses-ck/aoe2-replay-video` | MIT | 31 oct 2026 | En especificación | **Aviso**: su README desactiva detecciones basadas en BUILD (Castle, Monastery, SiegeWorkshop, Wonder, AgeUp) "porque `mgz` las lee mal para versiones de juego ≥ 57257" [D]. Es **nuestro build**. Debe contrastarse antes de apoyar el coach en las casas y edificios ordenados |
| `AoEInsights/mgz-fast` | MIT | archivado (feb 2026) | — | Ya descartado (`technical_feasibility.md`); recomprobado el 2026-12-10, sin cambios: `aoe2_referencias_externas.md` |
| `Mauro0o/AOE2-Analyst` | ? | HTTP 404 | — | No evaluable |

Confirmado **no considerado antes**: `aoe2ct/aoe2rec` como alternativa real con parches por versión, `liouh/aoe2rec`, el visor de `ozansahal` (verificación explícita en saves 67.2 y 68) y el dato del build 57257. Ninguno se ha ejecutado contra tus grabaciones.

### 2.4 Plataformas y APIs
| Fuente | Qué da | Acceso / restricciones | Grado |
|---|---|---|---|
| **AoE2 Insights (Pro)** | Gratis: build orders, APM, totales, clasificaciones. Pro: idle TC acumulado, aldeanos ociosos, housed, tasas de recolección, recursos flotantes, **valor vivo del ejército**, informe de batallas (recursos y unidades perdidos, edificios arrasados), control de mapa, minimapa, "lectura del entrenador" frente a jugadores de Elo similar. Análisis **por partida y bajo petición**, "a few minutes", cola con prioridad por nivel | **Sin API ni exportación** declaradas. Términos de Pro: uso personal; prohíben consultas masivas automatizadas, reventa y eludir cuotas; el alcance sobre la parte gratuita no se declara. Scout €21,89/año (2 análisis/semana), Standard €54,89 (6), Business €274,89 (30). Declaran que "older or very new patches may not be supported… or supported with a delay" | C |
| | Cómo obtienen el estado | Dicen que depende del "recorded game file"; no explican el método. Cifras como "valor del ejército en cada momento" **no salen de los comandos**: hay reproducción o simulación del motor [H] | H |
| **CaptureAge (CA:DE)** | Visor/analizador de partidas; `.caderec` solo desde su cliente | Términos (vigentes desde 2021-08-12, sin fecha posterior): prohíben ingeniería inversa, eludir limitaciones técnicas, redistribuir y uso comercial. Sin API ni exportación declaradas en la web leída; la FAQ devolvió 404. El operador es una BV belga | C |
| **LibreMatch** | Wiki con la API de World's Edge (`aoe-api.worldsedgelink.com`): comunidad (sin autenticación; listas, tablas, logros) y "Game" (requiere Steam); enlace de repetición `aoe.ms/replay/?gameId=…&profileId=…`. El gRPC listado en la wiki es de **C&C**, no de AoE | Páginas `usage`/`community`/`game` sin leer; estado de mantenimiento no declarado. El catálogo `aoe2-apis` dice que el desarrollo se frenó a mediados de 2024 [D] | C/D |
| **Catálogo `ustacode/aoe2-apis`** (MIT, 3 commits, verificado por él el 2026-07-10) | Backend de World's Edge "tolerado, no sancionado": historial por perfil, sin autenticación, sin límites publicados (LibreMatch sugiere no pasar de ~50 req/s). `aoestats.io`: volcados semanales en Parquet (~236 k partidas y 825 k filas de jugador por semana). `aoe2companion`: caché con 1–2 h de retraso, solo la última partida por nombre. `aoe2.net`: muerto. `aoe2insights`: sin API, protegido con Cloudflare. Estadísticas oficiales: interfaz humana sin API por partida | No verifiqué ninguna API: todo es lo que dice el catálogo. Licencias de `aoestats.io` y de `aoe2companion` sin declarar en lo leído | D |
| **Archivo de partidas del propio jugador** | Página de estadísticas oficial permite descargar el `.aoe2record` (artículo de soporte, visto en fase 1D; 403 a mi cliente) | Solo partidas propias | D |

---

## 3. Matriz de disponibilidad

Clave de fiabilidad: **A** exacta (valor del motor o del archivo), **M** media (derivación con supuestos medibles), **B** baja (cota o proxy), **—** no disponible. Complejidad: **S** días, **M** una a pocas semanas, **L** más.

### 3.1 Fuente, disponibilidad y fiabilidad
| Métrica | Fuente actual | Alternativas | Disponibilidad hoy | Fiabilidad | Frecuencia | Compat. por parche |
|---|---|---|---|---|---|---|
| **Idle TC** | `idle_tc`: modelo de cola con comandos (estimated) | (a) estado real: Insights Pro, CaptureAge, SAGE (cola y `currentAction` del TC); (b) Squire no lo mide | Estimado, con error medio ~34 s/edad (1 partida) | B–M; mejorable con validación SAGE | por partida, lote | Duraciones nominales y bonos cambian con el balance; catálogo por build |
| **Housed** | No disponible (solo cotas débiles con órdenes) | Squire (pantalla, **mientras se juega**); Insights Pro; estado SAGE (`population ≥ maxPop`) | No | — (órdenes) / A (estado) | — | Mismo |
| **Recursos** (stock y recolectado) | No | SAGE (stock y totales por jugador); Squire (flotantes, pantalla); Insights Pro; CaptureAge | No | A (estado) | 1 s / 60 s en SAGE | Los campos del estado dependen del build del motor/parser |
| **Población** | No; estimación por órdenes y casas falla en las pruebas (`housed_time.md`) | SAGE (`population`, `maxPop`, civil/militar); Squire; Insights | No | A (estado) | 1 s / 60 s | Idem |
| **Ejército vivo** | No (solo unidades pedidas) | SAGE (entidades por `ownerId`/`masterId`); Insights Pro (valor vivo) | No | A (estado) | 1 s / 60 s | Idem; costes del catálogo por build |
| **Daño** | No | SAGE (eventos `damage`; la columna del importe no se nombra en el README [H]); Insights (informe de batallas) | No | M–A (por verificar) | ms exactos | Idem |
| **Bajas** | No (solo borrados voluntarios) | SAGE (`death` + `tag`), Insights, CaptureAge | No | A (estado) | ms | Idem |
| **Edificios** | Órdenes de construcción (observed), no completados ni destruidos | SAGE (entidades `Created/Deleted/Updated`); Insights | Parcial | observed (orden) / A (estado) | por partida | Un aviso externo cuestiona la lectura de BUILD en ≥57257 [D]: contrastar |
| **Inversión** | Planificada (nominal, "valor de órdenes emitidas", catálogo base) | SAGE (gasto real derivable de recursos y colas); Insights ("eco efficiency") | No implementada | M (nominal) | por partida | Catálogo 188329; `amount` con varios edificios sin verificar (#14) |
| **Tecnologías** | Órdenes (observed); completadas: no observables | SAGE (`techStatus`, `research`) | Órdenes sí | observed / A (estado) | por partida | IDs por build en el catálogo |
| **Bonificaciones** | Catálogo: solo texto; modificadores sin curar | `genieutils-py`/DAT local (efectos estructurados; pendiente de aprobar); aoe2techtree (texto) | Texto, no usable | — (curación manual) | por parche | Cambian en cada parche de balance |
| **ELO / rating** | `postgame.leaderboards`: `rating`, `rank` (mapeo sin validar) | API de World's Edge (con tu `profile_id`: requiere autorización); aoestats.io (volcados); SAGE (`rmElo`, redondeado) | Parcial, sin validar | M | por partida / semanal (aoestats) | Estable en el postgame (campo de 2 bytes `unk` sin entender) |
| **Estrategias** (aperturas, transiciones) | No; reglas posibles sobre órdenes + catálogo | aoestats `replay_enhanced` (aperturas, subconjunto) [D]; SAGE (sin etiquetas) | No | M (heurística; confianza declarada) | por partida | Reglas dependen de la edad/costes del build |

### 3.2 Restricciones, complejidad y valor
| Métrica | Restricciones técnicas y legales | Complejidad | Valor para el coach |
|---|---|---|---|
| **Idle TC** | Con estado real: CaptureAge (términos) o SAGE (cadenas y originales bajo reglas de Microsoft). Insights sin API | **M** (calibrar con SAGE: arnés de validación) | **Alto**: es el hábito macro más citado; el valor depende del error medido |
| **Housed** | Squire: captura durante la partida (no cumple "solo partidas terminadas" sin decisión tuya); estado: SAGE solo como referencia | **L** | Alto, pero bloqueado por la fuente |
| **Recursos** | Igual | **L** | Alto (flotación, cuellos de botella) |
| **Población** | Igual | **L** (con SAGE: **M** solo para validar) | Medio–alto (curva de aldeanos); los aldeanos **pedidos** ya valen como proxy etiquetado |
| **Ejército vivo** | Estado; Insights de pago sin API | **L** | Medio (necesita bajas para valer) |
| **Daño** | Atribución no resuelta en el gRPC; en SAGE falta verificar el importe | **L** | Medio (táctica, no macro) |
| **Bajas** | Estado | **L** | Medio |
| **Edificios** | Órdenes: hoy; completados/destruidos: estado | **S** (órdenes) / **L** | Medio (casas, producción, Castillos) |
| **Inversión** | Datos del juego: uso local y personal (`licensing.md`) | **M** | Alto para el coach (nominal con etiqueta "base") |
| **Tecnologías** | Catálogo local | **S** | Alto (timings de mejoras, economía y militares) |
| **Bonificaciones** | Textos del juego no versionables; curación de datos propios | **M–L** | Alto para decir qué opción **estaba disponible** |
| **ELO** | Metadatos online con identificadores personales: autorización, privacidad y términos del backend ("tolerado, no sancionado" [D]) | **S** postgame / **M** proveedor | Alto para cohortes y expectativas ("a tu nivel, …"); riesgo de tratar el rating de postgame sin validar |
| **Estrategias** | Ninguna especial; criterio propio | **M** | **Muy alto** para el coach (decisiones y alternativas), con confianza declarada |

---

## 4. Automatización local de partidas (propuesta)

### 4.1 Principios
- Solo stdlib y componentes ya instalados (sqlite3, `os.scandir`, `hashlib`); **sin vigilantes de sistema de archivos externos** (sería una dependencia nueva).
- Los originales nunca se modifican: lectura `rb` y copia verificada a `data/raw`.
- Cada paso es idempotente y reanudable; el estado vive en un diario, no en la memoria del proceso.
- Una partida solo entra en el historial cuando hay **evidencia de final**; antes está `pendiente`.

### 4.2 Piezas
```mermaid
flowchart LR
  D["Detector: sondeo cada N s de replay_dir (MP Replay*)"] --> E["Puerta de estabilidad"]
  E --> I["Instantánea: copia verificada a staging, hash de la copia"]
  I --> P["parse_replay sobre la copia"]
  P --> G{"parse_complete y end_confirmed?"}
  G -- no --> W["pendiente / reintento con espera"]
  G -- sí --> A["compute + guardar resultado versionado"]
  A --> X["índice SQLite + manifiesto"]
  X --> U["UI lee el índice"]
  A -. opcional .-> M["MetadataProvider (apagado por defecto)"]
```
1. **Detector** (`rtslab watch`, proceso aparte; Streamlit solo lee). Sondeo de `replay_dir` por nombre `MP Replay*`, ignorando `rec.aoe2record` y archivos que no son partidas. Alternativa mínima sin proceso en segundo plano: al abrir la app, mostrar "N partidas nuevas sin analizar" y un botón "Analizar nuevas".
2. **Puerta de estabilidad**: tamaño y `mtime` iguales en dos sondeos separados (≥30 s) **y** cabecera y cuerpo leen hasta EOF **y** `end_confirmed` (el `world_time` del postgame coincide con la duración del cuerpo). Un archivo que no cumple permanece `pendiente`; no se guarda ni se copia. El umbral de 60 s actual pasa a ser un filtro previo, no la prueba de final.
3. **Instantánea estable**: copiar a un `staging/` con `.part`, verificar y calcular el hash **de la copia** y parsear la copia (cierra el hallazgo P1 de la revisión Codex: hash, parseo y copia reabren el original). Si el original cambió durante la copia, se descarta y se reintenta.
4. **Deduplicación**: clave `sha256` de la instantánea (igual que hoy). Reglas extra: un hash ya conocido no se reprocesa; un archivo parcial nunca llega a `data/raw`. Dos grabaciones de la misma partida desde puntos de vista distintos tienen hash distinto: no es un caso para el usuario único, pero queda documentado. [H]
5. **Diario de trabajos** (SQLite, `data/app/jobs.sqlite`): estados `descubierto → estable → instantánea → analizado → indexado`; `fallido(motivo, intentos, próxima_vez)` y `cuarentena` (ilegible o build no soportado). Escrituras con transacción; reintentos con espera creciente y límite.
6. **Recuperación al arrancar**: reconciliar manifiesto, `data/raw` y resultados con `verify()`; eliminar `.part`, `.tmp` y locks huérfanos con su antigüedad; volver a encolar lo que quedó `en curso`. Un resultado sin copia o una copia sin resultado se reparan sin tocar el original.
7. **Resultados versionados**: guardar `engine_version` (hash de `metrics/`+`events/`), `catalog_id`, `result_schema`, `parser` y `save_version`. Reprocesar al cambiar `(engine_version, catalog_id, schema)`, conservando el resultado anterior (los hallazgos cambian de forma auditable).
8. **Índice para el historial**: tabla SQLite con los campos que hoy resume `history()`; elimina la lectura de todos los JSON en cada recarga. Los JSON siguen siendo la fuente completa. Es la respuesta propuesta a la pregunta abierta "¿SQLite o JSON?" de `architecture_review.md`: ambos, con el índice derivable. **Decisión tuya.**
9. **Proveedor de metadatos online**: interfaz `MetadataProvider.lookup(partida) -> Metadata` con `NullProvider` por defecto. Todo lo que devuelva se almacena **aparte**, con `source`, `fetched_at` y una clase de evidencia nueva `external` (requiere ADR; hoy solo hay `observed/reconstructed/estimated`). Nunca se mezcla con las métricas del replay ni se usa para contradecirlas sin marcarlo. Cualquier llamada que incluya `profile_id` o nombres exige tu autorización expresa y revisión de términos (el backend es "tolerado, no sancionado" [D]); no se activa en esta fase.

### 4.3 Qué debe verificarse con una partida real antes de implementar
1. ¿El juego escribe el `.aoe2record` mientras se juega? ¿Con qué frecuencia cambian `mtime` y tamaño? ¿Hay bloqueo del archivo? Ahora es [H]. Prueba pasiva: observar `mtime` y tamaño de un archivo durante una partida tuya, sin abrirlo.
2. ¿`end_confirmed` es siempre verdadero en una partida terminada normalmente (11/11 hasta ahora) y falso en una interrumpida?
3. Comportamiento ante desconexión, cierre forzado y partidas que terminan sin `RESIGN`.

---

## 5. Actualizaciones del juego

| Necesidad | Propuesta |
|---|---|
| **Detectar un build nuevo** | Fuente primaria: la cabecera (u32 en el byte 16; 188329 en las 14 grabaciones locales) y el nombre de archivo (`v101.103.57257.0`; 188329 mod 65536 = 57257, observación). Cada partida se clasifica por su par `(save_version, build)` contra una **matriz de compatibilidad** versionada en Git |
| **Estados de un build** | `desconocido` → `sondeado` (parser lee cabecera y cuerpo con invariantes cumplidos) → `con_catálogo` → `validado` (contraste con una partida de control) → `degradado` o `bloqueado`. La UI muestra el estado en la cabecera de la partida |
| **Invariantes de sondeo** | jugadores únicos, `player_id` del cuerpo ⊂ jugadores de cabecera, `CIV_ANCHOR` encontrado, mapa con un único candidato, `end_confirmed`, fracción de IDs desconocidos en el catálogo por debajo de un umbral |
| **Actualizar el catálogo** | Hoy manual (`docs/knowledge_architecture.md`). Añadir un comando de solo lectura `check_updates` que, **si lo autorizas**, consulte públicamente los commits "Implement DE Update N" de `aoe2techtree` (Squire declara que se actualizan el mismo día) sin enviar ningún dato tuyo; importar el nuevo catálogo, ejecutar `catalog.diff` y marcar `source` hasta contrastar. No se copian verificaciones de un build a otro |
| **Validar la compatibilidad del parser** | Antes de apoyarse en un build nuevo: (1) pruebas de **regresión con "golden files"** locales: por build, hashes de resultados de partidas de control (los datos privados no entran en Git; solo la matriz de estados y los hashes de salida); (2) acciones desconocidas por tipo (como pide el issue #34 de `aoe2rec`): contar `Action.ERROR`/desconocidas y degradar en lugar de tumbar; (3) el postgame con bloque nuevo debe producir `end_confirmed=False` con aviso, no una excepción; (4) contraste de BUILD con una partida de control (aviso de §2.3) |
| **Evitar datos de otro parche** | Ya garantizado para el catálogo (inmutable por build, sin *fallback*). Añadir: `catalog_id` en el resultado, y que la UI **suprima costes y disponibilidad** si el build de la partida no tiene catálogo validado, mostrando "desconocido" |
| **Vigilar el parser** | Fijar `mgz` en `requirements.lock` (ya), registrar su versión en cada resultado (ya) y revisar cada seis semanas el estado de las incidencias de `mgz` y `aoe2rec`. Mantener la opción de **sustituir** el parser de cuerpo por `aoe2rec` (Rust vía binding o salida por proceso) como plan B, sujeto a aprobación de dependencia |
| **Retraso inevitable** | Insights Pro y Squire declaran el mismo retraso tras un parche. Política: un build nuevo arranca en `degradado` (solo comandos observados) hasta que pase la matriz |

---

## 6. Roadmap técnico hacia el Coach (por valor para el entrenador)

No hace falta resolver todas las métricas. El coach v0 puede funcionar con lo que ya es observado o reconstruido, y las métricas de estado entran después con error medido.

| Fase | Contenido | Dependencias | Valor | Esfuerzo |
|---|---|---|---|---|
| **P0** Cierre de partida y trazabilidad | `end_confirmed` como puerta; versionado de resultados (`engine_version`, `catalog_id`); recuperación de errores; matriz de compatibilidad por build | ninguna (toca `ingest/`, `service`, `storage/`; `events/`/`metrics/` solo para el aviso de postgame, con tu aprobación) | Base de todo lo demás | M |
| **P1** Automatización | Detector, puerta de estabilidad, diario, índice SQLite (§4) | P0 | Experiencia diaria; sin pasos manuales | M |
| **P2** Arnés de validación con SAGE | (1) medir tamaños en el repositorio sin descargar; (2) una partida de muestra con tu autorización; (3) comprobar que nuestro parser lee su `.aoe2rec` (build 175278); (4) derivar idle TC, housed, población y recursos de referencia; (5) medir el error de `idle_tc` y la hipótesis de órdenes rechazadas; (6) decidir qué métricas se publican con error declarado | D-1, D-2 | **Alto**: decide qué puede decir el coach con honestidad | M–L |
| **P3** Coach v0 por reglas | Hallazgos interpretables sobre métricas ya válidas: tiempos de edad, producción de aldeanos pedidos, primera orden militar, casas pedidas, apertura (con confianza), patrón recurrente entre tus partidas, "un foco para la próxima partida". Cada recomendación lleva evidencia, confianza, condiciones y lo que **estaba disponible** en ese instante (catálogo). Sin LLM; sin causalidad | Catálogo (parcial), cohortes de referencia | **Muy alto**, rápido | M |
| **P4** Cohortes de referencia | Con el `.aoe2rec` de SAGE y nuestro parser: distribuciones por rango de Elo y mapa de las **mismas características** que calculamos de tus partidas | P2, paridad de características | Alto: "a tu nivel…" | M |
| **P5** Base de conocimiento ampliada | Líneas y unidad efectiva por civ, modificadores de coste curados, `amount` (#14), inversión nominal | catálogo 188329 | Alto | M–L |
| **P6** Metadatos online opcionales | Proveedor con evidencia `external` (Elo del rival, historial propio) | decisión D-4, ADR | Medio | M |
| **P7** RAG y narración con LLM | Reglas deciden, el LLM redacta; evaluación con casos representativos, coste y latencia | P3–P5, validación con jugadores experimentados | Medio–alto | L |
| **P8** Observación de estado propia (opcional) | Solo si P2 muestra que el estimador no basta: prueba acotada de captura de pantalla (ver Squire, §2.2) con decisión sobre "solo partidas terminadas" | D-3 | Alto, riesgo alto | L |

**Cómo usar SAGE en cada eje** (resumen de §2.1):
- *Validación de reconstrucciones* → P2.
- *Características estratégicas* → P4, con paridad entrenamiento/inferencia; el estado solo explica.
- *Evaluación de recomendaciones* → plausibilidad y frecuencia por cohorte, asociación con el resultado frente al baseline de Elo; **no sustituye** la validación con jugadores.

---

## 7. Riesgos y alternativas

| Riesgo | Detalle | Mitigación / alternativa |
|---|---|---|
| Licencia y términos | Reglas de contenido de Microsoft sobre cadenas y `.aoe2record` de SAGE; términos de CaptureAge; Insights sin API | Uso local y personal; sin redistribución; decisión D-1; ninguna automatización de CaptureAge o Insights |
| Build distinto en SAGE | 175278 vs 188329: duraciones y costes pueden haber cambiado | Resultado del arnés = cota del estimador, no garantía; repetir cuando haya partidas del build vigente |
| Sesgo de SAGE | Solo 1v1 ranked, ≥10 min, actividad continua, Elo redondeado, selección semialeatoria | Declarar el dominio de validez; no extrapolar a equipos ni a niveles bajos |
| Peso de los datos | 1,35 TB | Solo metadatos y una muestra con aprobación |
| Parcheo | `mgz` con incidencias abiertas; cabecera propia validada solo en 68.9 | Matriz de compatibilidad, degradar, plan B con `aoe2rec` |
| Falsa precisión | Presentar un idle TC mejorado como cifra firme | Mantener `estimated` con error medido y rango |
| Privacidad | `profile_id` y rivales en cualquier proveedor online | Solo con tu autorización; sin identificadores en consultas por defecto |
| Alcance | Captura durante la partida (Squire) choca con "solo partidas terminadas" | D-3 |
| Resultados duplicados por parciales | §1.2 | Puerta de estabilidad (P0) |

**Alternativas descartadas** (sin cambios respecto a fases anteriores): gRPC como dependencia, reutilización de código AGPL, CaptureAge o Insights como fuente automatizada, simulación propia del motor. **Alternativas nuevas consideradas**: SAGE como verdad de campo (recomendada); `aoe2rec` como parser de respaldo (plan B); Squire como inspiración de procedimiento (no como dependencia); proveedor de metadatos online (aplazado).

---

## 8. Recomendación priorizada y decisiones que necesito

**Orden propuesto**
1. **P0 + P1** (cierre de partida, versionado, recuperación, automatización). Es el cimiento y no tiene riesgo legal.
2. **P2** (arnés SAGE) en paralelo con la **definición** de P3. P2 decide qué métricas se pueden publicar con error medido; P3 no depende de ello.
3. **P3 + P4** (coach v0 por reglas y cohortes). Primer valor visible para el entrenamiento.
4. **P5**, luego **P6/P7/P8** según lo que enseñe P2.

**Decisiones pendientes (no actuar hasta tu respuesta)**
- **D-1.** ¿Se acepta usar SAGE como verdad de campo local, dado que sus exports derivan de CaptureAge pero son un dataset CC0 de un tercero? (No es automatizar CaptureAge. El invariante actual lo dice de forma estricta.) Incluye aprobar el acceso a metadatos de su repositorio y, después, la descarga de **una** partida de muestra, con su tamaño ya medido.
- **D-2.** ¿Se aprueba el cambio de `events/` y `ingest/` para tolerar postgame desconocido y comprobar BUILD en 57257+? (Tu regla exige aprobación para tocar `events/` y `metrics/`.)
- **D-3.** ¿Se admite captura de pantalla durante la partida (estilo Squire) como instrumento de calibración, o se mantiene "solo partidas terminadas" sin excepciones?
- **D-4.** ¿Se acepta SQLite (estándar de Python, sin dependencia nueva) como índice del historial?
- **D-5.** ¿Se autoriza, más adelante, un comando de solo lectura que consulte commits públicos de `aoe2techtree` para detectar parches? No envía datos tuyos.
- **D-6.** ¿Cuál es el orden preferido entre P2 y P3 si hay que elegir?

---

## 9. Límites de esta investigación
- Las páginas se leyeron una sola vez vía agente de lectura; no hay segunda copia. El artículo SAGE no se pudo leer más allá del resumen (el extractor no procesó el PDF y no se instaló nada para ello).
- No se ejecutó la app de UI.2 ni se abrió ninguna partida; el análisis de §1.7 sale de código y de comprobaciones de existencia de archivos.
- No se comprobó cómo escribe el juego el `.aoe2record` ni qué hace la UI actual con builds no validados.
- No se ejecutó ningún parser nuevo contra tus grabaciones. Las afirmaciones sobre `aoe2rec`, `liouh/aoe2rec`, el visor de `ozansahal` y el aviso de BUILD en 57257 son de sus propios README y títulos de commit.
- El catálogo `ustacode/aoe2-apis` es secundario; ninguna API se llamó.
- Estado de los PR #139/#142 de `mgz` y `Cargo.toml` de Squire: sin leer.
- Licencia de `aoestats.io` y `aoe2companion`, términos de uso del backend de World's Edge y texto completo de las reglas de Microsoft: sin verificar (consultar `licensing.md`).
- Nada de esto es asesoría legal.
