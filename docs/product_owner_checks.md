# Comprobaciones pendientes del Product Owner

2026-12-13. En el orden en que desbloquean decisiones. Cada una remite a su protocolo; aquí solo está lo que cambia. Las grabaciones no se envían ni se suben: bastan tus notas y los informes, que no llevan nombres.

**Antes de empezar:** elige las 3 partidas de E2 y **no abras ningún informe suyo**. E1 usa otra partida.

| Orden | Qué | Tiempo | Desbloquea | Protocolo |
|---|---|---|---|---|
| 1 | E1: comprobación en 68.9 | 30 min | Mapa, destinos y contacto en el producto | Abajo |
| 2 | E2: etiquetado a ciegas de 3 partidas | 3 × 30 min | Llamar «útiles» a las 5 sugerencias | [tactical_labeling.md](tactical_labeling.md) |
| 3 | P1-B: cancelaciones | 6 min | Producción y máximo ordenado en 68.9 | [p1_protocolo.md](p1_protocolo.md) §3 |
| 4 | P1-C: rechazos | 4 min | Cuánto fiarse de las unidades estimadas | §4 |
| 5 | P1-D: housed | 4 min | Capacidad de población | §5 |

## E1: comprobación en 68.9
Una partida propia ya terminada que no sea de E2. Sirve la de 35:18, que además permite revisar el `SPECIAL`.

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts\tactical_report.py "<grabación>" --html data\reports\e1_tactico.html
.\.venv\Scripts\python.exe -X utf8 scripts\spatial_report.py "<grabación>" --html data\reports\e1_mapa.html
.\.venv\Scripts\python.exe -X utf8 scripts\game_state_report.py "<grabación>" `
  --catalog data\knowledge\_staging\188329\aoe2techtree-e56728e76b7d-s4-6a4e18228e02 --html data\reports\e1_estado.html
.\.venv\Scripts\python.exe -X utf8 scripts\p1_diagnose.py "<grabación>" --out data\reports\e1_diagnose.md
```

El informe táctico va **sin** `--catalog`: las sugerencias de E1.4 se midieron así, y esa evidencia no vale para la otra configuración.

Anota sí o no, fijado antes de mirar:

| Id | Comprobación | Pasa si |
|---|---|---|
| E1.1 | «Formatos no reconocidos» en el informe táctico | ninguno |
| E1.2 | `SPECIAL` en la sección de formatos del diagnóstico | ya no aparece; si aparece, copia esa sección |
| E1.3 | Centros iniciales y recursos principales frente al replay al minuto 0 | coinciden |
| E1.4 | Las 5 sugerencias: abre el replay en cada una | en al menos 4 hay combate o ataque en los 30 s siguientes |
| E1.5 | Tres producciones del Gantt: ¿ese edificio? | las 3 |
| E1.6 | Capacidad estimada a los 10 y 20 min frente al juego | difiere 10 como mucho |

Desde PI-1, E1.3 puede mirarse también en la web: arranca la API con `RTSLAB_WEB_EXPERIMENTAL=1`, sube la partida y abre «Match map» en Match Review, con el deslizador en 00:00.

```powershell
$env:RTSLAB_WEB_EXPERIMENTAL = "1"; .\run_web.bat
```

Si la API ya estaba abierta, cierra antes su ventana: el modo se lee al arrancar. Una partida subida antes de los motores, o antes de activar el catálogo de esquema 4 (2026-12-14), pide volver a subirla para ver el mapa.

E1 es una **comprobación funcional**: una partida no mide precisión. Si E1.4 falla, no se activa nada y se investiga.

## Prueba funcional del 2026-12-14 (caso de desarrollo)
Partida ranked 1v1 de 70 minutos, Muisca contra Teutons, Arabian Desert, en modo experimental. **No es una evaluación independiente** y ya no sirve para E2.

