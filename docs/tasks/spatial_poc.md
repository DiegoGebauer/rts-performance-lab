# Spatial Intelligence: PoC y validación técnica

Delegado por Claude. Bloque autorizado por el usuario el 2026-12-13: este encargo es el plan, implementa directamente.
Nivel: Research & Critical. Modelo y esfuerzo: `gpt-6.2-sol` medium.
Contexto: `research/spatial_intelligence_feasibility.md` (no repetir el estudio). Lee `AGENTS.md`.

## Objetivo
Componente experimental, determinista y aislado que interprete **dónde se ordena construir** en un 1v1: cerca de la economía propia o de la rival. No confirma edificios terminados, daño, bajas, alcance ni intención.

## Archivos que puedes crear (ninguno más; no modifiques archivos existentes)
- `src/rtslab/analysis/spatial.py`
- `src/rtslab/ingest/start_positions.py`
- `scripts/spatial_report.py`
- `scripts/validate_spatial_sage.py`
- `tests/test_spatial.py`
- `docs/spatial_engine.md` (contrato breve: entradas, salida, reglas, límites)

## Fuera de alcance
API, web, Coach, Strategy, contratos, almacenamiento, catálogo, `metrics/`, `events/`, `ingest/header.py`, recursos del mapa, ML, dependencias.

## 1. Motor: `analysis/spatial.py`
`analyze(orders, *, players, duel, town_centers=None) -> dict` serializable a JSON. Sin E/S.

`orders`: filas con la forma de las órdenes de inversión persistidas: `{kind: "building"|"tech", id, player, t_ms, seq, x, y}` (las `tech` no traen `x`, `y`; se ignoran otros `kind`). `town_centers`: `{player: (x, y)}` opcional.

Constantes (hipótesis fijadas **antes** de mirar datos; no las ajustes): `ALGORITHM_VERSION = 1`; `HOME_RATIO = 0.4`; `FORWARD_RATIO = 0.6`; `NEAR_TILES = 10`; `MIN_BASE_ORDERS = 3`.

IDs de edificio (constantes del motor; el catálogo deja el 71 sin nombre):
- base (estimador): House 70, Mill 68, Lumber Camp 562, Mining Camp 584, Folwark 1734, Mule Cart 1808, Settlement 2556
- economía (proximidad): Mill 68, Lumber Camp 562, Mining Camp 584, Farm 50, Town Center 71/109/621, Folwark 1734, Pasture 1889, Mule Cart 1808, Settlement 2556
- tower: 79, 234, 235, 236, Donjon 1665
- castle: Castle 82, Krepost 1251
- military: Barracks 12, Archery Range 87, Stable 101, Siege Workshop 49
- house: 70; el resto, `other`
- edades (tech): Feudal 101, Castle 102

