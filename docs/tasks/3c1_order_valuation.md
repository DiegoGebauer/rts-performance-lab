# Tarea 3C.1: valorar una orden con el catálogo

Delegado por Claude. **Aprobación del usuario: PENDIENTE.** Si esta línea dice PENDIENTE, no modifiques nada y dilo.

Modelo previsto: `gpt-6.2-sol`, esfuerzo `medium`.

## Objetivo
Una función pura que, dada **una** orden de un jugador y el catálogo de su build, devuelva su valor nominal base o la razón por la que no se puede calcular. Sin agregación.

## Archivos que puedes crear (y ningún otro)
- `src/rtslab/analysis/__init__.py` (solo un docstring)
- `src/rtslab/analysis/investment.py`
- `tests/test_investment.py`

La carpeta `src/rtslab/analysis/` no existe todavía.

## Fuera de alcance
Sumar órdenes, deduplicar tecnologías, edades, clasificación militar/económica, UI, `service`, persistencia, y cualquier cambio en `knowledge/`, `events/`, `metrics/`, documentación o pruebas existentes. Sin dependencias nuevas.

## Contrato
```python
RESOURCES = ("food", "wood", "gold", "stone")

def value_order(order: Mapping, catalog: "Catalog | None", catalog_state: str, civ: str | None = None) -> dict
```
Lee antes `src/rtslab/knowledge/catalog.py`. `investment.py` solo importa la biblioteca estándar y `rtslab.knowledge.catalog`.

**Entrada `order`:** `kind` (`"unit"` | `"building"` | `"tech"`), `id` (int | None), y opcionalmente `amount` y `building_ids` (lista). Otras claves se ignoran.
**`catalog_state`:** el motivo que acompaña a `catalog=None` (`unsupported_build`, `not_imported`, `invalid`, `no_build`).

**Salida:** siempre un dict nuevo con exactamente estas claves:

| Clave | Valor |
|---|---|
| `status` | `priced` · `unknown_id` · `unknown_field` · `conflict` · `invalid_amount` · `no_catalog` |
| `reason` | `catalog_state` si `status == "no_catalog"`; si no, `None` |
| `unit_cost` | dict con las cuatro claves de `RESOURCES`, o `None` |
| `cost_status` | `source` · `verified_replay` · `verified_game` · `None` |
| `quantity_min`, `quantity_max` | int o `None` |
| `total_min`, `total_max` | dict por recurso o `None` |
| `availability` | `available` · `not_listed` · `unknown` |
| `catalog_id` | `catalog.id` o `None` |
| `modifiers_applied` | siempre `False` |
| `evidence` | siempre `"estimated"` |

## Reglas
1. `kind` distinto de los tres: `ValueError`.
2. Sin catálogo: `no_catalog`; `availability="unknown"`; costes, cantidades y totales `None`.
3. Coste: `catalog.fact(kind, id, "cost")`. Si no hay valor, `status` es el del `Fact` (`unknown_id`, `unknown_field`, `conflict`). Si el valor no tiene exactamente las cuatro claves, `unknown_field`. **Nunca completar con 0.**
4. Un coste con los cuatro recursos en 0 es un dato válido (`priced`).
5. Cantidad, solo en `kind="unit"`: `amount` ausente = 1; debe ser `int` (no `bool`) y ≥ 1; en otro caso `invalid_amount`. `n = max(1, len(set(building_ids or [])))`; `quantity_min = amount`, `quantity_max = amount * n`.
6. `building` y `tech`: se ignoran `amount` y `building_ids`; cantidad 1 y 1.
7. Si `status != "priced"`, `unit_cost`, `cost_status`, cantidades y totales son `None`. Con catálogo, `catalog_id` y `availability` se informan siempre. Con coste inválido y `amount` inválido a la vez, prevalece el estado del coste.
8. `availability` = `catalog.available(civ, kind, id)`; `not_listed` **no** impide valorar.
9. No modificar `order` ni exponer dicts internos del catálogo: mutar el resultado no puede alterar llamadas posteriores.

## Pruebas (sintéticas, valores inventados, sin red ni `data/`)
Construye el catálogo directamente: `catalog.Catalog(data, manifest, verified)`, con `data = {"build": 7, "entities": {"unit": {...}, "building": {...}, "tech": {...}}, "civs": {...}}` y `manifest = {"source": "synthetic", "commit": "abc123abc123"}`.

Fixture: unidad 1 cuesta (11, 0, 7, 0); unidad 2 sin coste (`None`); edificio 10 (0, 0, 0, 13); tecnología 5 (2, 3, 0, 0); tecnología 8 con `cost: None, conflicts: ["cost"]`; tecnología 9 (0, 0, 0, 0). Civ "Aland": `{"unit": [1], "building": [10], "tech": []}` (cada civ lleva las tres claves).

| Caso | Entrada | Esperado |
|---|---|---|
| Un edificio | unit 1, amount 3, `[100]` | `priced`, 3/3, total (33, 0, 21, 0) |
| Orden colectiva | unit 1, amount 2, `[100,101,102]` | 2/6; (22,0,14,0) y (66,0,42,0) |
| Edificios repetidos | unit 1, `[100,100]` | 1/1 |
| Sin edificios ni amount | unit 1 | 1/1 |
| Tecnología | tech 5, amount 5, `[100,101]` | 1/1, (2,3,0,0) |
| Edificio | building 10 | 1/1, (0,0,0,13) |
| Coste cero | tech 9 | `priced`, totales en 0 |
| ID desconocido | unit 999, y `id=None` | `unknown_id`, totales `None` |
| Sin coste / conflicto | unit 2 / tech 8 | `unknown_field` / `conflict` |
| Cantidad inválida | `0`, `-1`, `None`, `"2"`, `True`, `1.5` | `invalid_amount` |
| Sin catálogo | los cuatro estados | `no_catalog`, `reason` igual al estado |
| Verificación propia | override `verified_game` de unit 1 con otro coste | usa ese coste y `cost_status` correspondiente |
| Verificación incompleta | override de coste sin `stone` | `unknown_field` |
| Disponibilidad | civ "Aland" con unit 1 / tech 5; `civ=None` | `available` / `not_listed` (y `priced`) / `unknown` |
| Aislamiento | mutar `unit_cost` y `order` | segunda llamada idéntica; `order` intacto |
| Forma | todos los casos | mismas claves; `modifiers_applied is False`; `evidence == "estimated"` |
| Tipo inválido | `kind="army"` | `ValueError` |

Formato de override: `{"facts": [{"kind": "unit", "id": 1, "field": "cost", "value": {...}, "status": "verified_game"}]}`.

## Comandos (PowerShell, desde el worktree)
```powershell
$env:PYTHONPATH = 'src'
..\rts-performance-lab\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests
pyright --pythonpath ..\rts-performance-lab\.venv\Scripts\python.exe
```

## Criterios de aceptación
- Solo existen cambios en los tres archivos.
- Todos los casos de la tabla tienen prueba y pasan.
- Las pruebas previas siguen pasando (algunas se omiten sin grabaciones privadas).
- Pyright: 119 errores previos como máximo y **ninguno** en los archivos nuevos.
- Código corto y legible, comentarios solo del porqué, en español.

## Restricciones
Sin commits, sin instalar nada, sin subagentes, sin red, sin leer datos privados. Si una prueba previa falla por permisos del sandbox, no la modifiques ni la esquives: informa. Si algo del contrato es ambiguo o contradice el código, detente y pregunta.

## Informe final
Cambios por archivo, comandos ejecutados con su resultado, lo no verificado y desviaciones.
