# Motor de interpretación del Coach (C2b.1)

`review(facts, *, thresholds=None)` proyecta un informe determinista a partir de métricas, I1, S1 y un objeto `Catalog` de K1. La API preparará `facts` en C2b.2. El consumidor recibe identificadores, parámetros, evidencia y procedencia. El catálogo de mensajes de C2b.3 convertirá esos identificadores en texto.

## Contrato y evidencia

- `players` contiene `player`, `civ` y `team`. `me` identifica a un participante válido. Los diccionarios de edades e Idle TC usan el número de participante como clave. Las edades registran `click_s` y `arrival_s` por separado. `orders` usa las filas de I1 con tiempo en ms y los demás tiempos de entrada están en segundos. `map_name` llega como contexto para S1, que decide el soporte por mapa.
- El motor recibe el informe original de `summarize`, el de `classify`, el catálogo y su estado. K1 requiere `catalog_state="ok"` y esquema 3 o superior. El enlace por build corresponde al proveedor del catálogo en C2b.2.
- `insufficient` indica ausencia de órdenes y de tiempos de edad para todos los participantes. Con alguna de esas dos fuentes, `limited` indica ausencia de S1, I1 o K1. `ready` indica que las tres fuentes están disponibles. Los estados individuales de S1 y la cobertura parcial de I1 se comunican en sus campos y límites.
- Un valor ausente desactiva la condición que lo necesita. Cuando se conoce solo el clic o la llegada, se emite el tiempo observado y se deja el otro en `null`. Un cero registrado en Idle TC o respaldado por I1 conserva su valor.
- Los clics, llegadas y órdenes son `observed`. S1, I1, Idle TC y las hipótesis de counters son `estimated`. Las recomendaciones heredan fuentes y evidencia del hallazgo. Los costes de I1 son nominales y aplican valores base. Una orden registra una intención de producir, construir o investigar.

## Contexto y priorización

El duelo exige dos participantes, equipos compatibles con oposición y `duel_confirmed=true`. Para los clics se admite también un par con `me` aunque falte confirmación de duelo. Un par con el mismo equipo explícito queda excluido. Sin identidad se muestran timings de todos los participantes, y en un duelo se pueden examinar counters en ambos sentidos. En equipos, cada participante conserva sus hechos y su lectura de S1. Las recomendaciones requieren `me`.

`comparable_openings` exige dos aperturas S1 `classified`, cada una con una sola etiqueta conocida de la misma familia. MAA y Militia Line comparten familia. Fast Castle y `opening.drush_fc` también, y son incompatibles con aperturas militares de Feudal en todos los clics. Comparar el clic describe el momento de la orden. Las diferencias pueden ser sensibles a bonificaciones de civilización, pendientes de K2.

La línea dominante es la que suma más unidades pedidas en el tramo de una edad, usando el `amount` total de cada orden y la raíz de K1. Las torres cuentan por orden de construcción. Cada línea conocida que queda fuera de la tabla genérica puede competir por su raíz. Si hay empate o alguna orden unitaria impide establecer la línea, se omiten las dos reglas que dependen de ella. La edad empieza en la llegada observada, o al inicio para Dark Age cuando los datos permiten situarla allí. El tramo termina en la siguiente llegada o al final de la partida. Si solo se observa el siguiente clic, se usa como límite conservador. Un salto a una edad posterior con la intermedia desconocida deja el tramo sin delimitar.

`priority` es el ordinal global, empezando en 1. La ordenación aplica, sucesivamente:

1. Si se conoce `me`, el hallazgo incluye a ese participante.
2. Hecho observado, estimación e hipótesis, en ese orden. Una recomendación ocupa el nivel de su hallazgo.
3. Mayor magnitud relativa a los umbrales efectivos. Se divide cada señal por su umbral. Si cualquiera de dos condiciones basta, se usa el máximo de las señales que se evalúan. Para la omisión de mejora se usa el mínimo de las dos condiciones obligatorias. Una regla sin umbral tiene magnitud 0. El resultado de todas las reglas se limita a 3 para la ordenación.
4. Posibilidad de generar una recomendación para el usuario según la regla y los datos disponibles.
5. Menor `t_s`, con los ausentes al final. Un empate se resuelve por identificador, participantes y orden fijo de las edades.

