# Spatial Intelligence fase 2: recursos y mapa

Delegado por Claude. Bloque autorizado por el usuario el 2026-12-13: este encargo es el plan, implementa directamente.
Nivel: Research & Critical. Modelo y esfuerzo: `gpt-6.2-sol` medium.
Parte del PoC ya integrado: lee `AGENTS.md`, `docs/spatial_engine.md`, `analysis/spatial.py`, `ingest/start_positions.py` y `scripts/spatial_report.py`. No reconstruyas lo que funciona.

## Objetivo
Reconstruir el estado **inicial** del mapa (recursos y objetos) y relacionarlo con las órdenes de construcción. Experimental, fuera del producto.

## Archivos
Crear: `src/rtslab/ingest/initial_objects.py`, `src/rtslab/analysis/resources.py`, `scripts/validate_resources_sage.py`, `tests/test_resources.py`.
Modificar: `src/rtslab/analysis/spatial.py`, `scripts/spatial_report.py`, `tests/test_spatial.py` (solo si cambia la salida), `docs/spatial_engine.md`.
Ninguno más. Fuera de alcance: API, web, Coach, Strategy, `metrics/`, `events/`, `ingest/header.py`, catálogo, SYNC, ML, dependencias.

## 1. Extractor `ingest/initial_objects.py`
`read(path) -> {status, reason, save_version, validation, map_size, objects, checks, diagnostics}`. Solo lectura (`rb`); nunca lanza por un archivo que no entiende.

Evidencia de Claude en la partida de desarrollo de SAGE (67.2): la lista de objetos de `mgz.fast.header` se puede leer entrando directamente en sus bloques, sin la parte de la cabecera que falla. Con ello, todas las entidades iniciales de la referencia salvo una mata de hierba quedan extraídas con su `instance_id`.
- Marcador de inicio de objetos: `re.compile(rb"\x0b\x00.\x00\x00\x00\x02\x00\x00", re.DOTALL)`.
- Para `n = 0 .. max(número de jugador)` (0 = Gaia): busca el marcador desde el final del jugador anterior y lee **tres** bloques consecutivos como `mgz.fast.header.object_block(data, pos, n, indice)`.
- Reutiliza `REGEXES`, `SKIP_OBJECTS`, `BLOCK_END` y `parse_object` de `mgz` (MIT), pero con **tu propio bucle acotado**: el `object_block` original puede no terminar con datos corruptos (cuando `find` devuelve -1). Cada iteración debe avanzar; pon un tope de objetos.
- Conserva solo clases `10, 30, 70, 80`; la 20 son decorativos.
- Cabecera y jugadores: `ingest.header.read_header` y `parse_players`.
- Dimensión del mapa: la misma estructura que usa `ingest.header.parse_map` (lista de DLC ascendente, un valor saltado, dimensión, dos campos), aplicada a cualquier versión; exige candidatos con una única dimensión entre 60 y 480.
- Falla cerrado (`status="unavailable"`, `objects=[]`, `reason` concreto) si: no hay dimensión; falta un marcador; una posición conservada no es finita o sale de `[0, dimensión]`; hay `instance_id` repetidos; algún jugador no tiene exactamente una posición distinta de Town Center `{71, 109, 141, 142}` en su bloque; Gaia no tiene ningún recurso reconocido.
- `objects`: `{owner, class_id, object_id, instance_id, x, y, category}`. `validation`: `"sage_67_2"` si `save_version == 67.2`, si no `"unverified"`.
- `diagnostics` (siempre, también si falla): versión, dimensión, marcadores hallados, objetos por jugador y bloque, recuento por categoría y número de IDs sin categoría. Sin nombres, IDs de perfil ni rutas.

Categorías por `object_id` (tabla explícita; lo no listado es `unknown`, no adivines):
- `gold` 66 · `stone` 102 · `berries` 59, 1059
- `wood` 302, 348–351, 399–414, 1051, 1052, 1053, 1063, 1144, 1146, 1248, 1249, 1250, 1347, 1350, 1984 (salvo 412)
- `herdable` 305, 594, 705, 833, 1060, 1142, 1245 · `huntable` 48, 65, 333, 810, 822, 2589
- `fish` 53, 69, 450, 451, 455–458 · `relic` 285 · `villager` 83, 293 · `town_center` 71, 109, 141, 142
Los rangos se aplican con la clase conservada; un ID de `wood` en clase 70 u 80 es `unknown`.

