# V-R2: qué hay disponible en las fuentes online de AoE II DE (2026-12-14)

**No es asesoría legal. Investigación y prueba acotada; no hay ninguna integración implementada.** Actualizado el mismo día con una descarga controlada (§11). Complementa y en parte corrige [official_sources_matrix.md](official_sources_matrix.md) (2026-12-09), que no llamó a ninguna API.

**Grados:** **[V]** comprobado hoy en una respuesta real o en el texto de la página · **[T]** afirmado por un tercero, sin comprobar · **[H]** inferencia mía.

## 1. Conclusiones
1. **Ninguna fuente consultada ofrece estado de la partida.** No hay recursos, población, producción, bajas, edificios, daño, tecnologías ni cifras por edad de una partida concreta. Los motores actuales siguen siendo imprescindibles.
2. **La API comunitaria de World's Edge sí da lo que el replay no sabe bien:** resultado, equipos, rating antes y después, fecha real y modo, sin autenticación [V].
3. **Con el Match ID basta para obtener la grabación**, y es la misma que guarda el juego: una descarga de prueba resultó **idéntica byte a byte** al archivo local del mismo jugador [V, una partida; §11].
4. **No hay permiso de uso como producto.** Hay una nota oficial que retira el inicio de sesión de `/community/`, no una licencia ni condiciones para terceros.
5. **El vínculo exacto funciona:** un valor de 16 bytes de las opciones de sala aparece en la cabecera de la grabación de esa partida [V, una partida].

