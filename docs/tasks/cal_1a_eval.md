# CAL-1a: procedimiento de evaluación reproducible y versionado del Coach

Delegado por Claude. Plan aprobado por el usuario el 2026-12-16 (bloque de consolidación del Coach): este encargo es el plan, implementa directamente.
Nivel: ingeniería de datos y refactorización acotada, sin cambiar comportamiento. Modelo y esfuerzo: `gpt-6-luna` `medium`. Skills: `aoe2-data-validation` (léela antes).
Autorizaciones concedidas: escritura solo en el worktree y TEMP; modificar los archivos de «Alcance»; ejecutar las pruebas del núcleo y de la API (`.venv-web`). Sin commits, sin red, sin instalar nada, sin leer `data/`, `config.local.toml`, grabaciones ni bases reales (el procedimiento se prueba con datos sintéticos).
Contexto: [coach_engine.md](../coach_engine.md). Reuse Before Build: reutiliza `api/main.py`, `api/review.py`, `api/engine_views.py`, `api/repo.py` y `api/tests/coach_fixtures.py`; no reescribas el Coach.

## Objetivo
Un procedimiento que compare versiones del Coach sobre un **almacén local** de partidas ya analizadas (el directorio de datos de la API), sin volver a leer grabaciones, con un baseline conservado. Mide **cobertura, frecuencia de hallazgos, abstenciones, incoherencias y regresiones**. La frecuencia **no** es precisión ni utilidad: ningún informe ni mensaje del procedimiento puede llamarlas así.

## Alcance y límites
Puedes modificar solo: `api/main.py` (solo extraer la composición del informe, sin cambiar su resultado), `api/review.py` (añadir la función de la sección 1), un archivo nuevo `scripts/coach_eval.py` y sus pruebas en `api/tests/test_coach_eval.py`.
Fuera de alcance: `src/rtslab/` completo (motores, metrics, events, analysis), contratos (`api/schemas.py`, `openapi.json`), `web/`, el repositorio SQLite (`api/repo.py`, solo lectura de sus métodos), y cualquier cambio del resultado de `GET /api/matches/{id}`: las pruebas existentes de la API deben pasar sin modificar.
Privacidad: el script no contiene rutas personales, nombres ni identificadores; recibe todo por argumentos. Sus salidas (JSON por partida) son **locales**: el script escribe solo donde se le indique y no imprime nombres de jugadores, identificadores de perfil ni resultados por partida en la salida estándar (solo agregados).

## Requisitos

### 1. Composición reutilizable (`api/review.py`, `api/main.py`)
Extrae de `get_match` la cadena `summarize_investment` → `build_strategy` → `net_unit_orders` (si hay retiradas) → `build_facts` → `review` a una función pública `compose_review(analysis, identity, orders, build_rows, catalog, catalog_state, *, removals=None, transform=None) -> ComposedReview` (`NamedTuple`: `report`, `facts`, `strategy`, `investment`). `transform`, si se pasa, es una función `StoredAnalysis -> StoredAnalysis` que se aplica **antes** de todo lo demás (permite ocultar datos en experimentos). `get_match` la usa y devuelve exactamente lo mismo que antes (sin `transform`).

### 2. Script `scripts/coach_eval.py`
Subcomandos (`argparse`), constante `PROCEDURE_VERSION = 1`:
- `run --store DIR --catalog-dir DIR --label TEXTO --out ARCHIVO.json [--exclude-file ARCHIVO] [--hide-arrivals]`: para cada partida del almacén (`DIR/web.sqlite3`, abierto **solo lectura** con `mode=ro`), lee su **firma guardada** (`SELECT signature FROM matches`) y llama a `repo.get_report_data(match_id, firma_guardada)`, para poder evaluar análisis guardados con una firma anterior. Carga el catálogo con `load_catalog` y llama a `compose_review`. `--exclude-file` lista identificadores de partida (uno por línea) que **se omiten del ajuste** (se cuentan, no se evalúan). `--hide-arrivals` aplica `transform` que vacía `age_ups` y fija `age_ups_status="none_detected"` (conserva los clics del `build_order`).
- `compare --a A.json --b B.json`: compara dos ejecuciones sobre las partidas comunes.
- `report --run A.json`: imprime el resumen agregado de una ejecución.

