# Sistema de diseño de la UI

## Vigente: web Obsidian (Visual 1, 2026-12-16)
- **Color:** fondo `#13171d`, superficie `#1a1f27`, realce `#222833`, línea `#2d3541`, texto `#e7eaef`, atenuado `#9ba5b4`; colores de jugador y de recursos del juego. Un solo acento, ámbar `#f0a35e`, para **tiempo**: edades, ventanas de revisión, pestaña activa y «Practice next». El color nunca va solo.
- **Tipografía** del sistema: `Palatino Linotype` en marca, títulos de página, civilizaciones y edades; `Bahnschrift` en el resto, con cifras tabulares. 14 px de base, 12 px mínimo, sin texto escalado dentro de SVG.
- **Densidad:** «Comfortable» y «Compact» (13 px), recordada en el navegador.
- **Anchos:** diseñado para 1920×1080 y 2560×1440 y comprobado a 1536×864 (1080p con escalado 125 %), 1280×720 y 390 px. Al ensanchar caben más bloques; el texto no crece.
- **Timeline:** el rival va en espejo respecto a la regla de tiempo. Las bandas de edad empiezan solo en una llegada observada. Todo lo demás son órdenes; no se dibujan duraciones ni finalizaciones. Cada ficha lleva el icono (o las iniciales) y `×n` unidades **ordenadas**; las órdenes cercanas se suman en una ficha apilada, con una marca por orden en su instante. Las fichas no se pisan. Los hallazgos sobre el mismo intervalo comparten número, y su trazo es discontinuo si la ventana es estimada.
- **Paneles:** cada uno mide lo que su contenido; no se estiran a la altura del vecino.
- **Evidencia:** si un bloque entero comparte evidencia, se indica en su cabecera; si difiere, por fila.
- Antes y después: [design/visual1](design/visual1/README.md).

## Histórico: boceto v2 para Streamlit (aprobado el 2026-12-09)
Las reglas de «Veracidad» de abajo siguen vigentes; tokens, anchos y pantallas ya no.

Contexto compartido por Claude y Codex. Boceto: `docs/design/ui_mockup.html` (datos ficticios; la barra superior muestra tamaño y escala de la ventana). Versión anterior: `ui_mockup_v1.html`. Referencias aportadas: `docs/design/chatgpt/`. Diagnóstico: `docs/ux_review.md`.

## Para quién y para qué
Jugador de AoE2 DE que revisa una partida terminada: qué pidió cada jugador y cuándo, en qué se diferencian y qué no se puede saber. Muestra diferencias; no afirma causas ni aconseja.

## Evaluación de las referencias
| Referencia | Se toma | Se descarta |
|---|---|---|
| A · Obsidian & Ember | Fondo, superficies, ámbar como acento; Idle TC y Housed con sitio propio | Fila de 4 tarjetas, "Dónde revisar tu partida" (sugiere diagnóstico y repite cifras), ancho máximo de 1540 px |
| B · Emerald & Bronze | Nada estructural | Columna lateral de tarjetas casi vacías; el verde se lee como "bien" |
| C · Midnight & Electric | El tiempo primero, a todo el ancho | Gráficos que crecen con el ancho (texto y puntos gigantes), órdenes como puntos sin icono |

**Decisión:** identidad de A + protagonismo temporal de C. El distintivo propio es el **timeline enfrentado** con los escudos de edad del juego como hitos.

Enfoques técnicos: Streamlit + HTML propio + Altair (elegido); componente JavaScript (segunda pila, para una futura migración); solo CSS (seguiría siendo un panel de tarjetas).

## Tokens
| Uso | Valor |
|---|---|
| Fondo / superficie / línea | `#101317` / `#1c222b` / `#2c343f` |
| Texto / atenuado | `#e6edf2` / `#9fb0bd` |
| Ámbar: edades, estructura temporal, sección activa | `#f0a35e` |
| Tú | `#16afc0` |
| Rival (solo duelo confirmado) | `#d9505f` |
| Otros participantes, en orden de número | `#c98a0a` `#9887ef` `#2fa32f` `#e24d8b` `#8f8f16` `#338ced` `#e76624` |

- Los colores originales de A no se distinguían lo suficiente (ámbar y coral, ΔE 12,9). Los de la tabla pasan el validador de paletas, incluida la separación con daltonismo.
- El color identifica jugadores, nunca mejor o peor. Junto a él va siempre el nombre; los textos usan los colores de texto.
- **Tipografía** del sistema: `Palatino Linotype` para civilizaciones y marca; `Bahnschrift` (reserva `Segoe UI`) para lo demás, cifras tabulares.
- **Iconos** locales de `assets/`, con nombre accesible y texto de reserva. Originales de 48 px (emblemas 104 px): no mostrarlos a más de su tamaño.

