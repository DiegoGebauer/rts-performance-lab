# Visual 3: Semantic Zoom, Economic Technology Timings y Macro

Delegado por Claude. Plan aprobado por el usuario el 2026-12-17: este encargo es el plan, implementa directamente.
Nivel: Feature. Modelo y esfuerzo: gpt-6.2-sol medium.
Skills: frontend-design (diseño original dentro del Design System vigente), aoe2-competitive-coach (solo la redacción en inglés).

## Objetivo
Tres refinamientos web sobre datos que la API ya entrega. Diseño vigente: `docs/ui_design_system.md`. Reutiliza componentes (`ComparisonTable`, `Panel`, `DetailPanel`, `Datum`, `EvidenceTag`, `MapCanvas`...) antes de crear otros.

## Archivos que puedes modificar
`web/app/`, `web/components/`, `web/lib/` (salvo `api-types.ts`), `web/e2e/` (salvo `performance-fixture.json`, que es un dato generado). Nada fuera de `web/`.

## Fuera de alcance
API, `src/`, algoritmos, reglas y umbrales del Coach, parser, Capability Gates, contratos HTTP, dependencias, documentación (la escribe Claude), commits, subagentes, datos privados, copiar diseños externos, iconos del juego (solo los activos locales que ya usa `LocalIcon`).

## Requisitos

### A. Tactical Map: Semantic Zoom
Hoy el lienzo (`map-canvas.tsx`) distingue solo `zoom < 2` y `zoom >= 2`. Convierte eso en niveles semánticos con una función pura y probada en `web/lib/map.ts` (p. ej. `detailLevel(zoom)` con 3 niveles: vista general, intermedio, detalle). Los umbrales son de presentación y quedan en una constante.
1. **Recursos** (`map.initial_resources`): vista general, marcas pequeñas y agrupadas por tipo con el color de recurso actual, sin etiquetas; intermedio, la marca de cada recurso; detalle, marca más grande con la inicial del tipo. Sin amontonar: no pintes más marcas de las legibles.
2. **Edificios** (Town Centers, construcciones, fortificaciones): vista general, símbolo de categoría sin letra; intermedio, símbolo más reconocible; detalle, caja con letra y nombre cuando exista (como hoy a `zoom >= 2`, pero con el nombre).
3. **Granjas y casas** (`farm`, `house`): atenuadas y sin etiqueta en vista general; solo se enfatizan en detalle.
4. **Murallas y puertas**: las murallas son línea continua (palisada punteada, como hoy) y su símbolo de extremo solo aparece en detalle; las puertas se distinguen de las murallas (símbolo propio) desde el nivel intermedio.
5. **Tipos de órdenes**: hoy hay cinco acciones (`MOVE`, `ORDER`, `PATROL`, `DE_ATTACK_MOVE`, `ATTACK_GROUND`) con forma distinta. Añade, sin romper la forma por acción: (a) una **clave** compacta y plegable con la forma y el nombre inglés de cada acción presente en la partida, y (b) en nivel de detalle, un relleno o trazo que distinga las acciones sin depender solo del color del jugador (accesible para daltónicos). Los nombres de las acciones salen de `lib/messages/en.ts`.
6. **Iconos de unidades**: la API no entrega identidad de unidad por orden (`group` es una categoría, no una unidad). Dibuja un icono de unidad **solo** si el dato trae una identidad conocida que `LocalIcon` pueda resolver; si no, conserva el glifo de la acción. Si ninguna orden la trae, no muestres iconos ni un vacío, y deja constancia en el resumen.
7. **Los destinos no son posiciones reales**: el aviso experimental vigente se conserva y no se añade ninguna copia, trayectoria ni «posición actual» de unidades. Las marcas siguen siendo destinos de órdenes.
8. Conserva reproducción, capas, ventanas del Coach, densidad, orientación, lista de órdenes, ampliar, selección y teclado. El diseño es original; no copies mapas de otros productos.
9. Rendimiento: el nivel semántico no debe reconstruir el mapa de bits del terreno ni dibujar más que antes en vista general.

