# C2b.5 · Backlog de estabilización (tras la prueba real de C2b.4)

Estado (2026-12-12): **C2b.5a integrada** (`1b40afc`, Codex `gpt-6-luna` medium): #1, #4, #5 (solo la presentación del `amount` total), #8, #9 (con el límite de nombres), #10, #11 y #12. **C2b.5b integrada** (`c4a3730`): #2, #3, #6 y #7. **GS-T nivel 2 integrado** (`8632dfc`, Codex `gpt-6.2-sol` medium): #13 y #14. El resto está registrado y sin autorizar. Se conserva el diseño Obsidian: no es un rediseño.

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

## P2 · Menores

| # | Pestaña | Hallazgo | Nota |
|---|---|---|---|
| 15 | Global | Identificadores en crudo en las reservas: `unit_9004` y `signalMessage`, que solo sustituye `_`. | Hace falta una reserva legible («Unknown unit») y mensajes de catálogo para las señales de S1. |
| 16 | Global | En las partidas por equipos, el selector de participante ocupa mucho espacio antes de las pestañas. | Compactarlo, sin rediseñar la cabecera. |
| 17 | Global | La portada y Ajustes siguen en español. | English-first (decisión 64). |
| 18 | Pruebas | Las e2e arrancan Next con Webpack porque Turbopack agotaba el tiempo en el entorno de Codex. | Revisar si se puede volver a Turbopack. `run_web.bat` no cambia. |
| 19 | Pruebas | Siguen pospuestas las auditorías de ultrawide, 4K, tablet y móvil. | Por decisión del usuario del 2026-12-11. |

## Prioridad elevada · Progresión de las líneas militares (#13 y #14)

Subida de P2 a P1 por decisión del usuario (2026-12-11). Estudio: `docs/technology_progression.md`.
- **#13.** Representar la progresión de órdenes tecnológicas de cada línea (Militia → Man-at-Arms → Long Swordsman → Two-Handed Swordsman), distinguiendo cuatro niveles: línea base de producción, progresión de órdenes, estado estimado y estado confirmado. La interfaz nunca afirma que una mejora se completó. Se representa primero el nivel 2 (órdenes), sin reconstrucción.
- **#14.** Agrupar la composición militar por línea y mostrar la lectura de Strategy («Militia line · upgrades ordered») con la progresión. Necesita que la API entregue la línea, el paso y los nombres (K1: `line_root`, `upgrade_tech`): es un cambio de contrato (no incluido en C2b.5b; requiere aprobación).
- **Technology State Engine:** componente futuro del Game State Engine (estados estimado y confirmado). Sin implementar.
- **Resuelto (2026-12-12, `8632dfc`):** nivel 2 de #13 y #14. Interpretación de #14 aprobada por el usuario: Military muestra la progresión y las órdenes de cada línea, sin duplicar el panel de Strategy ni modificar S1.

## Feedback adicional (segunda revisión de la versión integrada, 2026-12-11)

El usuario valora especialmente **Investment by age** y quiere darle más protagonismo. Se registra para la próxima estabilización; no es parte de C2b.5a.

| # | Pestaña | Hallazgo | Capa | Aceptación propuesta |
|---|---|---|---|---|
| 20 | Military y Economy | Dar protagonismo a «Investment by age»: la inversión militar por edad como comparación directa entre jugadores, con un selector de edad para Food, Wood, Gold y Stone, y el mismo concepto en Economy donde aporte valor. | web; API si falta algún dato | Comparación directa por edad entre los dos jugadores, selector de edad con los cuatro recursos, sin duplicar tablas ni gráficos, y con «estimated» visible. **No se comparan edades como si ambos jugadores hubiesen permanecido el mismo tiempo en ellas:** cada edad muestra su duración por jugador (o su llegada), o una advertencia cuando difiera. Todo sigue siendo inversión nominal. |
| 21 | Performance | «Town Center detail» muestra el mismo número de TC en todas las edades. Puede repetir el total de la partida en lugar de su evolución temporal. | por diagnosticar (web o datos) | Diagnóstico primero: ¿el dato por edad existe en el contrato o la web repite el total? Si no existe, la tabla muestra «—» por edad, no un valor repetido. |
| 22 | Performance | «Command totals by action» muestra identificadores técnicos. | web (mensajes) | Cada acción con un nombre comprensible en el catálogo `en.ts`; las no mapeadas, con una reserva legible y no con el identificador. |
| 23 | Global | Las tablas acumulativas extensas deben ser detalles opcionales. | web | Plegadas por defecto; el contenido principal sigue respondiendo a la pregunta del jugador sin ellas. |
| 24 | Strategy | Revisar la agrupación temporal del Build order. | web | Revisión primero; el cambio, si procede, se especifica aparte. |
| 25 | Futuro | **Investment by age** como fuente de características para Player Intelligence y Machine Learning. | — | Solo registro. No se amplían motores ni se implementan modelos de ML. Si se usa, requiere aprobación previa y la validación de `aoe2-data-validation`. |

## Limitaciones tras C2b.5b

- **#2:** si la partida acaba antes de Feudal se lee «Insufficient signals», sin aviso de final temprano.
- **#3:** los Skirmishers de refuerzo sin Spearmen no generan etiqueta.
- **#7:** el motivo de «Practise next» es general; no identifica la regla sin datos.
- Precisión estratégica sin validar con partidas reales etiquetadas; cobertura visual parcial de los mensajes nuevos.

## Limitaciones tras GS-T nivel 2

- Órdenes observadas; línea y paso reconstruidos; ninguna tecnología se estima ni se confirma como completada.
- Validación con el catálogo real y con partidas reales pendiente.
- Tecnologías gratuitas y bonificaciones requieren K2. «Not ordered» no implica que la tecnología no esté disponible ni que haya un error del jugador.
- Cancelaciones y rechazos no se distinguen. El resto, en `docs/TECHNICAL_STATE.md` («Progression Engine»).
- No se requiere reprocesar partidas existentes.

## Orden propuesto de ejecución

1. **C2b.5a (solo web, sin cambios de algoritmo; autorizada):** #1, #4, #5, #8, #9, #10, #11 y #12. Todos son defectos de presentación o de mensajes. Quedan fuera de 5a el #15 (identificadores de reserva y señales de S1) y los nombres que el payload no trae.
2. **C2b.5b (integrada):** #2 y #3 en S1, y #6 y #7 en el motor de revisión, versionados y probados con fixtures. La validación con partidas reales etiquetadas sigue pendiente (decisión 77).
3. **Progresión tecnológica (#13 y #14, integrada):** nivel 2 de órdenes, contrato 5. Pendiente la validación funcional con una partida analizada. El Technology State Engine es posterior.
3b. **Investment by age (#20) y el resto del feedback adicional (#21 a #24).**
4. **Menores:** #16 a #19, cuando convenga.
