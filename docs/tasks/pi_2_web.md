# PI-2b: el mapa como herramienta de revisión táctica (web), experimental

Delegado por Claude. Plan aprobado por el usuario el 2026-12-15: este encargo es el plan, implementa directamente.
Nivel: Feature (frontend y visualización). Modelo y esfuerzo: `gpt-6-luna` `medium`.
Skills: ninguna de dominio. Lee antes `web/components/obsidian/map.tsx`, `map-canvas.tsx`, `web/lib/map.ts`, `web/lib/messages/en.ts` (`mapText`) y `web/e2e/` (los fixtures y la API simulada de los tests del mapa).
Autorizaciones concedidas: escritura solo en el worktree y las carpetas temporales; implementación y pruebas dentro del alcance. Sin commits, sin red, sin lectura de datos privados.

## Contexto
`GET /api/matches/{id}/tactical` devuelve ya, además de `destinations`, los episodios de `contact`, los 5 `review_suggestions`, las `windows` (hipótesis) y, en cada destino, `target_id`, `target_class`, `signals`, `near_building` y `targets_initial_town_center` (contrato de [pi_2_api.md](pi_2_api.md); tipos en `web/lib/api-types.ts`). Cada capacidad llega como `enabled`, `experimental` o `gated` por `capabilities`; la interfaz solo muestra lo `experimental` o `enabled`, como hoy (`visibleCapabilities`). Capacidades nuevas: `tactical.contact`, `tactical.review_suggestions`, `tactical.windows` y `tactical.building_links`.

Hoy el mapa solo dibuja destinos. PI-2b **no rediseña el mapa ni el frontend**: añade capas, una línea temporal de momentos, un panel de evidencia y la relación entre un edificio seleccionado y las órdenes hostiles. Reutiliza los componentes, tokens y clases `map-*` existentes.

## Reglas de lenguaje y evidencia (no negociables)
- Una orden no es un combate. Nada de la interfaz dice ni insinúa combate, batalla, ataque confirmado, daño, bajas, destrucción, victoria o derrota, ni da una posición real de unidades. Usa «order», «destination», «candidate», «review this moment», «hypothesis».
- Cada elemento con `evidence` la muestra (`EvidenceTag`). Las ventanas muestran siempre la etiqueta «Hypothesis · not validated». Un dato ausente (`null`) se dice «unavailable», nunca 0 ni «none».
- Los episodios de contacto se rotulan «Contact candidate (order pattern)». Los puntos de revisión, «Review this moment», sin causa ni resultado.
- Todos los textos salen de `web/lib/messages/en.ts` (catálogo, inglés). No texto suelto en componentes.

## Requisitos

### 1. Capas nuevas en el mapa
- **`tactical.contact`:** un anillo por episodio en su `point`, visible cuando el instante del deslizador está dentro de `[start_ms, end_ms]` ampliado con la ventana de tiempo actual (misma selección de «1 min / 5 min / so far» que los destinos). Color del jugador, trazo distinto del de los destinos.
- **`tactical.review_suggestions`:** hasta 5 pines numerados (`rank`) en su `point`, **siempre visibles** (no dependen del deslizador); el pin cuyo `[from_ms, to_ms]` contiene el instante se resalta.
- **`tactical.windows`:** contorno discontinuo en su `point`, visible dentro de `[start_ms, end_ms]`; **oculta por defecto** (la casilla de capa empieza sin marcar) y rotulada como hipótesis.
- Casillas de capa, leyenda y contadores como el resto (`LayerControls`, `MapLegend`). Los jugadores sin `point` se cuentan como «unlocated», igual que hoy.
- Si una capacidad está `gated`, su capa no existe (ni casilla ni texto). Si el bloque es `null`, aparece «unavailable».

### 2. Línea temporal de momentos
Bajo el deslizador, un componente `MapTimeline` con tres filas: **Review moments** (hasta 5 marcas con su rango), **Contact candidates** (segmentos por jugador) y **Hypotheses** (segmentos por ventana, solo si `tactical.windows` es visible y la capa no está oculta). Cada marca o segmento es un `button` con nombre accesible («12:30–13:10 · Contact candidate · <jugador>»); al activarlo, el deslizador salta a su inicio (`t_ms` en los puntos de revisión), la selección pasa a ese elemento y se muestra su evidencia. El cursor del instante actual se ve en las filas. Debe funcionar con teclado y verse bien en 360 px (las filas hacen scroll horizontal o se compactan, sin desbordar la página). Añade además una lista alternativa colapsable («Moments · N») con los mismos botones, ordenados por tiempo.

