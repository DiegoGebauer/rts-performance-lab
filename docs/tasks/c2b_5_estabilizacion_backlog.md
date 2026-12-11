# C2b.5 · Backlog de estabilización (tras la prueba real de C2b.4)

Estado: **registrado, sin implementar.** Nada de esto se ejecuta sin un encargo aprobado. Se conserva el diseño Obsidian: no es un rediseño.

Origen: prueba personal del usuario con una partida real 1v1, el 2026-12-11. El usuario aprobó la dirección visual Obsidian, la distribución, el ancho del contenido y la navegación en cinco pestañas. Este documento no incluye valores, nombres ni identificadores de esa partida. Para reproducir cada hallazgo, construye un fixture sintético equivalente.

Las prioridades ordenan por impacto en el jugador:
- **P0:** induce a error, porque muestra un número o una afirmación incorrectos o engañosos.
- **P1:** resta utilidad o claridad al entrenamiento.
- **P2:** mejora o estudio.

Cada entrada indica la capa afectada y si necesita aprobación por tocar un algoritmo (AGENTS.md, decisión 77 para S1).

## P0 · Induce a error

| # | Pestaña | Hallazgo | Diagnóstico inicial (lectura de código, sin ejecutar) | Capa | Aceptación propuesta |
|---|---|---|---|---|---|
| 1 | Economy | Las categorías de «Where it went» no suman el total nominal. La diferencia coincide con la inversión militar nominal. | Es una **exclusión intencional sin avisar**, y por tanto un defecto de presentación. `web/components/obsidian/economy.tsx` filtra `military_unit` de las filas de categoría, pero el total sí la incluye. El motor I1 no está implicado. | web | Las filas visibles cuadran con el total: aparece «Military units» con un enlace a Military, o una fila de conciliación explícita. Una prueba unitaria comprueba que la suma de categorías iguala el total con cobertura completa. |
| 2 | Strategy | Las ventanas temporales de S1 superan la duración real de la partida. | S1 no recibe la duración de la partida y calcula las ventanas con sus parámetros fijos. | motor S1 (`src/rtslab/analysis/strategy*`) y API | Ninguna ventana supera la duración. S1 distingue entre «Insufficient signals» y una ventana de observación demasiado corta (estado o motivo nuevo, versionado). Las clasificaciones siguen siendo experimentales. **Requiere aprobación (cambio de algoritmo).** |
| 3 | Strategy | Las órdenes de Militia no deben leerse como un Drush ofensivo confirmado. | Hay que revisar la regla de apertura y su texto: una orden de Militia es una orden, no una intención confirmada. | motor S1 y mensajes | El texto describe órdenes («Militia ordered in Dark Age»), nunca «Drush» confirmado. Si la etiqueta se mantiene, va como lectura experimental con sus señales en contra. Se valida con fixtures. **Requiere aprobación si cambia la regla.** |
| 4 | Performance | Las órdenes de aldeanos no deben llamarse producción efectiva. | Hay que auditar los textos de Performance, Match Review y del catálogo `en.ts`. | web (mensajes) | Ningún texto dice «produced», «production» ni «trained» para órdenes. El catálogo usa «Villagers ordered» o «Villager orders», y una prueba unitaria lo comprueba sobre el catálogo. |
| 5 | Military | La estimación principal debe ser el `amount` total. La interpretación alternativa debe quedar identificada en el detalle. | Hay que revisar qué interpretación muestra cada vista (I1 `principal`/`alternative`) y cómo se etiqueta. | web; API si falta el dato | La cifra principal usa el `amount` total (E6/SAGE S2c). La alternativa solo aparece en el detalle, con su nombre y su evidencia. |

## P1 · Utilidad y claridad

