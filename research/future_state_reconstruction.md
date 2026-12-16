# Estado efectivo del juego durante la reproducción local (Fase 1C, consulta: 2026-12-06)

Solo investigación documental. No se instaló nada, no se ejecutó el juego, no se tocó el parser. Todo lo marcado "no verificado" requiere un PoC con autorización.

## 1. Fuentes leídas directamente
| Fuente | Qué se leyó | Hallazgo clave |
|---|---|---|
| [LibreMatch wiki gRPC](https://librematch.github.io/wiki/grpc/index.html) y `main.html`, `delta_format.html` | Proto `cade_api.rpc.CadeRemote` y formato de parche | AoE2DE **expone un servidor gRPC durante la reproducción de un replay**. RPC: `Info`, `Pause`, `SetFogOfWar`, `SetPerspective`, `Frames` (stream). Cada `Frame` trae `time`, `patch` (diff binario de estado), `reversePatch`, `event[]`, `command[]`, métricas. Eventos: `EntityKilled(id, killerId)`, `MarketTransaction`, `Tribute`, `PlayerChat`, `CombatNotificationSound`. Comandos: >50 tipos (`Queue`, `MultiQueue`, `Research`, `CancelBuild`, `DeleteObjects`...). Es ingeniería inversa del formato `.caderec`, no API oficial. |
| [librematch/delta-play-replay](https://github.com/librematch/delta-play-replay) (README, `docs/`, `crates/`, `examples/`) | README, `format.md`, `requirements.md`, `uncage/src/model.rs` (39 KB), `uncage-client/src/lib.rs`, ejemplo `playback_blob.rs` | **AGPL-3.0-or-later**, hobby, 7★, último push 2024-09-06 (más de 2 años sin actividad). Rust (cargo, protoc, OpenSSL, perl, MSVC). Define el **modelo de estado** que aplican los parches. El cliente se conecta a `https://[::1]:4341` con TLS mutuo y trae en el repo certificados/claves de cliente (no se abrieron). Escribe un blob `output.xz` con los `FrameSequence`; el ejemplo `playback` los reaplica sin el juego. `.dlpr` es **objetivo** (requisitos), no un formato estable implementado. |
| [CaptureAge docs](https://captureage.com/cade/docs) (`overview`, `scoreboard`, `dashboard`, `match-statistics`, `pie-chart`, `caderecs`, `pro`, `faq`) y [términos](https://captureage.com/terms) | Funcionalidad y licencia | CA:DE es un cliente espectador externo que **necesita el juego instalado y en marcha**; `.caderec` solo se genera desde el cliente (Pro, botón "Save Recording" tras ver la partida). Pro: salto a cualquier punto, "ultra fast forward", eficiencia económica, APM efectivo. Términos: uso personal no comercial; **prohíbe ingeniería inversa, uso comercial fuera de lo permitido y redistribuir/alojar**. |
| [ustacode/aoe2-apis](https://github.com/ustacode/aoe2-apis) `docs/03-replays-and-ingame-data.md` (MIT) | Sección sobre CaptureAge | Fuente secundaria: afirma que los recursos/unidades reales **solo salen del motor** y que CaptureAge reproduce el rec dentro del juego. Coincide con lo anterior; no aporta datos primarios sobre gRPC. |

## 2. Qué NO está verificado (importante)
- No hay evidencia de que el modelo `model.rs` (2024-09) coincida con la build **v101.103.57257.0 / save 68.9**. El parche exige la definición exacta del estado; si el motor cambió campos, el decodificador falla o interpreta mal. El proyecto dice buscar formatos "que no se rompan con cada versión", pero no demuestra compatibilidad.
- Semántica de campos: `Action.state`, `Entity.state`, `current_action`, `worker_num` no están documentados (solo nombres/tipos). "Idle" de aldeano o TC se debe **derivar e inferir** y validar contra CaptureAge.
- Cómo lanzar y automatizar la reproducción local de un `.aoe2record` desde línea de comandos, y a qué velocidad máxima corre y sigue sirviendo gRPC: no documentado en las fuentes leídas.
- Si el endpoint gRPC está activo con cualquier replay o solo con ciertas condiciones/modo (la doc dice "durante la reproducción"; cheats/espectador para partidas en vivo según CaptureAge).
- Que `Frames` entregue el estado completo desde t=0 sin pasos previos (snapshot inicial) o requiera conectar antes de arrancar.
- Licencia/permiso de usar los certificados incluidos en el repo y de conectarse al endpoint con ellos (ver riesgos).

## 3. Matriz de métricas
Clases: **D** directamente disponible en el modelo de estado · **V** derivable (hay que calcularla y validarla) · **?** no verificado. Todo está sujeto a la verificación de compatibilidad de la sección 2; hoy ninguna se probó con datos reales.

| Métrica | Clase | Campo/mecanismo (en `model.rs`/proto) | Cautela |
|---|---|---|---|
| Población efectiva | D | `PlayerAttributes.population`, `civilian_pop`, `military_pop` | Semántica a confirmar (incluye cola?) |
| Capacidad de población | D | `PlayerAttributes.max_pop` | Techo `unit_limit` aparte |
| Pop en cola/entrenando | D | `queued_pop_count`, `training_pop_count` | Útil para housed |
| Estado de TC | D | `BuildingEntity` (`built`, `hp`, `owner_id`, `master_id`) | Identificar TC por `master_id` (id 109 en datasets habituales; verificar) |
| Cola de producción efectiva | D | `BuildingEntity.production_queue[]` (`unit_id`,`tech_id`,`unit_count`) y `current_production_queue_action` → `MakeObjectAction.work_done` / `MakeTechAction.research_progress` | Resuelve el "phantom queue" de la Fase 1B |
| Idle TC | V | Cola vacía o sin acción activa por intervalo | Definición no confirmada (ver glosario) |
| Tiempo housed | V | `population >= max_pop` con cola no vacía y `work_done` detenido | Distinguir pop cap vs falta de recursos; no verificado |
| Aldeanos ociosos | V | Entidades con `master_id` de aldeano y `state`/`current_action` sin tarea | Valores de `state` sin documentar |
| Recursos disponibles | D | `food, wood, stone, gold` | Floating = derivable |
| Recolección total | D | `food_total, wood_total, stone_total, gold_total` | |
| Unidades activas | V | `world.entities` filtrado por `owner_id` | Hay `sleep_flag`/`dopple_flag` (doppelgänger por niebla) |
| Vida de unidades | D | `Entity.hp` | Máximo en `MasterEntity.hp` |
| Bajas | D/V | `Event.EntityKilled{id,killerId}` + entidad previa (`master_id`,`owner_id`); contadores `kills`, `units_killed_by_others`, `kills_by_player_N`, `kill_value` | Clasificar económica/militar por `master_id` |
| Daño infligido/recibido | ? / V parcial | No hay evento de daño en el proto; solo `hp` por entidad, `is_under_attack`, `hit_points_killed` | Atribución de daño no resuelta; deltas de `hp` sin atacante |
| Técnicas completadas | D | `Player.research_states` (`state`, `times_researched`, `research_done`) | |
| Composición militar efectiva | V | Conteo de entidades militares vivas por `master_id` | Mapeo id→tipo con `aocref` |
| Valor del ejército / económico | D/V | `build_value_current_units`, `build_value_current_buildings` | Semántica a validar |
| Edad actual | D | `current_era` | |
| Cancelaciones | D | `Command.CancelBuild`/`Queue` en el stream y cambio de cola | |

Lo que **no** necesita el motor y ya tenemos (parser actual): comandos con tiempo, build order, intención de age-up, APM, chat, metadatos de cabecera/postgame.

## 4. Alternativas técnicas
| Opción | Precisión | Velocidad | Complejidad | Mantenimiento | Coste/riesgo |
|---|---|---|---|---|---|
| A. Solo parser de comandos (actual) | Órdenes exactas; estado estimado (idle TC con error medio de 34 s/edad en la validación independiente) | Segundos/partida | Baja | Rompe con parches de cabecera | Ninguno |
| B. gRPC propio (cliente que reproduce el replay en el juego y decodifica `Frames`) | Estado real (si el modelo es compatible) | Mínimo tiempo real de la reproducción, posiblemente acelerada; requiere el juego abierto | Alta: protobuf + decodificador de parches con modelo exacto + automatizar lanzamiento | Alto: el modelo de estado depende de la build; proyecto base inactivo | Licencia AGPL si se reutiliza código; certificados de terceros; no escala en servidor |
| C. CaptureAge manual (exportar o leer estadísticas) | Real, con definiciones propias de CaptureAge | Manual | Baja (para calibración) | Dependencia de un tercero | Términos: no automatizar ni redistribuir; sin API |
| D. Simular el juego con reglas | Error acumulado | Rápida | Muy alta | Muy alto | No recomendado ("no reconstruir el motor") |
| E. **Híbrido**: parser actual (metadatos, comandos, rápido, todos los replays) + extracción gRPC por partida seleccionada (estado real) | Alta donde se aplica; el parser sirve de índice y de contraste | Parser seguido de un paso lento opcional | Media | Medio: solo el módulo gRPC depende de la build | Mismos riesgos que B, acotados a uso local |

## 5. Arquitectura recomendada
Híbrido **E**, local y opcional:
1. El parser actual no se toca; sigue siendo la fuente rápida de metadatos, comandos y métricas estimadas.
2. Un módulo separado `state/` (futuro) conecta al gRPC durante la reproducción de una partida elegida, guarda los `FrameSequence` crudos (archivo comprimido, sin modificar) y deriva series temporales (población, cola, recursos, idle, bajas) a Parquet/CSV por muestreo (p. ej. cada 1 s de partida).
3. Se calibra contra el parser actual y CaptureAge en 3-5 partidas; el idle TC del parser pasa a tener un error medido, y se descartan las estimaciones que el estado real corrige.
4. Todo lo derivado lleva la versión de build del juego y del modelo de estado.
Se separa la captura (cruda, reproducible) de la interpretación (derivadas, versionadas) para poder reinterpretar sin repetir la reproducción.

## 6. PoC mínimo propuesto (borrador inicial; ver versión revisada en sección 9)
Un solo replay propio ya validado manualmente (idle TC y housed observados por el usuario; los valores quedan en `research/_local/`):
1. Verificar con `Info` la `gameVersion`/`apiVersion` y que el endpoint responde (**ejecuta el juego**).
2. Capturar 60 s de `Frames` a archivo; decodificar con el modelo y comprobar si `population`, `max_pop`, recursos y `production_queue` aparecen coherentes con lo visto en pantalla. Criterio de parada: si el parche no decodifica, la ruta B queda descartada para esta build.
3. Solo si pasa: capturar la partida completa, derivar idle TC/housed/aldeanos ociosos y compararlos con los valores observados en CaptureAge.
Métrica de éxito: idle TC dentro de ±10 s por edad y housed dentro de ±10 s contra lo observado; tiempo de captura medido; 0 envío de datos a servicios externos.

## 7. Dependencias y autorizaciones necesarias (no concedidas)
- Instalar herramientas: Rust + MSVC Build Tools + protoc (o cliente gRPC Python `grpcio` + `protobuf`); alternativa Python con el `.proto` evitando Rust, pero el decodificador de parches habría que portarlo.
- Ejecutar el juego y abrir el replay (la apertura automática no está documentada).
- Decidir si se reutiliza código AGPL (copyleft de red: un servicio que lo incluya debe publicar su código) o se reimplementa desde la documentación del formato.
- Decidir sobre los certificados del repo: no se usan sin consulta; podrían ser credenciales de terceros.
- Consultar términos de CaptureAge antes de cualquier automatización.

## 8. Riesgos y restricciones
- **Comercial:** el endpoint no es oficial; el juego debe ejecutarse por partida (no escalable en servidor); las reglas de contenido de Microsoft y los términos de CaptureAge no permiten dar por hecho un uso comercial; AGPL obliga a abrir código si se integra. Para un micro-SaaS la vía realista sería procesamiento local del usuario.
- **Ámbito aceptado:** solo partidas terminadas, análisis posterior. Sin asistencia en vivo, sin modificar el ejecutable, sin inyectar código, sin saltar mecanismos de seguridad. Conectarse a un gRPC que el propio juego expone en reproducción local entra en el ámbito, pero el uso de certificados de cliente incrustados debe revisarse (autenticación TLS mutua puede ser un control de acceso).
- Fragilidad: depende de que cada parche conserve el modelo; proyecto base abandonado desde 2024-09.
- Atribución de daño no disponible como evento.

## 9. Revisión independiente (Codex, una ronda, solo lectura)
Solicitado: `gpt-6.2-sol`, esfuerzo `medium`, sin `--write`. **Codex no confirmó modelo ni esfuerzo efectivos** (solo "GPT-6 en Codex"); tratar como solicitados, no verificados. Revisó solo este borrador; no consultó fuentes externas ni ejecutó nada, así que sus puntos de licencia/términos tampoco están verificados.

| # | Severidad | Hallazgo | Acción incorporada |
|---|---|---|---|
| 1 | Alta | La viabilidad en la build 68.9 sigue abierta: que `Info` responda no prueba que `Frames` dé un estado base utilizable ni que el esquema 2024 sea correcto; un parche puede decodificar con valores erróneos. | "Estado real" es una **hipótesis**; cada paso del PoC exige evidencia por build. Un fallo con el modelo 2024 solo descarta ese decodificador. |
| 2 | Alta | La matriz mezcla "el campo existe" con "la métrica está validada" (p. ej. si `population` incluye reservas; `max_pop` vs `unit_limit`; stock vs acumulado; cancelación vs finalización de cola; cobertura de `EntityKilled` ante borrados). | Leer D/V de la sección 3 como **campo candidato / hipótesis de derivación**, no métrica validada. Columna futura: "validada en 68.9" (hoy: ninguna). "Resuelve el phantom queue" requiere observar una orden rechazada. |
| 3 | Alta | El PoC puede aprobar por coincidencia de totales (ventana de 60 s sin inicio definido; errores que se cancelan). | PoC rehecho abajo. |
| 4 | Alta | Acceso y licencia abiertos: material de cliente en un repo no prueba autorización; la afirmación AGPL era demasiado amplia. | PoC condicionado a un mecanismo de autenticación autorizado; AGPL depende del código reutilizado, la distribución y la interacción en red (el procesamiento local cambia el caso). Sin verificar. |
| 5 | Media | Falta política para métricas ausentes. | Política abajo. |

**Veredicto de Codex:** mantener el híbrido como hipótesis de investigación; el gRPC merece un PoC local acotado **si** se confirma acceso autorizado. Lo decide (a) una captura completa y verificable en la build objetivo y (b) validar cada métrica contra transiciones observadas.

### PoC revisado (sustituye a la sección 6)
1. Fijar build, replay y reloj de juego. Comprobar estado base y continuidad de la captura antes de interpretar nada.
2. Anotar de forma independiente (CaptureAge/visor) ventanas con: entrenamiento, investigación, bloqueo/desbloqueo por población, cancelación, bajas y varios TC.
3. Comparar **transiciones** con tolerancia ligada a la resolución observada; después los agregados (idle 16/64/339 s, housed 86 s).
4. Calibrar con la partida de validación y **validar con otra partida** (las reservadas siguen sin usarse hasta que lo indiques). Medir tiempo real de captura y cobertura.

### Política de métricas ausentes
Conservar órdenes y estimaciones con su procedencia; publicar métricas de estado solo para builds, intervalos y definiciones validados; calcular duraciones desde transiciones y muestrear a 1 s solo para exportar; marcar como "faltante" los intervalos con captura incompleta; mientras el gRPC no esté validado, anotación manual en las partidas que requieran métricas fiables.

---

# Fase 1D: ¿hay acceso autorizado al estado del juego? (consulta: 2026-12-06)
Solo lectura documental. No se instaló nada, no se ejecutó el juego, no se usaron certificados, no se invocó Codex. Decisiones del usuario aplicadas: sin certificados/credenciales de terceros, sin código AGPL en el producto principal, sin CaptureAge como fuente automatizada, app local aceptable, solo partidas finalizadas.

## 1. Hallazgos (por pregunta)
| # | Pregunta | Resultado | Grado |
|---|---|---|---|
| 1-3 | ¿Mecanismo autorizado, credenciales de desarrollo, interfaz documentada o programa para desarrolladores del gRPC? | **No encontré ninguno.** El gRPC solo aparece documentado por ingeniería inversa ([LibreMatch](https://librematch.github.io/wiki/grpc/index.html)). La documentación de LibreMatch tampoco dice que esté sancionado por World's Edge. No hay opción de configuración pública del juego que lo habilite para terceros. | Ausencia en las fuentes leídas; no prueba que no exista un acuerdo privado |
| 2 | Antecedentes Microsoft/World's Edge/CaptureAge | La alianza es oficial y pública ([anuncio 2020-05-03](https://ageofempires.com/news/we-and-ca-partnership)): CaptureAge se rediseñó "desde cero" con World's Edge y se describe como estudio socio de Xbox. Esa relación es **bilateral**; no hay indicio de que se extienda a terceros ni de que el gRPC sea una API pública. | Verificado (anuncio); extensión a terceros: no verificado |
| 3 | Programa de acceso para desarrolladores | Sin programa visible. World's Edge declara trabajar con socios "con acuerdos legales" y rechaza el uso engañoso de la marca ([official-age-titles](https://www.ageofempires.com/news/official-age-titles/)). El modding oficial existe (data/UI mods), sin evidencia de acceso a estado de replay. En el foro de AoE4 ([hilo 2026-10](https://forums.ageofempires.com/t/request-for-a-headless-game-api-for-age-of-empires-iv-following-the-starcraft-ii-precedent/290482)) piden una API headless y exportador de replays; **sin respuesta oficial en el hilo**. Un comentario sugiere que un mod podría servir en modo observador con replays (AoE4, no verificado). | Verificado (hilo); utilidad de mods en AoE2: no verificado |
| 4 | Exportación legítima de estadísticas | **No hay exportación oficial de estadísticas post-partida** (petición recurrente en foros, sin confirmación). Lo oficial: descargar el `.aoe2record` desde la página de Stats de ageofempires.com ([artículo de soporte](https://support.ageofempires.com/hc/en-us/articles/34920298779540-Downloading-Replay-Files-through-the-Age-of-Empires-Stats-page), vista por búsqueda; la página dio 403 a mi cliente). CaptureAge Pro genera `.caderec` solo desde su cliente, sin API de exportación documentada. | Mixto (ver nota) |
| 5 | Coste operativo con procesamiento local | Cero servidor para cómputo; el coste pasa al equipo del usuario (el juego abierto y la reproducción en tiempo real o acelerada por partida). Requiere copia legítima del juego. Incompatible con un SaaS web puro: la app de escritorio tendría que **lanzar y controlar el juego**, algo no documentado. | Razonamiento sobre fuentes verificadas |
| 8 | Contacto legítimo | CaptureAge: `support@captureage.com` (FAQ oficial, verificado) y su Discord. World's Edge: **no encontré formulario de socios/desarrolladores**; vías indirectas: soporte oficial, foros de AoE2 (modding / feedback) y Age Insiders. Un foro de septiembre 2026 afirma que World's Edge pasa a Activision (rumor sin fuente oficial). | Parcial |

Nota sobre términos: el texto de las [Game Content Usage Rules](https://www.xbox.com/en-US/developers/rules) lo conozco solo por resúmenes de búsqueda y prensa (no pude leer la página): licencia personal no comercial; promocionar un negocio comercial con contenido del juego exige permiso de Microsoft. Los términos de CaptureAge (leídos) prohíben ingeniería inversa y uso comercial no previsto. Ninguno autoriza a un producto comercial a conectarse al gRPC.

## 2. Reutilizar vs implementar
| Criterio | Reutilizar `delta-play-replay` | Implementación propia desde la especificación |
|---|---|---|
| Licencia | AGPL-3.0: descartado en el producto principal por decisión | Los documentos (formato de parche, proto) de LibreMatch tienen licencia **no verificada**; reimplementar desde una especificación pública reduce el copyleft pero no lo elimina por sí solo: requiere revisión legal antes de comercializar |
| Esfuerzo | Bajo en código, pero Rust + OpenSSL y modelo de 2024 | Medio-alto: decodificador de parches + modelo de estado por build (`model.rs` tiene 44 estructuras) |
| Mantenimiento | Proyecto sin actividad desde 2024-09 | Todo el coste de seguir cada parche del juego recae en nosotros |
| Acceso | Trae certificados de cliente: prohibido por decisión | Exige un mecanismo de autenticación autorizado, que **no existe a la vista** |

Conclusión: la complejidad real no está en protobuf sino en (a) autorización de acceso y (b) mantener el modelo de estado por build. Ninguna de las dos se resuelve eligiendo librería.

## 3. Qué se puede obtener sin el gRPC
- **Ya disponible (parser):** órdenes con tiempo, build order, intención/inicio/llegada de edad, chat, APM por comando, metadatos y postgame (duración, leaderboards).
- **Barato y local, sin autorización nueva:** (a) revisar qué campos trae el bloque `postgame` de tus replays 68.9 (puede incluir estadísticas por jugador; **no verificado**, mgz lo parsea en `fast`); (b) calibrar el estimador de idle TC con lecturas manuales de CaptureAge en el visor (permitido) leyendo también los tooltips de idle TC y housed; (c) mejorar el estimador con lo que ya sabemos (cancelaciones, tope de población con la fórmula de casas).
- **Sigue requiriendo estado real:** idle de aldeanos, housed fiable, recursos, bajas, daño.

## 4. PoC condicionado: **no se activa**
La condición era "mecanismo autorizado y técnicamente viable". No lo hay, por lo que **no propongo conectarme al gRPC**. Se deja diseñado por si cambia la condición, en Python con `grpcio` + `protobuf` (sin Rust):
1. Entorno: el venv actual más `grpcio` y `protobuf` (necesita tu autorización de instalación).
2. Compilar `cade_api.proto` con `grpc_tools` solo para obtener los stubs.
3. Con el juego reproduciendo un replay propio, llamar únicamente a `Info` y registrar `gameVersion`/`apiVersion` y el tipo de error. Sin `Frames`, sin guardar nada.
4. **Autenticación:** hoy el cliente de referencia usa TLS mutuo; si el servidor exige certificado de cliente, el PoC termina ahí: no se usan los del repositorio ni se busca eludir nada. Si algún día World's Edge o CaptureAge proporcionan un mecanismo autorizado, se reanuda con él.
Este paso tampoco está autorizado todavía; el hecho de que un puerto local exista no equivale a permiso.

## 5. Recomendación: **investigar una alternativa; descartar el gRPC como dependencia del producto por ahora**
1. **No avanzar** con el gRPC como base de producto: sin vía autorizada, con modelo de estado frágil por build y licencia/ámbito comercial sin aclarar.
2. **Alternativa principal (corto plazo, personal):** mantener el híbrido pero con calibración manual: parser + lecturas de CaptureAge sobre un número pequeño de partidas para medir el error de cada métrica y publicar solo lo que se valide. Siguiente paso concreto y sin coste: inspeccionar el `postgame` de tus replays y leer los tooltips de CaptureAge.
3. **Vía de acceso (opcional, mi sugerencia):** una consulta escrita y breve a CaptureAge (`support@captureage.com`) y, por los canales públicos de soporte/foro, a World's Edge preguntando si existe un programa de acceso a telemetría de partidas finalizadas para herramientas de análisis y bajo qué condiciones. Es contacto externo y no lo envío sin tu aprobación del texto; no incluir tu SteamID ni datos de partidas.
4. **Producto comercial:** replantear el valor como análisis basado en comandos con precisión declarada, más estado real solo si se obtiene un acuerdo. La reglamentación de contenido de Microsoft sigue bloqueando comercializar sin aclaración (ver `licensing.md`).

## 6. No verificado
La existencia de acuerdos privados; si el servidor gRPC exige certificado de cliente en tu build; el texto íntegro de las reglas de Microsoft; la licencia de la documentación de LibreMatch; el contenido del artículo de soporte de descarga de replays (403, solo fragmento); los campos de estadísticas del `postgame` en 68.9; la afirmación sobre Activision.

---

# Fase 1E: postgame y alternativas existentes (consulta: 2026-12-06)
Decisión del usuario: gRPC descartado como dependencia por ahora; parser intacto. Solo lectura local y documental. Sin instalar, sin capturas de pantalla, sin Codex, sin commits.

## 1. Postgame de las 11 partidas (inspección local de solo lectura)
Método: releí el final de cada `.aoe2record` y reparsé el marco del bloque (mgz.fast), sin modificar archivos ni parser. Scripts en el scratchpad de la sesión, no en el repo.

| Hallazgo | Resultado (11/11 idéntico) |
|---|---|
| Tamaño del postgame | **78 bytes** por partida (de 0,9 a 5,7 MB de archivo) |
| Estructura | versión 1, **2 bloques**: `leaderboards` (id 2, 38 B) y `world_time` (id 1, 4 B). Sin bytes sobrantes |
| `world_time` | uint32 en ms; coincide con la duración del cuerpo (ya confirmado: `end_confirmed` 11/11) |
| `leaderboards` | 1 tabla por partida, **id 3 (RM 1v1)** en las 11, con 2 jugadores: `number`, `rank` (posición en el ranking, ~9.000–12.700) y `rating` (Elo ~1197–1299) |
| Estadísticas económicas, militares, bajas, unidades producidas, recursos, población | **Ninguna.** No existen en el postgame ni como bloque desconocido |
| Series temporales | **Ninguna.** Solo valores finales (duración y ranking/rating) |
| Acciones `POSTGAME` dentro del cuerpo | 0 |
| Campos de semántica no verificada | `rank` y `rating` (¿previos o posteriores a la partida?), la asociación `number` ↔ jugador (ya marcada sin validar), el `unk` de 2 bytes de cada tabla |

Además, mgz.fast **lanza error** ante un bloque postgame de id distinto a 1/2: si un parche futuro añade estadísticas, el parser fallará en vez de ignorarlas (a vigilar, no a corregir ahora).

Conclusión: **el postgame no aporta estadísticas de partida**; solo duración y ranking/rating. Descartada esta vía como fuente de economía/militar. Las estadísticas de la pantalla final del juego no están en el archivo (se recalculan al reproducir).

Dato lateral del cuerpo (11 partidas, todas las acciones, sin interpretar): 17.106 `MOVE`, 5.695 `ORDER`, 2.262 `DE_QUEUE`, 2.241 `GATHER_POINT`, 1.399 `BUILD`, 731 `SPECIAL`, 521 `DE_TRANSFORM`, 319 `RESEARCH`, **142 `DELETE`**, **92 `SELL` / 91 `BUY`** (mercado), 6 `TOWN_BELL`, 46 `BACK_TO_WORK`, 37 `GAME`. Observables útiles aún sin explotar: borrados propios, uso de mercado, campana, atención por ráfagas de comandos.

**Cancelaciones:** 0 de 5.695 `ORDER` tienen `target_id == -1` y ninguna `DE_QUEUE` tiene cantidad ≤ 0 (en `AOE2TCIdleTime`, una orden con `building_id == -1` sobre el TC es el desencolado). Es decir, **no hay cancelaciones observables en estas 11 partidas**. Consecuencia: el "phantom queue" de la Fase 1B probablemente **no** se debe a cancelaciones, sino a órdenes emitidas y no aceptadas (sin recursos o población al tope) y/o a duraciones/bonos distintos. Hipótesis, sin probar.

## 2. Herramientas existentes (código leído cuando existe)
| Herramienta | Qué se leyó | Licencia | Estado |
|---|---|---|---|
| [aoe2-squire](https://github.com/chris-h-sg/aoe2-squire) (Rust) | README, `TECHNICAL_SPEC.md`, `DECISION_LOG.md`, `housing.rs`, `idle.rs`, `research/README.md` | **MIT** (2026) | Activo (push 2026-12-03), 7★, con fixtures y tests |
| [AOE2TCIdleTime](https://github.com/santolucito/AOE2TCIdleTime) (Python) | `README`, `main.py`, `utils.py`, `constants.py` | **Sin licencia** (todos los derechos reservados: no copiar) | Abandonado (2021), mgz antiguo, sin tests |
| agelytics (`tiuitobot/agelytics`) | **No accesible**: el repo devuelve 404 y la cuenta `tiuitobot` (creada 2026-02-01) no tiene repos públicos | ? | No evaluable |
| [TownBell](https://townbell.vercel.app/) | Solo la página pública | **Cerrado**, sin repo localizado | Servicio gratis, procesa en memoria |
| [AoE2 Insights Pro](https://www.aoe2insights.com/pro/) | Página de producto | Servicio comercial | Ver abajo |
| [aoestats.net](https://aoestats.net/) | **403 a mi cliente**; la búsqueda no encontró documentación | ? | No evaluable |

Qué hace cada una:
- **AOE2TCIdleTime:** suma el tiempo de trabajo del TC como `25 s × aldeanos encolados + investigaciones`, restando desencolados; idle = tiempo transcurrido menos trabajo acumulado. Es **el mismo modelo que el nuestro** (colas por órdenes emitidas), con supuestos propios: solo hasta la orden de Castillo, asume que todo desencolado es un aldeano, **no modela cola rechazada ni bloqueo por población/recursos**, sin validación ni tests. Reconoce en el README que CaptureAge "simula el juego".
- **AoE2 Squire:** arquitectura híbrida declarada ("Hybrid Data Strategy"): lee **la pantalla** durante la partida (DXGI, plantillas de dígitos por SSD, calibración de interfaz y mod "Anne_HK" para aldeanos ociosos), y **cruza** con el replay después. Mide aldeanos ociosos (segundos-aldeano por edad), housing ("bloqueado por población" y "unidades en cola cerca del límite"), gráfica de aldeanos, recursos flotantes (umbrales por edad, descartando ahorro de 60 s antes de gastos grandes). Housing e idle salen de **observaciones de pantalla** (`r.housing`, `r.idle_vils`), no de una reconstrucción. Para sincronizar tiempo real y de juego mapea los **gastos del replay con las caídas de recursos en pantalla** (alineación local por ventanas, velocidad 0,5–4,0, pausas detectadas); un fallo devuelve error, no una velocidad adivinada. Validación: tests de sincronización de estrés y "sanity report" (gastos del replay vs pantalla: 188/189 en su muestra); la afirmación de "100 % de acierto" en dígitos es **autodeclarada**, sobre sus propias fixtures. Tiene dependencia declarada **opcional** de CaptureAge como fuente de "alta fidelidad" (no la usa por defecto). Limitaciones propias: alt-tab/minimizar interrumpen, solo un mod de UI soportado, punto de vista del replay, pausas poco probadas, ≥1366×768, ventana en el monitor principal. No analiza idle TC.
- **TownBell:** afirma 300+ métricas calculadas del flujo de comandos: idle del TC, continuidad de producción de aldeanos, "curvas de gasto exactas por recurso reconstruidas de cada comando", control de mapa por edificios/exploración/cámara. **Reconoce que los replays no guardan recursos ni bajas** y dice no mostrar estimaciones disfrazadas de hechos. Sin código ni método publicado: no puedo decir cómo trata colas rechazadas ni cancelaciones.
- **AoE2 Insights Pro:** muestra idle TC acumulado, idle de aldeanos, flotación, valor militar vivo "en cada momento", control del mapa (% explorado), informe de batallas (recursos perdidos por tipo, unidades muertas, edificios arrasados) y minimapa reproducible. Eso es **estado real del motor**. No publica el método; los límites ("2/6/30 análisis por semana", "prioridad de cola", "en unos minutos") apuntan a un proceso por partida costoso en el servidor. Esto último es **inferencia mía**, no está declarado. Precio: €21,89/año (Scout), €54,89 (Standard), €274,89 (Business).
- Mencionada y no pedida: `AgeAlyser 2` (byrnesy924), paquete Python de código abierto que lista "TC idle time" entre sus métricas; no la leí.

Qué aprendemos:
1. **Nadie reconstruye housed ni idle de aldeanos solo desde comandos.** Squire lo observa en pantalla; Insights lo obtiene del estado del motor; TownBell no lo ofrece.
2. **Idle TC desde comandos es una técnica estándar** (la nuestra, AOE2TCIdleTime, probablemente TownBell) y todas comparten el mismo hueco: no ven órdenes rechazadas ni bloqueos.
3. **Validación:** la única herramienta que valida con rigor visible es Squire (comparar gastos del replay con la pantalla). Es una **idea reutilizable**: el cruce "gasto ordenado ↔ caída de recursos visible" distingue órdenes aceptadas de rechazadas.
4. **Reutilización:** solo Squire (MIT) permite adaptar código, con aviso de copyright; es Rust y está atado a su arquitectura de captura, así que lo realista es **tomar ideas y fixtures**, no el código. AOE2TCIdleTime: ni copiar. Datos de Squire (`data/`) derivan de SiegeEngineers (MIT), y el texto/ids de Microsoft siguen sujetos a sus reglas.
5. **Compatibilidad reciente:** Squire declara soporte "DE moderno" y se actualiza (diciembre 2026); no verificado con save 68.9. AOE2TCIdleTime es de 2021.

## 3. Visión computacional sobre reproducción local: evaluación
Evidencia: Squire demuestra que el enfoque es viable en un proyecto abierto y reciente. Lo siguiente es **mi evaluación**, no medición propia.

| Aspecto | Evaluación |
|---|---|
| Recursos, población y capacidad | **Viable**: son dígitos fijos de la barra superior; plantillas o OCR sencillo. Squire lo hace con plantillas por SSD y calibración de escala |
| Aldeanos inactivos | Viable **si** la interfaz muestra el contador (la de serie lo tiene; Squire exige un mod concreto: **no verificado** que no haga falta). El valor depende del punto de vista de la cámara/jugador |
| Housed/bloqueo poblacional | Viable: el juego muestra un aviso visual que Squire usa; la definición de housed queda **la del juego**, no la de CaptureAge |
| Colas de producción | **Débil**: solo se ven con el edificio seleccionado y hay que automatizar la selección. No recomendado |
| Idle TC | **No hay elemento de interfaz equivalente**; se deduciría de la cola visible o del estimador. No resuelto por visión |
| Bajas, daño, composición | Fuera de alcance razonable (minimapa/eventos): no viable con coste moderado |
| Sincronización con el replay | **Problema central.** Reproducir a velocidad variable exige mapear tiempo real ↔ tiempo de juego; Squire lo resuelve con alineación de gastos vs caídas; requiere desarrollo propio |
| Precisión esperable | Alta en dígitos legibles con calibración (Squire lo afirma; **no verificado**); baja ante cambios de resolución, mods, superposiciones, pausas y alt-tab |
| Coste computacional | Squire mide ~15–19 ms de lógica por fotograma y ~8 fps en su prototipo (su documento: 85 % del tiempo es E/S de depuración). Hay que **reproducir cada partida a tiempo real o acelerado** con el juego abierto: una partida de 30 min cuesta del orden de 30 min a 1x, menos a mayor velocidad (**límite de velocidad de reproducción no verificado**) |
| Impacto en el equipo | El juego es de un hilo (según Squire) y la captura debe ser ligera; para análisis posterior de una partida terminada el impacto es aceptable porque no compites |
| Restricciones | Solo partidas **finalizadas y locales**: sin uso en directo, sin leer memoria, sin tocar el ejecutable. Captura de pantalla pasiva (Squire sostiene que "no hay riesgo de baneo"; **afirmación suya, no verificada** por Microsoft). Términos del juego sobre captura/automatización: **no leídos** |
| Escala comercial | **No escala**: requiere el juego y la reproducción por usuario. Útil solo como app de escritorio local |

Veredicto: una **prueba de visión acotada sí merece la pena, pero no como producto**: como instrumento de **calibración** (verdad de campo visual) para medir el error del estimador de idle TC/housed en 2–3 partidas. Empezar sin captura continua: con 5–10 capturas de pantalla manuales de una de tus partidas en instantes conocidos, comprobar si población, capacidad, recursos, contador de ociosos y aviso de housed se leen bien con plantillas. Sin instalar ni implementar captura hasta que lo apruebes.

## 4. Mejoras posibles con el parser actual (sin visión ni gRPC)
1. **Documentar y vigilar el bloque postgame desconocido** (un parche con bloque nuevo rompería mgz.fast; capturar la excepción y degradar, no ahora).
2. **Indicadores de comandos no explotados**: borrados (`DELETE`), mercado (`BUY`/`SELL`), campana (`TOWN_BELL`), `BACK_TO_WORK`, puntos de reunión, atención (ráfagas por minuto). Observables, sin supuestos.
3. **Curva de gasto "ordenado"** (estilo TownBell): coste de cada orden de producción/investigación/construcción acumulado; es gasto **ordenado, no ejecutado**; requiere una tabla de costes con licencia clara.
4. **Idle TC por tramo "hasta Feudal / hasta Castillo"** (como Insights y AOE2TCIdleTime): ventanas más cortas, menos error acumulado; es una reparametrización, no un cambio de método.
5. **Cancelaciones:** sin casos en 11 partidas; añadir una prueba cuando aparezca uno (`ORDER` con `target_id == -1` sobre el TC), pidiendo una partida donde canceles una cola a propósito.
6. **Aceptación de órdenes (rechazadas):** no resoluble solo con comandos; es el hueco que cubre la calibración visual (sección 3) o el motor.

## 5. Recomendación priorizada
1. **Ahora, con el parser:** puntos 2 y 4 (sin riesgo); dejar el idle TC como **"estimado, con error declarado"**, no como cifra definitiva; añadir la vigilancia del postgame (punto 1) cuando se modifique el parser.
2. **Siguiente investigación barata:** lectura manual de los tooltips de CaptureAge (definición de idle TC y housed) y 5–10 capturas manuales para la prueba de visión de la sección 3.
3. **Visión por computador:** prueba de calibración acotada tras tu aprobación; **no** como parte del producto comercial.
4. **Posponer:** idle de aldeanos, housed fiable, recursos, bajas, daño, composición efectiva, control de mapa, colas visibles, cualquier cifra de estado del motor. Y cualquier dependencia de CaptureAge, gRPC o código AGPL.
5. **Contacto:** borradores privados en `research/_private/`; no se han enviado.

### Métricas maduras para un primer frontend local
| Mostrar como firme | Mostrar con etiqueta "estimado" | No mostrar |
|---|---|---|
| Duración, mapa y civilizaciones (en 68.9), build order, órdenes de producción/investigación, intención y llegada de edades, APM por comandos, borrados/mercado, resultado por rendición (fiabilidad media; marcar la incertidumbre), ratings del postgame (la asignación jugador↔rating **sin validar**) | Inicio efectivo de edad, idle TC por edad (error medio aún alto: 34 s/edad en la partida independiente), gasto ordenado | Housed, idle de aldeanos, recursos, bajas, daño, composición efectiva |

## 6. No verificado
Cómo calcula Insights/TownBell sus cifras; el código y la licencia de agelytics, TownBell y aoestats.net (no accesibles); soporte de Squire para save 68.9; velocidad máxima de reproducción de replays y posibilidad de automatizar su lanzamiento; términos del juego para captura de pantalla; que la inexistencia de cancelaciones sea general (solo 11 partidas de un jugador); la explicación del "phantom queue" (solo hipótesis).