Reglas:
- Si `duel` es falso o no hay exactamente 2 jugadores: `status="unavailable"`, `reason="not_duel"`, sin filas clasificadas. Sin órdenes BUILD: `reason="no_build_orders"`.
- Coordenada válida: números finitos (no `bool`) y `>= 0`. Si no, `indeterminate`; nunca 0 ni (0,0) por defecto.
- Base estimada de cada jugador: órdenes BUILD de «base» con coordenada válida y `t_ms` anterior a su **clic** a Feudal (la última orden `tech` 101; sin ella, todas), sin contar repeticiones exactas `(id, x, y)`. Con menos de `MIN_BASE_ORDERS`, desconocida. Posición = mediana de `x` y mediana de `y`. Se calcula siempre.
- Base usada: `town_centers` solo si trae coordenada válida para los **dos** jugadores (`source="header"`); si no, la estimada (`source="estimated_from_orders"`). Informa ambas y la distancia entre ellas.
- Distancia euclídea. `ratio = d_propia / (d_propia + d_rival)`. `zone`: `home` si `ratio < HOME_RATIO`; `forward` si `> FORWARD_RATIO`; `intermediate` entre medias (límites incluidos); `unknown` sin las dos bases o sin coordenada (también si las dos distancias suman 0).
- «Junto a»: distancia `<= NEAR_TILES` al edificio de economía más cercano **ordenado antes** (orden por `(t_ms, seq)`). Se calcula por separado para la economía propia y la rival, aunque las bases sean desconocidas.
- `label`: `defensive` si `zone=home`, rol tower/castle y junto a economía propia; `home` si `zone=home` en otro caso; `forward` si `zone=forward`; si no, `indeterminate`.
- Repetición (mismo jugador, id, x, y): la fila se conserva con `repeat_of_seq` y no cuenta dos veces.
- Cada fila BUILD: `player, t_ms, seq, building_id, role, x, y, distance_own, distance_rival, ratio, zone, label, near_own_economy, near_rival_economy` (cada una `{building_id, t_ms, seq, distance}` del más cercano dentro del radio, o `None`), `used_for_base, repeat_of_seq, evidence="estimated"`.
- Resumen por jugador: cobertura (órdenes BUILD, con coordenada, con zona conocida); recuentos sin repeticiones de torres y castillos `forward` y `defensive`, construcciones `forward`, y torres/castillos junto a economía rival (`potential_pressure`).
- `tower_rush_signal`: `compatible` si, antes de su clic a Castle (tech 102; sin él, toda la partida), hay al menos 1 torre `forward` y al menos 2 construcciones `forward` distintas (una segunda torre cuenta); `not_observed` si no; `unknown` si las bases o la cobertura no permiten saberlo (sin las dos bases, o sin coordenada en alguna torre de la ventana y sin llegar a `compatible`). Incluye los `seq` que lo sostienen. Nunca «confirmado».
- Salida además con `algorithm_version`, `thresholds`, `bases`, `status`, `reason`. Sin bases suficientes: `status="ok"` con `reason="base_unknown"` y zonas `unknown`.

## 2. Posiciones iniciales: `ingest/start_positions.py`
Lector experimental, aparte del parser. `read(path) -> {status, reason, save_version, validation, positions: {player: [x, y]}}`. Solo lectura (`rb`); nunca lanza por un archivo que no entiende.
- Usa `ingest.header.read_header` y `parse_players(raw, save)` para la cabecera descomprimida y los números de jugador.
- Registro de objeto (mismo formato que `mgz.fast.header.parse_object`, `'<bxH14xIxff'`): byte 0 clase = 80 (edificio), byte 1 propietario, u16 en 2 = id de Town Center {71, 109, 141, 142}, dos `f32` en el byte 23 = x, y.
- Posición plausible: finita, `1 <= v <= 480`, múltiplo de 0,5.
- Falla cerrado: cada jugador de la cabecera necesita **exactamente una** posición distinta (registros repetidos iguales cuentan una vez); propietarios que no son jugadores se ignoran. Si no, `status="unavailable"` para toda la partida y `positions={}`.
- `validation`: `"sage_67_2"` si `save_version == 67.2`; si no, `"unverified"`.
- Evidencia de Claude (muestras públicas de SAGE, 67.2): con este filtro, 20/20 jugadores coinciden con la posición inicial real; sin filtrar por clase aparecen registros de otras clases. En 68.9 no se ha probado.

## 3. Demostración: `scripts/spatial_report.py <grabación> [--all] [--json f] [--svg f]`
La ejecuta el Product Owner con su grabación; **tú no la ejecutas con grabaciones**. Flujo: `parse_replay` + `metrics.orders` (solo lectura, sin modificarlos) → `start_positions.read` → `analyze`; `duel` con `rtslab.duel.is_confirmed_duel`; exige `meta["usable"]`.
- Texto en español: versión de guardado y validación del lector; base de cada jugador (cabecera y estimada, con la distancia entre ambas y cuál se usa); torres, castillos y edificios militares (`--all`: todas las BUILD) con mm:ss, posición, distancias a las dos bases, zona, etiqueta y economía cercana; resumen y señal; aviso: órdenes, no edificios terminados; proximidad, no daño ni alcance; experimental.
- Si la etiqueta con la base estimada difiere de la etiqueta con la cabecera, muéstralo en la fila (segunda llamada a `analyze` sin `town_centers`).
- Identifica a los jugadores solo por número y civ. Nunca nombres, IDs de perfil ni rutas.
- `--svg`: mapa con biblioteca estándar, rombo como el minimapa (`sx = x + y`, `sy = y - x`), TC, bases estimadas, economía y torres/castillos/militares con la hora. Leyenda: la orientación frente al minimapa está sin verificar; comparar posiciones respecto a los dos TC.
- `--json`/`--svg` solo fuera del repositorio o dentro de `data/`.

