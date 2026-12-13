Delegado por Claude. Plan aprobado por el usuario el 2026-12-13: este encargo es el plan, implementa directamente.
Nivel: Research & Critical. Modelo y esfuerzo: gpt-6.2-sol high (estructuras binarias, reconstrucción con incertidumbre, análisis espacio-temporal).

# Tactical Intelligence, fase 1: actividad militar en el espacio y el tiempo (experimental, algoritmo 1)

## Objetivo
Pasar de «qué unidades pidió un jugador» a «dónde, cuándo y contra qué objetivos aparentes dio órdenes a su ejército», sin afirmar posiciones, combates, bajas ni intenciones. Todo resultado es experimental y **no se conecta al producto**.

## Archivos (solo estos)
Nuevos:
- `src/rtslab/ingest/unit_commands.py`: decodificación estricta de comandos con selección.
- `src/rtslab/analysis/military.py`: entidades, dueño, clase, familia y grupos.
- `src/rtslab/analysis/tactical.py`: señales, episodios, momentos y contrato.
- `src/rtslab/analysis/tactical_map.html`: plantilla del laboratorio.
- `scripts/tactical_report.py`, `scripts/validate_tactical_sage.py`.
- `tests/test_tactical.py`.
Existente: `scripts/p1_diagnose.py` (solo lo del apartado F).

Puedes **importar** sin modificarlos: `analysis/spatial*.py`, `resources.py`, `threat.py`, `exposure.py`, `territory.py`, `game_state_v2.py`, `ingest/initial_objects.py`, `start_positions.py`, `queue_commands.py`, `events/parse.py`, `scripts/spatial_report.py` (`output_path`, `write_new`, `_parse_clock`, `replay_orders`, `phase_orders`, `select_catalog`), `knowledge/`.

Fuera de alcance: `events/`, `metrics/`, API, web, Coach, Strategy, Investment, Idle TC, Game State, informes existentes, catálogo (no se activa ni se escribe), validadores existentes, dependencias nuevas, ML.

## Hechos medidos (build 175278; te los doy, no tienes acceso a los datos)
Cada acción de la grabación corresponde en orden, por tipo y jugador, a un comando de la referencia: `MOVE`=move, `ORDER`=interact, `SPECIAL`=unitorder, `FORMATION`=formformation, `STANCE`=unitaistate, `UNGARRISON`=unload, `PATROL`, `DE_ATTACK_MOVE`=attackmove, `STOP`, `FOLLOW`, `GUARD`, `ATTACK_GROUND`, `BUILD`, `WALL`=buildwall, `REPAIR`, `GATHER_POINT`=setgatherpoint, `DE_AUTOSCOUT`, `BACK_TO_WORK`, `DELETE` (cancelbuild o borrado).

### Estructuras
La acción trae `<bh` (jugador, longitud) y `len(data) == longitud + 3`. `raw` = lo que sigue. Little endian. Coordenadas f32. Exige la longitud exacta; si no cuadra, `layout_mismatch` y no se usa. `n` = nº de IDs u32.

| Acción | Campos (desplazamiento en `raw`) | IDs desde | Longitud |
|---|---|---|---|
| `MOVE` | `ffffffff`@0, x@4, y@8, **n i16**@12, `control_held` u8@14, `queued` u8@15, 4 bytes@16 | 20 | 20+4·max(n,0) |
| `ORDER` | target i32@0, x@4, y@8, n i16@12, `control_held`@14, `queued`@15, 4 bytes@16 | 20 | 20+4·max(n,0) |
| `PATROL`, `DE_ATTACK_MOVE` | n u32@0, `reset` u8@4, nº de puntos u8@7 (1–10), x[10] f32@8, y[10] f32@48 | 88 | 88+4n |
| `SPECIAL` | n u32@0, target i32@4, x@8, y@12, `ffffffff`@16, slot u32@20, orden u8@24, `00 00 01 00`@25 | 29 | 29+4n |
| `UNGARRISON` | n u32@0, x@4, y@8, target i32@12, 4 bytes@16, 1 byte@20 | 21 | 21+4n |
| `FORMATION` / `STANCE` | n u32@0, formación / postura u32@4 | 8 | 8+4n |
| `STOP`, `DE_AUTOSCOUT` | n u32@0 | 4 | 4+4n |
| `FOLLOW`, `GUARD` | n u32@0, target u32@4 | 8 | 8+4n |
| `ATTACK_GROUND` | n u32@0, x@4, y@8, 4 bytes | 16 | 16+4n |
| `GATHER_POINT` | n i16@0, x@4, y@8, target i32@12, tipo i32@16, 1 byte | 21 | 21+4n |
| `BUILD` | n i16@0, x@4, y@8, edificio u32@12 | 28 | 28+4n |
| `REPAIR` | n u32@0, target u32@4, 4 bytes | 12 | 12+4n |
| `WALL` | n u32@0, x1,y1,x2,y2 u16@4, edificio u32@12, 8 bytes | 24 | 24+4n |
| `DELETE`, `BACK_TO_WORK` | objeto u32@0 | — | 4 |