## 2. Mapa de recursos `analysis/resources.py`
Función pura, por ejemplo `build(objects, bases, orders, *, players)`. `bases`: `{jugador: (x, y)}` (TC inicial o estimada).
Constantes fijadas **antes** de medir: `DEPOSIT_LINK = {gold: 3, stone: 3, berries: 3, wood: 2}` (enlace simple, mismo tipo), `CAMP_TILES = 6`; `HOME_RATIO` y `FORWARD_RATIO` de `spatial`.
- Depósitos: `{id, type, x, y (centroide), count, members}`; las distancias a un depósito son al **objeto más cercano**, no al centroide. Debe ser rápido con ~2 000 árboles (usa rejilla, no todos contra todos).
- Territorio de cada depósito (y de cada objeto de oro/piedra): distancia a cada base; `ratio = d_a / (d_a + d_b)`: por debajo de `HOME_RATIO` es del lado `a`, por encima de `FORWARD_RATIO` del lado `b`, si no `neutral`. Sin las dos bases, `unknown`. Es asociación geométrica, no propiedad.
- Campamentos: órdenes Mining Camp 584 (gold, stone), Lumber Camp 562 (wood), Mill 68 (berries), Folwark 1734 (berries), Mule Cart 1808 (gold, stone, wood), Settlement 2556 (todos). Para cada una, depósitos compatibles a `CAMP_TILES` o menos, ordenados por distancia. No indica recolección.
- Todo describe el estado inicial: un recurso puede agotarse o talarse después. Objetos `evidence="reconstructed"`; territorio y relaciones `"estimated"`.

## 3. Geometría de amenaza en `spatial.analyze`
Nuevo argumento opcional `resources=None` (la salida de `resources.build`). `ALGORITHM_VERSION = 2`; con `resources=None` las zonas, etiquetas y señales actuales **no cambian** y los campos nuevos son `None`/`unknown`.
- Filas de rol `tower`, `castle`, `military` y Town Center: depósito más cercano por tipo (`gold`, `stone`, `berries`, `wood`) con `distance` y `territory`; cuáles quedan a `NEAR_TILES` o menos; y distancia a la orden de campamento propio y rival **anterior** más cercana (sin radio).
- `range_tiles=None` con `range_status="unknown"`: el catálogo no tiene alcances. No inventes radios ni tablas de alcance. Solo proximidad geométrica.
- Resumen por jugador: torres/castillos cerca de oro y de piedra del lado rival (sin repeticiones); `forward_cluster` = mayor número de órdenes `forward` distintas a `NEAR_TILES` de una de ellas; `territorial_pressure` = `{status: compatible|not_observed|unknown, seqs, interpretation: "hypothesis"}`, `compatible` si hay al menos 2 órdenes distintas de rol tower/castle/military, `forward` y a `NEAR_TILES` de un depósito del lado rival o de una orden económica rival anterior. `unknown` sin las dos bases o sin recursos y sin llegar a `compatible`.
- Nunca «completada», «disparó», «bloqueó», «controla» ni daño.

## 4. Informe `scripts/spatial_report.py`
- Usa `initial_objects.read`; si está disponible, sus TC son las bases; si no, el comportamiento actual (`start_positions`, estimador). Si ambos lectores dan TC distintos, dilo y no uses los objetos.
- Texto: estado del extractor y validación; recuento por categoría; depósitos de oro, piedra y bayas por lado con distancia a cada base (madera resumida); campamentos ordenados y su depósito cercano; por torre y castillo, oro y piedra más cercanos con distancia y lado, campamentos y bases; resumen y avisos (estado inicial, sin alcance, hipótesis).
- `--diagnose`: imprime solo `diagnostics`, `checks` y `reason` de ambos lectores, y termina (también si no es 1v1 ranked).
- `--until mm:ss`: el texto y el mapa incluyen solo órdenes hasta ese instante (los objetos iniciales siempre).
- `--svg`: añade oro, piedra, bayas, árboles (puntos pequeños), animales y reliquias, con leyenda. Los objetos iniciales y las órdenes se distinguen a la vista (forma), y los jugadores por color.
- `--html f`: el mismo SVG incrustado en una página autónoma, sin recursos externos, con un deslizador de tiempo (JavaScript mínimo) que oculta las órdenes posteriores al minuto elegido. Escapa todo el texto.
- `--json` incluye recursos (los árboles como depósitos, sin lista de miembros).
- Mismas reglas de rutas de salida. **No ejecutes el informe con grabaciones.**

