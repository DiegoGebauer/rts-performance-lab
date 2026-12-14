Delegado por Claude. Plan aprobado por el usuario el 2026-12-13: este encargo es el plan, implementa directamente.
Nivel: Research & Critical. Modelo y esfuerzo: gpt-6.2-sol high.
Objetivo: corregir los defectos que mostró el benchmark ([diagnóstico](#diagnóstico-hecho-por-claude)) y adoptar `hostile_target/1` en el laboratorio, sin cambiar reglas ni parámetros evaluados.

Archivos que puedes modificar: `src/rtslab/ingest/{unit_commands,queue_commands,initial_objects}.py`, `src/rtslab/analysis/{game_state,game_state_v2,military,tactical,resources,exposure,spatial_view}.py`, `src/rtslab/analysis/tactical_map.html`, `src/rtslab/analysis/game_state_v3.py` (nuevo), `scripts/{game_state_report,tactical_report,spatial_report}.py`, `tests/`.
Fuera de alcance: parser de `events/`, `metrics/`, Strategy, Investment, Idle TC, Coach, `api/`, `web/`, catálogo, validadores `scripts/validate_*.py`, `scripts/benchmark_sage.py`, documentación.
Skills: aoe2-replay-analytics, aoe2-data-validation.
Pruebas: `PYTHONPATH=src`, `D:\Python\rts-performance-lab\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests` (suite completa obligatoria). Tipos: `pyright --pythonpath D:\Python\rts-performance-lab\.venv\Scripts\python.exe src tests scripts` (base: 109 errores; no añadas ninguno).
Prohibido: commits, instalar dependencias, subagentes, leer datos privados o `data/`. Prueba con fixtures sintéticos.
Informa: cambios por archivo, pruebas ejecutadas, lo no verificado y desviaciones.

## Diagnóstico (hecho por Claude)
Medido en 30 partidas SAGE (175278 / 67.2), ya expuestas. No las tienes; las cifras son el respaldo de cada regla.

## A. `SPECIAL`: variante con byte 26 = 1 (`unit_commands` y `queue_commands`)
Cuerpo tras el prefijo de 3 bytes (`raw`). Hoy se exige `raw[16:20] == FFFFFFFF`, `raw[25] <= 1`, `raw[26:29] == 00 01 00`.
En 35 de 35 variantes, IDs, objetivo, posición, `extend` (byte 25) y acción (byte 24) coinciden con la referencia. El byte 26 no aparece en ningún campo de la referencia: significado desconocido.

Acepta **además**, con `raw[27:29] == 01 00`, `raw[25] <= 1`, `raw[26] == 1` y hueco `raw[20:24] == 0`, solo:
- `raw[24] == 5` y `raw[16:20] == FFFFFFFF`;
- `raw[24] == 1` y `raw[16:20]` igual a `64000000` o `00000000`.

Cualquier otra combinación se sigue rechazando (una prueba por cada borde). En filas aceptadas con byte 26 = 1, `unit_commands` añade `flag26=1` sin interpretarlo; las demás filas no cambian. La orden 4 (cancelación) no admite byte 26 = 1.

## B. Nomad (`initial_objects`)
Dos suposiciones fallan:
1. 35 objetos de Gaia (clases 10, 30, 70; peces y fauna decorativa) están hasta 3,5 casillas **más allá** del borde superior; la referencia da las mismas posiciones. Ninguno es negativo.
2. Nadie empieza con centro urbano: cada jugador tiene 2 o 3 aldeanos.

Reglas:
- Un objeto puede estar fuera solo si es de Gaia (`owner == 0`), de coordenadas finitas en `[0, size + 4]`; se marca `off_map=True`. El resto sigue exigiendo `[0, size]`.
- El control de centros pasa si cada jugador tiene exactamente una posición de TC (como hoy) **o** si ningún jugador tiene TC y cada uno tiene al menos un aldeano propio. Un estado mixto se rechaza. El resultado declara `start`: `town_center` o `nomad`.
- Los objetos `off_map` se conservan (sus IDs cuentan para el máximo inicial), pero no entran en recursos, depósitos, exposición, territorio ni mapas.
- Sin TC inicial, los consumidores (`resources`, `tactical`, `spatial_report`, Game State) devuelven desconocido donde dependan de él; nunca fallan ni inventan una base. No cambies cómo `spatial.analyze` infiere bases.
- Para partidas que hoy dan `ok`, la lista de objetos no cambia.

## C. Game State: cotas inferiores (nuevo `game_state_v3.py`)
`build()` con la firma de `v2.build`, `VERSION = 3`, reutilizando v2 (un punto de extensión pequeño en `v2._build` es válido; el comportamiento numérico de v1 y v2 no cambia).

Causas medidas: (a) el ID de un cimiento se asigna al colocarlo, que con órdenes encoladas es posterior a la orden; (b) unidades convertidas cuentan para dos jugadores; (c) pesqueros que ponen trampas y un explorador que levanta un puesto cuentan como aldeanos; (d) el carro de mulas es un edificio móvil y se cuenta como unidad.

Reglas v3 de las cotas (candidatas a unidad como en v2: ID > máximo inicial, seleccionado por una acción de unidad, no excluido):
1. Cada ID cuenta solo para **el primer jugador que lo selecciona** (orden cronológico `t_ms`, `seq`).
2. Evidencia de aldeano: `WALL`, o `BUILD` cuyo `building_id` no sea 199 (Fish Trap), 598 (Outpost) ni 1665 (Donjon). Un ID que ordena alguna trampa de pesca nunca es aldeano.
3. Los IDs crecen con el instante de creación (57 536 entidades sin una inversión), y todo ID referenciado ya existía (7 075 de 7 075). Cota temporal: `exists_by(i) = min` del primer `t_ms` en que aparece cualquier ID `j >= i` (en `ids` u objetivo), sin depender de enlaces. El instante de la cota es `min(primera selección, exists_by(i))`. Con `id_order_bound=False`, solo la primera selección.
4. Por cada `BUILD` de 1808 (carro de mulas) sin ID enlazado, la cota de unidades de ese jugador resta 1 desde el instante de la orden, sin bajar de 0. La cota de unidades nunca es menor que la de aldeanos.

Además:
- Cada fila de producción de v3 añade `reliability`: `horizon` (`0-10`, `10-20`, `20+` minutos), `unknown_orders` y `unmatched_cancellations` acumulados. Son señales descriptivas; **no corrijas ningún número con ellas**.
- En **todas** las versiones, las cotas inferiores dejan de llamarse `corroborated`: `evidence="reconstructed"` y `guaranteed=False`. Ajusta las pruebas que fijen la etiqueta. Los valores no cambian.
- `game_state_report.py`: v3 es el resultado principal y v1 y v2 quedan como comparación. Muestra cada recuento como intervalo (cota no garantizada – máximo ordenado) con la estimación dentro, el horizonte, y el aviso de que el error crece a partir de 10–20 minutos. Nunca presentes población viva, bajas, housed ni órdenes rechazadas.

## D. Clasificación de entidades (`military`, `tactical`): reglas 2, opcionales
`military.infer(..., rules=1)` y `tactical.Options(entity_rules=1)`. El valor 1 es el comportamiento actual, **por defecto** e idéntico. Con 2:
1. `BUILD` de 199 → clase `fishing_ship` (37/37 correctos); `BUILD` de 598 o 1665 no es evidencia de aldeano. `fishing_ship` queda excluido de los grupos militares y como objetivo es `enemy_unknown`.
2. `DELETE` solo es evidencia de edificio si ese ID no aparece en ningún `MOVE` de la partida.
3. La orden sobre un recurso inicial es evidencia **débil** de aldeano: cede ante evidencia militar o de pesquero; sola, sigue clasificando como aldeano.

La versión declarada es `algorithm_version=3` con reglas 2, y 2 en otro caso (también en cada evento). `tactical_report.py --algorithm {2,3}`, por defecto 2. La variante congelada hereda `entity_rules` de la ejecución.
No añadas ninguna otra regla de clase o familia.

## E. Adopción de `hostile_target/1` (laboratorio)
Medido: calcular los puntos de revisión sobre los episodios de la variante cambia los 5 primeros en 18 de 20 partidas. Por tanto **los puntos de revisión y los eventos principales no cambian**; `variants` conserva su estructura.
- Bloque nuevo `contact`: `signal="hostile_target/1"`, referencia a los eventos de la variante, y `validation` (`status`, `reference_build=175278`, `precision=0.92`, `recall=0.88`, `evaluated_configuration="tactical/2 + hostile_target/1"`). `status="independent_sample"` **solo** si `game_build == 175278`, reglas 2 no activas y opciones por defecto; si no, `not_validated_for_this_configuration`.
- Bloque nuevo `review`: `config="review/1"`, `episodes="primary"`, `suggestions=5`, `claim="review_suggestion"` y la misma regla de `validation` (`top5_damage_precision=0.89`).
- Laboratorio HTML: el contacto por defecto es `hostile_target/1`; el baseline (proximidad y objetivo) queda seleccionable. La lista principal son las 5 primeras «Sugerencias de revisión»; el resto, plegado como «Más puntos (sin validar)». Ningún texto las llama errores.

## Criterios de aceptación
De código (tuyos): cada regla con prueba sintética, incluidos sus bordes negativos; suite completa sin fallos; Pyright sin errores nuevos; v1, v2, algoritmo táctico 2 y `review/1` sin cambios numéricos en las pruebas existentes.

De datos (los mide Claude después, en las 30 partidas expuestas; **es regresión, no evaluación independiente**). Fijados antes de implementar:
| Id | Criterio |
|---|---|
| G1 | Violaciones de cotas v3 (oráculo original) menores que v2 en unidades y aldeanos; con los trebuchet contados (la referencia los marca como edificio) ≤ 0,5 % en ambos grupos |
| G2 | Afirmación por entidad («unidad de este jugador, existente en ese instante») ≥ 0,999 con el oráculo corregido |
| G3 | Mediana cota/verdad de v3 ≥ 0,95 × la de v2 |
| G4 | `ordered_max` sin violaciones; MAE estimado de v3 ≤ v2 + 0,05 por grupo |
| E1 | Reglas 2: precisión de aldeano ≥ 0,98 y ≥ reglas 1; recall ≥ reglas 1 − 0,01; militar ≥ 0,95; edificio ≥ reglas 1; desconocidos no aumentan |
| E2 | `fishing_ship`: precisión ≥ 0,99 |
| S1 | Cero `SPECIAL` no reconocidos en las 30; IDs exactos frente a la referencia ≥ 0,999 |
| N1 | Objetos iniciales `ok` en 30/30; idénticos a los actuales en las 28 sin Nomad; Nomad sin excepciones |
| C1 | Con la configuración evaluada, precisión y recall de contacto en las 20 se mueven ≤ 0,01 y los 5 primeros ≤ 0,02 |
