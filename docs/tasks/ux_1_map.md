# UX-1: Moments compactos, Map Replay y mapa desktop-first (web)

Delegado por Claude. Plan aprobado por el usuario el 2026-12-15: este encargo es el plan, implementa directamente.
Nivel: Feature (frontend). Modelo y esfuerzo: `gpt-6-luna` `medium`. Skills: ninguna de dominio.
Autorizaciones concedidas: escritura solo en el worktree y TEMP; implementación y pruebas dentro del alcance. Sin commits, sin red, sin datos privados.

## Contexto
El Product Owner probó PI-2 y el mapa funciona. Problemas: la línea «Moments» ([map-timeline.tsx](../../web/components/obsidian/map-timeline.tsx)) crece en altura con el número de eventos (`lane * 1.65rem`; `track` height = filas × 1,65 rem), los marcadores de Town Center y los pines de review moments usan números parecidos y el mapa aprovecha mal el ancho en 1920×1080 y 2560×1440 (`--page-width: 1140px`; el mapa sale pequeño). Se pide además reproducir en el tiempo lo que ya hay.

Reglas que siguen vigentes: una orden no es un combate; nada de posiciones, trayectorias, movimiento continuo, destrucciones ni combates inventados; cada elemento lleva `evidence`; los textos salen de `web/lib/messages/en.ts` (inglés) y la prueba de lenguaje prohibido sigue pasando; las capas, capacidades y el modo experimental no cambian; `CHECKS` y la API no se tocan.

## Requisitos

### 1. Moments: línea horizontal compacta con altura acotada
Sustituye la presentación por una sola banda horizontal:
- Altura **fija y acotada** (≤ 9 rem, sea cual sea el número de eventos), con tres carriles de altura constante (Review, Contact, Hypotheses; las hipótesis solo si su capa es visible). Eje de tiempo con marcas (`m:ss`) y el cursor del instante actual.
- Agrupación de eventos cercanos: función pura `clusterMoments(rows, duration, buckets)` en `web/lib/map.ts` que agrupa por cubo de tiempo (≈ 160 cubos en el ancho disponible; calcula con `ResizeObserver` el número de cubos a partir del ancho en píxeles, mínimo ≈ 14 px por cubo). Un grupo de varios eventos se dibuja como un chip con el recuento; uno solo, como su marca.
- Selección individual: al activar un chip de grupo se abre un listado (popover accesible, no modal, cierra con Escape y al elegir) con sus miembros ordenados por tiempo, cada uno un botón con su etiqueta completa («m:ss–m:ss · tipo · jugador»); al elegir uno se selecciona ese evento individual (mismo comportamiento que hoy: salta el deslizador, abre la evidencia). Una marca individual se activa directamente.
- Los review moments nunca se agrupan con nada (son 5) y siempre son visibles; los contactos y las hipótesis sí se agrupan.
- Acceso a los detalles: se conserva la lista «Moments · N» (colapsada), ahora con filtro por tipo y paginación de 50 en 50 («Show more») para 180+ filas.
- Teclado: cada marca/chip es un `button` con `aria-label`; el listado se navega con Tab; foco visible.
- Rendimiento: 180+ hipótesis y 40 contactos se pintan sin bloquear (calcula los grupos con `useMemo`).

### 2. Identificadores
- Los pines de review moments dejan de ser un número suelto: etiqueta «R1»…«R5» sobre un marcador en forma de bandera/diamante, con `data-marker="review"` y nombre accesible «Review moment N».
- Los Town Centers dejan de mostrarse con un número: marcador con la glifo de casa/TC y la etiqueta del jugador (la abreviatura que ya usa la leyenda; si no existe, «TC»), con `data-marker="town-center"` y nombre accesible «Starting Town Center · <jugador>».
- La leyenda explica los dos. Ningún marcador de review moment y de TC comparte forma ni etiqueta.

### 3. Map Replay
Barra de reproducción encima o debajo del deslizador (misma sección, reutiliza el estado `time`/`instant` de `MapInteractive`):
- **Play/Pause** (`aria-pressed`), velocidades **1×, 2×, 4×, 8×, 16×** (grupo de botones con `aria-pressed`), **−30 s / +30 s**, **Previous / Next review moment** (saltan al `t_ms` del review moment anterior/siguiente al instante actual; deshabilitados si no hay), y el deslizador existente, sincronizado.
- Reloj: avanza `instant` en tiempo de partida a `velocidad` segundos de partida por segundo real; usa `requestAnimationFrame` o un intervalo ≤ 100 ms con el tiempo real medido (no acumules error); al llegar al final se pausa; si se pulsa Play en el final, reinicia desde 0.
- Coherencia: seleccionar evidencia (un moment, una orden, un marcador del mapa), mover el deslizador a mano, usar ±30 s o Previous/Next **pausa** la reproducción y navega al instante pedido (sin saltos posteriores). Cambiar de partida o desmontar detiene el reloj (limpia el temporizador).
- Solo se reproduce la evolución temporal de los datos que ya existen: destinos, construcciones, contacto, hipótesis y review moments aparecen o se atenúan según el instante y la ventana actuales, con las reglas de hoy. **No** se interpolan posiciones ni se dibuja movimiento. Nota visible bajo la barra: «Replay shows when orders were recorded. Units are not tracked.» (catálogo).
- Atajos opcionales con el foco dentro del mapa: Espacio play/pause, `[`/`]` retroceder/avanzar 30 s. No deben capturar teclas cuando el foco está en un campo de formulario ni romper la navegación existente (flechas del deslizador, Escape).
- `prefers-reduced-motion`: sin animaciones propias; el reloj sigue siendo accionado por el usuario.

