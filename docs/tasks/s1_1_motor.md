# S1.1: motor de Strategy Intelligence (encargo para Codex)

Delegado por Claude.
- **Plan:** aprobado por el usuario el 2026-12-11. Visión general en `docs/tasks/s1_strategy_intelligence.md`; este encargo prevalece en los detalles.
- **Ejecutor:** Codex `gpt-6.2-sol` `medium`.
- **Dónde:** worktree `D:/Python/rts-performance-lab-codex`, rama `codex/s1`, creada desde `feature/alpha-03-p0`.
- **No hagas commit.**

## Lee antes de empezar
- **Skills:** `.claude/skills/aoe2-strategy-analyst/SKILL.md`, la principal. Está copiada en el worktree; **no la modifiques**. Además, `.claude/skills/aoe2-replay-analytics/SKILL.md` y `.claude/skills/aoe2-domain-expert/SKILL.md`.
- **Código de referencia:**
  - `src/rtslab/analysis/investment.py`: el formato de las órdenes, `summarize` y `by_age_category`;
  - `src/rtslab/knowledge/catalog.py`: `Catalog`, `line_root`, `building`, `available`;
  - `tests/test_investment.py`: catálogo sintético (`make_catalog`).
- **Terminología:** `research/competitive_glossary.md`, sección English-first.

## Objetivo
Crear un motor **puro** que clasifique por participante la apertura, la transición y el plan general con reglas interpretables, versionadas y con umbrales configurables. Cada clasificación lleva evidencia a favor y en contra.
- **Sin dependencias del resto de la app:** no importa `api/`, `web/` ni `ui/`, y no conoce el resultado de la partida.

## Archivos
| Archivo | Qué hace |
|---|---|
| `src/rtslab/analysis/strategy_rules.py` | `RULES_VERSION`, `DEFAULT_THRESHOLDS`, la taxonomía, las clases de línea, las clases de mapa y la tabla declarativa de reglas (`id`, `level`, `label`, `source`, `requires`, `contradicts`). Sin lógica de evaluación. |
| `src/rtslab/analysis/strategy.py` | `ALGORITHM_VERSION`, `classify(...)` y `features(...)` |
| `tests/test_strategy.py` | Pruebas sintéticas |
| `docs/strategy_engine.md` | Diseño breve en español, la tabla de reglas con su fuente y **un ejemplo sintético completo** de entrada y salida |

Puedes añadir una exportación en `src/rtslab/analysis/__init__.py` si hace falta. **No toques** `knowledge/`, `metrics/`, `events/`, el parser, `api/`, `web/`, `ui/`, `.gitignore`, las skills ni las dependencias.

## Entrada
```python
classify(orders, catalog, catalog_state, *, players, age_arrivals, map_name, usable,
         investment=None, thresholds=None) -> dict
```
- **`orders`:** las mismas filas que consume `investment.summarize`: `kind` (`unit`/`tech`/`building`), `id`, `player`, `t_ms`, `seq` y `amount` (por defecto 1).
  - `amount` cuenta como **total de la orden**, como el escenario principal de I1.
  - Las órdenes de tecnología de edad (`Feudal Age`…) son los **clics**.
- **`players`:** `[{"player": int, "civ": str | None}]`. El tipo de partida es `1v1` con dos participantes y `team` con más.
- **`age_arrivals`:** `{player: {"Feudal Age": t_ms, ...}}`, las llegadas **observadas**. Las ventanas usan la llegada.
- **`map_name`:** clase de mapa según `MAP_CLASSES`, que es curada, cita su fuente y es corta. Clases: `land_open` (Arabia…), `land_closed` (Arena, Black Forest…), `hybrid`, `water` y `unknown`.
- **`usable`:** `False` si la partida no es utilizable (grabación incompleta).
- **`investment`:** salida opcional de `summarize`. Si falta, las reglas se evalúan con las órdenes y el límite `investment_unavailable` lo declara.
- **`thresholds`:** sustituye entradas de `DEFAULT_THRESHOLDS`. Una clave desconocida lanza `ValueError`. Los umbrales efectivos se devuelven en la salida.

## Señales
- **Línea de una unidad:** `catalog.line_root(civ, unit_id)`.
- **Clase de la línea:** `LINE_CLASSES`, una tabla por **nombre** de la unidad raíz en el catálogo. Ejemplos: `Archer`→`archer`, `Skirmisher`→`skirmisher`, `Scout Cavalry`→`scout`, `Knight`→`knight`, `Militia`→`militia`, `Spearman`→`spear`, `Camel Rider`→`camel`, `Cavalry Archer`→`cavalry_archer`, `Eagle Scout`→`eagle`, `Battle Elephant`→`elephant`, `Monk`→`monk`, `Mangonel`/`Battering Ram`/`Scorpion`→`siege`.
- **Unidad única:** su edificio en el catálogo (`catalog.building`) es el Castle, resuelto por nombre en el catálogo. Se declara el límite `unique_unit_by_castle_building`, porque algunas unidades únicas o regionales se producen en otros edificios.
- **Sin clase:** una línea sin clase cuenta como `other_military` y se declara en `limits`.
- **Edificios y tecnologías:** por nombre del catálogo. Torres: Watch Tower, Guard Tower y Keep. Además: Town Center, Archery Range, Stable, Barracks, Siege Workshop, Monastery y Castle. Tecnologías: Man-at-Arms, Loom, Fletching y Bloodlines, entre otras. **No escribas IDs numéricos.**
- **Inversión:** si está disponible, la proporción de inversión militar por edad (`by_age_category`, escenario principal) se usa como evidencia.