Los umbrales deben ser positivos y finitos para formar esas razones. `thresholds` sustituye solo las claves indicadas y devuelve todos los valores efectivos. Una clave desconocida da `ValueError`. Los tiempos de diferencia se comparan a precisión de ms y la diferencia de proporciones a 12 decimales. Esta revisión devuelve `review_algorithm_version=3` y `review_rules_version=3`.

`headline` y `practice` contienen valores enteros de `priority` que identifican entradas concretas de `findings`. En orden de prioridad, `headline` toma hasta tres hallazgos habilitados por su regla y `practice` toma hasta dos recomendaciones de distinto `params.finding_id` de origen. En ambos bloques pueden seleccionarse dos entradas con el mismo identificador. Una recomendación identifica su hallazgo con `finding_id`, `finding_players` y, cuando corresponda, la edad o línea. `t_start` y `t_end` son límites históricos de revisión. Esta versión solo propone hábitos sin tiempo objetivo.

«Practise next» siempre aparece en la web. Cuando está vacío, explica primero si faltan datos para evaluar sugerencias, después si es necesario identificar al participante y luego si faltaron fuentes para evaluar todas las reglas. Con datos disponibles e identidad confirmada, indica que ningún hallazgo cumplió las condiciones para una sugerencia. «What stood out» indica que faltó evaluar reglas cuando el informe está limitado y no hay hallazgos destacados.

## Hallazgos de la versión 3

| Identificador | Tipo y fuentes | Condición y parámetros principales | Titular | Recomendaciones | Mensaje de ejemplo (EN) |
|---|---|---|---|---|---|
| `finding.strategy_read` | hypothesis · S1 | Un resumen por participante con resultado S1. `opening`, `transition` y `plan` conservan estado y etiquetas, junto con `experimental: true`. Las etiquetas conservan `id`, `rule_id` y `unit_id` si existe. | No | — | “Experimental read: Archers into Knights. Mixed plan: early aggression and all-in.” |
| `finding.age_timing` | fact · métricas | Una fila por edad con al menos un tiempo observado. `age`, `click_s`, `arrival_s`. | No | — | “You clicked Feudal at 08:10 and reached it at 10:00.” |
| `finding.age_click_gap` | difference · métricas, S1 | Apertura comparable y dos clics con diferencia ≥ `age_gap_min_s` (30 s). `click_s` sigue el orden de `players`. Incluye `gap_s`, `civ_bonuses_unmodelled` y `user_side` (`earlier` o `later`, `null` si falta identidad). | Sí | `review_window` si `user_side` es `later`. | “You clicked Castle 1:20 before your opponent with the same opening family.” |
| `finding.feudal_military_investment_gap` | difference · I1, métricas | Duelo con Feudal observado en ambos. Diferencia nominal militar ≥ `feudal_military_amount_gap_min` (200) o diferencia de proporción ≥ `feudal_military_share_gap_min` (0,20). Se compara la categoría `military_unit` sobre el total de Feudal en el escenario principal, con importes, proporciones y diferencias. La cobertura parcial señala `investment_partial_coverage` y requiere cargos positivos comparables en ambos. | Sí | `review_window` para comparar la inversión de forma neutral, con tramo conocido. | “Your Feudal military orders account for 68% of nominal investment, compared with 29% for your opponent (estimated).” |
| `finding.line_upgrade_not_ordered` | fact · métricas, K1 | Mejora clave de la línea dominante disponible según K1 para esa civ. La edad de desbloqueo está alcanzada, el tramo acumula ≥ `line_upgrade_age_min_s` (180 s) y ≥ `line_units_min` (6) unidades pedidas, y la mejora está ausente del historial. Se considera el requisito previo conocido. Incluye `tech_id`, `line`, `line_units`, `unlock_age`, `age_time_s`, procedencia y `confirmed_error: false`. Se emite la primera edad que cumple por participante y línea. | Sí | `practice_habit` (`match_upgrade_with_line`) para el jugador identificado como usuario. | “You ordered 8 Knights in Castle Age. Bloodlines does not appear in your recorded orders.” |
| `finding.counter_check` | hypothesis · métricas, K1 | En un duelo, primera orden de una línea compatible dentro del tramo de dominio del rival. K1 confirma desbloqueo de la unidad y de la mejora requerida a ese momento. Si coinciden `players`, `opposing_line`, `ordered_line`, `ordered_root_id` y `counter`, se agrupan las coincidencias. `params.ages` lista las edades en orden, `params.age` y `t_s` conservan la primera coincidencia, y `params.options` une las opciones sin duplicados. | Sí | — | “You ordered Skirms during Opponent’s Archers windows in Feudal Age and Castle Age (first at 13:20).” |
| `finding.villager_production_gap` | estimate · métricas | Idle TC para el usuario > `idle_tc_high_s` (90 TC-s) o superior al rival por ≥ `idle_tc_gap_min_s` (45 TC-s) en un duelo. `idle_tc_s`, `opponent_idle_tc_s` y `gap_s`. Los TC-s suman tiempo ocioso estimado entre centros. | Sí | `review_window` con tramo conocido y `practice_habit` (`keep_tc_queue`). | “Your Feudal Idle TC is estimated at 110 TC-seconds, 90 more than your opponent’s.” |
| `finding.investment_overview` | estimate · I1 | Duelo con cobertura completa en ambos. Mayor diferencia absoluta entre Food, Wood, Gold y Stone, en ese orden para empates, con mínimo `investment_gap_min` (200). `resource`, `amount`, `gap`, `scenario`. | No | — | “Gold had the largest gap in nominal investment (estimated). You ordered 1,010 gold’s worth, compared with your opponent’s 180.” |
| `recommendation.review_window` | recommendation · heredada | Tramo conocido de un hallazgo elegible que involucra al usuario. `t_start` y `t_end` señalan la ventana histórica. La recomendación de clic conserva `user_side`. | No | — | “Compare your Feudal military orders from 10:00 to 20:30 with your opponent’s.” |
| `recommendation.practice_habit` | recommendation · heredada | Hábito declarado por la regla del hallazgo elegible. La recomendación de mejora pide revisar su encaje con la línea. | No | — | “Review where Bloodlines fits into your Knight plan.” |

