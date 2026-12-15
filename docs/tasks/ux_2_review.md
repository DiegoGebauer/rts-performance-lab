# UX-2: órdenes netas en Military y Economy, y Match Review desktop-first (web)

Delegado por Claude. Plan aprobado por el usuario el 2026-12-15: este encargo es el plan, implementa directamente.
Nivel: Feature (frontend con lógica de datos: números netos que no pueden inducir a error). Modelo y esfuerzo: `gpt-6.2-sol` `medium` (subido desde Luna porque UX-1 con Luna necesitó una ronda de corrección completa). Skills: ninguna de dominio.
Autorizaciones concedidas: escritura solo en el worktree y TEMP; implementación y pruebas dentro del alcance. Sin commits, sin red, sin datos privados. **Se ejecuta después de UX-1** (la rama ya contiene sus cambios en `map*`, `en.ts` `mapText` y reglas `map-*` de `globals.css`: no los toques).

## Contexto
Las cancelaciones existen para mejorar la composición militar, la inversión, la línea temporal y el Coach, no para añadir una tabla protagonista. Hoy `ProductionOrders` ([production-orders.tsx](../../web/components/obsidian/production-orders.tsx)) es un panel principal con una tabla de cancelaciones, y la composición de Military ([military.tsx](../../web/components/obsidian/military.tsx)) usa órdenes brutas. Game State v4 ya reconstruye las cancelaciones: la API (`/production`) devuelve `unit_orders.participants[].units[]` (`ordered`, `cancelled`, `cancelled_ambiguous`, `removed_with_building`, `net_ordered`, `unit_id`, `name`, `group`), `net_is_upper_bound`, `unmatched_cancellations` y `unit_orders.cancellations[]` (`seq`, `t_ms`, `unit_id`, `name`, `status`: `matched`/`ambiguous_slot`/`no_pending_item`, `multiple_unverified`) y la serie `ordered`. Todo está tras la capacidad `production.ordered`, que no está verificada en 188329 (solo `experimental`).

Reglas que no cambian: capacidades y puertas, `CHECKS` y la API **no se tocan**; no se sustituye una métrica fiable por una estimación experimental (la vista bruta sigue siendo la predeterminada); cada número lleva su evidencia; un dato ausente no es 0; una orden no es una unidad producida; el Coach no cambia; textos solo desde `web/lib/messages/en.ts` (inglés).

## Requisitos

### 1. Datos de producción compartidos
`ProductionOrders` hace hoy su propio `getProduction`. Extrae la carga a un hook/almacén (`web/lib/use-production.ts` o dentro del contexto de `useReviewData`) para que Military, Economy y el panel de detalle compartan **una sola petición por partida**; sin cambios de contrato.

### 2. Funciones puras (en `web/lib/net-orders.ts`, con pruebas)
- `netByUnit(participant)`: por jugador, mapa `unit_id`/`name` → `{ordered, cancelled, ambiguous, removed, net, upperBound}`.
- `lineNet(line, netByName)`: neto de una línea de progresión sumando las unidades que la componen **emparejadas por nombre**; si alguna unidad de la línea no tiene fila de producción, el neto de la línea es **no disponible** (nunca 0) y se conserva el bruto con la etiqueta «net unavailable».
- `netSeries(orderedSeries, cancellations, units, group)`: serie acumulada de órdenes netas por jugador: la bruta de `production.ordered` menos las cancelaciones `matched` del grupo, restadas **en el instante del comando de cancelar** (`t_ms` de la cancelación), con mínimo 0; las `ambiguous_slot`, `no_pending_item` y `multiple_unverified` no se restan y marcan el tramo posterior como «≤» (cota superior). Si no hay `ordered`, no hay serie (`null`).
Casos de prueba: cancelación total, parcial, cancelación sin emparejar, ambigua, línea con una unidad sin fila, `value: null`, jugador sin unidades, varias cancelaciones en el mismo instante, y serie monótona decreciente solo en el instante de cancelar.

### 3. Military: composición neta
- Control «Gross orders / Net orders · Experimental» (grupo de botones con `aria-pressed`) en la cabecera del panel de composición, **solo** si `production.ordered` es visible y `unit_orders.cancellations !== null`. Predeterminado: **Gross**. Un `<p class="caption">` explica la diferencia («Net removes orders that were cancelled before completion. Experimental: not verified for this build.»).
- En **Net**: cada unidad y cada línea muestra el neto (con «≤» si `net_is_upper_bound` o hay ambiguas, como hoy) y, en una segunda línea tenue, «N ordered · M cancelled»; la barra se dibuja con el neto y un tramo atenuado hasta el bruto para las cancelaciones parciales. **Las unidades y líneas con neto 0 y cancelaciones > 0 (totalmente canceladas) no aparecen en la composición neta.** Una línea con mejoras ordenadas pero todo cancelado se muestra sin barra, con el texto «All N orders were cancelled» y sus mejoras (las mejoras no son cancelaciones). Un pie «N fully cancelled entries hidden · Show gross orders» (botón que cambia a Gross) cuando se oculte algo.
- Los segmentos de órdenes entre mejoras (`orderSegment…`) **permanecen en bruto** con una nota («Upgrade-segment counts are gross orders.»): no se netean sin marca de tiempo por pedido.
- Se conserva el acceso a las brutas: el control cambia de vista y la tabla «First unit orders» se mantiene.
- La inversión (`militaryInvestment`) y los tiempos no cambian.

