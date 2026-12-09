# Tarea UI.3: hitos del Resumen y sección Militar

Delegado por Claude. **Aprobación del usuario: PENDIENTE. POSPUESTA el 2026-12-09** a favor del motor de datos (`docs/plan_motor_datos.md`); la especificación se conserva intacta. Si esta línea dice PENDIENTE, no modifiques nada y dilo.

Modelo previsto: `gpt-6.2-sol`, esfuerzo `medium`. Rama: `codex/ui3-militar`. Requiere UI.1 y UI.2 integradas.

## Antes de empezar
Lee `src/rtslab/ui/` y, en el repositorio principal:
- `..\rts-performance-lab\docs\ui_design_system.md`.
- `..\rts-performance-lab\docs\design\ui_mockup.html` (pantallas "Resumen" y "Militar"; referencia visual, no copies su JavaScript).

## Archivos que puedes modificar (y ningún otro)
`src/rtslab/ui/data.py`, `pages.py`, `charts.py`, `theme.py`, `render_helpers.py`, `tests/test_ui.py`.

## Fuera de alcance
`metrics/`, `events/`, `knowledge/`, costes o inversión, unidades completadas, dependencias, componentes JavaScript.

## 0. Hitos del Resumen ("La partida en el tiempo", `observado`)
Sustituye al gráfico de edades del Resumen de duelo y a las filas de edad de "Frente a frente". Mismo eje y disposición enfrentada que el timeline militar, con tres filas por participante: edades (icono de la edad, hora y "N s antes" a su derecha), primera orden de cada unidad militar (icono y hora) y mejoras militares. En Team Game se conserva la carrera de edades de todos.

## Orden de la sección
Timeline militar · composición por edad · mejoras pedidas · acumulado (visible) · plegado "Otras tecnologías" · aviso de no disponibles. Se muestran los participantes elegidos (en duelo, los dos), en la rejilla adaptativa de UI.2.

## 1. Timeline militar
- Tramos de `30 × max(1, ceil(duración_s / 1500))` segundos.
- Un `st.altair_chart` **por participante** (los gráficos concatenados no se ajustan bien al ancho), todos con el mismo dominio X `[0, duración]` en minutos y el mismo ancho reservado para el eje Y (`minExtent` = `maxExtent`).
- Filas: una por unidad pedida, ordenadas por su primera orden, con el nombre como etiqueta; una fila "Mejoras" y una "Edades" junto al eje. La altura de la ventana no se puede detectar desde Python: usa filas fijas de 36 px.
- Marca: icono de la unidad con la cantidad debajo (formato de dos lecturas de UI.1, `3 o 6`). Sin icono: forma simple más cantidad. Tooltip: hora de la primera y última orden del tramo, número de órdenes, cantidad y edificios.
- Mejoras en el mismo tramo: un icono y "+N", con todas en el tooltip. Sin solapamientos.
- Franjas de fondo con las edades de ese participante (`mark_rect` con `x`/`x2`), nombradas en la fila "Mejoras".
- Si hay exactamente 2 participantes: el primero con "Mejoras" abajo y eje abajo; el segundo con "Mejoras" arriba y eje arriba, para que queden enfrentados. Con 1 o 3, todos igual que el primero.
- Participante sin órdenes militares: texto "sin órdenes militares registradas".
- Texto: órdenes emitidas, no unidades creadas; los monjes no se cuentan como militares; "Militia", "Archer", etc. nombran la línea base. Dos etiquetas: órdenes `observado`, cantidades `reconstruido`.

## 2. Composición por edad (`reconstruido`)
- `<table>`: filas = participantes, columnas = las 4 edades. La edad de una orden es la vigente según las llegadas de ese jugador (`age_at`).
- Columna final "Total" por participante (reemplaza al gráfico de barras por unidad, que se elimina; con 8 jugadores sus barras quedan lejos del nombre de la unidad).
- Celda: icono, nombre, cantidad (`3 o 6`) y barra (sólida hasta la lectura total, tenue hasta la lectura por edificio, escala común a toda la tabla).
- Distingue "sin órdenes" (edad alcanzada) de "no alcanzada".
- Añádela también al Resumen (duelo y Team Game), como un bloque más de la rejilla.

## 3. Mejoras pedidas (`observado`)
- `<table>`: filas = familias, columnas = participantes. Celda: icono y minuto de cada mejora pedida; si se pidió más de una vez, la última hora y "×N". Sin orden: `·`, con leyenda "sin orden registrada (no implica que no esté disponible)".
- Solo aparecen familias con alguna orden entre los participantes mostrados.
- Las familias viven en `data.py` como única fuente y `MILITARY_TECHS` se deriva de ellas:

| Familia | Tecnologías |
|---|---|
| Ataque cuerpo a cuerpo | Forging, Iron Casting, Blast Furnace |
| Armadura de infantería | Scale Mail Armor, Chain Mail Armor, Plate Mail Armor |
| Armadura de caballería | Scale Barding Armor, Chain Barding Armor, Plate Barding Armor |
| Ataque a distancia | Fletching, Bodkin Arrow, Bracer |
| Armadura de arqueros | Padded Archer Armor, Leather Archer Armor, Ring Archer Armor |
| Infantería | Man-at-Arms, Long Swordsman, Two-Handed Swordsman, Champion, Pikeman, Halberdier, Squires, Arson, Gambesons, Supplies |
| Arqueros | Crossbowman, Arbalester, Elite Skirmisher, Thumb Ring, Heavy Cavalry Archer, Parthian Tactics |
| Caballería | Bloodlines, Husbandry, Light Cavalry, Hussar, Cavalier, Paladin, Heavy Camel Rider |
| Asedio | Capped Ram, Siege Ram, Onager, Siege Onager, Heavy Scorpion, Siege Engineers |
| Generales | Ballistics, Chemistry, Conscription, Murder Holes, Heated Shot |

Los nombres se comprobaron contra el dataset de referencia actual. Las tecnologías únicas y mejoras de unidades únicas quedan en "Otras"; no las clasifiques por suposición.

## Retirar
La tabla cronológica de tecnologías militares (la sustituye la matriz) y el gráfico de barras por unidad (lo sustituye la columna Total). El aviso de datos no disponibles se queda.

## Criterios de aceptación (pruebas en `tests/test_ui.py`)
- Tamaño de tramo: 20 min → 30 s; 34 min → 60 s; 60 min → 90 s.
- Agregación por tramo y unidad conserva los totales de ambas lecturas de las órdenes originales.
- Hitos: una sola marca por unidad y participante, en la hora de su primera orden; las edades no alcanzadas no aparecen.
- Una orden en el instante exacto de llegada cuenta en la edad nueva.
- "sin órdenes" y "no alcanzada" aparecen en sus casos.
- Mejora repetida: última hora y "×2". Tecnología no clasificada: fuera de la matriz y presente en "Otras".
- Ninguna vista suma participantes distintos.
- Sin iconos y sin órdenes militares: se renderiza sin excepción.

## Pruebas
Con `PYTHONPATH=src`: `..\rts-performance-lab\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests`
Tipos: `pyright --pythonpath ..\rts-performance-lab\.venv\Scripts\python.exe`

## Prohibido
Commits, instalar dependencias, subagentes, leer datos privados.

## Informa
Cambios por archivo según estos criterios, pruebas y resultados, lo no verificado y desviaciones.