## 4. Validación: `scripts/validate_spatial_sage.py --out <json> [--sage-dir d]`
La ejecuta **Claude** (tú no lees `data/`); escríbela contra este esquema y prueba sus funciones puras con datos sintéticos. Sigue las guardas de rutas de `scripts/validate_idle_tc_sage.py` (solo lee dentro de `<sage-dir>`, por defecto `data/external/sage`; rechaza carpetas privadas de `data/`).
- Entradas por prefijo de `<sage-dir>/export60/<prefijo>/export60_parquet.zip` y `<sage-dir>/aoe2rec/sage_may2026_<prefijo>*.aoe2record`. `pyarrow` de `.venv`, importado dentro de `main`.
- `commands.parquet`: `sage:modelType` (diccionario; `"build"`), `worldTime` (ms), `issuer` (jugador), `objId` (id de edificio), `location1X`, `location1Y`.
- `players.parquet`: `sage:windowId`, `id` (0 = Gaia, se excluye), `startX`, `startY` (usa la ventana mínima).
- Jugadores = ids de `players` > 0; `duel=True` (el dataset es 1v1; una partida no trae postgame). Duración: `meta["duration_ms"]`.
- Métricas (agregadas y por partida, siempre con n):
  1. `build_coords`: nuestras BUILD frente a las de SAGE, emparejadas uno a uno por tiempo, jugador e id, con `|dx|,|dy| <= 0.5`.
  2. `header`: jugadores cuyo TC leído dista < 0,5 de la salida real; fallos.
  3. `estimator`: elegibles = jugadores de partidas de 480 s o más; cobertura; error frente a la salida real (mediana, máximo, lista).
  4. `labels`: `analyze` con base estimada frente a `analyze` con las posiciones reales, fila a fila. Denominador: filas cuya zona real es `home` o `forward` y con zona estimada conocida; informa aparte las desconocidas y la matriz de confusión de las tres zonas. Cortes: todas; **primario: filas no usadas para estimar la base** (`used_for_base=False`); torres y castillos; reales `forward`. Los dos primeros grupos se definen con el `used_for_base` de la ejecución estimada.
  5. `go_no_go`: cobertura >= 0,90; mediana de error <= 8; acuerdo primario >= 0,95. Sin casos, `inconclusive` (nunca aprobado). Muestra además el acuerdo de torres/castillos y `forward` con su n.
- Salida con versiones (python, pyarrow, mgz, `ALGORITHM_VERSION`, umbrales) y SHA-256 de las entradas. `--out` fuera del repositorio o en `data/`. Sin nombres de jugadores.

## Criterios de aceptación
- `tests/test_spatial.py` cubre, con datos sintéticos: home, forward, intermedia y ambos límites; base desconocida; partida por equipos; torre defensiva; señal `compatible`, `not_observed` y `unknown`; economía rival solo si se ordenó antes; coordenadas ausentes o inválidas; repeticiones; corte en el clic a Feudal; prioridad de la cabecera y recurso al estimador; lector de cabecera con bytes sintéticos (correcto, ambiguo, ausente, clase distinta); salida del informe sin nombres; funciones puras de la validación.
- Determinista: la misma entrada en otro orden de filas da la misma salida.
- Código simple y corto; sin dependencias nuevas.

## Skills
`aoe2-replay-analytics`, `aoe2-data-validation`.

## Pruebas
Con `PYTHONPATH=src`: `<repo principal>\.venv\Scripts\python.exe -X utf8 -m unittest tests.test_spatial` y, al final, la suite completa una vez (`-m unittest discover -s tests`) en el worktree.
Tipos: `pyright --pythonpath <repo principal>\.venv\Scripts\python.exe` sobre tus archivos.
Prohibido: commits, instalar dependencias, subagentes, leer datos privados o `data/`.
Informa: archivos creados, pruebas y resultados, lo no verificado y desviaciones.