- **Correcto según el jugador:** TC iniciales, recursos iniciales y bosques, cierres defensivos reconocibles, deslizador, zoom, composición militar acumulada, transición a Boom, plan «Boom + Tech switch» y, razonablemente, apertura y transición del rival.
- **E1:** evidencia **parcial** para E1.3 (centros y recursos iniciales). E1 sigue sin aprobarse: faltan E1.1, E1.2 y E1.4–E1.6.
- **Defectos comunicados y atendidos en PI-1.1:** edificios como cuadrados genéricos, TC adicionales indistinguibles, murallas poco claras, saturación de granjas, selección confundible con alcance, falta de vista cenital, identificadores sin nombre, Champi sin progresión, apertura Champi leída solo como «Archers», consejos genéricos o no comparables de Idle TC e inversión incoherente entre «At a glance» y Economy.
- **Sin resolver:** las reliquias siguen en su posición inicial (se rotula así; la grabación no registra su recogida); el jugador no obtuvo una alternativa estratégica concreta (ver ROADMAP, «Competitive Intelligence»).

**Repetir la prueba:** no hace falta volver a subir la partida; nombres, Strategy, Coach, progresión y categorías del mapa se calculan al leer.

## E2
Sin cambios respecto al protocolo. Si la partida es en Nomad, anótalo: es la primera vez que el laboratorio la admite.

## Entrega
Las tablas rellenas y, si algo falla, el informe correspondiente. Si hace falta abrir una grabación, autoriza **ese archivo** por su nombre.

## R2a: historial en la interfaz
Unos 10 minutos. No desbloquea E1 ni E2. Cierra las ventanas de la API y la web si estaban abiertas y ejecuta `run_web.bat`: la primera apertura migra la base.

Anota sí o no:

| Id | Comprobación | Pasa si |
|---|---|---|
| R2a.1 | Abrir «Historial» antes de subir nada | están tus partidas anteriores; la fecha puede ser desconocida |
| R2a.2 | Elegir 2 o 3 grabaciones 68.9 a la vez y analizarlas | cada archivo termina en «Listo» o «Ya estaba» |
| R2a.3 | Volver a «Historial» | una fila por partida, con fecha; mapa, civilizaciones, resultado y rating como en el juego |
| R2a.4 | Subir los mismos archivos otra vez | todos «Ya estaba» y el total no cambia |
| R2a.5 | «Ver análisis» desde dos filas | abre la partida correcta |
| R2a.6 | Si consigues la grabación de otro jugador de una partida tuya, subirla | la fila pasa a «Grabaciones 2», sin fila nueva |

R2a.6 es la única que puede descubrir algo no probado: si aparece una fila nueva, anótalo. No envíes el archivo.

## Coach 5 (2026-12-15)

Unos 15 minutos. Cierra las ventanas de la API y la web si estaban abiertas, ejecuta `run_web.bat` y abre desde «Historial» partidas ya subidas: no hace falta volver a subirlas. Elige al menos una ganada, una perdida y una corta.

| Id | Comprobación | Pasa si |
|---|---|---|
| C5.1 | Abrir Match Review | se ven las cinco secciones y lo principal se entiende en menos de un minuto |
| C5.2 | Leer cada tarjeta de «What to improve» y abrir «Evidence» | las horas y órdenes coinciden con lo que hiciste |
| C5.3 | Juzgar cada mejora | anota por tarjeta: útil, obvia, equivocada o injusta, y por qué |
| C5.4 | Leer «Practice next» | es algo que podrías intentar en tu próxima partida |
| C5.5 | Revisar las bonificaciones citadas de tu civilización y la rival | son correctas |
| C5.6 | Ver «Key moments» | las etiquetas no se pisan |

C5.3 es la que decide los umbrales: con 3 a 5 partidas anotadas se ajustan las reglas con criterio. No envíes grabaciones; bastan tus notas.

## PI-3a: cancelaciones y órdenes netas (2026-12-15)

Las cancelaciones **no están verificadas en 188329 / 68.9**, así que solo aparecen en modo experimental. En PowerShell, desde la carpeta del proyecto y con la web cerrada: `$env:RTSLAB_WEB_EXPERIMENTAL = "1"; .\run_web.bat`. Después vuelve a subir una partida en la que recuerdes haber cancelado unidades.

| Id | Comprobación | Pasa si |
|---|---|---|
| PI3.1 | Military, panel «Cancellations and net orders» | las unidades canceladas coinciden con las que cancelaste (mismo número; con «≤», el real no lo supera) |
| PI3.2 | Economy, el mismo panel para aldeanos | es coherente con lo que hiciste; los aldeanos pueden salir con «≤» |
| PI3.3 | Línea «N cancel commands recorded; M could not be matched» | anota N y M: M alto en tu build indicaría que la cola reconstruida no sirve ahí |
| PI3.4 | Cerrar y abrir sin la variable | el panel no aparece; quedan los avisos en Military y en el mapa |