## 2. Condiciones de acceso, revisadas antes de consultar
| Fuente | Lo que dicen | Decisión sobre consultar |
|---|---|---|
| Nota oficial de parche, 2023-12-12 ([foro](https://forums.ageofempires.com/t/age-of-empires-definitive-edition-update-100-2-31845-0/245735), categoría de noticias; la página no muestra el cargo de quien publica) | «We're also removing the requirement to perform a (platform) login to access the /community/ APIs»; el límite pasa a ser por IP [V] | **Sí**, pocas lecturas |
| [Microsoft Services Agreement](https://www.microsoft.com/en-us/servicesagreement), en vigor 2026-09-30, 3.a.vi | Prohíbe eludir restricciones de acceso y el «impermissible scraping» [V] | Sin eludir nada ni recorrer datos |
| API de `api.ageofempires.com` | Sus endpoints JSON exigirían enviar `Origin` y `Referer` del sitio oficial y un `User-Agent` de navegador ([aoe2kit](https://github.com/chrae/aoe2kit/blob/main/docs/AOE_MS_REPLAY_API.md)) [T] | **No**: hacerlo es eludir un control |
| `data.aoe2companion.com` | `robots.txt` excluye casi todo, incluida `/api/` [V] | **No** |
| AoE2 Insights | Sin API pública; `robots.txt` excluye `/api/`; los términos de Pro prohíben consultas automáticas masivas [V] | **No**; solo referencia de producto |
| aoestats.io | El sitio respondió 522 [V] | No se pudo revisar |
| wiki.librematch.org | Certificado inválido [V]; la copia en `librematch.github.io` y su código fuente sí se leen | Solo documentación |

**Lo consultado:** 8 lecturas a `/community/` (una con un parámetro erróneo, 400), 9 peticiones `HEAD` a enlaces de grabación y las reglas `robots.txt`, espaciadas, con nombre de cliente genérico y sin credenciales ni cabeceras falsas. Perfil de referencia: uno público, tomado de la clasificación 1v1. Las respuestas contenían nombres e identificadores de cientos de jugadores: se guardaron fuera del repositorio y se borraron al terminar.

**Después, con autorización expresa** (§11): 4 lecturas más sobre el perfil propio y **una** descarga de una grabación propia.

## 3. Endpoints
Base: `https://aoe-api.worldsedgelink.com/community/`, con `title=age2`.

| Para qué | Endpoint | Estado |
|---|---|---|
| Tablas de civilizaciones, modos, regiones | `leaderboard/getAvailableLeaderboards` | [V] |
| Clasificación | `leaderboard/getLeaderBoard2` | [V] |
| Perfil y estadísticas por clasificación | `leaderboard/GetPersonalStat` | [V] |
| Historial con resultado y rating | `leaderboard/getRecentMatchHistory` | [V] |
| Grabaciones de una partida | `leaderboard/getReplayFiles?matchIDs=[…]` | [V]; documentado en la [wiki de LibreMatch](https://github.com/librematch/wiki) |
| Contadores acumulados del perfil | `leaderboard/GetAvatarStatForProfile` | [V] |
| Catálogo de logros | `achievement/getAvailableAchievements` | [V] |
| Logros de un perfil | `achievement/getAchievements` | 400 por parámetro erróneo; no repetido (no son datos de partida) |
| Salas abiertas | `advertisement/findAdvertisements` | No consultado: solo partidas terminadas |
| Detalle postgame por partida | — | **No encontrado.** En `ageofempires.com` se declaran vacíos o caídos [T] |

Dos límites del historial [V para este perfil]: devolvió **como máximo 10 partidas por `matchtype_id`** (15 de 21 modos en el tope), así que no es un historial completo; y `counters` llegó vacío (`{}`) en las 768 filas, pese a que [ustacode/aoe2-apis](https://github.com/ustacode/aoe2-apis) lo describe como estadísticas de la partida.

## 4. Matriz de disponibilidad
Ejemplos con valores inventados. «Metadato» describe la partida, «agregado» acumula muchas, «estado» sería la evolución dentro de una.

| Campo | Fuente | Tipo y granularidad | Ejemplo | Comprobado | Fiabilidad | En nuestros motores | ¿Reconstruir? |
|---|---|---|---|---|---|---|---|
| Match ID | historial `id` | metadato, partida | `400000001` | [V] | alta | no existe (usamos SHA-256) | — |
| Identificador de 16 bytes | `options`, clave 52 | metadato, partida | `q83vEjRWeJC…==` | [V] presente y único desde 2023 (99/99); hallado en la cabecera de la partida probada | alta, con una muestra | está en la cabecera de save 68.9; **aún no lo extraemos** | no |
| Inicio y fin | `startgametime`, `completiontime` | metadato | `1796000000` | [V] | alta (reloj real, no de juego) | `played_at` = fecha del archivo | no |
| Mapa, modo | `mapname`, `matchtype_id` | metadato | `Arabia.rms`, `6` | [V] | alta | cabecera; modo inferido del postgame | no |
| Resultado | `resulttype` | metadato, jugador | `1` | [V] coherente con el rating en 703/703 filas con cambio | alta | inferido de una rendición, solo 1v1 | **no, si se vincula** |
| Equipo | `teamid` | metadato, jugador | `1` | [V] | alta | sin verificar (backlog #11) | no, si se vincula |
| Rating antes y después | `oldrating`, `newrating` | metadato, jugador | `1450 → 1466` | [V] | alta | el rating del postgame coincidió con el previo, en los dos jugadores [V, una partida] | no, si se vincula |
| Civilización | `civilization_id` | metadato, jugador | `5` | [V] | **numeración propia y cambiante** (§5) | cabecera | no |
| Ajustes de sala | `options`, `slotinfo` | metadato | población `200` [H sobre la clave] | [V] estructura; sin catálogo de claves | media | parcial | no |
| Perfil | `profile_id`, `alias`, país | metadato | `1234567`, `Jugador A` | [V] | alta | `profile_id` en cabecera: es el mismo [V] | no |
| Clasificación | `GetPersonalStat` | agregado, perfil | `rating 1450, 120-98` | [V] | alta | no existe | — |
| 199 contadores | `GetAvatarStatForProfile` | agregado vitalicio, perfil | `{id: 30, value: 812}` | [V] valores; **sin nombres** | desconocida | no existe | ver §7 |
| Bajas, edificios, mayor puntuación vitalicios | `GetFullStats` | agregado vitalicio | `unitsKilled` | [T], no consultado | — | no existe | — |
| Grabación | `getReplayFiles` | archivo por jugador | `M_400000001_….gz`, 0,5–2,6 MB | [V] una descargada | alta mientras exista | entrada del parser, sin cambios | — |
| Órdenes (entrenar, construir, investigar, mover) | la grabación | comandos, ms | ya soportado | [V] | alta | `events/` | — |
| **Recursos, población, producción real, bajas, daño, edificios vivos, mejoras completadas, cifras por edad** | **ninguna** | estado | — | **no encontrado** | — | estimados o desconocidos | **sí, y en parte imposible** |

**Restricciones de uso de todas las filas de `/community/`:** acceso tolerado y sin condiciones publicadas; límite por IP sin cifra oficial (terceros hablan de ~50 req/s y ~120/min para grabaciones); datos personales de terceros; sin redistribución; sin permiso comercial. El contenido del juego sigue las reglas de Microsoft ([licensing.md](licensing.md)).

## 5. Grabaciones: disponibilidad y compatibilidad
**Cómo se obtiene** [V]: historial del perfil → Match ID → `getReplayFiles` → un enlace firmado por jugador (caduca en 5–6 minutos) → archivo gzip. No hace falta el Profile ID para pedirlo, solo para elegir qué enlace. Los enlaces sin firma de `matchurls` responden 409 y no sirven. La ruta `aoe.ms/replay` redirige a `ageofempires.com`, que rechaza `HEAD` (405); queda sin comprobar y no hace falta.

**Cuánto duran** (un solo perfil, cuatro partidas; no es una garantía):

| Antigüedad | Jugadores | Grabaciones disponibles | La del perfil de referencia |
|---|---|---|---|
| 5 días | 2 | 2 | sí |
| 30 días | 8 | 7 | sí |
| 90 días | 6 | 2 | no |
| 370 días | 8 | 1 | no |

En las 174 partidas del historial, `matchurls` listaba la grabación del propio perfil en todas las de menos de 30 días y en ninguna de más de 90. La disponibilidad depende de cada jugador, no hay un plazo único. Por eso R2c debe adquirir pronto y guardar el resultado, no el enlace.

**Compatibilidad con nuestro parser** [V, una partida]: tras descomprimir gzip es el mismo archivo que escribe el juego, así que no requiere ningún cambio (§11).

**Trampa de civilizaciones** [V los datos, H la causa]: la tabla actual numera 0–44 en orden alfabético y añade después las nuevas. Las partidas de 2020 no pasan del id 34, así que la numeración se ha rehecho al menos una vez: **la tabla de hoy no descodifica partidas antiguas.** Además no coincide con la nuestra (`Indians`→Hindustanis, `Mayans`→Maya). Si hay grabación, manda la civilización de su cabecera.

## 6. Cómo vincular una partida online con nuestro análisis
1. **Identificador:** los 16 bytes de la clave 52 están en la cabecera descomprimida [V, una partida de save 68.9]. Con una lista de candidatas basta buscarlos; para guardarlos sin consultar el servicio hay que extraerlos de la cabecera, y eso está sin implementar.
2. **Respaldo si falla:** mismo conjunto de `profile_id`, mismas civilizaciones y mapa, y fecha de cabecera próxima a `startgametime`. Sin coincidencia única, no se vincula.
3. **Duplicados:** una partida online tiene una grabación **por jugador**, con distinto contenido. El SHA-256 sigue identificando archivos; el Match ID agrupa vistas de la misma partida. Nunca se cuenta dos veces.
4. **Versiones:** la API no da el build. `gamemod_id` crece con el tiempo (448 en 2020, 1824 ahora) y podría marcar la versión de datos [H]. El build de la cabecera manda.
5. **Evidencia:** lo online se guarda aparte, con fuente y fecha, como clase nueva `external` (requiere ADR). No sobrescribe lo leído del replay; si discrepan, se muestran ambos.
6. **Ausencias:** «sin grabación disponible» y «sin vincular» son estados normales, nunca ceros.

## 7. Contadores acumulados: una posibilidad sin demostrar
54 de los 199 contadores tienen una fecha de actualización a menos de 2 minutos del final de alguna partida del historial [V]. Si alguno cuenta bajas o recursos, **la diferencia entre una lectura antes y otra después de una partida daría su cifra** [H]. La wiki de LibreMatch dice que los ids bajos cuentan victorias por civilización y otros rangos acumulan bajas y recursos [T]; no hay tabla de significados. No todas las partidas actualizan contadores. Probarlo cuesta dos lecturas y una partida propia, con comparación contra la pantalla final del juego. No es base para nada hasta hacerlo.

## 8. Qué se simplifica y qué no
| Componente | Con una partida vinculada |
|---|---|
| Ganador inferido de la rendición | Se sustituye por el resultado del servicio, también en equipos |
| Mapeo del rating del postgame | Deja de hacer falta: viene por `profile_id` |
| Equipos (backlog #11) | Resuelto por `teamid` |
| Fecha de la partida y modo | Dato del servicio |
| Historial, ELO y V/D (R2) | Se alimentan sin parsear |
| Parser, órdenes, producción, Idle TC, inversión, estrategia, Coach, Spatial, Tactical, Game State, catálogo | **Sin cambios: siguen siendo imprescindibles** |

Las cargas manuales sin vínculo conservan la lógica actual, así que nada se puede borrar.

## 9. Arquitectura propuesta para R2a–R2d
```mermaid
flowchart LR
  U["El usuario pulsa Sincronizar"] --> P["MatchSource (interfaz)"]
  P -->|R2b| H["historial: metadatos external"]
  H --> L["vínculo: id de 16 bytes o compuesto"]
  H -->|R2c| F["getReplayFiles → descarga → gunzip"]
  M["carga manual"] --> W["worker actual (R2d)"]
  F --> W
  W --> R["repositorio versionado (R2a)"]
  L --> R
```
| Fase | Contenido | No incluye |
|---|---|---|
| **R2a** | Repositorio local por partida: SHA-256, identificador de cabecera, participantes como HMAC, versiones, sin reprocesar lo ya analizado. Deja preparado el enlace a un Match ID | Red |
| **R2b** | `MatchSource` con `NullSource` por defecto y `WorldsEdgeSource` opcional; consulta **solo cuando el usuario lo pide**, para su propio perfil; caché; del rival, solo HMAC, civilización y rating | Sondeo, perfiles ajenos, clasificaciones |
| **R2c** | Descarga de la grabación propia disponible; límites de tamaño al descomprimir; nunca guardar el enlace firmado; la carga manual sigue igual | Grabaciones de otros perfiles, descarga en lote |
| **R2d** | La cola actual, idempotente por Match ID y SHA-256; estados `descubierta → disponible/no disponible → descargada → analizada`; espera creciente ante 429 | Procesos permanentes |

Como el historial solo guarda las últimas 10 por modo, el historial completo **solo se acumula desde que se empieza a sincronizar**.

## 10. GO / NO-GO
| Fuente | Investigación | Beta privada gratuita | Producto de pago |
|---|---|---|---|
| World's Edge `/community/` (metadatos) | **GO** | **GO condicionado**: decisión tuya de asumir «tolerado, sin condiciones», a petición del usuario y solo su perfil | **NO-GO** sin permiso escrito |
| `getReplayFiles` | **GO**: probado con una descarga (§11) | **GO condicionado** a tu decisión | **NO-GO** sin permiso escrito |
| API de `ageofempires.com` y `aoe.ms` | **NO-GO** automatizada | NO-GO | NO-GO |
| Descarga manual desde la web oficial | GO | GO (como hoy) | Sin aclarar ([matriz](official_sources_matrix.md)) |
| LibreMatch | GO como documentación (GFDL-1.3; código AGPL, no usar) | NO-GO como servicio | NO-GO |
| ustacode/aoe2-apis | GO como índice (MIT); incompleto | — | — |
| chrae/aoe2kit | GO como documentación (LGPL-3.0, sin copiar código); no replicar sus cabeceras | — | — |
| AoE2 Insights | Referencia de producto | NO-GO | NO-GO |
| aoe2companion | NO-GO | NO-GO | NO-GO |
| aoestats.io | Pendiente (caído) | — | Licencia sin revisar |

## 11. Descarga controlada: resultados
Una partida propia 1v1 Random Map clasificatoria de menos de 30 días, elegida por su dueño junto con el archivo local. Build 188329, `save_version` 68.9. Sin identificadores, nombres, enlaces ni hashes.

| Comprobación | Resultado |
|---|---|
| El archivo local es esa partida | mismos dos `profile_id`, mapa, civilizaciones, resultado y hora de inicio (segundos de diferencia) |
| Vínculo Profile ID → Match ID → identificador | los 16 bytes del servicio aparecen **una sola vez** en la cabecera, después de los bloques de jugador y seguidos de una cadena |
| Formato | gzip (0,9 MB; 6,0 MB descomprimido); sin `Content-Encoding` ni nombre interno |
| Tamaño anunciado y recibido | iguales |
| SHA-256 | calculado antes y después de descomprimir; **el descomprimido es igual al del archivo local** |
| Parser | jugadores, eventos, chat, postgame y metadatos iguales; sin errores |
| Métricas | estado, tablas, conteos, actividad y calibración iguales |
| Web (base temporal) | análisis completo; con los motores experimentales activados, mapa, táctico y producción también respondieron |
| Deduplicación | subir el original después de la copia descargada: detectado como duplicado |
| Participantes, civilizaciones | coinciden. **Los números de civilización difieren** entre servicio y cabecera; los nombres coinciden |
| Resultado | el ganador inferido de la rendición coincide con el del servicio |
| Rating | el del postgame es el **previo** a la partida, y coincide en los dos jugadores |
| Duración | el juego dura ~1,6 veces el tiempo real del servicio, compatible con la velocidad 1,7 más la carga |

El archivo original no cambió (hash, tamaño y fecha). La copia, las bases temporales y las respuestas se borraron.

**GO / NO-GO técnico de la adquisición online:** **GO** para obtener la grabación propia de una partida reciente y analizarla con la cadena actual. No lo convierte en GO de producto: el permiso sigue sin existir (§10). Comprobado con **una** partida 1v1 de un build; no cubre partidas de equipo, otros builds ni grabaciones antiguas.

## 12. Siguiente bloque y cambios propuestos al roadmap (sin aplicar)
**Siguiente bloque recomendado: R2a con identidad de partida, sin red.**
1. Extraer de la cabecera el identificador de 16 bytes (save 68.9). Toca el parser: necesita aprobación. Se valida comparándolo con el del servicio en dos o tres grabaciones más, que habría que autorizar una a una.
2. Historial local versionado sobre el repositorio web: SHA-256 para archivos, identificador para agrupar vistas de una partida, participantes como HMAC, sin reprocesar. Incluye el mínimo de E2 (reanalizar sin sobrescribir), del que R2a depende.
3. Subida múltiple iniciada por el usuario y lista de partidas con resultado, civilización y mapa.

Fuera del bloque: consultas online, descargas, sondeo y cuentas.

**Roadmap:**
1. **V-R2:** «GO técnico para metadatos y grabaciones propias recientes; NO-GO para estado de partida y para uso comercial sin permiso».
2. **R2a:** guardar el identificador desde el principio, para no reprocesar después.
3. **R2b y R2c:** limitarlos al perfil propio, a petición; R2c adquiere en cuanto se sincroniza, porque las grabaciones desaparecen.
4. **Motores analíticos:** ninguna fuente online los adelanta ni los sustituye. V-R2 no cambia el orden de Civilization Intelligence, PI-2 y PI-3.
5. **Contacto con World's Edge:** antes de R2b conviene pedir permiso para usar `/community/` y `getReplayFiles` con el perfil del usuario. El borrador necesita antes la corrección señalada en [proposal_world_edge.md](proposal_world_edge.md).

**Observación aparte:** el mapeo del rating del postgame (`number = player_id-1`), marcado en el código como sin contrastar, coincidió con el servicio en esta partida. Una muestra no basta para cambiar la marca.

## 13. Pendiente y límites
- Compatibilidad, identidad de archivos e identificador: **una** partida 1v1, build 188329. Sin probar en equipos, otros builds ni grabaciones antiguas.
- Segunda comprobación posible, sin consultas automáticas: abrir una partida propia en la web oficial de estadísticas con sesión iniciada y ver si muestra cifras por partida.
- Retención, tope de 10 por modo y contadores: observados en **un** solo perfil muy activo, en un solo momento.
- No consultados: `ageofempires.com`, aoestats, aoe2companion, salas abiertas. No se revisó el texto íntegro de los artículos de soporte.
- Estos endpoints no están documentados por su dueño y pueden cambiar sin aviso.