`DE_QUEUE` y `RESEARCH` se leen como hoy (`queue_commands` / `events.parse`). `mgz` lee los IDs de `SPECIAL` y `UNGARRISON` un byte antes (salen ×256).

- **`MOVE` y `ORDER` con n = −1 reutilizan la selección**: la última selección explícita entre `MOVE` y `ORDER` del mismo jugador. Regla fijada en la partida de desarrollo (953/953 exacta; «última selección de cualquier comando» daba 92 %). `mgz` devuelve lista vacía: es cerca de dos tercios de los movimientos.
- `SPECIAL` orden 4 = quitar de una cola (selecciona edificios). Orden 5: sobre un edificio propio, compatible con guarnecerse. Orden 8: la usan aldeanos; no la interpretes.

### Composición de las selecciones (partida de desarrollo)
| Acción | Contenido |
|---|---|
| `FORMATION`, `STANCE`, `PATROL`, `STOP`, `FOLLOW`, `ATTACK_GROUND` | 100 % unidades militares (incluye scouts) |
| `BUILD`, `WALL` | 100 % aldeanos |
| `DE_QUEUE`, `RESEARCH`, `GATHER_POINT`, `BUY`, `SELL`, `BACK_TO_WORK`, `DELETE` | edificios |
| `UNGARRISON` | 97,5 % edificios |
| `MOVE` | 94 % no aldeanos, **incluye ganado** (cerdos); 6 % aldeanos |
| `ORDER` | 65 % aldeanos (recolección), 32 % militares |

### Verdad de referencia disponible (para el validador)
Zip Parquet por partida (`export60` las 10; `export1s` 01328, 01864, 02280):
- `commands`: `sage:modelType, worldTime, issuer, unitIds, targetIds, location1X, location1Y, waypoints` (x,y intercalados, NaN de relleno).
- `events`: `sage:modelType` = `damage`, `death`, `lifeCycle`, …; `worldTime, worldX, worldY, objectEntity, subjectEntity, objectPlayerId, subjectPlayerId`. En `damage` y `death`, **`objectEntity` es la víctima** (está en la posición del evento y pierde vida) y `subjectEntity` el atacante. El jugador 0 es Gaia. En desarrollo los eventos de daño cubren 318 de 344 pérdidas de vida.
- `entities`: `sage:windowId, id, type` (70 unidad, 80 edificio), `masterId, refMasterId, ownerId, worldX, worldY, hp, sage:creationTime, sage:deletionTime`. Aldeano: `masterId` o `refMasterId` en `refdata.villager_ids()`.
- `world`: `sage:windowId, time`. `players`: **lee solo** `sage:windowId, id, civilization`; nunca `name` ni `profileId`.

## Requisitos

### A. `ingest/unit_commands.py`
`read(path)` → `status` (`ok` | `read_error`), `actions`, `by_seq` (mismo `seq` que `events.parse`), `layout_mismatch` (contadores) y, por cada acción no reconocida, `seq`, acción y longitud. Cada fila: `action, player, ids, ids_source` (`explicit`|`reused`|`unknown`|`none`), y los campos de la tabla. Solo lectura, sin parchear `mgz`, sin resultados parciales ante un error de lectura.

