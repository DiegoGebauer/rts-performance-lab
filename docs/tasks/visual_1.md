Delegado por Claude. Plan aprobado por el usuario el 2026-12-16: este encargo es el plan, implementa directamente.
Nivel: Feature (frontend completo). Modelo y esfuerzo: gpt-6.2-sol medium.
Skills: ninguna `aoe2-*`.

# Visual 1: consolidación visual para una versión demostrable

## Objetivo
La misma aplicación y las mismas capacidades, en una interfaz compacta, legible al 100 % de zoom y con identidad propia para jugadores competitivos. Sirve como demostración de portafolio.

## Archivos
Puedes modificar `web/**` salvo `web/lib/api-types.ts`, `web/package.json` y `web/package-lock.json`.
**Fuera de alcance:** `api/`, `src/`, `scripts/`, `tests/` (Python), `docs/` y el resto del repositorio; el contrato HTTP; algoritmos del Coach, parser, métricas y Capability Gates; dependencias nuevas; datos nuevos; textos de los hallazgos del Coach; traducir pantallas que hoy están en español.

## Referencias (leer)
- `docs/design/ui_mockup.html`: maqueta original. Lo que se recupera es su **timeline enfrentado**: por jugador, una pista de edades, una fila por tipo de unidad militar y una de tecnologías, con bandas de edad y el rival en espejo.
- `docs/design/c2a/README.md`: decisión vigente «Obsidian» con escudos e iconos locales.
No copies diseños, código ni assets de otros productos.

## Sistema de diseño
**Color.** Se conservan `--bg #13171d`, `--surface #1a1f27`, `--raised #222833`, `--rule #2d3541`, `--ink #e7eaef`, `--muted #9ba5b4`, los colores de jugador y de recursos. Un único acento cálido, ámbar `#f0a35e` (la identidad original), solo para **tiempo**: edades, ventanas de revisión, pestaña activa y el marco de «Practice next» (sustituye a `--special`). El color nunca va solo: siempre con nombre, forma o texto.
**Tipografía** del sistema: `Palatino Linotype` (marca, títulos de página, nombres de civilización y de edad); `Bahnschrift` (lo demás, cifras tabulares). Escala en px: 12 (mínimo absoluto), 13, **14 base**, 16 título de panel, 20 título de página, 24 resultado. Interlineado 1.4. Texto corrido ≤ 80 caracteres.
**Espaciado** 4 / 8 / 12 / 16 / 24. Panel 12 px; fila de tabla ≈ 30 px; separación entre paneles 12 px.
**Compact.** Un conmutador global «Comfortable / Compact», recordado en `localStorage` (`data-density` en `<html>`): reduce rellenos, filas y alturas de pista; base 13 px; nada baja de 12 px ni se oculta. Sin errores de hidratación.
**Iconos:** `LocalIcon`/`CivEmblem` existentes (civs, unidades, tecnologías, edades si la API los sirve). Sin iconos habilitados, fallbacks propios y legibles (monograma, numeral romano). No añadas imágenes del juego.
**Estados:** hover, focus visible, activo, seleccionado y deshabilitado coherentes en botones, pestañas, filas y marcas. `prefers-reduced-motion` respetado; sin animaciones decorativas.
**Evitar:** rótulos en MAYÚSCULAS, etiquetas sobre los títulos, gradientes decorativos, sombras genéricas, rejillas de tarjetas idénticas.
**Evidencia y avisos:** compactos, nunca eliminados. Si todas las filas de un bloque comparten evidencia, una etiqueta en su cabecera; si difieren, por fila. Los avisos de calidad y experimentales van en una línea, con el detalle desplegable.

## Anchos
Se diseña para 1920×1080 y 2560×1440 CSS px y debe seguir siendo cómodo a **1536×864** (1080p con escalado 125 %) y sin desbordamiento horizontal de página a 1280×720 y 390 px. Contenido centrado con ancho máximo útil (≈1800 a 1920, ≈2350 a 2560). Al ensanchar caben más bloques; **el texto y los iconos no crecen**. Ningún texto dentro de un SVG escalado por `viewBox`.

