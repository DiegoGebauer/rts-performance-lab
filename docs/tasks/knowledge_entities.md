# Knowledge Engine: entidades, estadísticas, bonificaciones y parches (catálogo esquema 4)

Delegado por Claude. Bloque autorizado por el usuario el 2026-12-13: este encargo es el plan, implementa directamente.
Nivel: Research & Critical. Modelo y esfuerzo: `gpt-6.2-sol` medium.
Lee `AGENTS.md`, `docs/knowledge_architecture.md`, `src/rtslab/knowledge/*.py`, `scripts/import_knowledge.py`, `ingest/initial_objects.py`, `analysis/resources.py`, `analysis/spatial.py`, `scripts/spatial_report.py`, `scripts/validate_resources_sage.py`.

## Objetivo
Ampliar el catálogo de forma **aditiva** y sin cambiar ningún resultado actual mientras no se active: registro de entidades, nombres completos, estadísticas base, bonificaciones estructuradas, controles de calidad y actualización controlada por parche.

## Archivos
Crear: `knowledge/halfon.py`, `knowledge/bonuses.py`, `knowledge/gates.py` (y un módulo de registro si ayuda), `scripts/knowledge.py`, `scripts/validate_knowledge_sage.py`, `tests/test_knowledge_v4.py` (o varios `tests/test_knowledge_*.py`).
Modificar: `knowledge/catalog.py`, `knowledge/aoe2techtree.py`, `knowledge/builds.json`, `scripts/import_assets.py` (solo parametrizar `fetch`), `scripts/import_knowledge.py` (si hace falta), `ingest/initial_objects.py`, `analysis/resources.py`, `analysis/spatial.py`, `scripts/spatial_report.py`, `scripts/validate_resources_sage.py`, `docs/knowledge_architecture.md`, `docs/spatial_engine.md`, y pruebas existentes solo si cambia una salida de forma intencionada.
Fuera: `api/`, `web/`, `metrics/`, `events/`, `analysis/{investment,strategy,strategy_rules,progression,review,review_rules}.py`, contrato API, dependencias, ML. **Ningún dato del juego en Git** (ni en código, pruebas o docs): las pruebas usan datos sintéticos inventados.

## Fuentes (ya verificadas por Claude, mismo build 188329 y mismo DAT de origen: no son independientes)
**A. aoe2techtree** (`SiegeEngineers/aoe2techtree`, commit fijado en `builds.json`), checkout git:
- `data/data.json`: `{"civs": {Nombre: {"Unit": [ids], "Building": [ids], "Tech": [ids], "help_string_id": int, ...}}, "data": {"Unit": {id: {...}}, "Building": {...}, "Tech": {...}, "unit_upgrades": {unit_id: {ID, internal_name, Cost, ResearchTime}}}}`.
- Campos de `Unit`/`Building`: `HP, Attack, Range, MinRange, LineOfSight, MeleeArmor, PierceArmor, ReloadTime, GarrisonCapacity, AccuracyPercent, Attacks[{Class, Amount}], Armours[{Class, Amount}]`, y `Speed` solo en unidades. En origen, `Attack`, `Range`, `MeleeArmor` y `PierceArmor` son los valores **mostrados** al jugador; `MinRange`, `LineOfSight`, `ReloadTime`, `Speed`, `Attacks`, `Armours` son atributos internos.
- `data/trees/*.json` (ya se usan) y `data/locales/en/strings.json` `{str(id): texto}`: el texto de cada civ está en `strings[str(help_string_id)]`.

**B. HALFON** (`SiegeEngineers/halfon`, commit `7f96c37fc5f63c7141ec7d88e91c627beb375b28`, "Implement DE Update 188329"), checkout git, `data/units_buildings_techs.de.json`:
- `{"units_buildings": {id: {name (interno), localised_name, class, type, base_id, hit_points, line_of_sight, garrison_capacity, attack, melee_armor, pierce_armor, cost{food,wood,gold,stone}, ...}}, "techs": {id: {name, localised_name, cost, ...}}}`. Unos 2 700 objetos, incluida Gaia.
- Comprobado por Claude: nombres internos y costes idénticos a A en unidades, edificios y tecnologías; HALFON nombra todas las entidades que A deja sin nombre.