### B. Economy: Economic Technology Timings
Sustituye la tabla de mejoras económicas del `DetailPanel` «econOrders» por un panel principal de la pestaña Economy (visible, no plegado), `Economic technology timings`, calculado de `match.military.techs` (filas con `is_military = false`, evidencia `observed`) y `match.age_ups` (`arrival_s`).
1. Una fila por tecnología económica ordenada por algún jugador, ordenada por primer instante de orden. Una columna por jugador con: instante absoluto de la **orden** (primera orden de ese jugador) y la edad en que se ordenó, con su llegada a esa edad **cuando `arrival_s` sea observada** («+Xs after reaching Feudal Age»; antes de la llegada de esa edad no existe: usa la edad de la que partía).
2. Con dos jugadores visibles (par seleccionado o duelo), una columna de diferencia: absoluta (segundos, firmada con el jugador que ordenó primero) y relativa a la llegada de edad solo si **ambas** llegadas son observadas. Reutiliza la lógica de pares de `ComparisonTable`/`comparison-pair.ts` en lugar de duplicarla; si no encaja, extrae un cálculo común.
3. **Disponibilidad por civilización: no está en el contrato.** La API no entrega qué tecnologías económicas tiene cada civilización ni la edad que exige cada una; no las escribas de memoria. Por tanto: la ausencia de orden se muestra como «No order recorded» (no «not available» ni error), el panel incluye una nota breve que dice que la disponibilidad por civilización y la edad requerida de cada tecnología aún no forman parte de los datos, y que una celda vacía puede significar «no ordenada» o «no disponible para esa civilización». Muestra la civilización de cada jugador en la cabecera de columna si ya hay un componente que la ofrezca. Esa limitación queda también como comentario `// Contract gap:` junto al cálculo, con la propuesta: exponer `requires_age` y `available` por civilización desde el Knowledge Engine.
4. Sin datos (sin tecnologías económicas, o historial incompleto): estado vacío claro, nunca ceros. Evidencia: `observed` para el instante de orden; la diferencia relativa es `reconstructed` si usa llegadas observadas. **No** atribuyas recursos recolectados, efectos ni mejoras completadas: el texto habla siempre de órdenes («ordered», «order»).
5. La lógica (agrupar, ordenar, diferencias, llegada observada o no) va en `web/lib/` con pruebas unitarias; el componente solo presenta.
6. Una tecnología repetida por el mismo jugador cuenta solo su primera orden; no la sumes.

### C. Execution pasa a llamarse Macro
1. Nombre visible «Macro» (pestaña, título de la página, enlaces como el de Data Coverage, `metadata`, mensajes). La ruta `/performance` se **conserva** (los enlaces guardados no se rompen).
2. Orden de la página: primero Idle TC y Town Centers, luego órdenes de aldeanos (las visualizaciones acumuladas existentes con protagonismo: la tabla por edad y las series), después los hallazgos; **Commands per Minute** (gráfico, promedios y conteos por tipo) pasa a información secundaria al final (el gráfico en un `DetailPanel` o `secondary`). No quites ninguna visualización.
3. Los textos que dicen «Execution» (p. ej. `en.execution`) cambian; el mensaje `orders_not_execution` («...their execution is outside this analysis») no se toca: habla de ejecución de órdenes, no de la pestaña.

## Criterios de aceptación (con pruebas)
- Unitarias: niveles semánticos (límites exactos), clave de acciones, cálculo de Economic Technology Timings (primera orden, edad de partida, llegada observada o no, diferencia absoluta y relativa, ausencias, par de jugadores), sin ceros inventados.
- e2e: mapa en tres niveles de zoom (recursos, edificios, granjas, murallas y puertas; la clave de acciones; capas y ventanas siguen funcionando); aviso experimental presente; sin iconos de unidad cuando no hay identidad.
- e2e: Economy muestra el panel con la nota de disponibilidad, «No order recorded», diferencias absoluta y relativa, y estado vacío.
- e2e: la pestaña es «Macro», `/performance` sigue funcionando y el orden de paneles es el pedido. Actualiza las aserciones que mencionan «Execution» (`obsidian.spec.ts`, `visual-review.spec.ts`, `r1b.spec.ts`, `match-coverage.spec.ts`, `showcase.spec.ts`) e informa de cada una y por qué.
- Sin desbordamiento horizontal a 1920×1080 y 2560×1440 (1080p y 1440p) y a 1280. Teclado y foco visibles.
- `showcase.spec.ts` añade capturas sintéticas de Tactical Map con zoom (general y detalle), Economic Technology Timings y Macro, sin escribir en `docs/` salvo que ya lo haga por variable de entorno.

## Pruebas
Fixtures sintéticos exclusivamente (`web/e2e/*fixtures*`; amplíalos con tecnologías económicas, llegadas de edad y destinos con acciones variadas). En `web/`: `npm run typecheck`, `npm run lint`, `npm run test:unit`, `npx playwright test`. Si no puedes ejecutar el navegador en tu entorno, dilo: las ejecuta Claude.
Archivos con CRLF (algunos con BOM): consérvalos.

## Prohibido
Commits, instalar dependencias, subagentes, leer datos privados, tocar `src/`, `api/` o `metrics/`.

## Informa
Cambios por archivo según los requisitos, pruebas ejecutadas y resultados, aserciones cambiadas, lo no verificado y desviaciones.

## Resultado (2026-12-17)
- Implementado por Codex `gpt-6.2-sol` `medium` en una ronda (232 783 tokens) y auditado por Claude.
- Una corrección directa de Claude: la diferencia relativa a la llegada de edad solo se calcula si ambos jugadores ordenaron en la misma edad (prueba añadida).
- En el worktree: typecheck y lint sin errores, 82 unitarias y 115 e2e pasan (6 de captura opcionales omitidas); capturas sintéticas a 1920 y 2560 generadas fuera del repositorio y revisadas.
- Brecha de contrato documentada: disponibilidad por civilización y edad requerida de las tecnologías económicas.
- Sin comprobar: nada con partidas reales ([comprobaciones](../product_owner_checks.md)).
