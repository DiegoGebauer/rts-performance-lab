# Tarea UI.1: que la interfaz no engañe

Delegado por Claude. **Plan aprobado por el usuario el 2026-12-09.** El alcance aprobado es solo este incremento (UI.1).

Modelo previsto: `gpt-6.2-sol`, esfuerzo `medium`. Rama: `codex/ui1-veracidad`.

## Antes de empezar
Lee `src/rtslab/ui/` y, en el repositorio principal, `..\rts-performance-lab\docs\ui_design_system.md` (sección "Veracidad").

## Objetivo
Corregir lo que hoy puede leerse mal, sin cambiar la distribución de las pantallas.

## Archivos que puedes modificar (y ningún otro)
`src/rtslab/ui/data.py`, `pages.py`, `charts.py`, `theme.py`, `render_helpers.py`, `tests/test_ui.py`.

## Fuera de alcance
`metrics/`, `events/`, `storage/`, `service`, `knowledge/`, navegación, selector de partidas, dependencias.

## Requisitos
1. **Cantidades.** En `data.py`, una función única con las **dos lecturas sin verificar** de una orden: `total = Σ amount` y `por_edificio = Σ amount × max(1, len(set(building_ids)))`; formato `"12"` si coinciden y `"12 o 30"` si no (nunca con guion: no es un intervalo ni un límite). Úsala en toda cifra que sume `amount` (aldeanos y militares: tarjetas, hallazgos, distribución por unidad, acumulados). No elijas una lectura.
2. `unit_distribution` conserva `Pedidas` (lectura total) y añade `Pedidas_por_edificio`. Barras: sólido hasta la primera y tenue hasta la segunda; el tooltip nombra ambas lecturas.
3. Gráficos acumulados: línea continua para "total" y, solo si difiere, discontinua para "por edificio", explicado en el texto de la vista. Las casas (`amount=None`) no cambian.
4. **Militar:** elimina la tabla que suma las unidades de todos los participantes.
5. **Idle TC.** Función pura que diga si varios jugadores son comparables: todas sus filas de `idle_tc` tienen `multi_target_orders == 0` y `unknown_tc_orders == 0`. Columna ausente = no comparable. Rótulo: "TC-segundos, suma de N TC". Si son comparables, barras por edad con la cifra sobre cada barra y sin la tabla que hoy las repite. Si no, **un participante cada vez** (`st.segmented_control`, por defecto `me` o el primero), con sus cifras por edad, el motivo y los supuestos. La tarjeta de Resumen sigue siendo la del jugador de referencia. Validación técnica muestra todo.
6. **Mercado:** aparecen todos los participantes, con 0 si no hay órdenes; quita la fila de iconos de recursos. Si el resultado no tiene la clave `timeline_extra`, se dice "desconocido".
7. **Actividad:** no dibujes el minuto final incompleto; el texto lo indica.
8. **Historial:** el eje del gráfico va de antiguo a nuevo e incluye solo duelos 1v1 confirmados; el texto lo indica. La tabla no cambia.
9. **`t_ms`** desaparece de las tablas de Build order y Timeline y de sus textos. Sigue disponible en los datos.
10. **Grupo de aldeanos** en Build order: `Aldeanos pedidos ×6 (acumulado 6; 2 órdenes, hasta 0:30)`, para no confundirlo con las dos lecturas. El texto aclara que el acumulado usa la lectura "total".
11. **Evidencia:** una etiqueta junto al título de cada gráfico o tabla de las vistas de jugador. Las tres etiquetas usan color neutro y se distinguen por el borde: continuo (observado), punteado (reconstruido), discontinuo (estimado).
12. **Housed:** en Economía, bajo Idle TC, un bloque "Housed: no disponible" sin cifra ni cero, con el motivo (el replay no registra población ni bloqueos).

## Criterios de aceptación (cada uno con prueba en `tests/test_ui.py`, datos sintéticos)
- Orden con 2 edificios y `amount=3`: texto `3 o 6`; con 1 edificio: `3`.
- La distribución nunca suma jugadores distintos.
- El bloque Housed no contiene ninguna cifra.
- Sin comparabilidad, la vista muestra un solo participante y permite elegir cualquiera.
- No comparable con `multi_target_orders > 0`, con `unknown_tc_orders > 0` y sin esas claves; comparable con ambas en 0.
- Jugador sin operaciones de mercado aparece con 0; sin `timeline_extra`, "desconocido".
- Con duración de 12:30, la actividad termina en el minuto 11.
- Ninguna vista de jugador muestra `t_ms`.
- Las pruebas existentes pasan; solo cambia la que fija el texto del grupo de aldeanos.

## Pruebas
Con `PYTHONPATH=src`: `..\rts-performance-lab\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests`
Tipos: `pyright --pythonpath ..\rts-performance-lab\.venv\Scripts\python.exe`

## Prohibido
Commits, instalar dependencias, subagentes, leer datos privados.

## Informa
Cambios por archivo según estos criterios, pruebas y resultados, lo no verificado y desviaciones.