### 3. Panel de evidencia
Al seleccionar un punto de revisión, un episodio de contacto o una ventana, `MapSelection` muestra:
- Título («Review this moment #2» / «Contact candidate (order pattern)» / «<tipo> window · Hypothesis»), jugador(es), rango `m:ss–m:ss`, etiqueta de evidencia y, en las ventanas, «Not validated».
- **Por qué:** los `reasons` de un punto (texto legible de cada identificador), o `supporting` de un episodio o ventana; y, si existen, **Contradicting evidence** (`contradicting`, con su texto: p. ej. «No rival target was identified in these orders»).
- **Objetivos identificados** (episodios): número de IDs y de qué clases (`targets`).
- **Órdenes relacionadas:** hasta 20 de `order_seqs` (y `related_seqs` en ventanas, rotuladas «Rival orders nearby»), cada una un botón con hora, acción, clase de objetivo y etiquetas de señal; al activarla selecciona su marcador y mueve el deslizador. Si una orden no está en `destinations` (jugador oculto o sin punto), dilo.
- Una nota fija: «These are orders, not observed fights. The recording does not show unit positions, damage or losses.»

### 4. Edificio seleccionado → órdenes hostiles relacionadas
Al seleccionar un marcador de construcción, fortificación o TC, y solo si `tactical.building_links` es visible, una sección «Rival orders related to this building» con dos grupos y sin mezclar evidencias:
- **Targeted by id** (solo TC iniciales: órdenes con `targets_initial_town_center === true` cuyo jugador es el rival del dueño del TC): recuento y lista; etiqueta de la evidencia de la orden.
- **Destination within 10 tiles** (órdenes cuyo `near_building` coincide: mismo `seq` de la construcción, o `initial_town_center` y TC del rival): recuento y lista colapsada por defecto, rotulada «Proximity only · estimated».
- Para un edificio no inicial no hay enlace por ID: di «Orders cannot be tied to this building by target id.» y muestra solo el grupo de proximidad.
- Cada elemento lleva `evidence`; los dos grupos nombran su criterio. Nada de «attacked» ni «destroyed».
- Con `tactical.building_links` cerrada la sección no existe; si el enlace es `null`, «Building links unavailable».
Implementa el filtrado como funciones puras y probadas en `web/lib/map.ts` (p. ej. `relatedOrders`, `momentsInView`, `timelineRows`).

### 5. Catálogo de textos
En `mapText` (o un objeto nuevo en `en.ts`) añade los textos de capas, leyenda, línea temporal, panel de evidencia, grupos de enlace, los 9 `reasons` de los puntos (`first_identified_target`, `new_target_category`, `resumed_after_pause`, `target_area_shift`, `group_joined`, `approach_without_target`, `rival_orders_nearby`, `fortification_ordered`, `production_change_nearby`), los 7 tipos de ventana, las clases de objetivo, las señales y las 3 contradicciones. Un test unitario recorre las cadenas **nuevas** y falla si contienen: combat, battle, fight, kill, casualt, damage, destroy, won, lost, victory, defeat (sin distinguir mayúsculas), salvo en las frases fijas de negación de esta especificación, que se admiten de forma explícita en una lista.

### 6. Datos de prueba y API simulada
Amplía los fixtures y el servidor simulado de los e2e con una partida sintética que tenga: 5 puntos de revisión; 2 episodios de contacto (uno con `contradicting`); 3 ventanas de tipos distintos; destinos con `target_class`, `signals`, y `near_building`/`targets_initial_town_center`; un TC inicial del rival y una construcción rival con órdenes cercanas. Sin datos reales.

## Fuera de alcance
La API y los contratos (ya hechos), `api/`, `src/`, el Coach, un simulador de combate, posiciones o trayectorias de unidades, rediseñar el mapa, el resto de pestañas, dependencias.

## Criterios de aceptación y pruebas
1. Unitarias (`npm run test:unit`): `relatedOrders`, `momentsInView`, `timelineRows` y el test de lenguaje (sección 5). Casos con `null`, sin punto y con un jugador oculto.
2. e2e (nuevo archivo, p. ej. `web/e2e/tactical-review.spec.ts`), con la API simulada en los puertos del repositorio, sin ejecutar dos suites a la vez:
   - Con las capacidades `experimental`: aparecen las capas de contacto y revisión, la de ventanas existe pero está sin marcar; la línea temporal muestra 5 marcas de revisión; activar una mueve el deslizador y abre su evidencia (motivos y órdenes); activar una orden la selecciona.
   - Una ventana muestra «Hypothesis · not validated» y su evidencia.
   - Seleccionar el TC rival muestra los dos grupos con sus etiquetas; seleccionar la construcción muestra la nota de no enlace por ID.
   - Con `tactical.windows` y `tactical.building_links` `gated`: no hay capa de ventanas ni sección de enlaces.
   - Con `tactical.contact` `gated` pero `tactical.destinations` visible, el mapa de hoy sigue igual.
   - A 360 px de ancho no hay desbordamiento horizontal de la página y los botones de la línea temporal son accionables; adjunta captura.
   - Ningún texto visible de la sección táctica contiene las palabras prohibidas.
3. `npm run typecheck`, `npm run lint`, `npm run build`, unitarias, e2e de mapa (`e2e/map*.spec.ts` y el nuevo), y los e2e que toquen los fixtures que modifiques. Sin regresión en las pruebas existentes.
4. Tokens Obsidian y accesibilidad: foco visible, no depender solo del color (forma o patrón distinto para contacto, revisión y ventana), `aria-pressed` en botones conmutables, `prefers-reduced-motion` respetado si añades transiciones.

Archivos que puedes modificar: `web/components/obsidian/map.tsx`, `map-canvas.tsx`, `map-engines.tsx` (si hace falta para leer las capacidades), un componente nuevo `map-timeline.tsx`/`map-evidence.tsx`, `web/lib/map.ts`, `web/lib/map.test.ts`, `web/lib/messages/en.ts` (+ su test), `web/app/globals.css` (solo clases `map-*`), `web/e2e/` (fixtures, simulador y el nuevo spec) y `web/lib/api-types.ts` solo si `npm run gen:api` lo regenera.

Pruebas: las de arriba, con los scripts de `web/package.json`.
Prohibido: commits, instalar dependencias, subagentes, leer datos privados, tocar `api/` o `src/`.
Informa: cambios por archivo, pruebas ejecutadas con resultados, lo no verificado y desviaciones.