Registra en `builds.json` HALFON como fuente suplementaria del build 188329 sin romper las claves actuales.

## 1. Catálogo esquema 4
Extiende el 3 sin alterar sus claves ni valores de coste y tiempo. `SCHEMA = 3` y el importador actual siguen igual; el 4 lo produce el flujo nuevo. Añade:
- **Nombres:** `name` = el actual si existe; si no, el de la fuente B (`localised_name`); si tampoco, `None`. `name_source` por entidad. Si B da otro nombre distinto al de A, conserva el de A y guarda `name_alt`. Nada inventado. Las identidades siguen siendo por ID.
- **`objects`** (Entity Registry, espacio de IDs de tipo de objeto, distinto de tecnologías e instancias): `{id: {name, internal_name, class, type, base_id, category, category_source}}` desde B, con el nombre de A cuando exista. La categoría sale **de la clase del juego** (nunca del nombre): 32 `gold`, 8 `stone`, 7 `berries`, 15 `wood`, 58 `herdable`, 9 `huntable`, 10 `predator` (mezcla comida y no comida: no es recurso), 5 y 33 `fish`, 42 `relic`, 4 `villager`; si no, por `type`: 80 `building`, 70 `unit`; el resto `unknown`. No clasifiques como recurso objetos cuyo `type` no sea 10, 30 o 70. Guarda `class` tal cual (número); no inventes nombres de clases.
- **`stats`** `{"unit": {id: {...}}, "building": {...}}` desde A, nombres en minúscula (`hp, attack, range, min_range, line_of_sight, melee_armor, pierce_armor, attacks, armours, speed, reload_time, garrison_capacity, accuracy`). Un campo ausente no se escribe: nunca 0. Declara en el código qué campos son `displayed` y cuáles `internal`. No hay dimensiones/huella en las fuentes: desconocidas.
- **`civ_texts`** (texto descriptivo de referencia) y **`modifiers`** (ver §3), separados.
- **`sources`** en el manifiesto: repo, commit, nota de licencia y SHA-256 de cada archivo de A y B; `importer_version`; `catalog_sha256`. El contenido de `catalog.json` es determinista (sin fechas): dos generaciones dan el mismo hash.

