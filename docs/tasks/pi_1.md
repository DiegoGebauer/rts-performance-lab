# PI-1: mapa y destinos ordenados en Match Review

Delegado por Claude. Plan aprobado por el usuario el 2026-12-14: este encargo es el plan, implementa directamente.
Nivel: Feature. Modelo y esfuerzo: `gpt-6.2-sol` `medium`.

## Objetivo
Mostrar en Match Review (Next.js, `web/`) un mapa interactivo con los datos de `GET /api/matches/{id}/map` y los destinos ordenados de `GET /api/matches/{id}/tactical`, implementados en PI-0. Ninguna capacidad está habilitada hoy, así que el mapa solo aparece con la API en modo experimental. Con todo `gated`, la interfaz es la de antes.

Contrato (solo lectura): `api/engine_schemas.py`, `api/capabilities.py`, `api/engine_views.py`. Diseño: `docs/product_integration.md`.

## Archivos que puedes modificar
- `web/lib/api-types.ts`: **solo** regenerado con `npm run gen:api` (desde `web/`).
- `web/lib/api.ts`, `web/lib/messages/en.ts`, `web/lib/map.ts` (nuevo), `web/lib/map.test.ts` (nuevo).
- `web/components/obsidian/map.tsx`, `web/components/obsidian/map-canvas.tsx` (nuevos; puedes añadir otro si mejora la claridad).
- `web/components/review.tsx` (solo insertar el mapa al final), `web/components/obsidian/data.tsx` (solo el panel de motores).
- `web/app/globals.css` (solo reglas nuevas).
- `web/e2e/fake-api.mjs`, `web/e2e/fixtures.mjs` (solo añadir), `web/e2e/map-fixtures.mjs` (nuevo), `web/e2e/map.spec.ts` (nuevo).

## Fuera de alcance
`api/`, `src/`, `tests/`, `docs/`, dependencias, `package.json`, la navegación, Competitive Coach, Strategy. PI-2 a PI-4: **no muestres** `contact`, `review_suggestions`, `groups` ni nada de `/production`, aunque la respuesta los traiga. No edites capturas ni los e2e existentes.

## Requisitos

### R1. Puertas por capacidad
- Capacidades de PI-1: `map.terrain`, `map.town_centers`, `map.constructions`, `map.fortifications`, `map.initial_resources`, `tactical.destinations`.
- Una capacidad es visible si su `state` es `enabled` o `experimental`. Una capacidad `gated` no tiene capa, control ni mención.
- Sin ninguna capacidad visible en ambas respuestas, no se renderiza **nada** nuevo (ni título, ni aviso, ni hueco, ni estado de carga), sea cual sea `status`.
- Mientras carga no se renderiza nada.
- Alguna capacidad visible `experimental`: etiqueta visible «Experimental» y texto de que no está verificado para este build.
- La web no tiene interruptor propio: el modo experimental lo decide la API (`RTSLAB_WEB_EXPERIMENTAL`), apagado por defecto.

### R2. Estados de cada respuesta (solo si tiene capacidades visibles)
| Estado | Se muestra |
|---|---|
| `ok` | Sus capas |
| `not_computed` + `reupload_required` | Invitación a volver a subir la grabación, con enlace a `/` |
| `not_computed` + `engines_disabled` | Los motores están desactivados en la API local |
| `unsupported` | Motivo legible según `reason` (`incomplete_match`, `not_duel`, `base_unknown`, `command_stream_unavailable`, `map_unavailable`) |
| `failed` | «Not available for this match» y el motivo en texto legible |
| `gated` | La capa no está disponible para este build o esta partida |
| Error de la petición | Si la otra respuesta tiene capacidades visibles: aviso y botón de reintento. Si no (o fallan las dos): nada |

Una respuesta que no está `ok` no oculta las capas de la otra. Sin ninguna capa disponible, el panel muestra solo los estados, sin lienzo. Los identificadores (`reason`, `limitations`) nunca se muestran en crudo; uno desconocido cae en un texto genérico.

### R3. Ausente, vacío y desconocido
- `data.<capa> = null` en una capacidad visible: el control aparece deshabilitado con «Unavailable for this match». Nunca se muestra como 0.
- `[]`: la capa existe y tiene 0 elementos.
- Elementos con `point = null`: no se dibujan; se indica cuántos órdenes no tienen ubicación registrada.
- `evidence` se muestra con `EvidenceTag` donde se inspecciona o se rotula un elemento.
- Las `limitations` de las respuestas visibles aparecen como texto en un desplegable del panel.

### R4. Qué representa cada cosa (no confundir)
Título del panel: «Match map». Subtítulo: órdenes y posiciones iniciales de la grabación; no son posiciones de unidades. Leyenda con estas categorías distintas en forma, no solo en color:

| Capa | Significado | Trazo |
|---|---|---|
| Starting Town Centers | posición inicial (reconstruida) | anillo grande con el número de jugador |
| Initial resources | recursos al inicio; el agotamiento no se registra | punto pequeño con `--food`, `--wood`, `--gold-res`, `--stone`; reliquia aparte |
| Construction orders | orden de construir, no edificio confirmado | cuadrado hueco del jugador; con `end`, línea hasta `end` |
| Fortification orders | orden; alcance **nominal** del catálogo, el efectivo es desconocido | marcador propio y, si hay `nominal`, círculo discontinuo (`range`, y `min_range` si es mayor que 0) |
| Ordered destinations | destino de una orden, no posición de la unidad | forma por acción: MOVE punto, ORDER rombo, PATROL triángulo, DE_ATTACK_MOVE aspa, ATTACK_GROUND cruz |
| Probable water | estimación a partir de los peces iniciales | relleno azulado, rotulado «estimated» |