## Inventario del Coach actual

Los destinos describen el contrato del motor y el uso previsto de los datos existentes en las capas siguientes. C2b.1 añade el motor puro.

| Origen y regla actual | Destino | Motivo |
|---|---|---|
| `coach.summary_facts` · ganador inferido o indeterminado, rendición y tiempo | Retira del motor de interpretación. El resultado y el evento pertenecen a cabecera y timeline. | El motor recibe hechos neutrales y el Coach interpreta órdenes. |
| `coach.summary_facts` · mapa, civs y duración | Conserva en cabecera y contexto, sin identificador nuevo de Coach. | Los consumidores ya reciben esas métricas descriptivas. |
| `coach.make_coach` · comprobaciones de versión del guardado, final completo, duelo, identidad y conteo de órdenes | Cambia. C2b.2 prepara órdenes y datos aptos. El motor declara `state` y `limits`, y aplica los contextos por regla. | Un informe puede conservar hechos individuales en equipos y cuando falten fuentes. |
| `coach.order_data` · tiempos de edad y rescate de clic desde build order | Cambia a `finding.age_timing` sobre `facts.ages`. La extracción y su completitud competen al proveedor. | Una sola fuente neutral de clics y llegadas. |
| `coach.Orders.opening` · Drush, Fast Castle, dominante temprano y lectura no clara | Cambia a `finding.strategy_read` de S1. Se retira el detector de apertura propio, incluidos sus umbrales y la regla de dos torres. | S1 aporta taxonomía, variantes, estados de ambigüedad, transición y plan. |
| `coach.Orders.upgrade_note` · órdenes de MAA/Long Swordsman junto a apertura o contra | Cambia a detalle de órdenes de mejoras y señales de S1. | La línea del botón y la investigación ordenada se consultan por separado. |
| `coach.comparisons` · llegada ≥30 s, exclusión de Feudal si hay FC y evaluación como fortaleza/mejora | Cambia a `finding.age_click_gap` con aperturas comparables también en Castle. Las llegadas siguen en `finding.age_timing` o en la comparación de métricas. | Un clic tiene una referencia de intención y la diferencia se describe sin calificarla. |
| `coach.comparisons` · practicar el clic a la hora tomada del rival | Retira el objetivo de timing. `recommendation.review_window` conserva la revisión histórica. | La recomendación vigente carece de una referencia explícita en su contrato. |
| `coach.comparisons` · dos mayores diferencias ≥60 s entre primeras órdenes de tecnologías económicas | Retira el contraste automático. Timings disponibles en órdenes de investigación. | La comparación de las primeras órdenes por sí sola puede enfrentar planes distintos. |
| `coach.tech_contrasts` · mejora económica ordenada por un jugador y ausente para el otro | Retira el contraste automático. Las órdenes siguen disponibles en el detalle. | La relevancia económica de esa omisión necesita contexto de plan y estado. |
| `coach.omission_age`, `coach.omissions` · falta de Wheelbarrow, Hand Cart, Double-Bit Axe, Bow Saw, Horse Collar o Loom tras elegibilidad y 10 minutos | Cambia el diagnóstico contextual a `finding.line_upgrade_not_ordered` y `recommendation.practice_habit` para mejoras militares ligadas a una línea. Se retira la regla económica genérica. | La priorización de mejoras exige una señal específica de uso. Las órdenes económicas quedan en el detalle. |
| `coach.town_centers` · órdenes de TCs adicionales en Castle | Cambia a señal del plan de S1, que incluye Boom, y a órdenes de construcción en el detalle. | S1 integra TCs con otras señales del plan. La comparación exacta de filas y tiempos se puede consultar en el build order. |
| `coach.responses` · línea dominante genérica o unidad sin clasificar | Cambia la lectura estratégica a S1. La línea dominante por edad sirve de condición de `finding.counter_check` y `finding.line_upgrade_not_ordered`. | La composición por unidad queda en Military. Las líneas genéricas y counters conservan procedencia en `counters.py`. |
| `coach.responses` · cambio de clase dominante entre tramos | Cambia a transición y plan de S1 (incluido Tech Switch cuando corresponda). | Un cambio de dominante se interpreta como una señal de intención. |
| `coach.responses` · alternativa disponible, primera orden compatible y retraso de respuesta | Conserva el cruce de línea y árbol como `finding.counter_check`, incluida la primera orden compatible y el requisito de mejora. | La orden existente sustenta la hipótesis de respuesta. |
| `coach.responses` · alternativa sin ninguna orden compatible | Retira como hipótesis automática de respuesta. | C2b.1 exige una orden propia como señal positiva. |
| `coach.review_moments` · primera orden militar | Cambia a detalle de Military y línea temporal. | El timestamp original sigue siendo una métrica descriptiva. |
| `coach.review_moments` · mayor Idle TC positivo por edad | Cambia a `finding.villager_production_gap` y recomendaciones de ventana y hábito con estimación explícita. | El mayor tramo aislado puede ser irrelevante sin umbral. |
| `coach.review_moments` · rendición y hasta cinco momentos ordenados | Cambia a timeline para el evento, hallazgos con `t_s` y `recommendation.review_window` para los tramos pertinentes. | El ranking prioriza relevancia de revisión y el tiempo queda disponible por entrada. |
| `coach.make_coach` · top 3 de fortalezas, mejoras e hipótesis y top 2 de práctica | Cambia a prioridad ordinal, `headline` y `practice`. | Una sola selección aplica los criterios de evidencia, magnitud y acción. |
| `findings.findings` · `age_arrival_*` | Conserva en `finding.age_timing`, con clic y llegada donde estén disponibles. La comparación del Coach se expresa con `finding.age_click_gap`. | Se puede consultar la métrica individual de llegada en cualquier modo. |
| `findings.findings` · `first_military_order` | Conserva en detalle de Military y build order, sin nuevo identificador de Coach. | Es un timing de una orden. |
| `findings.findings` · `villagers_by_10` | Conserva en detalle de Economy. Idle TC tiene su propio `finding.villager_production_gap`. | Las unidades pedidas y los TC-s estimados miden señales distintas. |
| `findings.findings` · `houses_ordered` | Conserva en órdenes de construcción. | Describe órdenes y queda disponible para inspección. |
| `findings.findings` · `commands_per_min` | Conserva en Performance. | El indicador cuenta comandos registrados por minuto. |
| `findings.findings` · `idle_tc_peak` | Cambia a `finding.villager_production_gap` para alertas estimadas. Conserva la serie por edad en Performance. | La serie mantiene disponible el máximo aunque quede bajo el umbral del Coach. |
| `findings.findings` · `military_composition`, tres líneas por cantidad pedida | Conserva en detalle de Military. | El público puede consultar la composición por órdenes junto a los timings. |
| `findings.findings` · `military_techs` | Conserva las órdenes de mejoras en Military. | El detalle permite inspeccionar las investigaciones ordenadas. |
| `findings.findings` · `market_use` | Conserva compras y ventas en Economy. | I1 estima el coste base de órdenes y las operaciones de mercado son otro dato. |
| `findings.findings` · `unavailable_scope` | Cambia a códigos `limits` para dependencias y evidencia del Coach. La metodología general va en Data & Methodology. | Los límites pueden traducirse y mostrarse junto a su fuente. |