## Adaptación al ancho
Principio: al crecer el ancho caben **más bloques a la vez**; texto e iconos no cambian de tamaño. Al reducirse, los bloques se apilan; **ninguno se oculta**. Sin ancho máximo; margen `clamp(14px, 1.1vw, 36px)`; las líneas de texto, hasta 90 caracteres.

| Ancho en píxeles CSS | Columnas de bloques | Ejemplo |
|---|---|---|
| < 1200 | 1 | zoom 200 % en 1080p |
| 1200–1749 | 1 (bloques grandes) | 1280×720; 1080p con escala 150 % |
| ≥ 1750 | 2 | 1920×1080 |
| ≥ 2400 | 3 | 2560×1440; 4K con escala 150 % |
| ≥ 3200 | 4 | 3440×1440; 4K al 100 % |

Los timelines ocupan siempre todo el ancho. La maqueta compacta sus filas con altura ≤ 800 px; la app usará filas fijas de 36 px, porque Altair no conoce la altura de la ventana. El escalado de Windows y el zoom reducen los píxeles CSS: se diseña por píxeles CSS, no por la resolución del monitor.

**En Streamlit:** `st.container(key=...)` añade la clase `st-key-<clave>`; la rejilla se define con CSS sobre esas claves. No `st.columns` para estos bloques, porque no se reorganiza por ancho. Es el principal riesgo técnico (depende del DOM de Streamlit 1.68): se resuelve primero en UI.2.

## Pantallas
```
┌ marca · [selector de partida] · [Analizar] [Datos]                              ┐
├ ▌Franks · Tú          Victoria (inferida) · mapa · duración          Rival · Britons▐ ┤
├ Resumen · Militar · Build order · Economía · Timeline · Actividad · Historial · Validación ┤
│ LA PARTIDA EN EL TIEMPO (todo el ancho)                                          │
│ [Frente a frente] [Idle TC + Housed] [Composición]                               │
│ [Aldeanos] [Unidades militares] [Casas]                                          │
└──────────────────────────────────────────────────────────────────────────────────┘
```
- **Resumen 1v1:** hitos (edades con diferencia en segundos, primera orden de cada unidad militar, mejoras militares), Frente a frente, Idle TC + Housed, composición y tres acumulados.
- **Resumen Team Game:** participantes, edades de los 8, cifras de los elegidos (sin diferencias), composición e Idle TC.
- **Militar:** timeline por unidad, composición por edad con total, matriz de mejoras, acumulado, otras tecnologías (plegado), lo no disponible.
- **Economía:** aldeanos, casas, Idle TC + Housed, mercado, observaciones manuales (plegado, si existen).
- **Build order:** una columna por participante, sin scroll interno.
- **Historial:** tabla con emblemas y llegada a Feudal en el tiempo; lado a lado desde 1750 px.