## 5. Validación `scripts/validate_resources_sage.py --out <json> [--sage-dir d]`
La ejecuta Claude; escríbela contra este esquema, con las guardas de `validate_spatial_sage.py`, y prueba sus funciones puras con datos sintéticos.
- Entradas: las mismas muestras; para cada prefijo usa `export1s/<p>/export1s_parquet.zip` si existe y si no `export60/<p>/export60_parquet.zip`.
- `entities.parquet`: `sage:windowId`, `id`, `masterId`, `ownerId`, `worldX`, `worldY`, `type` (= clase), `sage:creationTime`. Referencia = filas de la ventana mínima con `sage:creationTime == 0`, leídas por lotes o filtrando con `pyarrow` (hay millones de filas).
- `masters.parquet`: `id`, `objectGroup`, `attributesHeld` (lista de `{type, amount}`); usa la primera fila de cada `id`.
- **Categoría de referencia, derivada de SAGE y no de nuestra tabla**: clase 10 con atributo 3 > 0 → `gold`; con 2 > 0 → `stone`; clase 10 con atributo 1 > 0 → `wood`; clase 10 con atributo 0 > 0 → `berries`; clase 70 con `objectGroup` 58 → `herdable`; clase 70 con atributo 0 > 0 y otro grupo → `huntable`; `objectGroup` 42 → `relic`; `objectGroup` 4 en clase 70 → `villager`; `masterId` en `{71,109,141,142}` → `town_center`; el resto, `other`. `fish` si aparece clase 10/70 con `objectGroup` 5 o 33 y atributo de comida; si no hay, queda sin referencia.
- Emparejamiento por `instance_id` = `id`. Una extracción no disponible cuenta todos sus objetos como no hallados.
- Por categoría, partida y agregado: TP, FP, FN, precision, recall, F1; error de posición (mediana, máximo); exactitud de `object_id` y de propietario; duplicados; matriz de confusión (categoría real × extraída, incluidas `missing` y `not_in_reference`); cobertura.
- **Desarrollo:** `01328` (se informa aparte y no entra en el veredicto). **Evaluación:** las demás.
- **Criterios (fijados antes de evaluar)** sobre el agregado de evaluación, para categorías con al menos 10 objetos de referencia: precision ≥ 0,95, recall ≥ 0,90, mediana de error ≤ 1 casilla; cobertura ≥ 0,90. Animales y aldeanos se mueven: su criterio de posición solo cuenta en las partidas con export de 1 s; en las demás se informa. Propietario ≥ 0,95 para `villager` y `town_center`; en `herdable` solo se informa (la referencia refleja conversiones). Menos de 10 objetos: `inconclusive`.
- Coherencia geométrica (mismas bases y constantes, extraído frente a referencia; precision, recall y F1 con n): lado de cada objeto de oro y piedra (`a`, `b`, `neutral`), y «a `NEAR_TILES` de oro/piedra» para cada orden de torre, castillo y militar.
- Salida con versiones, constantes y SHA-256 de entradas, sin nombres.

## Criterios de aceptación del código
- `tests/test_resources.py` con datos sintéticos: cabecera correcta; marcador ausente; dimensión ausente o ambigua; posición fuera del mapa; duplicados; jugador sin TC o con dos; datos truncados que **terminan**; categorías y `unknown`; depósitos (incluido enlace en cadena); territorio y `unknown` sin bases; campamentos; amenaza y sus estados; `resources=None` igual que antes; salidas sin nombres ni alcances inventados; HTML sin recursos externos; funciones puras de la validación.
- Determinista. Código corto y claro. Sin dependencias.

## Skills
`aoe2-replay-analytics`, `aoe2-data-validation`.

## Pruebas
Con `PYTHONPATH=src`: `<repo principal>\.venv\Scripts\python.exe -X utf8 -m unittest tests.test_resources tests.test_spatial` y, al final, la suite completa una vez en el worktree.
Tipos: `pyright --pythonpath <repo principal>\.venv\Scripts\python.exe` sobre tus archivos, sin errores.
Prohibido: commits, instalar dependencias, subagentes, leer datos privados o `data/`.
Informa: cambios por archivo, pruebas y resultados, lo no verificado y desviaciones.