Para habilitarlo sin modo experimental hace falta además la partida de control [P1-B](p1_protocolo.md) (unos 6 minutos).

**Desde Game State v4 (2026-12-15)** el panel usa el hueco por unidad: vuelve a subir las partidas (las anteriores piden volver a subirse) y verás menos «≤» y ninguna cancelación ambigua. Lo que decide si sirve en 188329 es P1-B.

**Contraste del 2026-12-15 con una partida de 68.9 (Romans contra Italians, autorizada, solo lectura, base temporal):** PI3.1 pasó para los tres Centurions (pedidos en 32:04, cancelados en 32:14: 3 pedidos, 3 cancelados, «≤ 0» neto, 0 estimados). Se muestran con «≤» porque el mismo jugador tiene otras cancelaciones sin emparejar. PI3.3: 12 cancelaciones del jugador de los Centurions, 6 sin emparejar (todas en un cuartel). La otra parte, 3 cancelaciones de aldeanos, salió ambigua y el panel de Economy las muestra como «≤». No habilita ninguna puerta: es una sola partida. Las 6 cancelaciones sin emparejar de un cuartel las explica la lectura de huecos «por unidad suelta» (SAGE 67.2: 606 de 612 emparejadas frente a 221), no la «por grupo» que usa hoy el motor; P1-B (pasos B7 a B11) lo decide en 68.9 y, de confirmarse, hay un cambio propuesto pendiente de aprobación ([detalle](game_state_engine.md)).

## PI-2: mapa táctico (2026-12-15)

Todo es experimental y no está verificado en 188329. En PowerShell, desde la carpeta del proyecto y con la web cerrada: `$env:RTSLAB_WEB_EXPERIMENTAL = "1"; .\run_web.bat`. Sube una partida de 1 contra 1 (o vuelve a subirla: las filas anteriores piden volver a subirse) y abre Match Review, panel «Match map».

| Id | Comprobación | Pasa si |
|---|---|---|
| PI2.1 | «Moments»: pulsa «Review this moment #1…#5» | el deslizador salta a ese momento, el panel muestra los motivos y las órdenes relacionadas; pulsar una orden la selecciona en el mapa |
| PI2.2 | Con los momentos de revisión, compara con lo que recuerdas | cada momento tiene órdenes del rival cerca y en esa zona; si alguno no te dice nada, anótalo (esto es el E2) |
| PI2.3 | Activa «Hypotheses» y abre una ventana | dice «Hypothesis · not validated» y nunca habla de combate, daño ni resultado |
| PI2.4 | Selecciona el TC inicial del rival | «Targeted by id» solo lista órdenes cuyo objetivo era ese TC; «Destination within 10 tiles» está rotulado «Proximity only · estimated» |
| PI2.5 | Selecciona una construcción | dice que no se puede enlazar por id y solo da el grupo de proximidad |
| PI2.6 | Cierra y abre sin la variable | no existen las capas de contacto, revisión, ventanas ni enlaces; el mapa de destinos sigue |

Capturas sintéticas: [docs/design/pi2](design/pi2/). Anota, para E2, cuántos de los 5 momentos te parecieron relevantes.

## Consolidación UX (2026-12-15)

Todo es experimental. En PowerShell, con la web cerrada: `$env:RTSLAB_WEB_EXPERIMENTAL = "1"; .\run_web.bat`. Sube de nuevo una partida (las filas anteriores piden volver a subirse) y revisa en una pantalla de 1920×1080 o mayor.

