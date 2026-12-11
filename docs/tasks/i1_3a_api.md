# Tarea I1.3a: inversión nominal en la API

Delegado por Claude. Plan aprobado por el usuario el 2026-12-10 (decisión 72). Ejecutor: Codex `gpt-6.2-sol` `medium`, en el worktree `D:/Python/rts-performance-lab-codex`, rama `codex/i1-3`. Una sola ronda de corrección. **No hagas commit.**

## Antes de empezar, lee
- `.claude/skills/aoe2-domain-expert/SKILL.md`, `.claude/skills/aoe2-replay-analytics/SKILL.md` («Invariantes») y `.claude/skills/aoe2-data-validation/SKILL.md` (secciones 1 y 2).
- `src/rtslab/analysis/investment.py` (el motor; contrato en `docs/tasks/i1_inversion_nominal.md`).
- `api/analysis_child.py`, `api/adapter.py`, `api/schemas.py`, `api/repo.py`, `api/main.py`, `api/version.py`, `api/tests/coach_fixtures.py` y `api/tests/fixtures.py`.

## Objetivo
Exponer en `GET /api/matches/{match_id}` la inversión nominal del motor por participante, recurso, edad, categoría y tiempo, con cobertura y procedencia, **reutilizando el motor sin reimplementarlo** y **calculándola al leer**, como el Coach.

## Arquitectura (obligatoria)
1. **Subproceso de análisis: solo extrae órdenes, sin catálogo.** Cuando la partida está `complete` y la cabecera validada (las mismas condiciones con que hoy se llama a `compute`), obtén las órdenes con `rtslab.metrics.metrics.orders(replay)`, una función pública existente que **no** se modifica. Convierte sus tres listas en filas del motor:
   - producción → `kind="unit"`, `id=unit_id`, `amount`, `building_ids`;
   - investigación → `kind="tech"`, `id=tech_id`;
   - construcción → `kind="building"`, `id=building_id`, `x`, `y`;
   - todas con `player`, `t_ms` y `seq`.
   
   Se devuelven en `ChildAnalysis.investment_orders`, validadas: jugador ∈ participantes, enteros donde el motor los exige. El subproceso **no** lee el catálogo ni cambia sus permisos ni su aislamiento.
2. **Persistencia:** tabla nueva `investment_orders(match_id, signature, position, player, row_json)`, análoga a `build_order`, con su índice y borrada por el mismo disparador que `build_order`. Se guarda en la misma transacción que el análisis. `StoredAnalysis` no cambia de estructura salvo `contract_version`.
3. **Al leer** (`get_match`):
   - Carga el catálogo **una vez**, con `rtslab.knowledge.catalog.load(build, config.catalog_dir)`, si `game_build` es int, la cabecera está validada y la partida es `complete`, **con independencia de que sea un duelo**.
   - El Coach sigue recibiendo el catálogo solo en duelo confirmado, como hoy: su comportamiento no cambia.
   - Llama a `investment.summarize(órdenes guardadas, catalog, estado, civs=…, age_arrivals=…)`. `civs` sale de `players[].civ` y `age_arrivals` de `age_ups[].arrival_s`; convierte a ms exactos, sin redondeos que muevan una orden de edad.
4. **Motor:** añade a `investment.py` solo `ALGORITHM_VERSION = 1` y la clave `algorithm_version` en `provenance`, y actualiza la prueba de procedencia de `tests/test_investment.py`. Nada más cambia en el motor.
5. **Versiones:**
   - `CONTRACT_VERSION = "3"`. La firma de análisis añade `inv-{ALGORITHM_VERSION}`.
   - Los resultados con firmas anteriores **no se borran ni se reescriben**. Al pedirlos, la API responde el `409 outdated_analysis` existente.
   - Actualiza `api/openapi.json` con `api/export_openapi.py`.
   - **No** regeneres `web/lib/api-types.ts`: es de I1.3b.

## Contrato público: `MatchAnalysis.investment`
```
investment: {
  status: "ready" | "no_catalog" | "unavailable",
  reason: str | null,            # código: unsupported_build | not_imported | invalid | no_build | incomplete | header_unvalidated | no_orders
  measure: "nominal_base_ordered", evidence: "estimated",
  label: "Nominal Investment — Estimated",
  provenance: {algorithm_version, catalog_id, modifiers_applied: false, principal_scenario, alternative_scenario,
               amount_rule_evidence, classification_version, notes: [str]} | null,
  participants: [ {
    player: int, civ: str | null,
    orders: {raw, deduplicated, repeated_tech, repeated_building, multi_building_unit_orders},
    coverage: {by_kind: {unit|building|tech: {orders, valued, excluded: {status: n}}}, ratio: float | null,
               partial: bool, unknown_ids: [{kind, id}], not_listed_valued: int},
    views: null | {principal | amount_per_building | raw_orders: {
      total: Resources, by_age: {age: Resources}, by_category: {category: Resources},
      by_age_category: {age: {category: Resources}}, timeline: [{t_s: float, food, wood, gold, stone}] } }
  } ]
}
Resources = {food: int, wood: int, gold: int, stone: int}
```
- `participants` en orden de `player`. Incluye todos los jugadores de la partida, también los que no tienen órdenes. **Sin** sumas de equipo, aliados ni rivales.
- `unavailable`: partida incompleta, cabecera sin validar, o análisis sin órdenes guardadas. Entonces `provenance` y `participants` van vacíos o nulos: **nunca ceros inventados**.
- `no_catalog`: hay participantes con `orders` y `coverage`, pero `views: null`.
- `t_s = t_ms / 1000` exacto. Todo lo demás, idéntico al motor.
- `label` es fijo, en inglés.
- No añadas el bloque a `StoredAnalysis`: se calcula al leer y no se persiste.