### B. `analysis/military.py`
Entradas puras (eventos, filas de A, objetos iniciales, catálogo opcional).
1. **Dueño** de un ID: el jugador que lo selecciona (`reconstructed`); si dos lo seleccionan, `unknown`. Objetos iniciales: cabecera (`observed`).
2. **Clase**, con la regla y su evidencia: `villager` (selección en `BUILD`/`WALL`/`REPAIR`, aldeano inicial, u `ORDER` sobre un árbol, oro, piedra o bayas inicial); `building` (acciones de la tabla, `SPECIAL` orden 4, edificio inicial); `animal` (ganado o caza inicial); `military` (acciones militares de la tabla, o scout inicial; nunca si ya es villager, building o animal); resto `unknown`. Conflictos → `unknown` con razón.
3. **Familia conocida:** para un militar no inicial de P, primera selección en `tb`: si hasta `tb` P solo había pedido **una** línea militar (excluye aldeanos, comercio y pesca; `line_root` con catálogo, `unit_id` sin él), esa es su familia (`reconstructed`). Con varias líneas, `unknown` con las candidatas. Nunca por proximidad a una orden de producción.
4. **Grupos:** por jugador, selecciones sucesivas de unidades no aldeanas, no edificios y no animales; se unen al grupo cuyo último conjunto tenga Jaccard ≥ 0,5 (mayor primero) y se vio hace ≤ 120 s. Id estable, miembros, primera y última orden. Que una unidad deje de aparecer **no** es una baja.

### C. `analysis/tactical.py`
`build(replay, commands, initial, catalog=None, *, options...)` puro, JSON determinista y `state`/filtros suficientes para el informe. Solo duelo 1v1 con bases (usa las del motor espacial); si no, `unsupported`.
1. **Órdenes militares:** `MOVE`, `ORDER`, `PATROL`, `DE_ATTACK_MOVE`, `ATTACK_GROUND` de selecciones `military` o `unknown` (marca cuál; excluye aldeanos, edificios y animales). Destino = coordenada del comando (es un destino ordenado, **no** una posición). Por orden: zona (razón de distancias a las bases, umbrales del motor espacial), edificio rival más cercano entre los `BUILD` rivales emitidos hasta ese instante y su TC inicial, depósito de recurso del lado rival más cercano (`resources.build`), y clase del objetivo (`enemy_villager|enemy_military|enemy_building|enemy_unknown|own|gaia|unknown`).
2. **Señales por orden:** `hostile_target` (objetivo de dueño rival), `near_enemy_building` (≤ R), `near_enemy_economy` (≤ R de depósito rival o de molino, campamento o granja rival ordenados), `in_enemy_zone`. R = 10 casillas (principal). **Candidata a contacto** = cualquiera de las tres primeras.
3. **Episodios:** por jugador, órdenes candidatas unidas en orden temporal si el hueco es ≤ 30 s y la distancia al centroide ≤ 20 casillas. Se emiten si tienen `hostile_target` o ≥ 2 órdenes. Con ventana, centroide, radio, grupos, unidades y sus clases/familias, objetivos, recuento de señales, evidencia a favor y **en contra** (p. ej. órdenes de vuelta a casa del mismo grupo en 30 s; todas las unidades de clase desconocida).
4. **Tipos de evento** (`claim`):
   - `order_pattern` (`reconstructed`/`estimated`): `contact_candidate`, `economic_pressure_candidate` (economía rival u objetivo aldeano), `building_pressure_candidate` (edificio u objetivo edificio; marca TC).
   - `geometric` (`estimated`): `forward_fortification` (reutiliza la señal espacial), `fortification_exposure` (alcance **nominal** de torre/castillo rival sobre un depósito, con `threat`/`exposure`; solo si hay estadística o tabla).
   - `hypothesis` (nunca como hecho): `early_aggression` (candidata antes del clic a Castle del atacante), `defensive_response` (órdenes militares, torre o castillo del rival a ≤ R del centroide en los 90 s siguientes), `counter_activity` (episodio del rival en la mitad del atacante en 120 s), `reinforcement` (IDs militares nuevos que se suman a un episodio activo), `target_shift` (mismo grupo, episodios a > 20 casillas en 120 s), `withdrawal` (tras un episodio, el grupo recibe destinos en su zona), `multi_front` (dos episodios del mismo jugador solapados a > 30 casillas).