| Id | Comprobación | Pasa si |
|---|---|---|
| UX1 | Match map, «Moments» | la banda no crece con muchos eventos; los chips con número abren un listado y se puede elegir cada evento |
| UX2 | Marcadores del mapa | los review moments son `R1`…`R5` y los Town Centers llevan una casa y el nombre del jugador |
| UX3 | Map Replay: Play, 2×/16×, ±30 s, Previous/Next review moment, Expand map | avanza y salta sin mover unidades; al elegir evidencia o mover el slider se pausa |
| UX4 | Military, «Net orders · Experimental» | las líneas totalmente canceladas desaparecen; las parciales muestran pedidas y canceladas; «Show gross orders» devuelve la vista bruta |
| UX5 | «Cancellation details» | está cerrado por defecto y su contenido coincide con tus cancelaciones |
| UX6 | Economy, línea «Villagers: N ordered · M net» | coherente con los aldeanos que pediste y cancelaste |
| UX7 | Anchura | la página usa el ancho disponible en 1080p y 1440p sin desbordar; anota qué panel sigue sin gustarte |

## CAL-1: llegadas estimadas (2026-12-16)
Vuelve a subir la grabación: el análisis anterior queda desactualizado.
| # | Qué revisar | Esperado |
|---|---|---|
| CAL1 | Una partida sin mensajes de llegada, contrastada con su repetición | la llegada real cae dentro del intervalo «estimated arrival between…» y nunca aparece como «reached» |
| CAL2 | Idle TC de esa partida | las edades posteriores a Dark aparecen como estimadas y Dark ya no abarca toda la partida |
| CAL3 | Ajustes del juego | identifica si alguna opción hace que la grabación incluya los mensajes de llegada (dato sin confirmar) |
| CAL4 | Un hallazgo de counter con opciones «available from» | la opción no existía antes de esa hora y la sugerencia tiene sentido |


## Player Performance v1 (2026-12-16)
Vuelve a subir las grabaciones (hasta 50 por tanda): sin análisis vigente no hay aperturas ni hábitos.
| # | Qué revisar en `/performance` | Esperado |
|---|---|---|
| PP1 | Cobertura de la cabecera frente a tu historial | las partidas, victorias y derrotas coinciden; lo excluido se explica |
| PP2 | Tres civilizaciones: aperturas, mapas y rivales | coinciden con lo que recuerdas; ninguna partida repetida |
| PP3 | Un hábito de «What to work on» o «Recurring strengths» | en la mayoría de las partidas señaladas el hallazgo de Match Review tiene sentido |
| PP4 | Primera carga y cambio de filtros | la espera es aceptable |

## Coach 8 (2026-12-16)
Vuelve a subir las grabaciones. Para cada señal, contrasta con la repetición y anota: útil, correcta pero irrelevante, o errónea.
| # | Qué revisar | Esperado |
|---|---|---|
| C8-1 | Una respuesta tardía a una línea rival | la respuesta tenía sentido antes; el texto no presume que viste el ejército |
| C8-2 | Un «sin orden de counter» | ninguna otra parte de tu ejército ya respondía a esa línea |
| C8-3 | Una mejora tardía | convenía antes y la línea seguía en uso |
| C8-4 | Tres líneas «Already ordered» con pocas unidades | decide si una o dos unidades cuentan como respuesta |
| C8-5 | El botón «Show mm:ss–mm:ss», con y sin mapa | lleva al momento correcto |

## Visual 1 (2026-12-16)
Con el zoom del navegador al 100 % y tus partidas.
| # | Qué revisar | Esperado |
|---|---|---|
| V1 | Match Review en tu monitor y con tu escalado de Windows | la primera mejora y la timeline se ven sin desplazar y se leen bien |
| V2 | Timeline de una partida larga o con muchas unidades | las agrupaciones se entienden y el zoom las separa |
| V3 | «Show», marcador y tarjeta; después mover el control de tiempo del mapa | la ventana, la tarjeta y el cursor coinciden |
| V4 | Iconos locales habilitados | escudos, unidades y tecnologías se distinguen a su tamaño |
| V5 | «Compact» | aporta densidad sin costar legibilidad |

## Visual 2 (2026-12-16)
Las capas del mapa necesitan la API en modo experimental.
| # | Qué revisar | Esperado |
|---|---|---|
| V2-1 | Pestaña Tactical Map sin modo experimental | dice qué capas bloquea la Capability Gate |
| V2-2 | Lo mismo con el modo experimental | el mapa conserva sus controles |
| V2-3 | «View on map» desde una ventana y «Back to review» | mismo intervalo en los dos sitios |
| V2-4 | «Key moments to review» en una partida con ventaja de edad | los momentos merecen mirarse y no parecen recomendaciones |
| V2-5 | «Coach coverage» sin mejoras | se entiende por qué no hay recomendaciones |
| V2-6 | Data Coverage | se entiende qué falta y ocupa poco |

