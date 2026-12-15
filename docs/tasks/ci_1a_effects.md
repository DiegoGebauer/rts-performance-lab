# CI-1a: disponibilidad coherente y modelo determinista de efectos

Delegado por Claude. Plan aprobado por el usuario el 2026-12-15: este encargo es el plan, implementa directamente.
Nivel: Research & Critical (motor de conocimiento; sin API ni web). Modelo y esfuerzo: `gpt-6.2-sol` `medium`. Skills: `aoe2-domain-expert` y `aoe2-data-validation` (léelas antes).
Autorizaciones concedidas: escritura solo en el worktree y TEMP; crear módulos, pruebas y un script. Sin commits, sin red, sin instalar nada, sin leer `data/` (Claude ejecuta lo que necesite el catálogo local), sin leer grabaciones.
Contexto: [coach_engine.md](../coach_engine.md) (CI-0), [knowledge_architecture.md](../knowledge_architecture.md), [external_technology_review.md](../research/external_technology_review.md) §3.4. Reuse Before Build: amplía `analysis/civ_effects.py` y `knowledge/*`; no reescribas.

## Objetivo
Una base **determinista y honesta** para decir qué cambia en un matchup: (1) disponibilidad sin las inconsistencias del árbol; (2) un modelo de efectos con estado de evidencia (`base`, `described`, `verified`, `unknown`) y reglas de independencia entre fuentes; (3) estadísticas efectivas por civilización, edad, unidad y escenario de mejoras declarado, que dicen explícitamente qué es desconocido. Hoy el catálogo (esquema 4, build 188329) trae estadísticas **base** de 255 unidades y bonificaciones de civ **descritas en texto** (CI-0 interpreta 45 de 281 líneas); **no trae efectos de tecnologías**. El modelo debe quedar listo para recibirlos, sin inventarlos.

## Alcance y límites
Puedes crear o modificar solo:
`src/rtslab/knowledge/availability.py` (nuevo), `src/rtslab/knowledge/effects.py` (nuevo), `src/rtslab/analysis/civ_effects.py` (ampliar), `src/rtslab/analysis/effective_stats.py` (nuevo), `scripts/check_availability.py` (nuevo), `tests/test_availability.py`, `tests/test_effects.py`, `tests/test_effective_stats.py` (nuevos), `tests/test_civ_effects.py` (ampliar).
Fuera de alcance: la importación del catálogo (`aoe2techtree.py`, `bonuses.py`, `extended.py`, `gates.py`, `halfon.py`, `catalog.py`: **no cambian el esquema, el hash ni el `id` del catálogo**), la API, la web, `metrics/`, `events/`, los consumidores (`review.py`, `progression.py`, `strategy.py`, `investment.py`: no los cambies), dependencias, un simulador de combate, bajas, daño real o resultados.

## Requisitos

### 1. Disponibilidad (`knowledge/availability.py`)
Hechos medidos sobre el catálogo 188329 (por Claude; reprodúcelos con fixtures sintéticos de la misma forma):
- 142 pares civ-tecnología están en `civs[civ]["tech"]` **sin regla** en `rules` (son los pasos de mejora de unidad: Heavy Camel Rider, Elite Battle Elephant…); `catalog.tree_status` devuelve `None` y `review.py` los trata como «no disponible o desconocido».
- 180 pares: `upgrade_techs` está indexado por un id de unidad **variante** (Pikeman 1787 frente a 358, Halberdier 1788 frente a 359, Spearman 1786 frente a 93, Dragon Ship 1302, Fast Fire Ship 532…) que la civ no lista, mientras que la tecnología sí está listada. 12 nombres de unidad tienen varios ids.
- 55 técnicas disponibles cuyo requisito (`requires`) es otra técnica no disponible para esa civ (Sappers→Hoardings, Squires→Gambesons), 14 unidades cuyo requisito unidad no está disponible (Dromon→Fast Fire Ship) y 3 edificios (Bombard Tower→Keep): el campo `requires` es un **enlace del árbol**, no siempre un requisito duro.
Implementa, sin tocar el catálogo:
- `Availability(state: "available"|"not_in_tree"|"unknown", via: str, notes: tuple[str, ...])` y `resolve(catalog, civ, kind, ident)` que reúne: listado directo, `tree_status` si existe, **equivalencia de variantes** (mismo nombre **y** misma técnica en `upgrade_techs`; disponible si cualquier miembro lo está), y técnicas de mejora sin regla que quedan `available` por la unidad que mejoran cuando esa unidad (o su variante) está disponible. `not_in_tree` nunca afirma imposibilidad: lleva la nota de `not_listed` (sustituciones y regionales). Un caso que no puede decidir es `unknown`.
- `check_catalog(catalog) -> list[Inconsistency]` con `kind` (`tech_without_rule`, `variant_upgrade_key`, `requirement_link_unavailable`, `building_unavailable_for_available_item`), `civ`, ids, nombres y el recuento; salida determinista (ordenada).
- `scripts/check_availability.py <carpeta del catálogo> <salida.json>`: lee un `catalog.json` ya cargado con `catalog.load` (esquema 4), escribe un archivo **nuevo** (falla si existe) con recuentos por tipo y los primeros 20 ejemplos de cada uno. No imprime rutas absolutas personales. Claude lo ejecutará sobre el catálogo local.
- Pruebas: fixtures sintéticos con las cuatro formas; variante con nombre igual pero técnica distinta **no** se unifica; un par sin información es `unknown`.

