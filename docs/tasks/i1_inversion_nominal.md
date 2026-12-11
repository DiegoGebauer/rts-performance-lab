# Tarea I1.1 + I1.2: inversión nominal por orden y agregada

Delegado por Claude. Plan aprobado por el usuario el 2026-12-10 (decisión 72). Sustituye a `docs/tasks/3c1_order_valuation.md`; si algo de `docs/investment_engine.md` contradice este encargo, prevalece este encargo.

Modelo: `gpt-6.2-sol`, esfuerzo `medium`.

## Antes de empezar, lee
- `.claude/skills/aoe2-domain-expert/SKILL.md` (el catálogo, no la memoria, da los hechos del juego).
- `.claude/skills/aoe2-replay-analytics/SKILL.md`, secciones «Invariantes» y «Clasifica cada dato».
- `.claude/skills/aoe2-data-validation/SKILL.md`, secciones 1 y 2 (solo datos sintéticos; niveles de evidencia).
- `src/rtslab/knowledge/catalog.py` (API del esquema 3: `Catalog`, `fact`, `available`).

## Objetivo
Un módulo puro que valora las órdenes de una partida con los costes **base** del catálogo y las agrega por participante, recurso, edad, categoría y tiempo. Mide **inversión nominal ordenada**, no gasto efectivo: no ve rechazos, cancelaciones, reembolsos, bonificaciones ni descuentos. Su `evidence` es siempre `estimated`. Es independiente de la API, la web, `service`, `events` y `metrics`.

## Archivos que puedes crear (y ningún otro)
- `src/rtslab/analysis/__init__.py` (solo un docstring)
- `src/rtslab/analysis/investment.py`
- `tests/test_investment.py`

`src/rtslab/analysis/` está vacía (no existe `__init__.py`).