- Terreno: `dimension × dimension`, índice `y * dimension + x`. Sombreado por elevación y un tono apagado por identificador de terreno (paleta fija pequeña), **sin nombrar** tipos de terreno: la leyenda dice que los colores solo separan tipos. «Probable water» replica `probable_water` de `src/rtslab/ingest/terrain.py` (identificadores de terreno bajo recursos `fish`) y solo existe si `map.terrain` y `map.initial_resources` son visibles y tienen datos.
- No se usa `side` de los recursos (su asignación a jugadores no está en el contrato).
- Colores de jugador: los de `useMatch().players` (resueltos a valor para el canvas). Nombres: el `label` ya calculado.
- Proyección en rombo, igual que `src/rtslab/analysis/tactical_map.html`: `sx ∝ (x + y)`, `sy ∝ (y - x)`, con relación ancho:alto 4:3.

### R5. Interacción
- **Capas:** casillas por capacidad visible. **Jugadores:** botones con `aria-pressed`; filtran todo lo que tiene jugador. **Acciones:** casillas para los destinos.
- **Tiempo:** `input type="range"` de 0 a la duración (o el mayor `t_ms`), con el instante en `mm:ss`. Construcciones y fortificaciones: acumuladas hasta el instante. Destinos: ventana «Last 1 min» (por defecto), «Last 5 min» o «So far». El instante inicial es el final. Town Centers y recursos no dependen del deslizador y se rotulan como estado inicial. Declara en texto a qué afecta.
- **Zoom:** botones acercar, alejar y restablecer (×1 a ×8), teclas `+`, `-`, `0` y flechas con el lienzo enfocado, Ctrl/⌘ + rueda, y arrastre para desplazar con zoom > 1. La rueda sin modificador debe seguir desplazando la página; en táctil, sin zoom la página se desplaza con normalidad.
- **Inspección:** clic o toque selecciona el elemento visible más cercano (umbral ~10 px CSS), lo resalta y muestra: tipo, jugador, instante («According to the order at 14:02»), `seq`, acción o edificio por id si no hay nombre, casilla y evidencia. Para Town Center y recursos, sin instante ni `seq`.
- **Teclado:** además del lienzo, una lista de las órdenes que están a la vista (las más recientes, máximo 50, con el total) permite seleccionar cada una.
- Un elemento seleccionado que deja de estar a la vista se deselecciona.

### R6. Data & Methodology
Solo con capacidades visibles: un panel «Map engines» con, por respuesta, motor, versión, configuración, catálogo, estado, puerta de cada capacidad de PI-1 y limitaciones. Con todo `gated`, la pestaña queda como antes.

### R7. Implementación
- Canvas 2D nativo; sin librerías nuevas. El terreno se pinta una vez en un lienzo auxiliar. Con miles de destinos, mover el deslizador sigue siendo fluido (sin recalcular terreno ni crear un nodo DOM por marcador).
- Lógica pura (proyección e inversa, filtro temporal, selección del más cercano, agua probable, visibilidad por capacidad) en `web/lib/map.ts`, con pruebas en `map.test.ts` al estilo de las existentes.
- Peticiones desde el cliente, con `AbortSignal` y tiempo límite, solo en Match Review y Data & Methodology. No alargan `getMatch`.
- Textos en inglés en `messages/en.ts`. Estética Obsidian: tokens y paneles actuales, sin paleta, tipografía ni animaciones nuevas. Panel a lo ancho: lienzo y columna de controles; apilado cuando el contenedor es estrecho (consulta de contenedor). Sin desbordamiento horizontal a 390, 1366 y 1920 px.
- El lienzo expone para las pruebas atributos `data-*` con las cuentas dibujadas por capa y el zoom.

### R8. API simulada y e2e
- `fake-api.mjs` sirve `/map` y `/tactical`. **Toda partida existente responde `gated`**, para que los e2e actuales no cambien.
- Partidas nuevas (mismo análisis base, identificadores propios) con datos **sintéticos** generados en `map-fixtures.mjs`: experimental completo (2 jugadores, incluyendo contacto y sugerencias que no deben aparecer); parcial (una capacidad `gated`, una capa `null`, una `[]`, órdenes sin punto); `not_computed` (partida anterior a PI-0) y `engines_disabled`; `unsupported`; `failed`; error de petición en una de las dos. Las respuestas simuladas deben cumplir los tipos de `api-types.ts`.
- `map.spec.ts` cubre R1 a R6: aspecto sin cambios con todo `gated`, puertas, estados, capas, filtro de jugador, deslizador, ventana, zoom, inspección por clic y por teclado y anchos 390/1366/1920. Los screenshots de la prueba van a `test-results/`, nunca a `docs/`.

## Criterios de aceptación
1. R1 a R8 cumplidos.
2. `npm run typecheck`, `npm run lint` y `npm run test:unit` pasan.
3. `api-types.ts` es exactamente la salida de `npm run gen:api`.
4. Sin dependencias nuevas ni cambios fuera de la lista.

Skills: `aoe2-replay-analytics` (órdenes frente a estado).
Pruebas: desde `web/`, `npm run typecheck`, `npm run lint`, `npm run test:unit`. Playwright puede no arrancar en tu sandbox: escribe `map.spec.ts`, no insistas si no arranca y dilo; lo ejecutará Claude.
Prohibido: commits, instalar dependencias, subagentes, leer datos privados.
Informa: cambios por archivo, pruebas ejecutadas, lo no verificado y desviaciones.