### Activación explícita (compatibilidad)
- `load()` sin activación se comporta **exactamente como hoy** (mayor esquema ≤ 3). Un esquema 4 solo se usa si `<data_dir>/knowledge/<build>/active.json` apunta a él (carpeta y `catalog_sha256`); puntero inválido → `"invalid"`, sin caer en otro.
- Staging en `<data_dir>/knowledge/_staging/<build>/<carpeta>/`; `load()` nunca lo mira. Función para cargar una carpeta concreta (validando hash) para el laboratorio.
- Activar copia a `<build>/` sin sobrescribir y escribe el puntero de forma atómica; se puede volver a `s3`. Los catálogos históricos se conservan.
- `Catalog.id`: igual que hoy para ≤3; el 4 añade `:<8 hex del catalog_sha256>`. En cualquier esquema, si hay hechos verificados propios cargados, añade `+v<8 hex>` de su contenido canónico (defecto #18). Sin hechos, el ID no cambia.
- `diff` compara también `objects`, `stats` y `modifiers` (sin romper la salida actual).

### Consultas
`category(object_id) -> Fact`, `stat(kind, id, field) -> Fact` (`source` o `unknown_field`/`unknown_id`), `modifiers(civ) -> list|None`, y un mapa `{object_id: categoria}` de recursos y aldeanos para Spatial. Con esquema < 4 responden desconocido.
Revisa que ningún consumidor compare `schema == 3`.

## 2. Controles de calidad `gates.py`
`run(catalog, previous=None) -> [{gate, level: ok|warning|error|not_applicable, count, examples}]`: integridad referencial (civs, requisitos, edificios, `upgrade_techs`, sustituciones, stats, IDs de modificadores), unicidad e IDs válidos por espacio (rechaza claves JSON duplicadas al leer las fuentes), cobertura de nombres (error si baja respecto al anterior; aviso si falta alguno), campos requeridos, coherencia de líneas (ciclos o raíz irresoluble), disponibilidad por civ, costes y tiempos no negativos, compatibilidad entre fuentes (nombre interno distinto = error; coste distinto = aviso), cobertura por categoría (error si faltan oro, piedra, árboles, bayas, aldeanos o TC), campos desconocidos (recuento), y diferencias con el anterior (bajas y cambios, informativo). Un error bloquea la activación. Desconocido nunca se vuelve cero.

## 3. Bonificaciones `bonuses.py` (K2 inicial)
Gramática **cerrada** sobre los textos de civ; ningún texto libre se convierte en regla sin encajar entero.
Formato del texto (ejemplo sintético):
```
Test civilization<br>\n<br>\n• Widgets work +15% faster<br>\n• Gadget Halls cost -50% wood starting in Castle Age<br>\n• Sprockets +1/+2 range in Castle/Imperial Age <br>\n<br>\n<b>Unique Unit:</b> <br>\n...<br>\n<b>Unique Techs:</b> <br>\n• ...<br>\n<br>\n<b>Team Bonus:</b> <br>\nGadget Halls work +10% faster
```
Las viñetas van antes de `Unique Unit` (ámbito `civ`); la sección `Team Bonus` es ámbito `team` (puede no llevar viñeta). Una frase puede partirse con `<br>\n` (p. ej. tras `/`). Ignora `Unique Unit`/`Unique Techs`.
Formas admitidas (la frase completa, sin restos; `ages` es `in A/B[/C/D] Age` o `starting in X Age`, y el número de valores debe casar con el de edades):
1. `<objetivos> cost(s) -N[/N...]% [recurso] [ages]` → `cost_percent`.
2. `<objetivos> cost(s) -N <recurso> [ages]` → `cost_flat`.
3. `<objetivos> free` / `<objetivos> technologies free` / `<objetivos> upgrades free` → `free`.
4. `<objetivos> work(s) +N[/N...]% faster [ages]` → `work_rate_percent`.
5. `<objetivos> +N[/N...] range [ages]` → `range_add`.
6. `<objetivos> +N[/N...]% HP [ages]` → `hp_percent`.
7. `<objetivos> +N line of sight [ages]` → `line_of_sight_add`.
8. `Advancing to [the next|<X>] Age costs -N% [recurso]` → `age_up_cost_percent`.
Cualquier otra frase, o una con `;`, `:`, paréntesis, `but`, `per`, `maximum`, dos efectos unidos, etc., queda como texto (`parsed=False`).
Objetivos: conserva la frase original; resuélvelos a IDs **solo** si cada elemento de la lista (`A, B and C`) coincide exactamente con el nombre de una unidad, edificio o tecnología del catálogo (admitiendo el plural simple `s`). Grupos (`Infantry`, `Buildings`, `... Units`, `...-line`, `... technologies`) quedan `target_resolution="unresolved"`, sin IDs.
Cada modificador: `{civ, scope, kind, resource, values, ages, target_text, targets[{kind,id}], target_resolution: exact|unresolved, source_text, status: "parsed_from_description", executable: false}`. Informa cobertura: líneas totales, interpretadas y resueltas, por tipo y por civ. **Ningún motor los aplica.**

## 4. CLI `scripts/knowledge.py`
`check` (solo lectura: `git ls-remote` del HEAD de cada fuente frente al commit fijado; no escribe nada), `stage --build N [--src dir] [--halfon-src dir] --accept-personal-use` (checkouts git locales verificados contra `builds.json`, sin cambios locales; o descarga explícita; genera dos veces para comprobar reproducibilidad, ejecuta los controles y guarda `gates.json` en staging), `diff --build N` (candidato frente al activo o vigente), `activate --build N --yes` (rechaza si hay errores), `deactivate --build N`, `status`. Opción `--dest` para `data_dir`. Sin tareas programadas ni actualizaciones automáticas. Un build sin entrada en `builds.json` no se importa.

## 5. Spatial
- `initial_objects.read(path, categories=None)`: con un mapa del catálogo, este decide las categorías de recursos y aldeanos; la tabla actual queda como respaldo para TC y para lo que el mapa no cubra, y `predator` no desplaza una entrada `huntable` existente. `unknown` se mantiene. El resultado declara `category_source` (`builtin` o el ID de catálogo). Sin mapa, salida idéntica a hoy.
- `incomplete_categories`: con la tabla interna, como hoy; con catálogo, vacío pero con `category_validation="not_independent"`. La ausencia de un recurso nunca se presenta como inexistencia.
- `spatial_report.py`: usa el catálogo solo si la grabación declara `game_build` igual al del catálogo (activo, o el indicado con `--catalog <carpeta>`; con otro build o build desconocido, rechaza el catálogo y avisa). En las órdenes de torre, castillo y TC muestra el **alcance base de la fuente** (sin mejoras ni bonificaciones), con procedencia y estado; `range_status="base_source"`. No calcules "dentro de alcance", no dibujes áreas y no apliques modificadores. Sin dato: `unknown`.

## 6. Scripts de validación (Claude los ejecuta con datos reales)
- `validate_resources_sage.py --catalog <carpeta>`: regresión **descriptiva** (no independiente) con las categorías del catálogo, aunque el build difiera; antes, comprueba la equivalencia por ID (clase de `masters.objectGroup` en SAGE frente a `objects.class`) y usa el catálogo solo para los IDs equivalentes, informando el resto. Sin `--catalog`, resultado idéntico al actual.
- `validate_knowledge_sage.py --catalog <carpeta> --out <json> [--sage-dir d]`: une `masters.parquet` de todas las muestras (1 s o 60 s). Columnas útiles de SAGE (build 175278, extraídas del juego en ejecución): `id, playerId, type, objectGroup, hp, objCapacity, radiusX, radiusY, weaponRange, minimumWeaponRange, origWeaponRange, speedOfAttack, attributesHeld[{type, amount}]`. Informa por ID compartido: clase y tipo iguales o no; para edificios y unidades, coincidencia de `hp`, alcance, alcance mínimo, guarnición y recarga (usa las filas del jugador 0 o, si no, los valores base más frecuentes; las mejoras y bonificaciones pueden variarlos: informa discrepancias, no las corrijas); con detalle para 79, 82, 109, 234, 235. Es corroboración entre builds, no validación de 188329.

## Criterios de aceptación (fijados antes de medir)
1. Sin activación: `load()`, IDs sin hechos verificados y salidas de todos los consumidores, idénticos; suite completa sin regresiones.
2. Con sintéticos: esquema 4, controles (cada error y aviso relevante), staging, activación, rechazo con errores, reversión, reproducibilidad, puntero inválido, build sin catálogo.
3. Sobre 188329 (lo mide Claude): 100 % de unidades, edificios y tecnologías con nombre y 0 nombres inventados; los IDs desconocidos del estudio espacial quedan clasificados por clase; 0 errores de controles; dos generaciones idénticas; cada modificador interpretado revisado contra su frase (uno erróneo obliga a corregir o retirar la forma); costes y tiempos sin diferencias con el catálogo s3.
4. `validate_resources_sage.py` sin `--catalog` da las mismas cifras que hoy.

## Cómo probar
```
PYTHONPATH=src <repo principal>/.venv/Scripts/python.exe -X utf8 -m unittest tests.test_knowledge_v4 tests.test_k1 tests.test_resources tests.test_spatial
PYTHONPATH=src <repo principal>/.venv/Scripts/python.exe -X utf8 -m unittest discover -s tests
```
No tienes red ni acceso a `data/`. No ejecutes `check` ni descargas. No hagas commits.

## Informe
Cambios por archivo según estos criterios, pruebas y resultados, lo no verificado y desviaciones.
