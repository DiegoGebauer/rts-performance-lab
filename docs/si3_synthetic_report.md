# SINTÉTICO — CASOS CONSTRUIDOS, NO EVIDENCIA DE PRECISIÓN COMPETITIVA

El acuerdo previo entre revisores es un techo realista de la precisión.

Órdenes sintéticas. Las hipótesis del motor son estimadas. Las métricas son reconstruidas.
Wilson 95 % entre corchetes. * indica n < 30. Independencia sin garantizar.
Los intervalos ilustran el cálculo y carecen de interpretación poblacional.

## Versiones y ejecución

- `bench_version` = `"synthetic-1"`
- `evidence` = `"reconstructed"`
- `final_evaluation` = `false`
- `independence` = `"not_guaranteed"`
- `limits` = `["synthetic_only","orders_not_execution","not_population_intervals"]`
- `review_algorithm_version` = `12`
- `review_rules_version` = `11`
- `schema_version` = `1`
- `strategy_algorithm_version` = `5`
- `strategy_rules_version` = `4`
- `taxonomy_version` = `"si3-1"`
- `thresholds_sha256` = `{"review":"179d34a69800ec5fbcfc9e6784adf7b74a741d82e56e3c5f611b53f435105dd7","strategy":"0558719dd33e1cb4ee28c9d72a861cb658c1f3c2c1a0a66e9e94bccc720636bc"}`

## development

### Acuerdo previo

Kappa — (no_pairs, n=0) · Alfa — (no_pairs, n=0)
Desacuerdos `[]` · no_decision `{}`

### Estrategia

| Predictor | Cobertura | Precisión selectiva | Exactitud penalizada | Aviso |
|---|---|---|---|---|
| S1 | 16/27* · 0.593 [0.407, 0.755] | 10/16* · 0.625 [0.386, 0.815] | 10/16* · 0.625 [0.386, 0.815] | — |
| always_abstain | 0/27* · 0.000 [0.000, 0.125] | — (no_units, n=0) | 0/16* · 0.000 [0.000, 0.194] | Cobertura < 0,5 |
| majority | 27/27* · 1.000 [0.875, 1.000] | 9/27* · 0.333 [0.186, 0.522] | 9/16* · 0.562 [0.332, 0.769] | — |

Mayoría por nivel en desarrollo `{"opening":"opening.archers","plan":"plan.early_aggression","transition":"transition.knights"}`

Abstención 11/27* · 0.407 [0.245, 0.593] · motivos `{"ambiguous":1,"insufficient_signals":10}`

Límites concurrentes `{"civ_specific_rules_not_modelled":11,"investment_unavailable":11,"orders_not_execution":11,"unique_unit_by_castle_building":11}`

| Referencia | Acierto exacto o abstención correcta |
|---|---|
| simple | 7/13* · 0.538 [0.291, 0.768] |
| mixed | 3/3* · 1.000 [0.438, 1.000] |
| no_decision | 8/9* · 0.889 [0.565, 0.980] |
| out_of_taxonomy | 2/2* · 1.000 [0.342, 1.000] |

Jaccard medio en mixtas 1.000 (n=3)

### Desacuerdos motor y referencia

Las etiquetas candidatas de ambiguous cuentan como abstención.
Fuentes de referencia {"constructed":27}

| Caso | Nivel | Referencia | Etiquetas S1 | Estado |
|---|---|---|---|---|
| c01 | plan | ["plan.early_aggression"] | ["plan.all_in","plan.early_aggression"] | mixed |
| c02 | plan | ["plan.early_aggression"] | ["plan.all_in","plan.early_aggression"] | mixed |
| c03 | transition | ["transition.knights"] | ["transition.crossbows","transition.knights"] | mixed |
| c03 | plan | ["plan.early_aggression"] | ["plan.all_in","plan.early_aggression"] | mixed |
| c05 | plan | ["plan.tech_switch"] | ["plan.all_in","plan.tech_switch"] | mixed |
| c07 | opening | ["opening.fast_castle"] | ["opening.fast_castle"] | ambiguous |
| c09 | plan | "no_decision" | ["plan.early_aggression"] | classified |


