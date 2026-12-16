# Full Game State Discovery: ¿hay una vía para obtener estado real de partidas terminadas? (2026-12-15)

**No es asesoría legal. Investigación de código y documentación públicos; no se instaló ni ejecutó código de terceros, no se conectó ninguna interfaz y no se envió ningún mensaje.** Complementa, sin repetirlos, [online_sources_vr2.md](online_sources_vr2.md), [game_state_engine.md](game_state_engine.md) y [licensing.md](licensing.md). No reabre el detector SYNC.

**Grados:** **[V]** leído hoy en el código, la documentación o los datos publicados · **[T]** afirmado por un tercero, sin comprobar · **[H]** inferencia mía.

## 1. Respuesta corta
1. **Hoy no existe ninguna vía utilizable para obtener el estado de la partida que sube un usuario.** Los motores actuales siguen siendo la única fuente del producto.
2. **La novedad relevante es `librematch/genie`**: un motor determinista que reproduce grabaciones sin el juego. Es la única alternativa que podría dar todo el estado, en servidor y sin CaptureAge. Todavía no sirve: un solo build (158041, anterior a los nuestros), 2,8 % de partidas completadas en su propio banco de pruebas, sin salida de estado estable, AGPL/GPL y derivado de ingeniería inversa del ejecutable.
3. **SAGE es la mejor verdad de campo gratuita** para validar nuestros motores, no una fuente para las partidas del usuario.
4. **La vía sostenible pasa por permiso**, no por tecnología: CaptureAge y World's Edge. El dataset SAGE declara permiso escrito de CaptureAge y verbal de un representante de Microsoft para su investigación [T], así que pedirlo no es inaudito.
5. **Aviso para el plan comercial** (ya recogido en `licensing.md`, ahora con texto leído): las reglas de contenido de Microsoft (fechadas en enero de 2015) limitan el uso a no comercial, excluyen sitios con suscripción y prohíben la ingeniería inversa para acceder a los assets [V: [reglas](https://www.xbox.com/en-US/developers/rules)]. Cómo se aplican a un servicio que solo procesa grabaciones del usuario es una cuestión jurídica abierta.

## 2. Qué dato daría cada alternativa
«Motor» = está en la memoria de la simulación, sin salida estable. «Mostrado» = se ve en pantalla, sin exportación.

| Dato | genie | CaptureAge (app) | gRPC del juego | Datos SAGE (offline) | API comunitaria | Nuestros motores |
|---|---|---|---|---|---|---|
| Bajas | Motor | Mostrado | Sí (`EntityKilled`) | Sí (`death`) | No | No |
| Atacante y víctima | Motor | No documentado | Sí (`id`, `killerId`) | Eventos con dos entidades; semántica sin verificar [H] | No | No |
| Daño | Motor | No documentado | No hay evento; habría que derivarlo del estado [H] | Evento `damage` sin columna de cantidad; `hp` por entidad | No | No |
| Posiciones | Motor | Mostrado | Sí (estado) | Sí (1 s / 60 s) | No | Solo de órdenes |
| Edificios destruidos | Motor | Mostrado | Sí (estado) | Sí (`deletionTime`) | No | **No** |
| Recursos | Motor | Mostrado | Sí (estado) | Sí | No | Solo gasto ordenado |
| Población | Motor | No documentado | Sí (estado) | Sí | No | Capacidad estimada |
| Producción completada | Motor | Mostrado (entrenados) | Sí (estado) | Sí (creación de entidades) | No | Estimada |

En las 10 partidas SAGE ya estudiadas hay 24 554 muertes y 12 386 eventos de daño ([sage_s2b.md](sage_s2b.md)). Que haya menos daños que muertes indica que la tabla de daño **no es completa o no es por golpe**: no usarla sin validarla [H].

## 3. Matriz GO / NO-GO
| Alternativa | Viabilidad técnica | Comercial y licencia | Cómputo | Builds | Dependencia | Veredicto |
|---|---|---|---|---|---|---|
| **genie** como motor de estado | Inmadura | AGPL-3.0 (motor) y GPL-3.0 (formatos); ingeniería inversa; exige el DAT del juego | CPU sin GUI; ver §4.1 | Solo 158041 | Proyecto joven de terceros; el DAT sale de un depot de Steam | **NO-GO** integrar · **GO vigilar** |
| **CaptureAge**, automatizado | Sin API ni exportación documentada | Términos: uso personal no comercial; prohíben ingeniería inversa y sortear limitaciones | GUI y juego instalado | Lo mantiene su equipo | Total | **NO-GO** |
| **CaptureAge**, acuerdo o exportación autorizada | Desconocida hasta preguntar | Requiere permiso escrito | Desconocido | — | Total | **GO contactar** |
| **SAGE**, validación offline | Probada (S0–S2c) | Datos CC0 salvo cadenas; derivados de CaptureAge: revisar antes de uso comercial | Bajo | 175278 (y 56005) | Dataset estático de investigación | **GO** (ya en uso) |
| **SAGE** como proveedor para partidas del usuario | No: no publica extractor de `.aoe2record` | — | — | — | — | **NO-GO** |
| **SAGE**, colaboración | Alta: mismo interés, código MIT | Acordar procedencia | — | — | Personas | **GO contactar** |
| **gRPC del juego** | Existe: lo usa CaptureAge | No es una API pública; documentado por ingeniería inversa; el cliente de LibreMatch incluye certificados y claves | Juego en marcha en Windows | Cambia sin aviso | World's Edge | **NO-GO** (decisión 7) |
| **LibreMatch**, colaboración | Documentación y motor | AGPL: no incorporar código | — | — | Voluntarios | **GO contactar** |
| **API oficial o comunitaria** | Sin estado (V-R2) | Sin permiso de producto | — | — | — | **NO-GO** para estado |
| **World's Edge**, permiso o API | Desconocida | Es quien puede autorizar | — | — | Total | **GO contactar** |
| **Scripts XS / RMS** | El script debe ir en el mapa al jugarse [H] | — | — | — | — | **NO-GO** para ranked |
| **Otros visores y parsers** | Comandos y estado inicial | MIT o GPL | Bajo | Varía | — | **NO-GO** como fuente de estado |

## 4. Evidencia por alternativa

### 4.1 librematch/genie
Fuente: [repositorio](https://github.com/librematch/genie), [NOTICE](https://github.com/librematch/genie/blob/HEAD/NOTICE), [DEBUGGING](https://github.com/librematch/genie/blob/HEAD/docs/DEBUGGING.md), [banco de pruebas](https://github.com/librematch/genie-progress) [V].

- **Qué es:** biblioteca en Rust que reimplementa el motor, con 19 sistemas y un mundo completo (jugadores, objetos, mapa, combate). Creado el 2026-10-15; 14 estrellas.
- **Builds:** reproduce **solo 158041** y necesita el `empires2_x2_p1.dat` de ese build (depot de Steam 20295388). Nuestras grabaciones son 175278 y 188329: **no las lee**.
- **Madurez:** en el último informe completado (2026-11-12, 1 000 grabaciones de su build) hay 28 completas (25 con todos los puntos de control coincidentes), 533 con divergencia y 423 paradas por mecánicas sin modelar. El avance mediano es el 20 % de la partida.
- **Estado disponible:** está en `genie-core`, que su README declara «not a stable API»; la fachada estable que anuncia no está en el árbol. No hay exportación.
- **Rendimiento:** mediana de 5,6 s por partida completada (máximo 53 s) y unas 1 200–1 500 actualizaciones por segundo, por núcleo, con 16 en paralelo. Una partida larga completa costaría del orden de decenas de segundos de CPU [H].
- **Licencia:** motor y herramientas AGPL-3.0, formatos GPL-3.0. Ofrecen licencia separada a los desarrolladores del juego. La AGPL obliga a ofrecer el código de las versiones modificadas a quien las use por red; si basta con ejecutarlo como proceso aparte es una cuestión jurídica, no la doy por resuelta.
- **Origen:** documenta las rutinas portadas con direcciones del descompilador y genera tablas «from build 158041's symbol table»: es ingeniería inversa del ejecutable. Para un producto comercial es el mayor riesgo.

**Qué tendría que cambiar para reconsiderarlo** (todo a la vez): soporta el build vigente y sigue los parches en semanas; ≥ 95 % de un corpus 1v1 representativo llega al final con puntos de control coincidentes; publica una API o exportación estable; base legal para el DAT en servidor y respuesta de Microsoft sobre uso comercial; coincide con SAGE en una muestra nuestra.

### 4.2 CaptureAge
Fuente: [estadísticas](https://captureage.com/cade/docs/cade-latest/match-statistics), [grabaciones](https://captureage.com/cade/docs/cade-latest/caderecs), [términos](https://captureage.com/terms) (2021-08-12), [ficha oficial](https://www.ageofempires.com/games/aoeiide/capture-age/) [V].

- Muestra puntuación, bajas y muertes, recursos, tecnología, sociedad (unidades entrenadas, castillos) y APM. Las páginas leídas **no documentan** API, SDK, plugins ni exportación.
- `.caderec` guarda el estado y se ve sin el juego en marcha, pero exige el juego instalado y la interfaz; generarlos es función Pro. No hay especificación publicada.
- Términos: uso «personal, non-commercial»; prohíben ingeniería inversa, «work around any technical limitations» y ofrecer la aplicación a terceros. No mencionan API ni extracción de datos.
- `captureage.nolt.io/98` respondió **403** a la lectura automática: **no sé qué pide ni qué contestaron**. Hay que abrirla en un navegador.
- Contacto publicado: support@captureage.com o su Discord.

### 4.3 gRPC del juego (documentación de LibreMatch)
Fuente: [wiki, API gRPC](https://github.com/librematch/wiki/tree/HEAD/src/grpc), [delta-play-replay](https://github.com/librematch/delta-play-replay) [V].

- **Existencia técnica:** al reproducir una grabación, el juego expone el servicio `CadeRemote`: flujo de cambios de estado, comandos y eventos (`EntityKilled` con víctima y atacante, mercado, tributo, chat, aviso de combate). No hay evento de daño.
- **Autorización:** ninguna. La definición se obtuvo por ingeniería inversa del formato `.caderec`; el repositorio del cliente incluye certificados y claves para conectarse. **No los descargué ni se usarán.** Que CaptureAge lo use es fruto de su propia relación con el estudio, no un permiso para terceros.
- `delta-play-replay` es un proyecto de afición (AGPL-3.0), sin cambios desde septiembre de 2024.

### 4.4 SAGE
Fuente: [código](https://github.com/Siewart/sage) (MIT), [dataset](https://huggingface.co/datasets/Siewart/sage) (CC0 salvo cadenas; revisión 2026-10-12), artículo en INLG 2026 [V].

- El código publicado **consume** datos exportados; su `gamestate-extractor.ts` resume el dataset, no lee grabaciones. La cadena `.aoe2record → .caderec → Arrow` pasa por CaptureAge y no está publicada; declaran un éxito del 80–90 % [T].
- `may2026`: 1v1 ranked, build 175278, con grabación, `.caderec` y tablas a 1 s y 60 s (recursos, población, entidades con posición y `hp`, colas, eventos). Es exactamente la verdad de campo para órdenes netas y producción. Descargar más muestras requiere tu autorización.
- La ficha declara «written permission from CaptureAge and verbal permission from a Microsoft representative» [T]. Ese permiso es suyo; no nos cubre.
- Colaboración posible: ellos ponen estado y experiencia de extracción; nosotros, análisis de comandos, evaluación de errores y un caso de uso de coaching. Contacto: issues del repositorio, discusiones de Hugging Face o su Discord.

## 5. Cómo encajaría un futuro Game State Provider (sin implementarlo)
No se crea ninguna interfaz ahora: no hay proveedor real contra el que diseñarla. Cuando lo haya, encaja en piezas que ya existen:
- Sería **otra fuente**, no un sustituto: los motores actuales siguen calculando siempre y son el resultado cuando el proveedor falta o falla.
- Se ejecutaría **aislado**, como los motores actuales (subproceso con límites de tiempo y memoria) o como servicio aparte si la licencia lo exige.
- Se activaría por **par (proveedor, build)** con Capability Gates, tras validarlo contra verdad de campo.
- Sus valores llevarían **procedencia propia** (proveedor y versión). Estado simulado por un tercero no es `observed`: decidir su nivel de evidencia antes de mostrarlo.
- Su versión formaría parte de la identidad del resultado, para recalcular cuando cambie.

## 6. Siguientes pasos propuestos (ninguno hecho)
1. Revisar y enviar, si quieres, los borradores privados de contacto (`research/_private/`). Orden sugerido: SAGE (bajo riesgo, respuesta probable), CaptureAge, World's Edge, LibreMatch.
2. Abrir `captureage.nolt.io/98` en tu navegador y pegarme el texto.
3. Volver a mirar genie cuando anuncie soporte de un build reciente (su banco de pruebas publica JSON estables).
4. Seguir con lo que sí controlamos: órdenes netas de cancelaciones y su validación en 68.9.