## Veracidad
1. **Evidencia** junto a cada título, por trazo del borde: `observado` continuo, `reconstruido` punteado, `estimado` discontinuo, `no disponible` tenue. **Órdenes observadas, cantidades interpretadas** (decidido el 2026-12-09): qué se ordenó y cuándo (edades, casas, mercado, tecnologías, comandos, instantes de las órdenes) es `observado`; toda cantidad que dependa de `amount` (aldeanos, unidades militares, Build order, tabla del Historial) es `reconstruido`. Si un bloque muestra ambas cosas, lleva las dos etiquetas o marca las filas reconstruidas.
2. **Cantidades:** son órdenes. Cuando una orden se dio con varios edificios, hay **dos lecturas sin verificar** (backlog #14): "total" = Σ `amount`; "por edificio" = Σ `amount × edificios`. Se muestra `12 o 30`, nunca `12–30`: no es un intervalo ni un límite confirmado. En barras y líneas: sólido o continuo para "total", tenue o discontinuo para "por edificio".
3. **Idle TC:** TC-segundos de N TC. Se compara solo si ningún jugador mostrado tiene órdenes a varios TC ni de duración desconocida y todos tienen el mismo número de TC (2026-12-09). El mismo número no implica el mismo tiempo operativo: las diferencias no demuestran mejor gestión. Si no, se ve **un participante cada vez**, con selector y sus límites.
4. **Housed:** bloque reservado, "no disponible", sin cifra. No es reconstruible solo con órdenes (`research/housed_time.md`).
5. **Estados distintos:** `sin órdenes` · `no alcanzada` · `desconocido` (con motivo) · `·` en la matriz (sin orden registrada).
6. De las unidades militares solo se conoce cuándo se **pidieron**.
7. Sin bandos ni ganador fuera de un duelo confirmado. Los monjes no cuentan como militares en la clasificación actual.
8. `t_ms`, build y demás datos técnicos solo en Validación técnica.

## Inventario: dónde queda cada dato actual
| Hoy | Destino |
|---|---|
| Resultado, civs, mapa, duración, modo, avisos de calidad | Cabecera persistente |
| Tarjetas de llegada a edad y gráfico de edades | Hitos del Resumen |
| Comandos/min, aldeanos al min 10, casas, hallazgos | Frente a frente |
| Idle TC (tarjeta, gráfico y tabla por edad) | Bloque Idle TC (cifra por edad en la barra; la tabla desaparece) |
| Aldeanos y casas acumulados | Economía y Resumen |
| Mercado, observaciones manuales | Economía (los 4 iconos de recursos, decorativos, se quitan) |
| Unidades por tipo (barras y tabla sumada) | Composición, columna Total (la suma que mezclaba jugadores se elimina) |
| Militar acumulado | Militar y Resumen |
| Tecnologías militares (tabla) y otras | Matriz de mejoras y plegado |
| Build order y sus filtros | Igual, sin `t_ms` ni scroll interno |
| Timeline general y Actividad | Sin cambios de contenido; solo estética (la tabla de Timeline, sin `t_ms`) |
| Historial: filtros, tabla, abrir partida, Feudal | Igual, con nueva distribución |
| Validación técnica | Sin cambios |
| Última grabación, importar, atribución, leyenda | Menú "Datos" |

## Validación visual con Playwright (auditoría de Claude)
Tamaños: 1280×720, 1920×1080, 2560×1440, 3440×1440, 3840×2160. Escalado: 125 % y 150 % sobre 1920×1080, 150 % sobre 3840×2160. Zoom 200 % (960×540). Con una 1v1 y un Team Game, en todas las secciones:
1. `scrollWidth == clientWidth`: sin desplazamiento horizontal.
2. Los mismos bloques (claves `st-key-*`) visibles en todos los tamaños.
3. Bloques por fila según la tabla de anchos; tamaño de letra e iconos constante.
4. A 1280×720 el contenido empieza antes de los 220 px.
5. Sin recortes ni marcas solapadas desde 1280 de ancho (los gráficos Altair, por captura).
6. Los gráficos se reajustan al cambiar el tamaño; sin errores de consola; foco de teclado visible.
7. Los resultados guardados no cambian.

La emulación no sustituye una prueba con el escalado y el zoom reales en tu monitor.

## Herramientas de diseño evaluadas (no instaladas)
| Herramienta | Qué ofrece | Valor con Streamlit |
|---|---|---|
| Figma MCP | Contexto de diseños hechos en Figma | Ninguno hoy: no hay archivos en Figma; el boceto HTML cumple ese papel |
| 21st.dev Magic MCP | Busca y genera componentes React, vía servicio remoto | Ninguno: no se usan en Streamlit y envía peticiones fuera |
| shadcn MCP | Registro de componentes React | Ninguno ahora; reconsiderar solo si se migra a React |

## Plan de implementación
| Inc. | Contenido | Especificación | Modelo |
|---|---|---|---|
| 1. Que no engañe | Dos lecturas de cantidad, Idle TC individual, Housed, ceros, minuto parcial, historial, `t_ms`, etiquetas | `docs/tasks/ui1_veracidad.md` | `gpt-6.2-sol` medium |
| 2. Estructura e identidad | Rejilla adaptativa, paleta, cabecera, navegación, selectores, Frente a frente, Build order | `docs/tasks/ui2_estructura.md` | `gpt-6.2-sol` medium |
| 3. Tiempo y militar | Hitos del Resumen, timeline militar, composición, mejoras | `docs/tasks/ui3_militar.md` | `gpt-6.2-sol` medium |

Cada incremento parte del anterior integrado en `feature/alpha-03-p0`, con tu aprobación. Estado: 1 integrado el 2026-12-09; 2 y 3 pendientes.

## Fuera de este plan
Motor de inversión, validación de `amount`, medición de Housed, parser y métricas, otro framework, y de la revisión UX: Actividad plegada, abrir partida desde la fila y balance por civilización.

## Visual 2 (2026-12-16)
- **Tactical Map** es una pestaña propia, después de Match Review. Encima del mapa, las ventanas del Coach con la misma numeración y las llegadas de edad observadas.
- **Tiempo compartido:** la ventana y el instante se conservan entre pestañas. «View on map» y «Back to review» llevan de uno a otro.
- **Bloqueos:** nunca una vista vacía; se dice qué capas faltan y por qué.
- **Tres niveles en Match Review:** recomendación (ámbito verificable), momento para revisar (intervalo, sin «Consider») y contexto (sin intervalo). Un momento no repite el intervalo de una recomendación.
- **Cobertura:** una línea plegable para las comprobaciones del Coach; los KPI no disponibles, como filas de texto sin cifras.
