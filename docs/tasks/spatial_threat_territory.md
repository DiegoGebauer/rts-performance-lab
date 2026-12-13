# Spatial Intelligence fase 3: geometría de amenaza y territorio

Delegado por Claude. Bloque autorizado por el usuario el 2026-12-13: este encargo es el plan, implementa directamente.
Nivel: Research & Critical. Modelo y esfuerzo: `gpt-6.2-sol` high (varios módulos con geometría, tiempo, dos jugadores y evidencia incompleta que interactúan; un error se presenta al usuario como un hecho del mapa).
Lee `AGENTS.md`, `docs/spatial_engine.md`, `analysis/spatial.py`, `analysis/resources.py`, `ingest/initial_objects.py`, `scripts/spatial_report.py` y la sección «Esquema 4 local» de `docs/knowledge_architecture.md`. No reconstruyas lo que funciona.

## Objetivo
Convertir las órdenes de construcción, los recursos iniciales y el terreno en **escenarios** de alcance, exposición y presión territorial, visibles en un mapa interactivo. Experimental: no se conecta a API, web, Coach ni Strategy.

Regla en todo el bloque: una orden no es un edificio terminado, una tecnología ordenada no está investigada, un área es un escenario condicional y un dato ausente es desconocido (nunca 0 ni «no hay»). Nada de «controla», «bloqueado», «seguro», «disparó», daño, «óptimo» ni causas.

## Archivos
Crear: `src/rtslab/ingest/terrain.py`, `src/rtslab/analysis/{threat,exposure,territory,spatial_strategy,spatial_view}.py`, `src/rtslab/analysis/spatial_map.html`, `src/rtslab/knowledge/overrides/range_effects.json`, `scripts/validate_spatial_sage.py`, `tests/test_spatial_phase3.py`.
Modificar solo si hace falta: `scripts/spatial_report.py`, `analysis/spatial.py`, `ingest/initial_objects.py` (exponer la dimensión del mapa), `tests/test_spatial.py`, `docs/spatial_engine.md`.
Ninguno más. Fuera: API, web, Coach, Strategy, `metrics/`, `events/`, `ingest/header.py`, esquema del catálogo, SYNC, ML, dependencias.

## 1. Terreno (`ingest/terrain.py`)
`read(path) -> {status, reason, dimension, terrain, elevation, validation, diagnostics}`; listas planas por filas (`y*dimension+x`); solo lectura; nunca lanza.
Evidencia de Claude en la partida de desarrollo (67.2): `parse_de` falla, pero la sección del mapa se localiza por `struct.pack("<II", dim, dim)` en la cabecera descomprimida y se lee con `mgz.fast.header.parse_map` empezando 8 bytes antes; terreno y elevación coincidieron en las 14 400 casillas. Comprueba la firma real de `parse_map` en el paquete instalado. La dimensión sale del lector existente. Falla cerrado si no hay exactamente una lectura coherente (número de casillas `dim²`, elevaciones plausibles).
Agua: no hay una tabla verificable de IDs de terreno. Marca como «agua probable» (inferida, `estimated`) los IDs de terreno que en **esa** grabación tienen peces iniciales encima; el resto se dibuja por ID sin nombrarlo. No calcules transitabilidad ni rutas. La elevación se dibuja y no modifica alcances (efecto no verificado).

## 2. Geometría de amenaza (`analysis/threat.py`)
Puro. Entradas: órdenes (BUILD e investigación), jugadores, catálogo de esquema 4 (opcional) y la tabla de efectos.
Familias: `tower` {79, 234, 235}, `bombard_tower` {236}, `castle` {82}, `krepost` {1251}, `town_center` {71, 109, 141, 142, 621}. Las órdenes repetidas (mismo jugador, familia y posición) son un solo emplazamiento con su primera orden y el número de repeticiones.
Tres niveles, nunca mezclados:
1. **nominal**: `range` y `min_range` de `catalog.stat("building", id, ...)`. Sin dato, sin área.
2. **potential**: nominal más los efectos de las tecnologías **ordenadas** por ese jugador hasta el instante consultado. Escenario `estimated`; lista las tecnologías aplicadas.
3. **effective**: siempre `unavailable`.
Huella: aparte, desde la tabla, con estado `estimated` (otro build). Sin huella: área = disco de radio `R` desde el punto de la orden. Con huella: distancia del punto al cuadrado de semilado `h` ≤ `R` (borde exterior). `min_range` excluye lo más cercano. Límites inclusivos en `R`. Documenta el modelo como supuesto. Town Center: indica que disparar depende de la guarnición, no observable. `area_at`/`contains(site, point, t_ms, level)`.
Sin catálogo del mismo build no hay alcances en el producto ni en el informe; el validador puede pasar un catálogo de otro build y lo etiqueta.

