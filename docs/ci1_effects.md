# CI-1a: disponibilidad coherente y efectos deterministas

Estado: implementado y experimental (2026-12-15). No cambia el catálogo, la API, la web ni el Coach, y no abre ninguna Capability Gate. Especificación: [tasks/ci_1a_effects.md](tasks/ci_1a_effects.md).

## Qué hay y qué falta (catálogo 188329, esquema 4)
| Dato | Estado en el catálogo |
|---|---|
| Estadísticas base de 255 unidades (HP, ataques y armaduras por clase, alcance, recarga, velocidad) | Sí, como base |
| Costes y tiempos base | Sí |
| Bonificaciones de civilización | Solo texto: 281 líneas |
| Efectos de tecnologías (qué cambia cada mejora) | **No existen** |
| Nombre de las clases de ataque y armadura | Solo las clases 3 (perforante) y 4 (cuerpo a cuerpo) |

Sin los efectos de tecnologías no se puede decir el ataque, la armadura ni el HP finales de una unidad con mejoras. Eso solo sale de leer el DAT del juego. Solicitud pendiente de autorización; ver «Siguiente paso».

## Disponibilidad (`knowledge/availability.py`)
`resolve(catalog, civ, kind, id)` devuelve `available`, `not_in_tree` o `unknown`, con la vía y las notas. `check_catalog` y `scripts/check_availability.py` listan las inconsistencias. Medidas en 188329 (reproducidas de forma independiente):

| Inconsistencia | Pares | Qué era | Tratamiento |
|---|---|---|---|
| `tech_without_rule` | 142 | Pasos de mejora de unidad (Heavy Camel Rider, Elite Battle Elephant…) listados por la civ sin regla del árbol; `tree_status` daba `None` | Disponibles por la unidad que mejoran |
| `variant_upgrade_key` | 180 | `upgrade_techs` indexado por un id variante de la unidad (Pikeman 1787 frente a 358, Dromon…) que la civ no lista | Variante con mismo nombre **y** misma técnica |
| `requirement_link_unavailable` | 72 (55 técnicas, 14 unidades, 3 edificios) | El requisito del árbol es un enlace, no siempre un requisito duro (Sappers→Hoardings, Bombard Tower→Keep) | Se señala; no se corrige el catálogo |
| `building_unavailable_for_available_item` | 0 | — | — |

12 nombres de unidad tienen varios ids. `not_in_tree` nunca afirma imposibilidad (sustituciones y unidades regionales).

## Modelo de efectos (`knowledge/effects.py`)
Cada `Effect` lleva atributo, operación (`add`, `mul`, `set`), valor por edad, objetivos, condición (edad, tecnología requerida, rival, ámbito civ o equipo), fuentes y estado: `base`, `described`, `verified` o `unknown`.

**Regla de independencia:** `verified` exige una fuente de **observación** (medida en una grabación o comprobada en el juego) que coincida, dentro de una tolerancia declarada, con otra familia distinta. Dos fuentes derivadas del mismo DAT o de los mismos textos no cuentan como independientes, y una sola fuente nunca verifica. Un desacuerdo da `conflict`. Orden de fiabilidad: `unknown` < `described` < `base` < `verified`; un cálculo hereda el peor de sus entradas.

## Efectos de civilización (`analysis/civ_effects.py`, versión 2)
La gramática interpreta ahora 66 de 281 líneas (CI-0: 45; +21) y 48 de 56 civilizaciones tienen al menos una. No interpretadas: 138 de forma no soportada, 53 por objetivo ambiguo y 24 no son de combate. Todo es `described`. El resto sigue sin interpretar: preferimos dejar una línea sin leer a adivinar su objetivo.

Conversión declarada: «+p% más rápido» multiplica el intervalo de recarga por `1 / (1 + p/100)`. No está contrastada en el juego.

## Estadísticas efectivas (`analysis/effective_stats.py`)
`effective_stats(catalog, civ, unit, Scenario(age, techs))`:
- `techs=None` significa «mejoras no especificadas»: los valores salen `unknown`, nunca el base. `techs=frozenset()` es «sin mejoras».
- Sin proveedor de efectos de tecnología, toda técnica del escenario aporta `unknown`.
- Los efectos que dependen del rival («+2 vs. Ranged Soldiers», bonus recibido) no se aplican a un valor general y se declaran en `not_applied`. «Upgrades free» solo afecta al coste de las mejoras, no al de la unidad.
- Una unidad que la civilización no puede entrenar o que no existe en esa edad da `UnitUnavailable`.
- Las clases sin nombre se emiten como `class_<n>`; no se inventan nombres.

Ejemplo (sin mejoras, solo bonificaciones descritas): Muisca, Archer, armadura cuerpo a cuerpo 0 → 2 en Castle y 3 en Imperial; Teutons, Knight, 2 → 3 en Castle y 4 en Imperial; Teutons, Archer, sin efectos modelados. Es lo que las descripciones permiten afirmar: no incluye mejoras del Blacksmith.