### 2. Modelo de efectos (`knowledge/effects.py`)
Dataclasses inmutables y serializables:
- `Source` (`family`: `dat`, `strings`, `observation`; `origin`: descripción corta; `build`).
- `Targets` (`unit_ids`, `lines`, `armor_classes`, `groups`, `all_units`) y `Condition` (`age_min`, `age_max`, `requires_tech`, `versus_class`, `scope`: `self`/`team`/`civ`).
- `Effect` (`id` estable, `origin_kind`: `civ_bonus`, `team_bonus`, `tech`, `unique_tech`; `origin`: nombre o id; `attribute`, `op`: `add`/`mul`/`set`, `values_by_age`: `{age: valor}`, `targets`, `condition`, `status`, `sources`, `text` original).
- Atributos: `attack` (con `attack_class`), `armor` (con `armor_class`), `bonus_damage` (con `versus_class`), `hp`, `range`, `min_range`, `speed`, `reload_time`, `line_of_sight`, `cost` (con `resource`), `train_time`, `research_time`.
- `status`: `base` (de la estadística base), `described` (de una descripción), `verified`, `unknown`. **Regla de independencia (función `verification_status(sources)`):** `verified` exige **al menos una fuente de la familia `observation`** (medida en grabación o comprobada en el juego) que coincida dentro de una tolerancia declarada con **otra familia distinta**. Dos fuentes derivadas del mismo DAT (`dat`) o de los mismos textos (`strings`) **no** se cuentan como independientes; una sola fuente nunca da `verified`. Con valores discrepantes devuelve `conflict`. Pruebas de cada rama.
- `weakest(statuses)`: orden de peor a mejor `unknown` < `described` < `base` < `verified` (`base` es la estadística del catálogo sin contrastar; `described` es una frase interpretada, más débil porque depende de la gramática). Documéntalo y prueba que un cálculo hereda el peor de sus entradas.

### 3. Efectos de civilización (`analysis/civ_effects.py`, `CIV_EFFECTS_VERSION=2`)
Lectura sobre el texto de `catalog.civ_text`, sin tocar el catálogo. Convierte los `Effect` de CI-0 al modelo nuevo (`status="described"`, `Source(family="strings")`) **y amplía la gramática** a las formas combate-relevantes que hoy quedan sin interpretar (82 de las 182 líneas sin interpretar; mide cuántas añades). Ejemplos reales, a reproducir en fixtures sintéticos:
`Infantry +1/+2/+3 attack in Feudal/Castle/Imperial Age`; `Mounted Units deal +20/30/40% bonus damage in Feudal/Castle/Imperial Age`; `Infantry, Slingers and Skirmishers +5/10/15 HP in Feudal/Castle/Imperial Age`; `Infantry attacks +33% faster starting in Feudal Age`; `Cavalry Archers attack +25% faster`; `Siege Weapons attack +25% faster`; `Foot Archers and Skirmishers +2 attack vs. buildings`; `Scout Cavalry-line +1 attack vs. Ranged Soldiers`; `Scout Cavalry-line +1 pierce armor and upgrades free` (dos efectos); `Elephant Units receive -25% bonus damage`; `Transport Ships +100% HP, +20 carry capacity` (el segundo no es de combate: se ignora sin descartar el primero); `Military Units train +15% faster`.
Reglas: la frase debe encajar entera; un objetivo ambiguo o irresoluble deja la línea sin interpretar (nunca adivinar); la serie por edad exige correspondencia completa; «starting in» desde esa edad; «vs.» queda como condición `versus_class` o `versus_group` y no entra en el valor general; los porcentajes de velocidad de ataque (`faster`) se modelan como `reload_time` con `op="mul"` y la conversión declarada en el código y en su prueba (si la conversión exacta es ambigua, déjala sin interpretar y cuenta el motivo). Mantén las 45 líneas ya interpretadas (sin regresión: las pruebas actuales siguen pasando) y expón un recuento por motivo de no interpretación (`ambiguous_target`, `unsupported_shape`, `non_combat`).
`effects(civ, catalog)` conserva su firma y salida actuales; añade `effects_v2(civ, catalog)` con el modelo nuevo y `coverage(catalog)` (por civ: líneas, interpretadas, por motivo).

