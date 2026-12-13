# Progresión tecnológica de las líneas militares (estudio breve)

Estado: **estudio, sin implementar** (2026-12-11). Prioridad elevada por el usuario: una estrategia de infantería no debe mostrarse solo como «Militia» si hay órdenes de Man-at-Arms, Long Swordsman o Two-Handed Swordsman. No se implementa la reconstrucción tecnológica; solo se define cómo representar lo que ya se observa y qué falta.

## Qué se observa y qué no

El replay contiene **órdenes**, no estado (AGENTS.md). Para una línea militar hay tres tipos de dato:

| Dato | Fuente | Qué prueba |
|---|---|---|
| Órdenes de entrenamiento (`QUEUE`) con `unit_id` | replay | Que se ordenó producir una unidad. Si la orden usa el botón base de la línea (hipótesis a validar con SAGE y fixtures; el motor de revisión ya agrupa por `line_root`), no distingue Militia de Man-at-Arms |
| Órdenes de investigación (`RESEARCH`) con `tech_id` | replay | Que se ordenó una mejora, no que se completó |
| Edad alcanzada | mensaje de llegada de edad | Requisito de la mejora cumplido en ese instante |

Lo que **no** existe hoy: cuándo termina la investigación, si se canceló o se rechazó por recursos (P1 pendiente), ni qué variante entrena un edificio en cada instante.

## Cuatro niveles que no se mezclan

| Nivel | Definición | Evidencia | Disponible hoy |
|---|---|---|---|
| **1. Línea base de producción** | Línea (`line_root`) de las unidades ordenadas: «Militia line», «Archer line» | `reconstructed` (orden + catálogo) | Sí en el motor (`review.py`); la API aún no la entrega a la web |
| **2. Progresión de órdenes tecnológicas** | Mejoras de esa línea **ordenadas**, con su tiempo y su paso: Man-at-Arms → Long Swordsman → Two-Handed Swordsman | `observed` (la orden) + `reconstructed` (su asignación a línea y paso mediante el catálogo) | Parcial: la web lista los nombres de las mejoras ordenadas, sin asociarlas a la línea ni a su paso |
| **3. Estado tecnológico estimado** | Mejora que probablemente está disponible en un instante: orden + tiempo base de investigación + espera de cola | `estimated` | No. Falta el tiempo de cola real, las bonificaciones de civ (K2) y los tiempos base verificados |
| **4. Estado tecnológico confirmado** | La mejora está completada | `observed` solo con una fuente de estado | **No existe** con el replay (clases 5 y 6 de `research/game_state_engine.md`) |

Regla de mensaje: la interfaz dice «Man-at-Arms ordered at 06:40», nunca «upgraded to Man-at-Arms». Un estado estimado lleva su etiqueta «estimated» y nunca se presenta como el nivel 4.

**Un nivel intermedio con valor:** una orden de un paso *n+1* solo puede emitirse si el paso *n* está completado (la mejora está encadenada en el árbol). Una orden de *n+1* implica por tanto que *n* se completó antes, siempre que la orden no sea rechazada y quede registrada. Es una inferencia `reconstructed` que **hay que validar** (SAGE registra el estado de RESEARCH) antes de mostrarla como tal. El último paso ordenado de una línea nunca queda implicado.

## Cómo aprovecha K1 la representación de la progresión

K1 (`src/rtslab/knowledge/catalog.py`, esquema 3) ya contiene lo necesario para el nivel 2:

- `line_root(civ, unit_id)`: línea base de una unidad, con los pasos de mejora resueltos.
- `upgrade_tech(unit_id)`: tecnología que desbloquea esa unidad. Su inversa asigna una orden `RESEARCH` a un paso de una línea.
- `available`, `age`, `building`, `requires`, `tree_status`: la mejora existe para esa civ, en qué edad y con qué prerrequisitos. Una mejora que la civ no tiene no puede mostrarse como pendiente; un `not_listed` no prueba su ausencia.
- Costes y tiempos **base**: sin bonificaciones. Hoy solo hay 3 tiempos verificados (backlog #3), así que no bastan para el nivel 3.

Propuesta de representación (nivel 2, sin reconstruir estado), por participante y línea:

```
Militia line   ● Militia ordered 03:10 (first)
               ◆ Man-at-Arms ordered 05:40 → ◆ Long Swordsman ordered 09:15
               ◇ Two-Handed Swordsman — not ordered
```

- Una fila por línea con producción u mejoras ordenadas; los pasos sin orden aparecen como «not ordered» solo si el catálogo confirma que la civ los tiene.
- Evidencia por elemento. Sin «completed», «reached» ni barras de progreso.
- Se muestra en **Military**, en lugar de la lista de nombres de mejoras, y alimenta la lectura de Strategy («Militia line · upgraded to Long Swordsman ordered», con S1 experimental).

## Cambios necesarios (no se implementan aquí)

1. **API/contrato (C2b.5b):** incluir en `review` o en una sección nueva la línea y el paso de cada orden, y los nombres de unidad y tecnología resueltos con el catálogo (esto también resuelve «Unit #N»). Es un cambio de contrato: requiere aprobación.
2. **Web:** una vista de progresión por línea en Military (nivel 2), con iconos de tecnologías.
3. **S1:** que la clasificación pueda citar la progresión como señal, con su versión de algoritmo.

## Technology State Engine (futuro)

Componente del **Game State Engine** (`research/game_state_engine.md`), que sustituye al nivel 2 por los niveles 3 y 4 cuando haya datos:

- **Entradas:** órdenes `RESEARCH` y de entrenamiento, llegadas de edad, catálogo K1 y bonificaciones K2.
- **Salida por jugador y mejora:** `ordered_at` (observado), `implied_by_successor` (reconstruido), `earliest_complete_estimate` (estimado) y `confirmed` (solo con fuente de estado).
- **Límites declarados:** cancelaciones, órdenes rechazadas, bloqueo de cola, bonificaciones de civ y de equipo.
- **Validación:** contra SAGE (RESEARCH 251/251 en el build 175278; equivalencia con el build 188329 sin demostrar), con la comparación de `aoe2-data-validation`.
- Reglas del proyecto: versionado del algoritmo, evidencia visible y ningún dato ausente como 0.

No empieza sin aprobación; depende de K2 para los tiempos y de la decisión sobre P1 (cancelaciones y rechazos).

## Actualización 2026-12-13
El nivel 2 está integrado en el producto. Un nivel 3 experimental (orden + duración nominal) y la inferencia por sucesor existen en el Game State Engine, sin conectar: [game_state_engine.md](game_state_engine.md). La cola nominal **no** sirve para fechar investigaciones (H8).