## Observación independiente: HP en SAGE (exploratoria)
`scripts/ci1_hp_sage.py` compara el HP del primer instante en que se ve cada unidad en las 30 partidas SAGE públicas (build 175278) con el HP base del catálogo (188329). Es exploratoria y confundida: build distinto, mejoras y bonificaciones sin modelar, y las 30 partidas ya estaban expuestas. 5869 de 6310 observaciones tienen HP de catálogo; 39 tipos con al menos 10 observaciones.
- Coinciden con la base: Longbowman 90 %, Blackwood Archer 97 %, Gbeto 97 %, White Feather Guard 96 %, Traction Trebuchet 100 %.
- No coinciden de forma sistemática: Villager (66 % por encima de 25), Knight (70 % por encima de 100, valor más frecuente 120), Cavalry Archer, Camel Scout (95 % por encima) y Champi Scout. Hipótesis: mejoras del juego que cambian el HP; sin la lista de mejoras investigadas no se puede atribuir el cambio a una causa.
- Utilidad: la observación sirve como segunda familia de fuentes en `verified` para efectos de HP **cuando se cruce con las órdenes de investigación** de cada partida, y no depende del DAT. Una orden de investigación no prueba que la mejora terminara; ese cruce es el siguiente paso.
- Atención: la tabla de entidades etiqueta varias unidades con ids que no están en el catálogo (aprox. 7 % de las observaciones).

## CI-1b: hechos de combate (experimental, 2026-12-15)
`analysis/combat_facts.py` calcula, para un atacante y un defensor con escenarios explícitos, el daño teórico por golpe y los golpes necesarios, sin simular batallas. `analysis/declared_effects.py` es un proveedor de `TechEffects` que lee un JSON explícito y deja el origen de los efectos desacoplado; un efecto declarado no es `verified` por sí solo. Especificación: [tasks/ci_1b_combat.md](tasks/ci_1b_combat.md); experimentos: [ci1_experimentos.md](ci1_experimentos.md).
- **Fórmula (descrita, no verificada en el juego):** por clase de ataque, `max(0, ataque − armadura de esa clase)`, sumado, con un mínimo de 1 declarado aparte.
- **Regla de la clase ausente:** si el defensor no lista la clase, el ataque de esa clase no aplica. La primera versión trató la ausencia como armadura 0 y daba +15 «contra elefantes» a un Spearman sobre un Knight; los datos la contradicen, porque las unidades listan con valor 0 las clases a las que pertenecen. Es otro supuesto sin verificar (E8) y el resultado lleva `damage_if_absent_zero` como alternativa.
- **Ejemplos** (Imperial, sin mejoras, bonificaciones descritas; golpes para eliminar):

| Atacante | Defensor | Daño por golpe | Golpes |
|---|---|---|---|
| Romans Spearman | Italians Knight | 16 | 7 |
| Romans Pikeman | Italians Knight | 24 | 5 |
| Romans Halberdier | Italians Knight | 36 | 3 |
| Romans Scorpion | Italians Knight / Archer | 9 / 11 | 12 / 3 |
| Italians Knight | Romans Knight / Archer | 8 / 10 | 13 / 3 |
| Italians Cavalier | Romans Knight | 10 | 10 |
| Italians Genoese Crossbowman | Romans Knight / Archer | 9 / 6 | 12 / 5 |

Para Muisca frente a Teutons, el Knight de Teutons hace 8 de daño al Archer de Muisca en Castle (4 golpes) y 7 en Imperial (5 golpes), porque la bonificación descrita de armadura de Muisca sube de +2 a +3. Sin mejoras del Blacksmith ni Bloodlines: no hay efectos de tecnologías, así que los escenarios con mejoras salen `unknown`. Son hechos teóricos por golpe, no resultados de un enfrentamiento.
- **Reproducir:** `python scripts/ci1_matchups.py <carpeta del catálogo> <salida.json> [--effects efectos.json]` (la salida queda en local).

## Limitaciones
- Sin efectos de tecnologías no hay estadísticas finales con mejoras; el modelo ya las admite (`TechEffects`).
- No es un simulador de combate ni atribuye daño, bajas ni resultados. La fórmula de daño por clase no se aplica hasta verificarla en el juego.
- Los bonus de equipo no se propagan a aliados: el escenario los incluye o no, sin tener en cuenta quién los recibe.
- 188329 sin comprobación en el juego: P1-B, E1 y E2 siguen pendientes.

## Pendiente registrado
- Sincronizar las órdenes netas (Game State v4) con Key moments, Investment, Strategy y Coach. Hoy solo alimentan Military, Economy y la timeline experimental.
- Cruzar HP observado con órdenes de investigación en SAGE.

## Siguiente paso: efectos de tecnologías
El 2026-12-15 se comprobó la vía de Advanced Genie Editor, que se distribuye con el juego (notas y licencias en su carpeta de herramientas): edita datos pero no documenta exportación ni consulta de efectos, clases de armadura o modificadores, así que no sustituye a un lector del DAT ([licencias](../research/licensing.md)). Hasta nueva autorización, el proveedor declarado y los experimentos controlados ([ci1_experimentos.md](ci1_experimentos.md)) cubren el hueco.

Se necesita autorización específica para: dependencia `genieutils-py` (LGPL-3.0, versión a fijar tras revisar su etiqueta publicada), lectura del archivo de datos del juego de la instalación local del usuario (solo `rb`), justificación (única fuente estructurada de efectos y clases de armadura), tratamiento: todo lo derivado queda local y fuera de Git, sin copiar código de Genie. Mientras no se conceda, CI-1 continúa con lo descrito y sin tecnologías.