## 1. Timeline interactiva (sustituye al gráfico de «Key moments»)
Componente nuevo en HTML/CSS (o SVG dibujado a píxeles reales con `ResizeObserver`), en Match Review, con los datos que ya llegan: `match.timeline`, `match.age_ups`, `match.military`, `match.review`.
- Participantes: el par visible (1v1: tú y rival, en espejo respecto a una regla de tiempo central).
- Por jugador: **Edades** (◇ orden de avance, ◆ llegada observada con escudo/numeral y hora, diferencia entre ambos); **una fila por tipo de unidad militar** pedida (las de `match.military.units`; si superan 6, las menos pedidas en «Other units»), con cantidades; **Tecnologías** (órdenes de investigación, militares destacadas).
- Bandas de fondo por edad que empiezan **solo** en una llegada conocida. Si la llegada es desconocida no hay cambio de banda: solo la orden, y se dice.
- Todo es una **orden** salvo la llegada observada. No dibujes duraciones de investigación o producción, finalizaciones, unidades vivas ni llegadas inventadas. El contrato web no trae llegadas estimadas como eventos: la estimación solo aparece en las ventanas de los hallazgos que la declaran (`evidence: estimated`), con trazo discontinuo.
- **Agrupación:** marcas de una fila a menos de ~24 px se unen en una con recuento; al activarla se listan sus eventos con hora y evidencia. Al hacer zoom se separan.
- **Tooltip** por hover y foco: hora, jugador, qué se ordenó, cantidad y evidencia.
- **Zoom temporal:** botones −, +, «Fit», teclado (+, −, 0) y Ctrl+rueda, con desplazamiento horizontal propio; rótulos de fila fijos. La rueda sin Ctrl no se secuestra.
- **Capas:** conmutadores Ages / Military / Technologies.
- **Coach 8:** los hallazgos con ventana (la lógica actual de `findingInterval`) aparecen como marcadores numerados en una pista de revisión; el mismo número va en su tarjeta. Activar marcador, tarjeta o «Show mm:ss–mm:ss» resalta la ventana, marca la tarjeta seleccionada y centra la ventana si hay zoom.
- **Mapa:** se conserva `seekRequest`. Activar un evento o una ventana lleva el mapa a ese instante. Añade a `MatchMap` un aviso opcional del instante actual para pintar un cursor en la timeline; la reproducción del mapa no debe volver a calcular la timeline en cada fotograma.
- Teclado: todas las marcas alcanzables y con nombre accesible. Conserva la lista textual «Key moments by participant» y la versión móvil. La región «Key moments» y su estado «Review interval …» se mantienen.
- La agrupación, escala y ticks van en funciones puras de `web/lib/` con pruebas unitarias.

## 2. Match Review
El jugador debe ver qué revisar, cuándo y por qué sin desplazarse.
```
[cabecera compacta: civ · resultado, duración, mapa · civ]   [pestañas]
┌ raíl de revisión (≈380–460 px) ┐ ┌ Key moments: timeline ──────────────┐
│ What to improve (1,2,…)        │ │ − + Fit   Ages Military Technologies │
│  [12:30–16:50] qué · por qué   │ │ You: edades / unidades / tecnologías │
│  Evidence ▸                    │ │ ── regla de tiempo · revisión ──     │
│ What you did well              │ │ Opponent (espejo)                    │
│ Practice next (marco ámbar)    │ └──────────────────────────────────────┘
└────────────────────────────────┘ ┌ Strategic review (contexto) ─────────┐
┌ Match map, a todo el ancho ───────────────────────────────────────────────┐
```
- Jerarquía: mejoras primero, con la ventana como botón destacado; fortalezas compactas (una línea si no hay); contexto estratégico y matchups después; evidencia plegada.
- A 1920×1080, sin desplazar: cabecera, pestañas, la primera mejora con su botón y la timeline de ambos jugadores. A 1536×864: la primera mejora y el inicio de la timeline. Por debajo de ~1300 px, una columna.
- El mapa sigue siendo un elemento destacado y grande, con **todos** sus controles, capas y funciones. Compacta su columna (reproducción en una barra junto al control de tiempo; capas al lado) sin perder ninguno.