El JSON de una ejecución contiene: `meta` (`procedure_version`, `label`, `created`, `git_commit` con `git rev-parse HEAD` o `null`, `review_algorithm_version`, `review_rules_version`, `strategy_algorithm_version`, `strategy_rules_version`, `idle_tc_version`, `signature`, `catalog_id`, `matches`, `excluded`, `hidden_arrivals`) y `matches`: lista con, por partida, `match_id`, `mode` (1v1/equipos), `review_state`, `me` (jugador), `arrivals_observed` (nº de llegadas observadas de `me`), `findings` (lista de `id`, `verdict`, `evidence`, `players`) y solo los ids, `strategy_labels` (por nivel, ids de las etiquetas de `me`), `limits`, `invariants` (lista de ids de invariante incumplidos).

### 3. Métricas del resumen (`report` y `compare`)
- **Cobertura:** partidas con ≥1 etiqueta de estrategia por nivel; con ≥1 fortaleza; con ≥1 mejora; con ≥1 hallazgo que no sea de contexto; con estado `ready`/`limited`/`insufficient`.
- **Frecuencia:** conteo y fracción de partidas por (`id`, `verdict`).
- **Abstenciones:** conteo de partidas por límite (`limits`) y de partidas sin ninguna etiqueta de estrategia.
- **Incoherencias:** conteo de partidas por invariante (sección 4).
- **Regresiones (`compare`):** para las partidas comunes, (`id`, `verdict`) que aparecen o desaparecen para el jugador `me`, agregados por (`id`, `verdict`); y, solo para partidas con **todas** sus llegadas observadas, el número de partidas cuyo conjunto de (`id`, `verdict`) cambió (esperado 0 salvo cambios declarados). `compare` avisa si las versiones de procedimiento, de catálogo o de firma difieren.
- Texto fijo en el informe: «La frecuencia de un hallazgo no mide su precisión ni su utilidad».

### 4. Invariantes (registro `INVARIANTS: dict[str, Callable]`, extensible)
Cada una recibe la partida compuesta (`report`, `facts`) y devuelve `True` si se **incumple**:
- `counter_option_option_not_available`: un `finding.counter_option` de `me` con una opción cuya `age` es posterior a la `age` del hallazgo (orden Dark < Feudal < Castle < Imperial).
- `counter_option_prior_orders`: un `finding.counter_option` de `me` con veredicto `improvement` cuando `facts["orders"]` contiene órdenes de `me` de alguna unidad de `options` **anteriores** a `start_s`.
- `estimated_arrival_as_observed`: un hallazgo con `params["arrival_basis"] == "estimated"` y `evidence == "observed"`.
- `improvement_on_estimated_arrival`: un hallazgo `improvement` con `params["arrival_basis"] == "estimated"`.
Las dos últimas no se incumplen hoy (no existe el parámetro); existen para la siguiente fase.

## Criterios de aceptación (pruebas obligatorias en `api/tests/test_coach_eval.py`)
Construye con los fixtures sintéticos un almacén temporal con ≥3 partidas (reutiliza `coach_fixtures.py`; si necesitas una partida con `counter_option` incoherente, crea el fixture sintético). Comprueba:
1. `get_match` devuelve lo mismo antes y después de la extracción (las pruebas existentes de la API pasan sin cambios).
2. `run` produce un JSON con los campos de la sección 2, es **determinista** (dos ejecuciones iguales salvo `created`) y abre la base en solo lectura (la base no cambia: compara su hash antes y después).
3. `--exclude-file` omite partidas y las cuenta; `--hide-arrivals` deja `arrivals_observed == 0` y conserva los clics.
4. `compare` de una ejecución consigo misma da 0 regresiones; con una ejecución a la que se retira un hallazgo, informa de su desaparición.
5. Cada invariante se dispara con un caso sintético mínimo y no se dispara en el caso limpio.
6. La salida estándar de `run` y `report` no contiene el nombre de ningún jugador del fixture ni su identificador de perfil.
7. Núcleo y API pasan completos; `pyright` sin errores en los archivos tocados; `git diff --check`.

## Informe de cierre
Cambios por archivo, pruebas y resultados, tokens consumidos, lo no verificado y cualquier desviación.
