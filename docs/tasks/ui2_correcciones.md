# Tarea UI.2: correcciones de auditoría (ronda única)

Delegado por Claude. **Plan aprobado por el usuario el 2026-12-09** (incremento UI.2; esta es su ronda de correcciones).

Modelo: `gpt-6.2-sol`, esfuerzo `medium`. Rama: `codex/ui2-estructura`. El worktree ya contiene tu implementación de `..\rts-performance-lab\docs\tasks\ui2_estructura.md`, sin commit: corrige sobre ella, no la descartes.

## Archivos que puedes modificar (y ningún otro)
`src/rtslab/ui/data.py`, `pages.py`, `charts.py`, `theme.py`, `render_helpers.py`, `tests/test_ui.py`. **No toques `tests/test_assets.py`**: su corrección la aplica Claude con autorización del usuario.

## Correcciones (comprobadas en el navegador con Playwright)

1. **"Avance de edades": filas, etiquetas e iconos superpuestos.** La altura total del gráfico (`36 × participantes + 24` px) incluye leyenda y eje, y deja menos de 36 px de área útil por fila: en 1v1 las dos filas se funden en una línea y, con 8 participantes, "Oscura/Feudal/Castillos" de cada fila tapan a las de la siguiente.
   - Cada participante dispone de al menos 40 px de área útil, más el espacio de leyenda y eje (p. ej. `40 × n + 70`). Ninguna etiqueta ni icono se solapa con los de otra fila, en 1v1 y con 8 participantes, a 1280 px y a 1920 px.

2. **Huecos verticales en la rejilla.** Con bloques de distinta altura, la rejilla por filas deja zonas vacías de 300 px o más (p. ej. bajo "Frente a frente" y bajo "Órdenes de aldeanos" cuando "Idle TC" es más alto; bajo "Mercado"). El usuario pidió aprovechar el espacio en 1920 y 2560.
   - Empaqueta los bloques por columna en lugar de por fila (por ejemplo, CSS `column-count` con `break-inside: avoid` y los bloques de ancho completo con `column-span: all`), u otra técnica solo de CSS que consiga lo mismo.
   - Mismas columnas por ancho que la tabla del sistema de diseño (1/1/2/3/4), mismas claves `st-key-*`, ningún bloque oculto, sin ancho máximo ni desplazamiento horizontal, letra e iconos de tamaño fijo, sin `display:none` en bloques de datos.
   - Criterio que medirá Claude: entre dos bloques consecutivos de una misma columna no hay más de 24 px de hueco, y las columnas terminan a alturas parecidas (diferencia ≤ 30 % de la altura del conjunto).
   - Elimina las reglas CSS que dejen de usarse (p. ej. la de 6 columnas entre 2400 y 3199 px, que no se aplica).
   - Si el DOM de Streamlit no permite empaquetar por columna, detente e infórmalo.

3. **Idle TC lado a lado: acumulado que invita a comparar.** La línea "Idle TC acumulado en edades con estimación · Tú: 957 TC-s · Rival: 249 TC-s" suma edades distintas (4 frente a 3) y presenta cifras comparables, contra lo aprobado (no presentar diferencias como mejor gestión).
   - Esa línea solo aparece cuando se muestra **un** participante. En la vista lado a lado no hay totales: solo las barras por edad y la advertencia.

4. **Build order:** la cabecera "Tiempo" se parte ("Tiemp/o"). Que no se parta a ningún ancho (`white-space:nowrap` y ancho suficiente).

5. **Historial, gráfico de Feudal:** el área útil queda en unos 45 px porque las fechas verticales ocupan casi toda la altura. Aumenta la altura para que el área útil sea de al menos 120 px.

6. **"N s antes":** muestra segundos enteros (como las tarjetas anteriores: `17 s antes`), no decimales (`62.35 s`). Si el redondeo da 0, no añadas "antes".

## Criterios de aceptación (con prueba en `tests/test_ui.py`)
- `age_race` tiene una altura de al menos `40 × participantes + 60`, con 2 y con 8 participantes.
- Lado a lado (mismo `n_tcs`, sin órdenes a varios TC) no aparece "Idle TC acumulado"; con un participante sí.
- La diferencia de tiempos se muestra en segundos enteros; con una diferencia menor de medio segundo no se añade "antes".
- Las pruebas de la primera ronda siguen pasando.

## Pruebas
Con `PYTHONPATH=src`: `..\rts-performance-lab\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests` (solo deben fallar las 2 pruebas conocidas de `tests/test_assets.py`).
Tipos: `pyright --pythonpath ..\rts-performance-lab\.venv\Scripts\python.exe` (sin diagnósticos nuevos frente a la base).

## Prohibido
Commits, instalar dependencias, subagentes, leer datos privados, cambiar contenidos o pantallas, o hacer mejoras no listadas.

## Informa
Cambios por archivo según estos criterios, pruebas y resultados, lo no verificado y desviaciones.