## 3. Resto
- La pestaña de partida «Performance» pasa a llamarse **Execution** (etiqueta y título; la ruta no cambia). El enlace global «Performance» sigue siendo Player Performance.
- **Economy, Military, Strategy, Execution:** tablas de ancho contenido (etiqueta y valor cerca), dos columnas en ancho, gráficos con alturas coherentes, los mismos datos y desplegables.
- **Player Performance:** barra de filtros compacta; en ancho, rejilla con «What to work on», fortalezas y diferencias en columnas; gráfico de civilizaciones con su tabla; matriz de aperturas y evolución lado a lado. Ningún dato ni denominador desaparece.
- Inicio, Historial, Ajustes y Data & Methodology: el mismo sistema, sin rediseñar su contenido.

## Fixture y capturas
- `web/e2e/showcase-fixtures.mjs`: una partida **sintética e inventada** con material suficiente (dos jugadores, 3 edades, 5–6 tipos de unidad por lado, varias tecnologías, órdenes agrupables, hallazgos con ventana, matchups, mapa mediante los fixtures de mapa). Respeta el contrato 8; nombres ficticios. Servida por `fake-api.mjs`.
- `web/e2e/showcase.spec.ts`: se omite salvo `SHOWCASE_DIR`; guarda a 1920×1080 y 2560×1440 Review, Economy, Military, Strategy, Execution, Player Performance, Historial e inicio. Debe funcionar **también sobre la interfaz anterior** (commit `9b377fe`), para comparar: usa solo selectores presentes en ambas. Iconos deshabilitados. No versiones las imágenes: las genera Claude.

## Criterios de aceptación y pruebas
En `web/`: `npm run typecheck`, `npm run lint`, `npm run test:unit` y `npx --no-install playwright test`, todos sin fallos.
- e2e nuevos: tooltip, agrupación y su lista, zoom y «Fit», capas, marcador ↔ tarjeta ↔ ventana, mapa sincronizado en ambos sentidos, nombre Execution, Compact persistente, sin desbordamiento horizontal a 390, 1280, 1536, 1920 y 2560, tamaño de letra mínimo 12 px.
- Los e2e existentes conservan su cobertura funcional. Solo puedes cambiar aserciones que codifican el diseño anterior (anchos, alturas de gráfico, el nombre «Performance» de la pestaña, estructura de «Key moments»), y **lista cada cambio con su motivo**. No elimines ni debilites comprobaciones de comportamiento, evidencia o avisos.
- Sin pérdida de información: enumera en tu informe cualquier dato que haya cambiado de sitio o quedado plegado.

## Prohibido
Commits, instalar dependencias, subagentes, red, leer datos privados (`data/`, `research/_local`, `research/_private`, `config.local.toml`).

## Informa
Cambios por archivo, pruebas y resultados, aserciones modificadas, datos reubicados, lo no verificado y desviaciones. Detén solo los procesos que tú inicies.
## Cierre (2026-12-16)
Implementado por Codex y auditado por Claude, que corrigió en una pasada:
- El separador «·» escrito como «?» en los totales de «Other units», y BOM en archivos nuevos.
- Una marca de revisión por hallazgo: ahora una por intervalo, dibujada con su duración.
- Los grupos usan un círculo distinto de las cantidades `×n`.
- Diferencia de llegada entre jugadores (la especificación era ambigua).
- Columnas en Military sin cambiar el orden de lectura, Execution y «What to work on».
- El cursor del mapa ya no aparece en el final de la partida antes de usarlo.
- Partida de demostración con inversión, producción, estrategia y una segunda ventana de revisión.

Aserciones cambiadas respecto a `9b377fe`: las que lista el informe de Codex (pista HTML en vez de SVG, «Execution», orden de secciones, ancho y altura de gráficos) y el selector de columnas de Military en `review.spec.ts`.

## Corrección tras la validación con una partida real (2026-12-16)
Hecha directamente por Claude, dentro del alcance aprobado:
- **Timeline:** fichas con icono y `×n` ordenadas en lugar de círculos con recuento; una marca por orden; sin solapes (e2e con órdenes densas a 1280 y 1920).
- **Economy y Military:** los paneles ya no se estiran; en Military, unidades a la izquierda y tiempos y mejoras a la derecha.
- **Mapa:** no era una regresión ([diagnóstico](visual_1_diagnostico.md)); se corrigió el rótulo final de su eje, que se partía en vertical.
- Aserciones cambiadas: el selector de columnas de Economy en `review.spec.ts`; la prueba de tooltip espera a que cargue el mapa (falló una vez en la suite completa y pasó 8 de 8 a solas).