### 4. Timeline neta (Military)
En el detalle «Military orders over time» (hoy `OrdersTable`) añade, bajo la tabla bruta y **solo si hay `netSeries`**, un gráfico compacto de pasos (reutiliza `metric-chart.tsx`) con dos métricas «Gross ordered» y «Net ordered (experimental)» por jugador, evidencia `reconstructed` y la etiqueta «≤» cuando corresponda; los instantes de cancelación se marcan en el eje. La tabla bruta sigue siendo accesible. Sin la capacidad, nada cambia.

### 5. Detalle de cancelaciones secundario
`ProductionOrders` pasa de `Panel` principal a **detalle desplegable cerrado por defecto** (`DetailPanel`, junto a los otros detalles de Military y Economy), con el título «Cancellation details» y recuento («N cancel commands · M unmatched»). Su contenido y avisos no cambian. Si la capacidad está cerrada o no hay datos, no existe.

### 6. Economy
Evalúa e implementa la integración equivalente: el panel de aldeanos usa el mismo hook y muestra una línea compacta por jugador «Villagers: N ordered · M net (≤)» con su evidencia **solo** si `production.ordered` es visible y hay `unit_orders`; la tabla de cancelaciones de aldeanos queda en el mismo detalle desplegable. Sin gráficos nuevos. Anota en el informe qué otra vista de Economy se beneficiaría (p. ej. la inversión neta), sin implementarla.

### 7. Match Review desktop-first (1920×1080 y 2560×1440)
- Sube el ancho de página: `--page-width` pasa a ser fluido, p. ej. `min(100% - 2*gutter, 1760px)` desde 1600 px de ancho y `2100px` desde 2200 px; cabecera, `.page` y pie siguen alineados. Por debajo de 1600 px, el comportamiento de hoy.
- Reorganiza los paneles cuando tenga sentido, conservando la identidad Obsidian: en las páginas de Match Review (Summary, Economy, Military, Strategy, Data) los paneles secundarios y los `DetailPanel` se colocan en **dos columnas** desde ≥ 1500 px (reutiliza `.review-columns`/`.obsidian-columns`); la composición y los paneles con tablas anchas ocupan el ancho completo; los grupos de «dos jugadores» siguen lado a lado.
- Sin líneas de lectura excesivas: los párrafos mantienen `max-inline-size` (≈ 80 ch); las tablas y gráficos usan el ancho.
- Sin espacios laterales innecesarios: a 1920 y 2560 el contenido principal ocupa ≥ 88 % del ancho de la ventana menos el padding.
- Móvil y portátil: sin regresión a 1280, 768 y 360 px (sin desbordamiento horizontal).

## Fuera de alcance
`api/`, `src/`, parser, contratos, capacidades y puertas, Coach, el mapa (UX-1), dependencias, datos reales. No cambies la lógica de las métricas brutas existentes.

## Datos de prueba
Reutiliza los fixtures de `production.spec.ts` y amplíalos con una partida larga (≈ 60 min) con: una línea militar totalmente cancelada, una parcialmente cancelada, una cancelación `ambiguous_slot`, otra `no_pending_item`, una unidad sin fila de producción, aldeanos con cancelaciones y la serie `ordered`.

## Criterios de aceptación y pruebas
1. Unitarias de `web/lib/net-orders.ts` (casos de la sección 2).
2. e2e (ampliar `production.spec.ts` y `review.spec.ts` o nuevo `ux-review.spec.ts`):
   - Military arranca en **Gross**; el control Net solo existe con `production.ordered` visible; en Net desaparecen las líneas totalmente canceladas, las parciales muestran «N ordered · M cancelled» y el pie ofrece volver a Gross; con ambiguas aparece «≤»; la línea con unidad sin fila muestra «net unavailable» y no 0.
   - El gráfico neto aparece solo con serie y deja la tabla bruta.
   - «Cancellation details» está cerrado por defecto y se abre; no hay ya un panel «Order cancellations» principal.
   - Economy muestra la línea de aldeanos solo con capacidad visible.
   - Con `production.ordered` `gated`: sin control, sin gráfico, sin detalle.
   - 1920×1080 y 2560×1440: el contenido principal ocupa ≥ 88 % del ancho útil; dos columnas de paneles secundarios; capturas en ambas resoluciones (modo `RTSLAB_DOC_SHOTS`, en un spec de capturas nuevo o ampliado). A 1280, 768 y 360 px no hay desbordamiento horizontal.
   - La prueba de lenguaje prohibido cubre los textos nuevos.
3. `npm run typecheck`, `npm run lint`, `npm run build`, `npm run test:unit` y **todos** los e2e (`npx playwright test`), sin servidores simultáneos.
4. `web/e2e/map-replay.spec.ts` ya contiene la comprobación «el canvas a 2560×1440 es más ancho que a 1920×1080»; falla hoy porque el ancho de página es fijo y debe pasar con el ancho fluido de esta tarea. Tampoco debes quitar `.map-layout` ni sus reglas: solo no reintroducir ningún truco de «romper el contenedor» para el mapa.
5. Las expectativas de pruebas existentes que dependan del panel principal de cancelaciones o del ancho 1140 se actualizan, explicando el motivo en el informe.

Archivos que puedes modificar: `web/components/obsidian/{military,economy,production-orders,match-data,index}.tsx` y los componentes de página de Match Review que necesiten columnas, `web/lib/net-orders.ts` (+ test), `web/lib/use-production.ts`, `web/lib/messages/en.ts` (solo `productionText` y textos de Military/Economy nuevos), `web/app/globals.css` (variables de página y reglas de Military/Economy/columnas; no `map-*`), `web/e2e/` (fixtures y specs de producción y revisión).
Prohibido: commits, instalar dependencias, subagentes, tocar `api/`, `src/`, datos privados o `map*`.
Informa: cambios por archivo, pruebas y resultados, lo no verificado y desviaciones.