### 4. Modo expandido / fullscreen
Botón «Expand map» (`aria-pressed`): usa la API Fullscreen sobre el contenedor `.match-map`; si no existe o falla, cae a un modo expandido CSS (posición fija sobre toda la ventana, fondo `--bg`, con scroll interno). Escape o el mismo botón salen. En expandido, el canvas ocupa el máximo alto disponible sin desbordar (`height: calc(100dvh - controles)`), manteniendo la relación del mapa. El estado de selección, tiempo y reproducción se conserva al entrar y salir.

### 5. Mapa desktop-first
- En ≥ 1600 px: el panel del mapa usa el ancho disponible. Sube el ancho máximo de página solo cuando haga falta para el mapa (variable CSS nueva `--page-width-wide`; el resto de páginas las ajusta la tarea UX-2, **no toques `--page-width` global**): el panel del mapa puede romper el contenedor con `width: min(100vw - 2*gutter, 2200px)` centrado, o la solución más limpia que encuentres, sin barras de scroll horizontales.
- Disposición: canvas grande a la izquierda (≈ 70 % del ancho del panel) y columna de controles de ~22–26 rem a la derecha; panel de evidencia y enlaces **bajo el canvas** o en la columna derecha según espacio; la línea Moments ocupa todo el ancho bajo el canvas. En 1080p el canvas y la barra de reproducción deben verse sin hacer scroll vertical dentro del panel (altura del canvas ≤ ≈ 62 vh).
- Mantén la identidad visual (tokens Obsidian, clases `map-*`). 1440p (2560×1440): el canvas crece, no se queda con márgenes enormes ni líneas de texto de más de 80ch.
- Móvil (360 px): una columna; la barra de reproducción se reparte en dos filas, los botones tienen ≥ 40 px de alto; sin desbordamiento horizontal.

### 6. Textos
En `mapText` (catálogo): etiquetas de la barra de replay, velocidades, previous/next, expandir/salir, la nota del replay, los nombres accesibles de los marcadores, el filtro y «Show more». Pasan por la prueba de lenguaje prohibido.

## Fuera de alcance
`api/`, `src/`, contratos, el Coach, capacidades y puertas, Military/Economy y el resto de páginas (tarea UX-2), `--page-width` global, dependencias, datos reales.

## Datos de prueba
Amplía los fixtures sintéticos de los e2e con tres escenarios representativos de partida larga (selecciónalos por id de fixture o por un parámetro del servidor simulado): **A** 5 review moments + 8 contactos + 12 hipótesis; **B** 5 + 40 + 60; **C** 5 + 40 + 190 hipótesis y ≈ 3 000 destinos en una partida de 62 min. Con tiempos repartidos y agrupados en ráfagas, para que haya grupos reales.

## Criterios de aceptación y pruebas
1. Unitarias: `clusterMoments` (vacío, un evento, ráfaga, límites de cubo, nunca agrupa los review, orden estable), la lógica del reloj extraída como función pura (avance por velocidad, pausa al final, reinicio desde 0, ±30 s con límites), y siguiente/anterior review moment.
2. e2e (nuevo `web/e2e/map-replay.spec.ts` y ajustes de los existentes), en 1920×1080, 2560×1440 y 360×800:
   - En A, B y C la altura de la banda Moments es la **misma** (±2 px) y ≤ 9 rem; en C hay chips de grupo y al activar uno aparece su lista, de la que se puede elegir un evento individual que abre su evidencia.
   - Los marcadores `review` y `town-center` tienen formas/etiquetas distintas y nombres accesibles propios.
   - Play avanza el deslizador (usa el reloj falso de Playwright, `page.clock`, para no esperar), cambia de velocidad, pausa al seleccionar evidencia y al mover el deslizador, ±30 s y Previous/Next funcionan y se deshabilitan en los extremos, y al llegar al final se pausa.
   - Expandir entra y sale (con y sin la API Fullscreen simulada), conservando selección y tiempo.
   - A 1920×1080 el canvas ocupa ≥ 60 % del ancho del panel y a 2560×1440 es mayor que a 1920; a 360 px no hay desbordamiento horizontal.
   - Capturas con `RTSLAB_DOC_SHOTS` en las tres resoluciones y el escenario C (en `tactical-shots.spec.ts`).
3. `npm run typecheck`, `npm run lint`, `npm run build`, `npm run test:unit` y todos los e2e del mapa (`map*.spec.ts`, `tactical-review.spec.ts`, el nuevo); un spec cada vez, sin servidores simultáneos; si el runner queda colgado al limpiar en Windows, detén solo lo que lanzaste.
4. Sin regresiones: las pruebas de lenguaje y de accesibilidad existentes siguen pasando.

Archivos que puedes modificar: `web/components/obsidian/map*.tsx`, `web/lib/map.ts`, `web/lib/map.test.ts`, `web/lib/messages/en.ts` (solo `mapText`), `web/app/globals.css` (solo reglas `map-*`, `.match-map` y variables nuevas), `web/e2e/map-fixtures.mjs`, `web/e2e/map*.spec.ts`, `web/e2e/tactical-*.spec.ts`.
Prohibido: commits, instalar dependencias, subagentes, tocar `api/`, `src/` o los datos privados, y modificar los archivos de Military/Economy.
Informa: cambios por archivo, pruebas y resultados, lo no verificado y desviaciones.
