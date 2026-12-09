# Tarea UI.2: estructura adaptativa, identidad, selectores y "Frente a frente"

Delegado por Claude. Plan aprobado por el usuario el 2026-12-09.

Modelo previsto: `gpt-6.2-sol`, esfuerzo `medium`. Rama: `codex/ui2-estructura`. UI.1 ya está integrada (`c3ecef8`): parte de ahí y conserva su comportamiento.

## Antes de empezar
Lee `src/rtslab/ui/` y, en el repositorio principal:
- `..\rts-performance-lab\docs\ui_design_system.md` (tokens, adaptación al ancho, pantallas, inventario).
- `..\rts-performance-lab\docs\design\ui_mockup.html` (referencia visual; no copies su JavaScript).
- `..\rts-performance-lab\docs\design\chatgpt\` (solo orientación visual: manda el sistema de diseño; ignora sus datos ficticios y su notación de rangos).

## Prioridades del usuario
Identidad visual nueva; aprovechar el ancho, sobre todo en 1920×1080 y 2560×1440, sin zonas vacías grandes; navegación, cabecera y selectores; distribución adaptativa; Build order. **Conserva los iconos que hoy se muestran y todas las funciones y métricas.**

## Eliminaciones aprobadas (no quites nada más)
Barra lateral (su contenido pasa a la fila superior, "Datos" y el pie); tarjetas del Resumen y "Hallazgos" (pasan a "Frente a frente" y bloques); selector de participante propio de Build order; barra de herramientas de Streamlit.

## Archivos que puedes modificar (y ningún otro)
`src/rtslab/ui/app.py`, `pages.py`, `data.py`, `charts.py`, `theme.py`, `render_helpers.py`, `.streamlit/config.toml`, `tests/test_ui.py`, `ARCHITECTURE.md` (solo la fila de `ui/app.py`).

## Fuera de alcance
`metrics/`, `events/`, `ingest/`, `knowledge/`, `storage/`, `service`, Idle TC Rate, dependencias, fuentes o imágenes externas, componentes JavaScript, el timeline de hitos, el timeline militar, la composición y la matriz (UI.3).

## Requisitos
1. **Sin barra lateral.** Fila superior: marca · selector de partida (ancho) · "Analizar última partida" · `st.popover("Datos")` con importar, nombre de la última grabación, leyenda de evidencia y atribución. Los mensajes de análisis y error se conservan. El aviso de iconos y no afiliación queda además visible en una línea al pie de cada sección cuando hay iconos (condición de `research/licensing.md`).
2. **Selector de partida** (`key="hist"`): etiqueta construida por una función pura en `data.py`.
   - Duelo: `Franks vs Britons · Arabia · 34:10 · Victoria (inf.) · 05 dic 21:14`; primero tu civ si se conoce.
   - Resto: `8 jugadores · Tú: Franks · Black Forest · 52:30 · 03 dic 20:02`.
   - Se omite lo que no exista. Una partida no utilizable lo dice. Sin "vs", rival ni resultado fuera de un duelo confirmado.
3. **Cabecera persistente** (no en Historial). Duelo: emblema, civ y rol a cada lado; en el centro resultado "(inferido)" o desconocido, mapa, duración y `1v1 ranked`. Sin identificadores internos (`ranked_1v1`). No repite las horas de edad. Sin duelo confirmado: una línea con mapa, duración y número de jugadores, sin resultado ni bandos. Los avisos actuales (sin `my_profile_ids`, final no confirmado, equipos sin verificar) se mantienen.
4. **Navegación** (`key="nav"`): `st.segmented_control` horizontal, `required=True`, `persist_state="session"`, etiqueta oculta, en este orden: Resumen, Militar, Build order, Economía, Timeline, Actividad, Historial, Validación técnica. Debe verse completa a 1280 px.
5. **Participante global** (solo sin duelo confirmado): `st.pills` multiselección bajo la cabecera, clave por partida, `persist_state="session"`. Por defecto, `me` o el primero. Máximo 3: si se eligen más, usa los 3 primeros y dilo. Si no queda ninguno, usa el predeterminado.
   - Resumen: todos, resaltando los elegidos. Gráficos de líneas: el resto atenuado. Barras, tablas, Militar, Build order (reemplaza su selector propio) y Timeline: solo elegidos. Validación técnica: todos. Idle TC se decide sobre los participantes mostrados (los dos en duelo).
6. **Etiquetas** fuera de duelo: `Tú`, y `Britons (J5)` para los demás (`J5` si no hay civ).
7. **"Frente a frente"** (duelo): función pura que devuelve las filas y una tabla HTML (`<table>`, texto escapado). Filas: llegada a Feudal, Castillos e Imperial (omite la que nadie alcanzó; "no alcanzada" para quien no; UI.3 las traslada a los hitos); primera orden militar; aldeanos pedidos hasta el minuto 10 (solo si dura ≥10 min); unidades militares pedidas; casas ordenadas; comandos/min (no es eAPM). En las filas de tiempo, "N s antes" en el lado anterior. Sin colores de mejor/peor ni causas. Cada fila lleva el icono que hoy tiene su tarjeta, si lo hay. Las filas de aldeanos y unidades militares usan las dos lecturas de UI.1 (`24 o 30`) y van marcadas `reconstruido`; las demás, `observado`.
   - Reemplaza a las tarjetas y a los hallazgos. Elimina `findings` y sus dos pruebas; traslada sus garantías (sin datos no se inventa nada, sin lenguaje causal) a las pruebas nuevas.
8. **Resumen:** gráfico de edades a todo el ancho; Frente a frente; el bloque de Idle TC y Housed de UI.1; y los acumulados de aldeanos, unidades militares y casas (reutiliza los gráficos). En Team Game: participantes, edades de todos, cifras de los elegidos sin diferencias, e Idle TC.
9. **Rejilla adaptativa (hazla primero).** Cada bloque es un `st.container(key=...)`; la disposición se define con CSS sobre `.st-key-*` según la tabla de anchos del sistema de diseño. Sin `st.columns` para los bloques, sin ancho máximo, sin desplazamiento horizontal y sin ocultar nada en pantallas pequeñas. Letra e iconos de tamaño fijo. Si el DOM de Streamlit no permite la rejilla, detente e infórmalo.
10. **Economía** e **Historial** usan la misma rejilla. En Historial, los puntos de Feudal usan el emblema de tu civ (punto simple si no hay icono).
11. **Build order:** tabla HTML por participante (icono, tiempo, tipo, orden; texto escapado), sin scroll interno; mismos filtros y agrupaciones.
12. **Identidad:** colores del sistema de diseño en `theme.py`, `data.py` (`OWN`, `RIVAL`, `OTHERS`) y `[theme]` de `.streamlit/config.toml`; tipografía indicada; foco visible por teclado.
13. `.streamlit/config.toml`: `[client] toolbarMode = "minimal"`.
14. **Detalles vistos al validar UI.1:**
    - La leyenda del gráfico de Idle TC comparable queda pegada al aviso: deja separación.
    - Historial: el cursor muestra `feudal_min` (debe decir "Llegada a Feudal (min)") y el eje puede mostrar decimales largos.
15. **Comparabilidad de Idle TC.** Se mantienen las condiciones y avisos de UI.1 y se añade una: lado a lado solo si todos los participantes mostrados tienen el mismo `n_tcs`. Si difiere o falta, un participante cada vez, con el motivo. Va en `idle_comparison_issues`, única fuente para Resumen y Economía.
    - En la vista lado a lado: "El mismo número de TC no implica el mismo tiempo operativo: estas diferencias no demuestran una mejor gestión económica."
    - Aclara una vez en el bloque que N son los TC que recibieron órdenes de aldeano en toda la partida, no los operativos en cada edad.
    - Sin cifras de diferencia, colores de mejor/peor ni frases que sugieran quién gestionó mejor.

## Criterios de aceptación (pruebas en `tests/test_ui.py`)
- Idle TC: con distinto `n_tcs` y contadores en cero no es comparable y dice por qué; con el mismo es comparable y muestra la advertencia; con `n_tcs` ausente no es comparable.
- El aviso de no afiliación aparece fuera de "Datos" cuando hay iconos.
- Etiquetas del selector: duelo con y sin resultado, y Team Game sin "vs", "Rival", "Victoria" ni "Derrota".
- Filas de "Frente a frente": diferencia en segundos correcta, "no alcanzada", ninguna fila de Idle TC (tiene su propio bloque), lista vacía sin datos.
- En Team Game, cambiar el participante cambia las columnas de Build order, y la elección se conserva al cambiar de sección. Nunca hay más de 3.
- Todas las secciones se renderizan sin excepción con `at.segmented_control(key="nav")` en resultados completos, incompletos, Team Game y 2 jugadores sin ranking.
- Abrir una partida desde Historial sigue funcionando.
- Sin iconos instalados no falla ni quedan huecos sin texto.
- Cada bloque del Resumen tiene su clave de contenedor; el CSS no contiene `display:none` para bloques de datos ni un `max-width` de página.
- Ningún color de `OTHERS` coincide con `RIVAL` ni con el ámbar de estructura.

La disposición por resolución la valida Claude con Playwright (sistema de diseño, "Validación visual").

## Pruebas
Con `PYTHONPATH=src`: `..\rts-performance-lab\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests`
Tipos: `pyright --pythonpath ..\rts-performance-lab\.venv\Scripts\python.exe`

## Prohibido
Commits, instalar dependencias, subagentes, leer datos privados.

## Informa
Cambios por archivo según estos criterios, pruebas y resultados, lo no verificado y desviaciones.