## Fuera de alcance
API, web, `ui/`, `service`, persistencia, esquemas de resultados, `knowledge/`, `events/`, `metrics/`, documentación y pruebas existentes. Tributos, mercado, murallas, bengalas y actividad militar (backlog #16). Comparaciones entre jugadores o sumas por equipo. Sin dependencias nuevas.

## Contrato
`investment.py` solo importa la biblioteca estándar y `rtslab.knowledge.catalog` (para tipos).

```python
RESOURCES = ("food", "wood", "gold", "stone")
KINDS = ("unit", "building", "tech")
AGES = ("Dark Age", "Feudal Age", "Castle Age", "Imperial Age")
SCENARIOS = ("amount_total", "amount_per_building")   # el primero es el principal
CATEGORIES = ("economic_unit", "military_unit", "support_unit", "unclassified_unit", "building", "technology", "age_up")
CLASSIFICATION_VERSION = 1
ECONOMIC_UNITS = frozenset({"Villager", "Fishing Ship", "Trade Cart", "Trade Cog"})
SUPPORT_UNITS = frozenset({"Monk", "Missionary", "Transport Ship"})
AGE_UP_TECHS = frozenset({"Feudal Age", "Castle Age", "Imperial Age"})
AMOUNT_RULE_EVIDENCE = "sage_build_175278"

def value_order(order: Mapping, catalog: "Catalog | None", catalog_state: str, civ: str | None = None) -> dict
def summarize(orders: Iterable[Mapping], catalog: "Catalog | None", catalog_state: str, *,
              civs: Mapping[int, str | None], age_arrivals: Mapping[int, Mapping[str, int]]) -> dict
def cumulative_at(timeline: Sequence[Mapping], t_ms: int) -> dict
```

### I1.1 `value_order`: una orden
**Entrada:** `kind`, `id` (int | None) y, opcionalmente, `amount` y `building_ids` (lista). Otras claves se ignoran. `catalog_state` es el motivo que acompaña a `catalog=None` (`unsupported_build`, `not_imported`, `invalid`, `no_build`).

**Salida:** siempre un dict nuevo con exactamente estas claves:

| Clave | Valor |
|---|---|
| `status` | `priced` · `unknown_id` · `unknown_field` · `conflict` · `invalid_amount` · `no_catalog` |
| `reason` | `catalog_state` si `status == "no_catalog"`; si no, `None` |
| `name` | nombre del catálogo (`fact(kind, id, "name")`) o `None` |
| `category` | una de `CATEGORIES`, o `None` sin catálogo |
| `unit_cost` | dict con las cuatro claves de `RESOURCES`, o `None` |
| `cost_status` | `source` · `verified_replay` · `verified_game` · `None` |
| `quantity` | cantidad del escenario `amount_total`, o `None` |
| `quantity_per_building` | cantidad del escenario `amount_per_building`, o `None` |
| `total`, `total_per_building` | dict por recurso, o `None` |
| `availability` | `available` · `not_listed` · `unknown` |
| `catalog_id` | `catalog.id` o `None` |
| `modifiers_applied` | siempre `False` |
| `evidence` | siempre `"estimated"` |

**Reglas:**
1. `kind` fuera de `KINDS`: `ValueError`.
2. Sin catálogo: `no_catalog`; `availability="unknown"`; `name`, `category`, costes, cantidades y totales `None`.
3. Coste: `catalog.fact(kind, id, "cost")`. Sin valor: `status` es el del `Fact` (`unknown_id`, `unknown_field`, `conflict`). Un valor sin exactamente las cuatro claves de `RESOURCES` (valores `int` ≥ 0, no `bool`): `unknown_field`. **Nunca completar con 0.** Un coste con los cuatro recursos en 0 es válido (`priced`).
4. Cantidad, solo en `unit`: `amount` ausente = 1; debe ser `int` (no `bool`) y ≥ 1; si no, `invalid_amount`. `n = max(1, len(set(building_ids or [])))`; `quantity = amount`; `quantity_per_building = amount * n`. En `building` y `tech` se ignoran `amount` y `building_ids`: 1 y 1.
5. Si `status != "priced"`: `unit_cost`, `cost_status`, cantidades y totales `None`. Con catálogo, `catalog_id`, `availability`, `name` y `category` se informan siempre. Con coste y `amount` inválidos a la vez, prevalece el estado del coste.
6. `availability = catalog.available(civ, kind, id)`; `not_listed` **no** impide valorar.
7. Categoría, por el nombre del catálogo (clasificación provisional, `CLASSIFICATION_VERSION`): `unit` → `economic_unit` si está en `ECONOMIC_UNITS`, `support_unit` si está en `SUPPORT_UNITS`, `unclassified_unit` si no hay nombre, y `military_unit` en otro caso. `tech` → `age_up` si está en `AGE_UP_TECHS`; si no, `technology` (también sin nombre). `building` → `building`.
8. No modificar `order` ni exponer dicts internos del catálogo: mutar el resultado no puede alterar llamadas posteriores.

### I1.2 `summarize`: agregación
**Entrada:** órdenes con `player` (int), `t_ms` (int ≥ 0), `seq` (int), `kind`, `id` y, opcionalmente, `amount`, `building_ids`, `x`, `y`. Una orden sin `player`, `t_ms` o `seq` enteros (no `bool`): `ValueError`. `civs`: civ por jugador (puede faltar o ser `None`). `age_arrivals`: `{jugador: {"Feudal Age": t_ms, ...}}`, llegadas observadas.

**Orden de proceso:** por `(t_ms, seq)`. El resultado no depende del orden de entrada.

**Tres vistas** con la misma estructura, cada una con su regla de cantidad y de deduplicación:

| Vista | Cantidad de unidades | Tecnologías y edificios repetidos |
|---|---|---|
| `principal` | `quantity` (`amount` = total) | deduplicados |
| `amount_per_building` | `quantity_per_building` | deduplicados |
| `raw_orders` | `quantity` | cada orden cuenta |

**Deduplicación** (solo `principal` y `amount_per_building`; las unidades nunca se deduplican):
- Tecnología (incluidos los age-ups): un cargo por `(player, id)`, fechado en la **última** orden por `(t_ms, seq)`.
- Edificio: un cargo por `(player, id, x, y)`, fechado en la **primera** orden. Si falta `x` o `y`, no se deduplica.
- Una repetición **no** se interpreta como cancelación, rechazo ni construcción duplicada. Solo se cuenta (`orders.repeated_tech`, `orders.repeated_building`).

**Edad de un cargo**, según su instante: la última llegada del jugador con `t ≤ t_ms`, entre Feudal, Castle e Imperial. Sin ninguna anterior: `Dark Age`. Si el jugador tiene llegadas y la primera no es `Feudal Age` (inicio no estándar), los cargos anteriores a esa primera llegada van a `undetermined`. Un jugador sin llegadas: todo `Dark Age` (limitación declarada: no se distingue un inicio no estándar sin avances).

**Salida:**
```python
{
  "status": "ok" | "no_catalog",
  "reason": catalog_state | None,
  "measure": "nominal_base_ordered",
  "evidence": "estimated",
  "provenance": {
    "catalog_id", "modifiers_applied": False, "principal_scenario": "amount_total",
    "alternative_scenario": "amount_per_building", "amount_rule_evidence": AMOUNT_RULE_EVIDENCE,
    "classification_version": CLASSIFICATION_VERSION,
    "notes": [...]   # textos breves en español; ver abajo
  },
  "players": {
    <player>: {
      "civ": str | None,
      "orders": {"raw": n, "deduplicated": n, "repeated_tech": n, "repeated_building": n,
                 "multi_building_unit_orders": n},
      "coverage": {
        "by_kind": {kind: {"orders": n, "valued": n, "excluded": {status: n}}},
        "ratio": valued/orders sobre órdenes brutas (None sin órdenes),
        "partial": bool,                 # True si ratio < 1 o no hay catálogo
        "unknown_ids": [[kind, id], ...] # ordenada, sin repetidos
        "not_listed_valued": n
      },
      "views": None | {view: {
        "total": res,
        "by_age": {age: res},             # AGES + "undetermined"
        "by_category": {category: res},   # todas las CATEGORIES
        "by_age_category": {age: {category: res}},
        "timeline": [{"t_ms": t, "food":..., "wood":..., "gold":..., "stone":...}, ...]
      }}
    }
  }
}
```
- `res` siempre tiene las cuatro claves con enteros. Una categoría o edad sin órdenes valoradas vale 0; lo desconocido no entra en la suma, se refleja en `coverage`.
- `timeline`: acumulado tras cada instante con cargos, un punto por `t_ms` distinto, en orden creciente. Sin cargos: lista vacía.
- `players` incluye cada jugador con órdenes y cada jugador de `civs`. Es **por participante**: sin sumas por equipo, aliados ni rivales.
- `no_catalog`: `views` es `None` en todos los jugadores; la cobertura cuenta las órdenes con `excluded = {"no_catalog": n}`, `ratio = 0.0` si hay órdenes y `partial = True`.
- `notes` debe decir, como mínimo: que es inversión nominal ordenada y no gasto efectivo; que los costes son base, sin bonificaciones de civ ni de equipo; que `amount_per_building` es un escenario de sensibilidad, no un máximo demostrado, y que ambos no forman un intervalo garantizado; que la regla `amount` = total tiene respaldo en el build 175278 y está sin confirmar en otros builds y con `amount > 1`; que cancelaciones, rechazos y reembolsos no son observables; y las reglas de deduplicación.
- `multi_building_unit_orders`: órdenes `unit` con más de un edificio distinto.

### `cumulative_at`
Valor acumulado (las cuatro claves) del último punto con `t_ms ≤ t`; antes del primero, o con la lista vacía, todo 0. Para comparar con momentos concretos de la partida.

## Pruebas (sintéticas, valores inventados, sin red ni `data/`)
Construye el catálogo con `catalog.Catalog(data, manifest, verified)`: `data = {"build": 7, "entities": {"unit": {...}, "building": {...}, "tech": {...}}, "civs": {...}}`, `manifest = {"source": "synthetic", "commit": "abc123abc123", "schema": 3}`. Cada civ lleva las tres claves. Formato de override: `{"facts": [{"kind": "unit", "id": 1, "field": "cost", "value": {...}, "status": "verified_game"}]}`. **No** uses ni copies datos de partidas reales.

Fixture mínimo (valores inventados): unidad 1 «Villager» (5, 0, 0, 0); unidad 3 «Knight» (6, 0, 7, 0); unidad 4 «Monk» (0, 0, 9, 0); unidad 2 sin coste; unidad 6 sin nombre (1, 1, 1, 1); edificio 10 «House» (0, 3, 0, 0); tecnología 5 «Loom» (2, 0, 1, 0); tecnología 101 «Feudal Age» (50, 0, 0, 0); tecnología 8 con `cost: None, conflicts: ["cost"]`; tecnología 9 (0, 0, 0, 0). Civ «Aland» con `{"unit": [1, 3], "building": [10], "tech": [5, 101]}`.

**I1.1** (como mínimo):

| Caso | Esperado |
|---|---|
| unit 1, amount 3, `[100]` | `priced`, 3/3, total (15,0,0,0) |
| unit 3, amount 2, `[100,101,102]` | `quantity` 2, `quantity_per_building` 6 |
| unit 1, `[100,100]` / sin `building_ids` ni `amount` | 1/1 |
| tech 5 con amount 5 y dos edificios; building 10 | 1/1 |
| tech 9 | `priced`, totales 0 |
| unit 999 e `id=None` | `unknown_id`, totales `None` |
| unit 2 / tech 8 | `unknown_field` / `conflict` |
| amount `0`, `-1`, `None`, `"2"`, `True`, `1.5` | `invalid_amount` |
| sin catálogo, los cuatro estados | `no_catalog`, `reason` igual |
| override `verified_game` / override sin `stone` | usa ese coste y estado / `unknown_field` |
| civ «Aland» con unit 1 / unit 4 / `civ=None` | `available` / `not_listed` y `priced` / `unknown` |
| categorías | Villager → `economic_unit`, Knight → `military_unit`, Monk → `support_unit`, unidad 6 → `unclassified_unit`, Feudal Age → `age_up`, Loom → `technology`, House → `building` |
| aislamiento | mutar el resultado y `order` no cambia una segunda llamada; `order` intacto |
| forma | mismas claves siempre; `modifiers_applied is False`; `evidence == "estimated"` |
| `kind="army"` | `ValueError` |

**I1.2** (como mínimo):
- Tecnología repetida: principal y `amount_per_building` cobran una vez en la última orden (y en su edad); `raw_orders` cobra todas; `repeated_tech` correcto.
- Edificio repetido en la misma posición: un cargo en la primera; en otra posición o sin `x`/`y`, cargos separados.
- Unidades repetidas: nunca se deduplican.
- Orden a varios edificios: el principal usa `amount`; `amount_per_building` usa `amount × n`; `raw_orders` usa `amount`.
- Edades: antes de Feudal → `Dark Age`; tras cada llegada, su edad; primera llegada Castle → `undetermined` antes de ella; jugador sin llegadas → `Dark Age`; orden en el mismo `t_ms` que la llegada → la nueva edad.
- Categorías: por categoría y por edad y categoría; suma de categorías = `total` = suma por edades = último punto de `timeline`.
- Timeline: un punto por `t_ms`, creciente; dos órdenes en el mismo `t_ms` forman un punto; `cumulative_at` antes, en y después de los puntos, y con la lista vacía.
- Cobertura: coste desconocido, conflicto e `invalid_amount` reducen `ratio`, aparecen en `excluded` y en `unknown_ids` (sin `invalid_amount`), y no suman 0 a ningún recurso; `partial` correcto; `not_listed_valued`.
- Sin catálogo: `status`, `views is None`, cobertura según el contrato.
- Varios participantes (p. ej. 4): cada uno por separado; un jugador de `civs` sin órdenes aparece con ceros y `ratio None`; no existe ninguna suma por equipo.
- Independencia del orden de entrada: mismo resultado con la lista invertida.
- `ValueError` con `player`, `t_ms` o `seq` ausentes o `bool`.
- `provenance` y `notes`: claves y contenido mínimo.

## Comandos (PowerShell, desde el worktree)
```powershell
$env:PYTHONPATH = 'src'
..\rts-performance-lab\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests
pyright --pythonpath ..\rts-performance-lab\.venv\Scripts\python.exe
```

## Criterios de aceptación
- Solo existen cambios en los tres archivos.
- Todos los casos anteriores tienen prueba y pasan; las pruebas previas siguen pasando (algunas se omiten: las que usan partidas reales están bloqueadas sin autorización, es lo esperado).
- Pyright: no más errores que la línea base de la rama (106 errores en `370fe20`) y **ninguno** en los archivos nuevos.
- Funciones cortas y legibles; comentarios solo del porqué, en español; los nombres del contrato, exactos.

## Restricciones
Sin commits, sin instalar nada, sin subagentes, sin red, sin leer datos privados (`data/`, `config.local.toml`, `research/_local/`, grabaciones). Nunca definas `RTSLAB_ALLOW_PRIVATE_RECORDINGS`. Si una prueba previa falla por permisos del sandbox, no la modifiques ni la esquives: informa. Si algo del contrato es ambiguo o contradice el código, detente y pregunta.

## Informe final
Cambios por archivo según los criterios de aceptación, comandos ejecutados con su resultado, lo no verificado y desviaciones.