## Taxonomía y reglas iniciales (`RULES_VERSION = 1`)
**Ventanas:**
- **Apertura:** la Dark Age y la ventana de Feudal. Esta va desde la llegada a Feudal hasta `opening_feudal_window_s` (por defecto 600 s) o el clic de Castle, lo que llegue antes.
- **Transición:** desde la llegada a Castle durante `transition_window_s` (por defecto 420 s).
- **Plan:** toda la partida.

**Umbrales por defecto:** son los indicados entre paréntesis en la tabla. Su fuente es AoE2 Openings (AO, con su `rule`) o el glosario del proyecto (G).

| Etiqueta | `requires` | `contradicts` (ejemplos) | Fuente |
|---|---|---|---|
| `opening.drush` | Militia en Dark ≥ `drush_militia_min` (3) | — | AO `drush`, G |
| `opening.fast_castle` | Clic de Castle − llegada a Feudal < `fc_max_feudal_s` (540) y militares de apertura (militia + archer + scout) en Feudal < `fc_max_feudal_military` (4) | militares en Feudal ≥ 1 | AO `fast_castle`; G usa 180 s sin militares (documenta la diferencia) |
| `opening.drush_fc` | drush y fast_castle | — | AO `drush_fc` |
| `opening.maa` | militia en Feudal ≥ `maa_min` (2) **y** orden de Man-at-Arms | — | AO `maa_rush_light`, G |
| `opening.militia_line` | militia en Feudal ≥ `maa_min` sin la orden de Man-at-Arms | — | G |
| `opening.archers` | archer en Feudal ≥ `archers_min` (2) y Archery Range en Feudal | — | AO `archer_rush_light` |
| `opening.scouts` | scout en Feudal ≥ `scouts_min` (2) y Stable en Feudal | — | AO `scout_rush_light` |
| `opening.skirms_spears` | skirmisher ≥ 2 y spear ≥ 2 en Feudal | — | AO `pike_skirm` |
| `opening.trush` | torres en Feudal ≥ `trush_towers_min` (3) | — | AO `tower_rush`; G ≥2 |
| `transition.knights`, `.crossbows`, `.camels`, `.cavalry_archers`, `.eagles`, `.elephants`, `.monks`, `.siege` | unidades de la clase en la ventana ≥ `transition_unit_min` (4; `siege` 2). Para `crossbows` también basta la orden de Crossbowman | — | G; AO, umbrales de Castle |
| `transition.unique_unit` (con `unit_id`) | unidades únicas en la ventana ≥ `transition_unit_min` | — | G |
| `transition.boom` | Town Center construidos en la ventana ≥ `boom_extra_tc_min` (2) | ninguna orden de aldeano en la ventana | G `Boom` |
| `plan.early_aggression` | apertura militar (cualquier `opening.*` salvo `fast_castle`) y proporción militar de la inversión en Feudal ≥ `aggression_military_share` (0,4), si hay inversión | sin inversión: solo con órdenes, y se declara | G |
| `plan.boom` | `transition.boom` | — | G |
| `plan.all_in` | órdenes militares continúan mientras no hay órdenes de aldeano durante ≥ `all_in_no_villager_s` (300), antes de Imperial | — | G `All-in` |
| `plan.tech_switch` | la clase militar dominante cambia entre tramos consecutivos de `segment_s` (300) tras Castle, con ≥ `switch_min_units` (5) en cada tramo | — | G `Tech switch` |

**Las reglas por civ de AO** (Sicilians, Cumans, Romans, civs de elefantes, Hoang Rush) quedan **fuera de la versión 1**. Documéntalas como trabajo futuro.

## Estados por nivel (sin probabilidades)
| Estado | Cuándo |
|---|---|
| `unsupported` | `usable` es falso; `catalog_state != "ok"` o no hay catálogo; mapa `water` o `hybrid`; civ desconocida |
| `insufficient_signals` | Ninguna regla del nivel cumple `requires`, o falta la llegada a la edad que define la ventana. **Nunca** se elige una etiqueta por defecto |
| `classified` | Una sola etiqueta cumple `requires` y ningún `contradicts` |
| `mixed` | Dos o más etiquetas cumplen `requires`, por ejemplo `opening.archers` y `opening.scouts`. Todas van en `labels` |
| `ambiguous` | Alguna etiqueta cumple `requires` y también un `contradicts` |