5. **Momentos:** une eventos solapados (hueco ≤ 30 s, centros ≤ 25 casillas) de cualquier jugador. Puntuación por **señales distintas**, no por número de órdenes (hostil 3, economía 2, edificio 2, fortificación nueva 2, respuesta 1, cancelación o cambio de línea militar pedida cercanos 0,5). Los 5 principales por partida, penalizando uno en la misma zona a < 120 s de otro ya elegido. Contexto de producción desde `game_state_v2` solo como texto de contexto `estimated`, si hay catálogo del mismo build.
6. **Contrato** `schema: "tactical.experimental/1"`: cada evento lleva `id, type, claim, evidence, validation` (`passed`|`failed`|`not_validated`, lo fija una tabla en el módulo, inicialmente `not_validated`), `player, start_ms, end_ms, zone, entities, target, supporting, contradicting, limitations` (identificadores en inglés), `algorithm_version`. Ningún campo ni texto puede decir combate, baja, daño, llegada ni intención.

### D. `scripts/tactical_report.py`
`<grabacion> [--catalog c] [--html f] [--json f] [--until m:ss]`. Texto resumido en consola y HTML autónomo (sin recursos externos; todo escapado): mapa (orientación como el laboratorio espacial), recursos iniciales, bases, construcciones ordenadas, alcances nominales, **marcadores** de destinos distintos por jugador y tipo (forma y color), deslizador con ventana temporal, filtros por jugador y tipo de evento, lista de momentos (clic lleva al instante), panel de evidencia a favor, en contra y limitaciones, grupos, cronología, y cobertura (selecciones reutilizadas, sin recuperar, clases desconocidas, formatos no reconocidos). No dibujes trayectorias ni animes unidades; si unes destinos sucesivos de un grupo, línea discontinua rotulada «secuencia de destinos ordenados». Jugadores como J1/J2 y civilización; sin nombres ni datos de cuenta. Textos en español. Marca visiblemente lo no validado. Requiere `usable` y `end_confirmed`; avisa si el guardado no está verificado. Salidas solo nuevas (reglas de `spatial_report`).

### E. `scripts/validate_tactical_sage.py <carpeta_sage> <salida.json> [--catalog c]`
Desarrollo: `01328`. Evaluación: `00804, 01509, 01864, 01892, 02117, 02280, 02298, 02314, 02684`. 1 s: `01328, 01864, 02280`. No ajusta parámetros. Sin nombres, perfiles ni rutas en la salida. Declarado: los recuentos de decodificación de las 10 partidas ya se miraron; la regla de reutilización y las composiciones salen solo de `01328`; los eventos de daño de las partidas de evaluación no se han inspeccionado.

**Referencia de contacto:** eventos `damage` con atacante y víctima jugadores distintos (1 y 2), agrupados por atacante con la misma regla de episodios (30 s, 20 casillas). Significativo = ≥ 3 eventos. **Emparejamiento:** un episodio predicho acierta si `[inicio − 10 s, fin + 60 s]` solapa uno de referencia (de cualquier atacante) con centroides a ≤ 20 casillas. Precisión = predichos que aciertan (contra cualquiera); recall = significativos cubiertos por algún predicho; informa también la versión «mismo atacante». Economía: víctimas aldeanas. Edificios: víctimas edificio.
**Baselines:** (i) «avance»: episodios de todas las órdenes militares con destino en la mitad rival (razón > 0,5); (ii) nulo temporal: los mismos episodios predichos desplazados ±300 s.