## Archivos que puedes modificar
- `api/analysis_child.py`, `api/adapter.py`, `api/schemas.py`, `api/repo.py`, `api/main.py`, `api/version.py`, `api/openapi.json` y `api/README.md` (documenta el bloque y la firma).
- Nuevo `api/investment.py`: conversión de órdenes y ensamblado de la respuesta. Python con la biblioteca estándar y el motor; los modelos pydantic van en `schemas.py`.
- `src/rtslab/analysis/investment.py` y `tests/test_investment.py`, solo lo del punto 4 de la arquitectura.
- `api/tests/`: nuevo `test_i1.py`. En `fixtures.py` y `coach_fixtures.py` puedes ampliar los constructores sintéticos. En las pruebas existentes solo puedes cambiar lo que obligue el cambio de contrato o de firma.

## Fuera de alcance
`web/**`, `src/rtslab/metrics/`, `src/rtslab/events/`, `service.py`, `src/rtslab/ui/`, el Coach (salvo recibir el catálogo cargado una vez), tributos, mercado y murallas (I1.4). Sin dependencias nuevas.

## Pruebas (solo sintéticas; ni `data/` ni grabaciones)
En `api/tests/test_i1.py`, con un catálogo sintético instalado en una carpeta temporal, como `coach_fixtures.install_catalog`:
1. **Catálogo disponible, 1v1:** `status=ready`; **paridad**: `participants[*]` es igual, campo a campo, a `investment.summarize(...)` sobre las mismas órdenes, salvo `t_s`, que es `t_ms/1000`.
2. **Catálogo parcial** (un ID sin coste): cobertura < 1, `partial=true`, el ID en `unknown_ids` y ningún recurso suma ese ID.
3. **Catálogo ausente:** `not_imported` y `unsupported_build` → `no_catalog` con su `reason`, `views: null` y cobertura con `excluded.no_catalog`.
4. **Team game** (4 u 8 jugadores): todos los participantes, con un jugador sin órdenes en ceros y `ratio: null`. No existe ninguna clave de equipo. Hay catálogo aunque no sea un duelo, y el Coach sigue `insufficient` como hoy.
5. **Identidad desconocida:** la inversión no depende de la identidad (misma respuesta con `identity.state` `unknown` y `manual`).
6. **Resultados antiguos:** un análisis guardado con la firma anterior sigue en SQLite y la API responde `409 outdated_analysis`. Reanalizar crea la firma nueva sin borrar la antigua.
7. **No disponible:** partida incompleta o cabecera sin validar → `unavailable` con su `reason`, sin órdenes guardadas y sin ceros.
8. **Subproceso:**
   - la conversión de `metrics.orders` produce las filas esperadas a partir de una `replay` sintética;
   - unidad, tecnología y edificio, con `amount` y `building_ids`;
   - `x` e `y` conservados.
9. **Persistencia:** las filas sobreviven a guardar y leer; se borran con la partida.
10. **Contrato:** `contract_version == "3"`, la firma contiene `inv-1` y `openapi.json` incluye `investment`.

## Comandos (PowerShell, desde el worktree)
```powershell
$env:PYTHONPATH = 'src;.'
D:\Python\rts-performance-lab\.venv-web\Scripts\python.exe -X utf8 -m unittest discover -s api/tests -t .
$env:PYTHONPATH = 'src'
D:\Python\rts-performance-lab\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests
pyright --pythonpath D:\Python\rts-performance-lab\.venv-web\Scripts\python.exe api
pyright --pythonpath D:\Python\rts-performance-lab\.venv\Scripts\python.exe src/rtslab/analysis tests/test_investment.py
```
Líneas base en `2d736ac`:
- API: 58 pruebas OK, 4 omitidas (paridad con pandas);
- núcleo: 179 OK, 5 omitidas (grabaciones privadas bloqueadas, esperado);
- Pyright en `api`: 3 errores.

## Criterios de aceptación
- Solo cambian los archivos permitidos.
- Pasan todas las pruebas nuevas y las existentes; las omisiones son las de la línea base.
- Pyright: como mucho 3 errores en `api` y ninguno en archivos nuevos o tocados por ti.
- No cambian `metrics/` ni `events/`, y el subproceso no amplía permisos.
- Ningún dato ausente sale como 0; nada se suma por equipo.
- Comentarios solo del porqué, en español; nombres del contrato exactos.

## Restricciones
- Sin commits, sin instalar nada, sin subagentes, sin red.
- Sin leer datos privados (`data/`, `config.local.toml`, `research/_local/`, grabaciones). Nunca definas `RTSLAB_ALLOW_PRIVATE_RECORDINGS`.
- Fixtures con nombres ficticios evidentes.
- Si una prueba falla por permisos del sandbox, informa sin esquivarla.
- Si algo es ambiguo o contradice el código, detente y pregunta.

## Informe final
Cambios por archivo según los criterios de aceptación, comandos con resultados, lo no verificado y las desviaciones.
