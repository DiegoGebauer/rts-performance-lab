# K1: ronda de corrección (única)

Encargo para Codex en el worktree, rama `codex/k1-e6a`, sobre los cambios sin commit de K1 y E6a. **No hagas commit.** No toques los archivos de E6a salvo lo indicado. Sin red, sin grabaciones, sin `data/`. Modelo `gpt-6.2-sol`, esfuerzo `medium`.

## Hallazgo de la auditoría (Claude, con el catálogo real del commit `e56728e`)
En el árbol real de aoe2techtree, **el primer paso de cada línea de mejora usa `link_node_type = "Unit"`, no `"UnitUpgrade"`**. Solo los pasos posteriores usan `UnitUpgrade`. Ejemplos (los mismos en Franks y Armenians, y en casi todas las civs):

| Unidad | `link_id` | `link_node_type` | Tecnología en `unit_upgrades` |
|---|---|---|---|
| 75 Man-at-Arms | 74 | `Unit` | 222 |
| 77 Long Swordsman | 75 | `UnitUpgrade` | 207 |
| 358 Pikeman | 93 | `Unit` | 197 |
| 546 Light Cavalry | 448 | `Unit` | 254 |
| 24 Crossbowman | 4 | `Unit` | 100 |
| 6 Elite Skirmisher | 7 | `Unit` | 98 |
| 283 Cavalier | 38 | `Unit` | 209 |
| 550 Onager | 280 | `Unit` | 257 |

Hay **una** excepción: `2550 Champi Scout`, con relación `Unit` y **sin** fila en `unit_upgrades`. No es una mejora.

**Efectos medidos en el catálogo importado:**
- `line_root(civ, 77)` devuelve 75 en lugar de 74, y `line_root(civ, 358)` devuelve 358 en lugar de 93.
- La tecnología 222 (Man-at-Arms) no tiene edad, edificio ni requisito.
- `requires(civ, "tech", 207)` apunta a la unidad 75 en lugar de a la tecnología 222.

**Efectos en el Coach:**
- Para Piqueros, Caballería ligera y Man-at-Arms no exige la mejora («requiere investigar…» desaparece).
- Busca la respuesta del jugador en órdenes de `Pikeman`, `Light Cavalry` o `Man-at-Arms`, cuando el build order registra el botón base (`Spearman`, `Scout Cavalry`, `Militia`). Por eso afirmaría «Sin una orden de esa línea registrada» aunque la haya.

Con este defecto, retirar `BASE_BUTTON` y `TECH_PREREQUISITES` **no** tenía un sustituto fiable. Las pruebas pasaron porque los fixtures sintéticos (`tests/test_k1.py:34`, `api/tests/coach_fixtures.py:48`) usan `UnitUpgrade` en todos los pasos, algo que el árbol real no hace.

## Corrección requerida
1. **Normalizador** (`src/rtslab/knowledge/aoe2techtree.py`). Una unidad cuyo requisito es otra unidad, con relación `Unit` **o** `UnitUpgrade`, es un paso de mejora **solo si** la unidad destino tiene fila en `unit_upgrades`. Sin esa fila, conserva la relación de origen sin inventar mejora (caso Champi Scout). Guarda la relación de origen tal cual en `requires.relation` y añade un campo explícito para el paso de mejora (p. ej. `upgrade_step: true`), sin reescribir la relación de origen. Con eso:
   - La tecnología 222 recibe edad, edificio y estado de la unidad 75, `line_from=74` y `line_to=75`.
   - `requires(civ, "tech", 207)` pasa a ser la tecnología 222.
2. **Consultas** (`catalog.py`). `line_root` sigue los pasos de mejora así marcados. `line_root(civ, 77) == line_root(civ, 75) == 74`; `358 → 93`; `546 → 448`; una unidad base devuelve su propio id. Si falta el dato, devuelve `None`, como ahora.
3. **Esquema.** El contenido del catálogo cambia y `write` nunca sobrescribe, así que **sube `SCHEMA` a 3**. `load` debe seguir prefiriendo el esquema más alto existente y aceptar el 1 y el 2 como lectura. El Coach exige el esquema 3 o superior (es decir, el que tiene este arreglo); con uno anterior, omite las reglas y deja la nota «sin verificar», como hoy con el esquema 1.
4. **Fixtures realistas.** Cambia los fixtures sintéticos de K1 y C1 para que reproduzcan la forma real: primer paso con `Unit` más fila en `unit_upgrades`, pasos posteriores con `UnitUpgrade`, y un caso tipo Champi Scout (`Unit` sin `unit_upgrades`). Regenera `web/e2e/coach-fixtures.json` si cambia.

## Criterios de aceptación
1. Pruebas unitarias con fixture de forma real: `line_root` 77→74, 75→74, 358→93, 546→448, 74→74; el tipo Champi Scout no es un paso de mejora y su `line_root` no inventa un origen.
2. `upgrade_tech` y las reglas de la tecnología 222: edad Feudal, edificio 12, `line_from=74`, `line_to=75`. `requires(…, "tech", 207)` es `{kind: "tech", id: 222, …}`.
3. Excepciones de Armenians en el fixture: Long Swordsman en Feudal, tecnología 207 en Feudal y tecnología 222 en Feudal, igual que en Franks.
4. Prueba del Coach que reproduce la equivalencia del antiguo `BASE_BUTTON`:
   - Una orden de `Spearman` cuenta como respuesta de la línea Piqueros, y la alternativa exige «Pikeman».
   - Una orden de `Militia` cuenta para «Línea de milicia mejorada» y exige Man-at-Arms o Long Swordsman según la edad alcanzada.
   - Una orden de `Scout Cavalry` cuenta para Caballería ligera.
5. Con catálogo del esquema 1 o 2, el Coach no propone reglas de árbol y deja la nota «sin verificar».
6. Todas las suites en verde: núcleo, API (incluida la paridad si está disponible) y web (lint, `tsc`, unitarias y e2e). `git diff --check` limpio. Las pruebas de E6a no cambian.

Informa de los cambios por archivo, las pruebas y lo no verificado. Claude reimportará el catálogo real y repetirá la comprobación de Armenians.