| Etiqueta | Soporte | Precisión | Recall | F1 |
|---|---|---|---|---|
| opening.drush | 0 | — (no_units, n=0) | — (no_units, n=0) | — (no_units) |
| opening.fast_castle | 1 | — (no_units, n=0) | 0/1* · 0.000 [0.000, 0.793] | 0.000 |
| opening.drush_fc | 0 | — (no_units, n=0) | — (no_units, n=0) | — (no_units) |
| opening.maa | 0 | — (no_units, n=0) | — (no_units, n=0) | — (no_units) |
| opening.militia_line | 0 | — (no_units, n=0) | — (no_units, n=0) | — (no_units) |
| opening.champi | 0 | — (no_units, n=0) | — (no_units, n=0) | — (no_units) |
| opening.eagles | 0 | — (no_units, n=0) | — (no_units, n=0) | — (no_units) |
| opening.other_military | 0 | — (no_units, n=0) | — (no_units, n=0) | — (no_units) |
| opening.archers | 5 | 5/5* · 1.000 [0.566, 1.000] | 5/5* · 1.000 [0.566, 1.000] | 1.000 |
| opening.scouts | 1 | 1/1* · 1.000 [0.207, 1.000] | 1/1* · 1.000 [0.207, 1.000] | 1.000 |
| opening.skirms_spears | 0 | — (no_units, n=0) | — (no_units, n=0) | — (no_units) |
| opening.trush | 0 | — (no_units, n=0) | — (no_units, n=0) | — (no_units) |
| transition.knights | 3 | 3/3* · 1.000 [0.438, 1.000] | 3/3* · 1.000 [0.438, 1.000] | 1.000 |
| transition.crossbows | 2 | 2/3* · 0.667 [0.208, 0.939] | 2/2* · 1.000 [0.342, 1.000] | 0.800 |
| transition.camels | 0 | — (no_units, n=0) | — (no_units, n=0) | — (no_units) |
| transition.cavalry_archers | 0 | — (no_units, n=0) | — (no_units, n=0) | — (no_units) |
| transition.eagles | 0 | — (no_units, n=0) | — (no_units, n=0) | — (no_units) |
| transition.champi | 0 | — (no_units, n=0) | — (no_units, n=0) | — (no_units) |
| transition.elephants | 0 | — (no_units, n=0) | — (no_units, n=0) | — (no_units) |
| transition.monks | 0 | — (no_units, n=0) | — (no_units, n=0) | — (no_units) |
| transition.siege | 0 | — (no_units, n=0) | — (no_units, n=0) | — (no_units) |
| transition.unique_unit | 0 | — (no_units, n=0) | — (no_units, n=0) | — (no_units) |
| transition.boom | 1 | 1/1* · 1.000 [0.207, 1.000] | 1/1* · 1.000 [0.207, 1.000] | 1.000 |
| plan.early_aggression | 4 | 4/5* · 0.800 [0.376, 0.964] | 4/4* · 1.000 [0.510, 1.000] | 0.889 |
| plan.boom | 1 | 1/1* · 1.000 [0.207, 1.000] | 1/1* · 1.000 [0.207, 1.000] | 1.000 |
| plan.all_in | 0 | 0/4* · 0.000 [0.000, 0.490] | — (no_units, n=0) | 0.000 |
| plan.tech_switch | 1 | 1/1* · 1.000 [0.207, 1.000] | 1/1* · 1.000 [0.207, 1.000] | 1.000 |
| micro | 19 | 18/24* · 0.750 [0.551, 0.880] | 18/19* · 0.947 [0.754, 0.991] | 0.837 |
| macro | — | 0.830 (n=9) | 0.889 (n=9) | 0.769 (n=10) |

### Matriz de confusión

Celdas con frecuencia positiva. Las demás valen cero, incluida la fila ABSTAIN.
El JSON incluye ambos ejes completos con ABSTAIN, no_decision y out_of_taxonomy.

| Referencia | Respuesta | n |
|---|---|---|
| no_decision | ABSTAIN | 8 |
| no_decision | plan.early_aggression | 1 |
| opening.archers | opening.archers | 4 |
| opening.archers+opening.scouts | opening.archers+opening.scouts | 1 |
| opening.fast_castle | ABSTAIN | 1 |
| out_of_taxonomy | ABSTAIN | 2 |
| plan.boom+plan.early_aggression | plan.boom+plan.early_aggression | 1 |
| plan.early_aggression | plan.all_in+plan.early_aggression | 3 |
| plan.tech_switch | plan.all_in+plan.tech_switch | 1 |
| transition.boom | transition.boom | 1 |
| transition.crossbows | transition.crossbows | 1 |
| transition.crossbows+transition.knights | transition.crossbows+transition.knights | 1 |
| transition.knights | transition.crossbows+transition.knights | 1 |
| transition.knights | transition.knights | 1 |

### Coach · coherence

9 casos · precisión 14/14* · 1.000 [0.785, 1.000] · recall 14/17* · 0.824 [0.590, 0.938]


| Caso | Esperados | Emitidos |
|---|---|---|
| c01 | opening, transition, economy, pivot | economy, opening, pivot, transition |
| c02 | opening, transition, economy, pivot | economy, opening, pivot, transition |
| c03 | opening, transition, economy, pivot | opening, pivot, transition |
| c04 | opening, economy, pivot | economy, opening, pivot |
| c05 | transition, economy | ∅ |
| c06 | ∅ | ∅ |
| c07 | ∅ | ∅ |
| c08 | ∅ | ∅ |
| c09 | ∅ | ∅ |


| Exactitud humana | Votos |
|---|---|
| correct_useful | — (no_units, n=0) |
| correct_trivial | — (no_units, n=0) |
| debatable | — (no_units, n=0) |
| incorrect | — (no_units, n=0) |
| insufficient_evidence | — (no_units, n=0) |

Sin recomendación en 0 votos.

| Utilidad | 1 | 2 | 3 | 4 | No evaluable |
|---|---|---|---|---|---|
| specificity | — (no_units, n=0) | — (no_units, n=0) | — (no_units, n=0) | — (no_units, n=0) | 0 |
| timeliness | — (no_units, n=0) | — (no_units, n=0) | — (no_units, n=0) | — (no_units, n=0) | 0 |
| applicability | — (no_units, n=0) | — (no_units, n=0) | — (no_units, n=0) | — (no_units, n=0) | 0 |
| practice | — (no_units, n=0) | — (no_units, n=0) | — (no_units, n=0) | — (no_units, n=0) | 0 |
| strategy | — (no_units, n=0) | — (no_units, n=0) | — (no_units, n=0) | — (no_units, n=0) | 0 |
| evidence | — (no_units, n=0) | — (no_units, n=0) | — (no_units, n=0) | — (no_units, n=0) | 0 |