| # | Pestaña | Hallazgo | Diagnóstico inicial | Capa | Aceptación propuesta |
|---|---|---|---|---|---|
| 6 | Match Review | Los hallazgos de Archers frente a Militia line en Feudal y en Castle son redundantes. | El motor de revisión emite un hallazgo por edad para el mismo par de líneas. La selección no agrupa por par. | motor de revisión (`src/rtslab/analysis/review*`) | El mismo par de líneas genera un único hallazgo que cita las edades afectadas, o la selección deduplica por par. La regla y la selección se versionan. **Requiere aprobación (cambio de algoritmo).** |
| 7 | Match Review | No aparecen recomendaciones concretas en esta partida. | Hay que revisar la priorización y la cobertura de las recomendaciones del motor (C2b.1), sin inventar acciones. Puede ser correcto que no haya ninguna. | motor de revisión y web | Si no hay recomendaciones, la vista explica por qué en una línea («No finding met the conditions for a practice item»). La cobertura se revisa con fixtures. No se añade ninguna acción sin una regla con evidencia. |
| 8 | Match Review | Construcción gramatical «You's». | Las plantillas `${name}’s` de `web/lib/messages/en.ts` (por ejemplo `recorderMessage` y el mensaje de counters) no contemplan «You». | web (mensajes) | Una función de posesivo devuelve «your» o «Your» para el jugador propio. Hay prueba unitaria. |
| 9 | Military | «Counters and availability» muestra «Unit #N» y «technology #N» como información principal. | `availabilityMessage` en `en.ts` formatea identificadores sin resolver su nombre. | web y API (nombres del catálogo) | Se muestran el nombre de la unidad y de la tecnología del catálogo, y el identificador queda como reserva secundaria. |
| 10 | Military | Faltan los iconos de tecnologías. | Es una regresión desde Alpha 0.2/R1: las vistas Obsidian no usan `LocalIcon` para tecnologías. | web | Las mejoras y tecnologías muestran su icono local cuando está disponible, y una reserva textual cuando no. |
| 11 | Performance | Falta el promedio de comandos por minuto como dato visible. | Existe en una tabla plegada (`performance.tsx`). Streamlit lo mostraba como «No es eAPM». | web | El promedio aparece junto al gráfico «Activity», con la aclaración «Not eAPM». |
| 12 | Performance | Mejorar la presentación temporal del Idle TC. | Hoy se muestra una tabla por edad en TC-segundos. | web; API si hace falta una serie | Una representación temporal (por edad o marcada en la línea de tiempo) que conserve «TC-seconds» y la evidencia «estimated». No se muestra como tiempo real de inactividad. |

## P2 · Estudio y menores

| # | Pestaña | Hallazgo | Nota |
|---|---|---|---|
| 13 | Military | Representar la progresión de mejoras de cada línea militar. | Muestra las mejoras **ordenadas**, nunca completadas. Necesita la relación de líneas del catálogo (`line_root`, `upgrade_tech`) expuesta por la API. Primero hay que diseñarla. |
| 14 | Military | Agrupar la composición por línea. | Pendiente desde C2b.4: la API no entrega la línea. Va con el #13. |
| 15 | Global | Identificadores en crudo en las reservas: `unit_9004` y `signalMessage`, que solo sustituye `_`. | Hace falta una reserva legible («Unknown unit») y mensajes de catálogo para las señales de S1. |
| 16 | Global | En las partidas por equipos, el selector de participante ocupa mucho espacio antes de las pestañas. | Compactarlo, sin rediseñar la cabecera. |
| 17 | Global | La portada y Ajustes siguen en español. | English-first (decisión 64). |
| 18 | Pruebas | Las e2e arrancan Next con Webpack porque Turbopack agotaba el tiempo en el entorno de Codex. | Revisar si se puede volver a Turbopack. `run_web.bat` no cambia. |
| 19 | Pruebas | Siguen pospuestas las auditorías de ultrawide, 4K, tablet y móvil. | Por decisión del usuario del 2026-12-11. |

## Orden propuesto de ejecución

1. **C2b.5a (solo web, sin cambios de algoritmo):** #1, #4, #5, #8, #9, #10, #11 y #15. Todos son defectos de presentación o de mensajes. Es un encargo acotado y verificable con fixtures sintéticos.
2. **C2b.5b (motores, con aprobación):** #2 y #3 en S1, y #6 y #7 en el motor de revisión. Necesitan versionar el algoritmo y probarlo con fixtures. La validación con partidas reales etiquetadas sigue pendiente (decisión 77).
3. **C2b.5c (estudio):** #12, #13 y #14. Primero se diseñan; después se implementan.
4. **Menores:** #16 a #19, cuando convenga.