Si `opening.drush_fc` coincide, sustituye a `opening.drush` y `opening.fast_castle`; no se declara como mezcla de ambas.

## Salida
```text
{ algorithm_version, rules_version, catalog_id, thresholds, context:{map_name, map_class, game_type},
  participants:[{ player, civ,
     opening|transition|plan:{ status, labels:[{id, rule_id, unit_id?}], window:{from_s,to_s}|null,
        evidence:[{rule_id, signal, value, threshold, t_s|null, supports:"for"|"against", evidence:"observed"|"estimated"}],
        execution:"not_evaluated" } }],
  limits:[ids ordenados] }
```
- **Identificadores** en inglés y estables. Sin frases.
- **Evidencia:** las órdenes y las llegadas son `observed`; la inversión es `estimated`.
- **Contexto:** en team games no hay agregados de equipo ni referencias a un rival concreto.
- **Límites que siempre aparecen:** `orders_not_execution` y `civ_specific_rules_not_modelled`. En team games, también `team_roles_not_modelled`.
- **Resultado:** ningún campo de victoria, derrota ni causa.

## Variables para modelos futuros
`features(report, player) -> dict[str, str | int | float | bool | None]`, plano y con claves estables:
- `{level}_status`;
- una clave booleana por etiqueta de la taxonomía (`opening_scouts`…). Vale `True` si está en `labels`, `False` si el nivel se pudo evaluar (classified, mixed o ambiguous) y no la tiene, y `None` si el nivel es `insufficient_signals` o `unsupported`;
- `feudal_arrival_s`, `castle_click_s` y `castle_arrival_s`, con `None` si faltan;
- los recuentos por clase en cada ventana, con `None` si la ventana no existe.

No se implementa ningún modelo.

## Criterios de aceptación y pruebas (`tests/test_strategy.py`, solo sintéticas)
| # | Criterio |
|---|---|
| A1 | Cada etiqueta de la tabla tiene un caso positivo y un negativo cercano (por ejemplo, `opening.maa` frente a `opening.militia_line`) |
| A2 | Sin órdenes militares ni clic de Castle → apertura `insufficient_signals`, no `fast_castle` |
| A3 | Archers y Scouts que cumplen sus umbrales → `mixed` con ambas etiquetas |
| A4 | Fast Castle con una orden militar en Feudal → `ambiguous`, con evidencia `against` |
| A5 | Toda etiqueta tiene `rule_id` y evidencia con valor, umbral y tiempo |
| A6 | `execution == "not_evaluated"` en todos los niveles; ningún campo de resultado ni causa |
| A7 | Unidad única por edificio Castle → `transition.unique_unit` con `unit_id`; sin catálogo → `unsupported` |
| A8 | Mapa de agua → `unsupported`; mapa desconocido → se evalúa y aparece el límite `map_class_unknown` |
| A9 | Falta la llegada a Feudal → apertura `insufficient_signals` |
| A10 | Una orden con `amount` 5 cuenta 5 |
| A11 | Ocho participantes clasificados por separado, sin agregados de equipo |
| A12 | `thresholds` cambia el resultado de forma esperada; una clave desconocida → `ValueError`; los umbrales efectivos en la salida |
| A13 | Determinismo: misma entrada, misma salida; `algorithm_version`, `rules_version` y `catalog_id` presentes |
| A14 | `features`: claves estables; `None` para lo no evaluable, nunca 0 ni `False` |
| A15 | `strategy.py` y `strategy_rules.py` no importan `api`, `web` ni `ui` (prueba sobre el AST) |
| A16 | Sin inversión → se evalúa y aparece el límite `investment_unavailable` |

## Comandos (en el worktree)
```powershell
$env:PYTHONPATH="src"; D:\Python\rts-performance-lab\.venv\Scripts\python.exe -X utf8 -m unittest tests.test_strategy -v
$env:PYTHONPATH="src"; D:\Python\rts-performance-lab\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests
pyright --pythonpath D:\Python\rts-performance-lab\.venv\Scripts\python.exe src/rtslab/analysis tests/test_strategy.py
```
- **Línea base del núcleo:** 180 pruebas, 175 OK y 5 omitidas. Las omitidas usan grabaciones privadas y están bloqueadas por defecto: **no definas `RTSLAB_ALLOW_PRIVATE_RECORDINGS`**.
- **Pyright:** sin errores nuevos en los archivos nuevos. Si no está disponible, dilo y no lo instales.

## Restricciones
Sin commits, instalaciones, red ni subagentes. No leas `data/` (salvo `data/knowledge`, que no necesitas), `config.local.toml` ni `research/_local/`. Solo datos sintéticos.

## Informe final
Cambios por archivo según los criterios A1–A16, comandos con resultados, el ejemplo sintético, lo no verificado y las desviaciones.