V3 de Visual 1 se comprueba ahora entre Match Review y Tactical Map.

## Core KPI 1 (2026-12-17)

| # | Comprobación | Resultado esperado |
|---|---|---|
| CK1-1 | Sesión S3 (y S2, S1) con [idle_tc_validation.md](idle_tc_validation.md): hoja, `run` y `aggregate` | Los comandos funcionan con tu grabación y el informe nombra cada paso de tu hoja |
| CK1-2 | ¿Un paso de la hoja resulta difícil de observar o ambiguo? | Anótalo: se simplifica antes de la segunda ronda |
| CK1-3 | Tiempo real de cada sesión | Cabe en lo estimado (25, 25, 20 y 12 min) |

## Coach 9 (2026-12-17)

| # | Comprobación | Resultado esperado |
|---|---|---|
| C9-1 | Partida propia con un counter ordenado antes de la amenaza y sin la mejora de la línea (Spearman frente a Knight, o Skirmisher frente a Archer): volver a subir y abrir Match Review | Aparece un Key moment to review con la mejora que no tiene orden registrada, sin presentarse como error |
| C9-2 | Partida con la mejora ordenada a tiempo | Aparece como fortaleza y no como momento a revisar |
| C9-3 | Partida sin esos matchups | Nada nuevo: el Coach no cambia |
| C9-4 | El texto de los momentos nuevos (reutiliza los de las mejoras de línea) | ¿Se entiende sin sugerir que hubo un error confirmado? Anota cuáles confunden |

## Visual 3 (2026-12-17)

| # | Comprobación | Resultado esperado |
|---|---|---|
| V3-1 | Tactical Map de una partida con mapa: ampliar a 2× y a 4× | Más detalle (recursos, edificios, granjas, murallas y puertas) sin amontonarse; la clave plegable explica las acciones; el aviso de destinos sigue visible |
| V3-2 | Economy: Economic technology timings con dos jugadores | Órdenes y diferencias claras; «No order recorded» y la nota de disponibilidad se entienden |
| V3-3 | Pestaña Macro | Idle TC y Town Centers primero, órdenes de aldeanos después, Commands per minute al final |
| V3-4 | 1080p y 1440p | Sin desbordamiento horizontal ni cortes en las tres pantallas |

## Coach 10 (2026-12-18)

| # | Comprobación | Resultado esperado |
|---|---|---|
| C10-1 | Volver a subir una partida propia con Spearmen (o Skirmishers) ordenados antes de la presión del rival y la mejora de la línea ordenada tarde | Aparece «Counter upgrade timing» como Key moment to review con el intervalo; abre en el inicio de la ventana |
| C10-2 | Partida con la mejora ordenada poco después de la presión | No aparece el momento |
| C10-3 | ¿El texto se entiende sin sugerir un error confirmado ni una causa de la derrota? | Anota las frases que confundan |
| C10-4 | Rendimiento del jugador | No aparece ningún hábito nuevo del Coach 10 |
| MDQ-1 | Macro: ¿se ve el CPM y el gráfico de aldeanos sin desplegar nada, y el total de Town Centers aparece una vez por jugador? | Anota lo que falte o confunda |
| MDQ-2 | Economy: ¿las diferencias en mm:ss y los dos paneles de tecnologías se leen bien? | Anota las tecnologías que esperabas ver en el otro panel |
| MDQ-3 | ¿Las órdenes de Town Center por edad coinciden con lo que construiste? | Anota las diferencias (son órdenes, no TC terminados) |
| CK2-1 | Reutiliza Core KPI 1 (`docs/idle_tc_validation.md`) con una partida en la que construyas un 2.º TC tras Castle: ¿Dark y Feudal siguen siendo comparables y el Idle por TC de Castle tiene sentido? | Anota la partida y lo que no cuadre |
| CK2-2 | Macro: la columna «Town Centers identified (from orders)» ¿coincide con los TC que ya habías usado en cada edad? | Anota las diferencias (son órdenes, no edificios activos) |
| CK2-3 | Vuelve a subir una partida guardada con Idle TC v3 | Debe aparecer «stale» hasta que se reanalice |