### 4. Estadísticas efectivas (`analysis/effective_stats.py`)
- `Scenario(age, techs: frozenset[int] | None, team_bonuses: bool = True, civ_bonuses: bool = True)`. `techs=None` significa «mejoras no especificadas»: los atributos que dependen de tecnologías se devuelven `unknown`, **no** con el valor base. `techs=frozenset()` es «sin mejoras».
- `effective_stats(catalog, civ, unit_id, scenario, tech_effects=None) -> dict[attribute, StatValue]`; `StatValue(value, base, status, applied: tuple[effect ids], unknown: tuple[str, ...])`. Parte de `catalog.stat` (base) y `catalog.fact(cost/time)`, aplica en orden determinista (primero `add`, después `mul`, con la regla de apilado documentada y probada) los efectos descritos de la civ (y del equipo si el escenario lo pide) que alcanzan a la unidad en esa edad, y los de `tech_effects` (protocolo `TechEffects` con `effects_for(tech_id) -> list[Effect]`; **hoy no hay implementación**: con `tech_effects=None` toda técnica del escenario aporta `unknown("tech_effects_unavailable:<id>")`).
- Estado: el peor de sus entradas; un valor sin ningún efecto aplicado y sin técnicas desconocidas es `base`; con efectos descritos, `described`; nunca `verified` salvo lo que dicte `verification_status`.
- Un efecto que alcanza a la unidad pero cuyo valor depende de una edad que el escenario no fija se trata como `unknown` (no se asume).
- Resuelve variantes con `availability`: una unidad que la civ no puede entrenar devuelve error explícito (`UnitUnavailable`), no valores.
- Armaduras y ataques: las estadísticas base traen listas `armours` y `attacks` de `{Class, Amount}`. Conserva los ids de clase. Solo las clases 3 (perforante) y 4 (cuerpo a cuerpo) tienen nombre en el catálogo (coinciden con `pierce_armor` y `melee_armor`); **no inventes nombres para las demás**: se emiten como `class_<n>` con `name=None`.
Pruebas con catálogos sintéticos: base sin efectos; efecto por edad; apilado add+mul; `techs=None` frente a `frozenset()`; técnica sin proveedor; proveedor sintético con efectos; efecto de equipo desactivado; unidad no disponible; estado heredado.

## Criterios de aceptación
1. Todas las pruebas nuevas y las existentes de `tests/test_civ_effects.py` pasan; el núcleo completo (`PYTHONPATH=src` en el worktree) sin regresiones.
2. Ningún cambio en el esquema, hash o `id` del catálogo ni en consumidores (comprueba con `git diff --stat` que solo tocas los archivos permitidos).
3. Pyright sin errores nuevos en los archivos tocados.
4. Determinismo: dos ejecuciones dan la misma salida (prueba).
5. Sin datos del juego en el repositorio: solo fixtures sintéticos.

Pruebas: `PYTHONPATH=src` con la `.venv` del repositorio principal para el núcleo; Pyright global (`pyright <archivos>`).
Prohibido: commits, dependencias, subagentes, leer `data/`, red.
Informa: cambios por archivo, pruebas y resultados, decisiones sobre la conversión de velocidad de ataque, lo no verificado y desviaciones.
