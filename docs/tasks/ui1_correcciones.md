# Tarea UI.1: correcciones de auditoría (ronda única)

Delegado por Claude. **Plan aprobado por el usuario el 2026-12-09** (incremento UI.1; esta es su ronda de correcciones).

Modelo: `gpt-6.2-sol`, esfuerzo `medium`. Rama: `codex/ui1-veracidad`. El worktree ya contiene tu implementación de `..\rts-performance-lab\docs\tasks\ui1_veracidad.md`, sin commit: corrige sobre ella, no la descartes.

## Archivos que puedes modificar (y ningún otro)
`src/rtslab/ui/data.py`, `pages.py`, `charts.py`, `theme.py`, `render_helpers.py`, `tests/test_ui.py`.

## Correcciones

1. **Idle TC pierde las edades no alcanzadas.** Comprobado en el navegador: un jugador sin Imperial ya no tiene "Imperial" en el eje; antes se mostraba "—".
   - Las 4 edades aparecen siempre en el eje, en orden.
   - Donde un participante mostrado no alcanzó la edad, el texto "no alcanzada" ocupa el sitio de su barra (con varios jugadores, en su posición). Nunca 0.
   - El texto de la vista conserva que "no alcanzada" no es 0 s.

2. **Advertencias eliminadas al reescribir textos.** Restáuralas, conservando lo nuevo:
   - Actividad: "no es eAPM (no distingue los comandos efectivos)".
   - Timeline: "son órdenes emitidas, no completadas".
   - Historial: la advertencia de muestra que existía ("Con N partidas no hay base para hablar de tendencia: se muestran los puntos, sin línea ni promedio." si N < 20; si no, "Interpreta con cautela: la muestra mezcla mapas y rivales."), con N = partidas dibujadas en el gráfico.
   - Resumen, tarjeta de Idle TC: además de "TC-segundos, suma de N TC", "error medio ~34 s por edad".

3. **Etiquetas de evidencia incoherentes** (el mismo dato aparece como observado en un sitio y reconstruido en otro). Regla única:
   - `observado`: edades, casas (tarjeta y gráfico), mercado, comandos (tarjeta, gráfico de Actividad y tabla por tipo), tecnologías, Timeline, Feudal del Historial.
   - `reconstruido`: cifras que dependen de la lectura de `amount` (aldeanos y unidades militares, en tarjeta y gráficos), Build order y la tabla del Historial.
   - `estimado`: Idle TC.

4. **Militar, gráfico por unidad.**
   - Las cantidades solo se ven al pasar el cursor. Añade la cifra al final de cada barra con el formato de `amount_text` (`27 o 39`), sin que se corte en el borde derecho ni sumar jugadores.
   - Los símbolos de la leyenda se ven atenuados por la capa tenue: deben tener opacidad completa.
   - Ordena las unidades por la mayor cantidad de un solo participante (descendente), sin sumar jugadores; hoy quedan alfabéticas.

## Criterios de aceptación (con prueba en `tests/test_ui.py`)
- Idle TC: jugador sin Imperial → el gráfico tiene las 4 edades y una marca "no alcanzada" solo en Imperial; ninguna cifra 0 en su lugar.
- Los textos del punto 2 aparecen en sus vistas.
- Casas lleva la misma etiqueta en Resumen y Economía.
- Barras militares: texto `3 o 6` para el jugador con dos lecturas y `2` para el otro; ningún total entre jugadores.
- Las pruebas de la primera ronda siguen pasando.

## Pruebas
Con `PYTHONPATH=src`: `..\rts-performance-lab\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests`
Tipos: `pyright --pythonpath ..\rts-performance-lab\.venv\Scripts\python.exe` (sin diagnósticos nuevos frente a HEAD)

## Prohibido
Commits, instalar dependencias, subagentes, leer datos privados, cambiar la distribución de pantallas o hacer mejoras no listadas.

## Informa
Cambios por archivo según estos criterios, pruebas y resultados, lo no verificado y desviaciones.