`range_effects.json` (como `overrides/188329.json`, por build; el cargador ignora con aviso una entrada cuyo nombre no coincide con `catalog.fact("tech", id, "name")`). Build `188329`; fuente: textos de ayuda del build, contrastados con los efectos del DAT 147949:

| tech | nombre | familias | efecto |
|---|---|---|---|
| 199 / 200 / 201 | Fletching / Bodkin Arrow / Bracer | tower, castle, krepost | +1 alcance cada una (**no** el Town Center) |
| 486 | Eupseong | tower | +2 |
| 691 | Hill Forts | town_center | +3 |
| 11 | Crenellations | castle | +3 |
| 10 | Artillery | bombard_tower | +2 |
| 322 | Murder Holes | tower, bombard_tower, castle, krepost | `min_range` = 0 |

Semilado (`estimated`, masters de SAGE build 175278): tower 0,5; castle 2; town_center 2; las demás familias, `null`.

## 3. Exposición de recursos (`analysis/exposure.py`)
Por emplazamiento, nivel e instante, sobre los depósitos de `resources.build` (oro, piedra, bayas, madera) y los objetos de comida sueltos: objetos totales y dentro del área, proporción, distancia mínima al miembro más cercano. Por jugador: depósitos de su lado expuestos a emplazamientos rivales, superposición (cuántas áreas cubren un objeto), campamentos y TC ordenados dentro de áreas rivales, y depósitos alternativos del mismo tipo de su lado no expuestos (número y distancia a la base). Distancia de cada depósito a los edificios militares ordenados. Todo lleva la fiabilidad de su categoría (`incomplete_categories`, `unreliable_categories`). Sin mapa de recursos: `unknown`. Son objetos **iniciales**: no digas que estén disponibles después.

## 4. Territorio (`analysis/territory.py`)
Compara, sin sustituir la heurística actual:
- A: `d_own/(d_own+d_rival)` con las bases (con dos bases, un Voronoi equivale a partir en 0,5: decláralo);
- B: edificio ordenado más cercano (propio contra rival) con las órdenes hasta el instante;
- C: agrupación por enlace simple (radio `NEAR_TILES`) de órdenes militares y de fortificación.
Salida: zona de cada orden según A y B y sus desacuerdos; concentraciones adelantadas; expansiones en zona neutral; defensas cerca de la economía propia; presión sobre recursos rivales. Densidad o influencia continua solo si aporta algo que A–C no dan; justifica la decisión en `docs/spatial_engine.md`.

## 5. Hipótesis estratégicas y tiempo (`analysis/spatial_strategy.py`)
Cada hipótesis: `{status: compatible|not_observed|unknown, evidence_for, evidence_against, missing, seqs, interpretation: "hypothesis"}`; `unknown` si faltan bases, recursos o alcances necesarios. Usa los dos jugadores. Reglas fijadas antes de medir:
- `tower_rush`: antes del click a Castle del autor, alguna torre ordenada `forward`, o cuya área potencial (con huella) alcanza un depósito del lado rival o una orden económica rival anterior.
- `defensive_towers`: torres `home`/`defensive` cerca de economía propia (en contra de `tower_rush` si no hay ninguna adelantada).
- `forward_castle`: castillo ordenado `forward`. `castle_drop`: además su área alcanza la base rival, una orden económica rival o un depósito del lado rival.
- `gold_pressure` / `stone_pressure`: un área de fortificación rival a ese recurso cubre objetos del lado de la víctima.
- `exposed_expansion`: campamento o TC propio ordenado dentro de un área rival o fuera de la zona `home`.
- `forward_military`: edificios militares ordenados `forward` antes de Castle junto con órdenes de unidades militares del autor.
El número de torres por sí solo nunca decide. No uses ni modifiques `strategy.py`.

