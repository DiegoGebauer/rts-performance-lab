# C2a: estudio visual (2026-12-11)

> **Decisión (76):** se elige **Obsidian**, con escudos reales de civilización e iconos locales de AoE2. La recomendación de abajo (Castle Steel) no se adoptó.

Solo estudio y maquetas: no es una implementación. Datos **sintéticos e inventados**: un 1v1 en Arabia, Franks contra Mongols, con «You» y «Opponent». No proceden de ninguna partida real. Criterios: `docs/product_acceptance_criteria.md`.

## Cómo verlo
- Abre `docs/design/c2a/study.html` en el navegador. Es un archivo autónomo, sin dependencias ni red.
- La barra negra superior cambia de dirección y no forma parte del producto.
- Las pestañas Match Review, Economy y Military son navegables. En Economy, los botones cambian la métrica del gráfico y al pasar el ratón aparecen los valores.
- **Capturas**, en `docs/design/c2a/screens/`:
  - `<dirección>-<vista>-1440.png`, a escritorio;
  - `<dirección>-review-390.png` y `<dirección>-economy-390.png`, a móvil.

## Qué es común a las tres direcciones (decisión de contenido, no de estilo)
La estructura es idéntica en las tres, para que la comparación aísle el lenguaje visual.
- **Navegación (N1, N2):** Match Review · Economy · Military · Strategy · Performance. Data & Methodology va como enlace secundario arriba.
- **Match Review, legible en 30 s:**
  1. **«What stood out»**: tres hallazgos tipados (Key difference, Observed fact, Strategic hypothesis), cada uno con su etiqueta de evidencia.
  2. **«Practise next»**, el único elemento dorado.
  3. **«Key moments»**: línea de tiempo de dos carriles con las edades, la primera orden de cada línea y el final, y el hueco clave anotado («Castle 2:35 later»). Es el elemento memorable.
  4. **«At a glance»**: tres filas con la diferencia.
- **Economy (E1–E3):**
  1. Tabla directa con Food, Wood, Gold y Stone, el valor de cada jugador y «You vs opponent».
  2. «Over time» con **una métrica a la vez**, elegida con un botón, y una línea por jugador con etiqueta directa al final.
  3. «Where it went»: barras pareadas por categoría.
- **Military (M1, M2):**
  1. Composición por jugador: icono, línea y número de órdenes.
  2. Tabla de **Timings** con la diferencia.
  3. Mejoras ordenadas en el tiempo.
  4. La inversión militar, plegada al final.
- **Evidencia (V1, V2):** una etiqueta con glifo y texto (● Observed, ◌ Estimated) junto a cada métrica. La metodología va en «How this is calculated», plegada. Ningún párrafo de limitaciones se repite.
- **Colores con significado, iguales en las tres:**

  | Uso | Colores |
  |---|---|
  | Jugadores (convención AoE2) | azul `#4a7fe8`, rojo `#e0483e` |
  | Recursos | Food `#d9604a`, Wood `#b07d45`, Gold `#e2b93b`, Stone `#a9adb3` |

  **El dorado especial** (`--special`) solo enmarca «Practise next»: es un borde, nunca un relleno ni una barra, para no confundirlo con el recurso Gold.
- **Diferencias en texto:** se escriben como «2:35 later» o «−1,420 less», sin verde ni rojo de estado. Así no se confunden con los colores de jugador y no juzgan si una diferencia es buena o mala.
- **Iconos:** los de recurso son marcadores dibujados para el estudio, y las unidades usan casillas con iniciales. En el producto se usarán los **iconos locales de AoE2** (`LocalIcon`, servidos desde la instalación del usuario). No se incluyen recursos gráficos del juego en el repositorio.

## Las tres direcciones
| | Obsidian | Castle Steel | Dark Medieval |
|---|---|---|---|
| Fondo y superficie | `#13171d` / `#1a1f27` (gris azulado) | `#1c1d1e` / `#252627` (gris piedra neutro) | `#161419` / `#1e1b21` (tinta, gris violáceo muy apagado) |
| Texto | `#e7eaef` / `#9ba5b4` | `#e6e4df` / `#a8a59e` | `#ece6da` / `#a7a09a` |
| Títulos | Bahnschrift seminegrita | Bahnschrift **condensada** | **Palatino Linotype** |
| Paneles | Planos, borde fino, radio 6 px | **Placas biseladas**: cabecera de acero con remaches, textura de piedra casi imperceptible, radio 2 px | Planos; las cabeceras llevan una doble línea y un rombo |
| Marca de jugador | Hexágono | Placa cuartelada | **Escudo heráldico** |
| Pestaña activa | Subrayado | Placa elevada | Subrayado con tipografía serif |
| Carácter | Herramienta moderna y limpia, la más legible y la menos «AoE2» | Recuerda los paneles de piedra y metal del interfaz del juego sin marrón ni amarillo | La identidad medieval más clara; con más adornos sería temática |

Todas las fuentes son del sistema (Windows): no se descargó ninguna.

## Hallazgos de color (validador de paletas, modo oscuro)
- **1v1 (azul frente a rojo):** pasa todas las comprobaciones sobre las tres superficies, también la del daltonismo.
- **Ocho colores de jugador de AoE2:** **fallan** como paleta categórica. Azul y púrpura se confunden con deuteranopia (ΔE 3,4), y gris y cian quedan cerca incluso con visión normal (ΔE 11,6). Son una convención del juego y no se cambian, así que **en team games el color nunca va solo**:
  - siempre con nombre;
  - agrupado por equipo;
  - en los gráficos, el participante elegido se resalta y los demás pasan a gris.
- **Cuatro colores de recurso:** también fallan como paleta categórica (Wood y Food, ΔE 2,5 con protanopia). Por eso **nunca codifican series en un gráfico**: el gráfico muestra una métrica a la vez (E3) y el recurso siempre lleva su icono y su nombre.

## Recomendación
**Castle Steel como base**, con una opción: tomar de Dark Medieval los **escudos heráldicos** de jugador.
- Es la única de las tres que reconoce el mundo de AoE2 (piedra y acero) sin volver al amarillo y al marrón.
- Conserva la legibilidad de Obsidian, porque la textura es casi imperceptible y el bisel solo está en las cabeceras.
- Dark Medieval, con la tipografía serif en todos los títulos y adornos, se acerca a lo temático y lee peor en tamaños pequeños.

## Pendiente de decidir antes de implementar (C2b)
- La dirección elegida y si se adoptan los escudos.
- **Team games:** una maqueta propia (selector de participante y agrupación por equipo), que este estudio no cubre.
- **Móvil:** las pestañas se desplazan en horizontal y la línea de tiempo de Match Review se encoge. Probablemente necesite una versión vertical.
- **Strategy y Performance:** solo tienen un marcador de posición. Su contenido llega con S1 (`docs/tasks/s1_strategy_intelligence.md`) y con C2b.