I1 añade dos lecturas sin equivalente directo en el Coach actual, la diferencia nominal militar en Feudal y el recurso con mayor diferencia de inversión nominal.

## Ejemplo sintético reproducible

La prueba construye un duelo en Arabia de 1700 s, con `me=1`, dos participantes de la civ sintética Aland, catálogo K1 de esquema 3, I1 con cobertura completa y S1 calculado a partir de las órdenes.

| Participante | Feudal, clic/llegada (s) | Castle, clic/llegada (s) | Órdenes, cantidad y tiempo (s) | Idle TC en Feudal |
|---|---|---|---|---|
| 1 | 490 / 600 | 1070 / 1230 | Archery Range ×1 a 620, Archers ×8 a 650, Skirms ×2 a 800, Fletching a 820, Knights ×8 a 1400 | 110 TC-s |
| 2 | 550 / 660 | 1150 / 1310 | Archery Range ×1 a 700, Archers ×4 a 720, Villagers ×10 a 730 | 20 TC-s |

Con los umbrales de la tabla, las dos versiones del Coach son 3, `state=ready` y `limits` contiene `civ_specific_rules_not_modelled`, `orders_not_execution` y `unique_unit_by_castle_building`. Ambas aperturas son `opening.archers` y se marcan experimentales. El jugador 1 tiene `transition.knights` y un plan `mixed` con `plan.early_aggression` y `plan.all_in`. El jugador 2 tiene `insufficient_signals` en transición y plan.