Cronología: primera orden adelantada, aparición de cada área (por orden; la finalización es desconocida), órdenes económicas nuevas dentro o cerca, depósitos que entran en un área (también al ordenar una tecnología), y respuesta del rival en los 180 s siguientes (torres, murallas, edificios o unidades militares ordenadas; cercanas a lo afectado cuando tienen posición). «Respuesta» significa solo sucesión temporal y cercanía.

Contrafactual: comparar dos posiciones hipotéticas de un emplazamiento (objetos cubiertos por tipo y lado). Nunca «construible», «mejor» ni «óptima».

## 6. Vista y mapa (`analysis/spatial_view.py`, `spatial_map.html`, `spatial_report.py`)
`spatial_view` devuelve un modelo JSON reutilizable por una futura web, **sin nombres de jugadores, IDs de perfil ni rutas** (J1/J2 y civilización). `--html` genera con él una página autónoma sin recursos externos (≤ 5 MB): terreno y elevación; zoom y arrastre; capas activables (recursos por tipo, órdenes, áreas nominal/potential/huella, territorio); filtro por jugador y por tipo de edificio; ficha al pulsar un objeto (con evidencia y fuente del alcance); deslizador de tiempo que filtra órdenes y tecnologías; cronología e hipótesis; dos torres hipotéticas para comparar; leyenda que distinga objetos iniciales, órdenes y escenarios hipotéticos, por forma y no solo color. Etiquetas solo al pasar o pulsar, para que no se superpongan. Datos en un `<script type="application/json">` con `<` escapado; texto insertado con `textContent`. Sin alcances, la página lo dice y sigue funcionando. `--svg`, `--json` y el texto conservan lo que ya dan; el texto puede añadir un resumen breve de hipótesis. El catálogo se elige como hoy (`--catalog` o el activo del build).

## Criterios de aceptación (fijados antes de medir)
1. Sin catálogo, `spatial.analyze` y el texto del informe no cambian lo que ya daban; la suite completa pasa; Pyright sin errores nuevos.
2. Pruebas sintéticas: borde de `R`, alcance mínimo, huella, superposición, órdenes repetidas, tecnología antes y después del instante, efecto de nombre no coincidente, estadística desconocida, build distinto, categorías incompletas, coordenadas inválidas, sin recursos, sin terreno, cada hipótesis en sus tres estados, escapado del HTML y ausencia de nombres.
3. Terreno en las nueve partidas SAGE no usadas al desarrollarlo (todas menos 01328): dimensión exacta y ≥ 99 % de coincidencia en terreno y en elevación, por partida.
4. Los emplazamientos derivados de órdenes representan ≥ 95 % de las fortificaciones **terminadas** en SAGE (mismo dueño y familia, a ≤ 1,5 casillas; el TC inicial aparte).
5. Objetos de recurso cubiertos calculados desde la orden frente a desde la posición real: Jaccard ≥ 0,95.
6. Análisis ≤ 5 s por grabación sin contar la lectura; la página abre sin errores de consola.
Sin umbral, solo informado: fracción de órdenes realizadas y terminadas, desacuerdos A/B, estados de las hipótesis y su sensibilidad a la huella (0, `h`, `h`+1). Ninguno mide precisión estratégica.

## Validador (`scripts/validate_spatial_sage.py`)
`--sage-dir`, `--catalog`, `--out`. Lo ejecuta Claude; tú no tienes los datos. Estructura: `aoe2rec/*.aoe2record`; `export60/<id>/export60_parquet.zip` y, para 01328, 01864 y 02280, `export1s/<id>/export1s_parquet.zip`. Tablas usadas: `map.parquet` (`x, y, elevationLevel, terrainType`), `entities.parquet` (`sage:modelType` = `BuildingEntity`, `id, masterId, ownerId, worldX, worldY, built`, ventanas `sage:windowId`), `settings.parquet` (`mapWidth`). Reutiliza la lectura de `validate_resources_sage.py`; `pyarrow` ya está instalado en el entorno. El JSON no lleva nombres, IDs de perfil ni rutas.

## Entrega
No ejecutes nada con grabaciones ni accedas a `data/`. Ejecuta las pruebas, Pyright sobre tus archivos y `git diff --check`. No hagas commits. Informa por criterio, con desviaciones y lo no verificado.