| Id | Hipótesis (partidas de evaluación) | Criterio |
|---|---|---|
| T1 | Decodificación frente a `commands` | IDs ≥ 0,999 (`MOVE`/`ORDER` con reutilización ≥ 0,99), coordenadas y objetivos ≥ 0,999, por acción |
| T2 | Dueño reconstruido | ≥ 0,99 |
| T3 | Clase | precisión aldeano ≥ 0,95, militar ≥ 0,95, edificio ≥ 0,99; y recall militar ≥ 0,50 sobre IDs militares seleccionados |
| T4 | Familia conocida | precisión ≥ 0,95; informa cobertura |
| T5 | Clase de objetivo de `ORDER` | precisión ≥ 0,95 sobre los asignados (≠ unknown); informa cobertura |
| T6 | `contact_candidate` | precisión ≥ 0,60, recall ≥ 0,60 y F1 ≥ F1 de «avance» + 0,05 |
| T7 | `economic_pressure_candidate` | precisión ≥ 0,50, recall ≥ 0,50 y F1 mayor que «avance» |
| T8 | `building_pressure_candidate` | precisión ≥ 0,50, recall ≥ 0,60 y F1 mayor que «avance» |
| T9 | Error espacial (T6 acertados) | mediana ≤ 10 casillas |
| T10 | Error temporal (inicio predicho − real) | mediana entre −45 y +15 s |
| T11 | 5 momentos principales por partida | ≥ 0,80 contienen daño hostil (ventana de emparejamiento, ≤ 25 casillas) y cubren ≥ 0,40 de los eventos; mejor en ambos que 5 ventanas elegidas por número de órdenes militares |
| T12 | Cohesión de grupos (1 s: 01864, 02280) | mediana de la distancia mediana entre miembros ≤ 8 casillas y ≤ 0,5 × la de conjuntos aleatorios del mismo tamaño de militares vivos del jugador (semilla fija) |
| T13 | Llegada (descriptiva, 1 s) | fracción de destinos `MOVE` militares a los que la mitad del grupo llega a ≤ 3 casillas en 60 s; sin umbral |
| T14 | Coste | `build` ≤ 10 s por partida sin la lectura |

`pass` es `true`/`false`/`null` (n insuficiente: < 20 en T6–T11 agregado, o n = 0). Agregado y por partida, desarrollo y evaluación separados. Informa sensibilidad de T6 con R ∈ {5, 10, 15}, hueco ∈ {15, 30, 60} s y distancia ∈ {15, 20, 30}; ablación de T6 sin reutilización de selección, sin `hostile_target`, sin proximidad y solo con clase `military`; y proporción de órdenes con clase desconocida.

### F. `scripts/p1_diagnose.py`
Añade una sección que liste cada acción de comando no reconocida (reloj, jugador, acción, longitud y bytes en hexadecimal), usando los contadores existentes y `unit_commands`. Solo acciones de juego, nunca chat ni cabecera. Motivo: en una grabación 68.9 apareció un `SPECIAL` no reconocido.

## Pruebas
`tests/test_tactical.py`, sintéticas, con bytes construidos en la prueba: cada estructura y su rechazo; reutilización (con y sin selección previa, por jugador); dueño y clases con conflictos; familia con una y varias líneas; grupos; señales, episodios y evidencia en contra; hipótesis no presentadas como hechos; momentos sin duplicados; determinismo; `unsupported` sin duelo; HTML escapado y sin URL externa ni datos personales; validador sobre un export sintético pequeño (omitido sin PyArrow). Las pruebas existentes no cambian de comportamiento. Suite completa en el worktree (`PYTHONPATH=src`, `<repo principal>\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests`) y Pyright sin diagnósticos nuevos (`pyright --pythonpath <repo principal>\.venv\Scripts\python.exe`).

Skills: aoe2-replay-analytics, aoe2-data-validation, aoe2-domain-expert, aoe2-strategy-analyst.
Prohibido: commits, instalar dependencias, subagentes, red, leer `data/` o grabaciones.
Informa: cambios por archivo, decisiones de diseño, pruebas y resultados, lo no verificado y desviaciones.

## Criterios de aceptación y autorizaciones
Criterios de aceptación del encargo: los requisitos A–F con sus pruebas sintéticas, la suite completa sin fallos y Pyright sin diagnósticos nuevos. Las hipótesis T1–T14 las evalúa Claude con los datos; que una falle no es un fallo del encargo, ajustar para que pase sí lo sería.
Autorizaciones: escribir solo en los archivos listados del worktree. Sin commits, red, dependencias ni datos privados.