| Prioridad | Identificador | Participante(s) | Parámetros principales |
|---:|---|---|---|
| 1 | `finding.age_click_gap` | 1, 2 | Castle, 1070 / 1150 s, diferencia 80 s, `user_side: earlier` |
| 2 | `finding.age_click_gap` | 1, 2 | Feudal, 490 / 550 s, diferencia 60 s, `user_side: earlier` |
| 3 | `finding.line_upgrade_not_ordered` | 1 | 8 Knights pedidos, 470 s en Castle, Bloodlines ausente, `confirmed_error: false` |
| 4 | `recommendation.practice_habit` | 1 | `match_upgrade_with_line`, revisar Bloodlines al pasar a Knights |
| 5 | `finding.age_timing` | 1 | Feudal, 490 / 600 s |
| 6 | `finding.age_timing` | 1 | Castle, 1070 / 1230 s |
| 7 | `finding.investment_overview` | 1, 2 | Gold, 1010 / 180 nominales, diferencia 830 |
| 8 | `finding.villager_production_gap` | 1, 2 | Feudal, 110 / 20 TC-s, diferencia estimada 90 TC-s |
| 9 | `recommendation.practice_habit` | 1 | `keep_tc_queue`, a partir de Idle TC |
| 10 | `recommendation.review_window` | 1 | Comparar inversión militar, Feudal del jugador 1, 600–1230 s |
| 11 | `recommendation.review_window` | 1 | Idle TC, Feudal del jugador 1, 600–1230 s |
| 12 | `finding.feudal_military_investment_gap` | 1, 2 | 680 / 280 nominales, ≈ 68 % / 29 %, cobertura completa |
| 13 | `finding.counter_check` | 1, 2 | Skirms a 800 s, frente a la línea de Archers |
| 14 | `finding.strategy_read` | 1 | Lectura S1 experimental del jugador 1 |
| 15 | `finding.strategy_read` | 2 | Lectura S1 experimental del jugador 2 |

`headline=[1, 2, 3]` selecciona las diferencias de clic a Castle y Feudal y la ausencia de una orden de Bloodlines. `practice=[4, 9]` selecciona los hábitos `match_upgrade_with_line` y `keep_tc_queue`.

Para obtener la entrada y la salida íntegras desde el worktree, con `PYTHONPATH=src`:

```python
import json

from rtslab.analysis.review import review
from tests.test_review import synthetic_facts

facts = synthetic_facts()
print(json.dumps(facts, default=vars, indent=2))
print(json.dumps(review(facts), ensure_ascii=False, indent=2))
```
