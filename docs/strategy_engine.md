# Strategy Intelligence

> **Estado: experimental** (decisión 77). Ninguna clasificación se presenta como fiable hasta que se valide con partidas reales etiquetadas por el usuario.

## Limitaciones conocidas (2026-12-12)
| Limitación | Consecuencia |
|---|---|
| El cese temprano de órdenes de aldeano es una **señal de posible all-in**, no una confirmación | `plan.all_in` describe un patrón de órdenes. La producción real, la población y la intención del jugador no se observan |
| La detección de **unidades únicas** por su edificio de producción (Castle) es **parcial** | Las unidades únicas o regionales de otros edificios no cuentan como `transition.unique_unit` |
| Las **clases de mapa** cubren pocos mapas | El resto se evalúa con `map_class_unknown`, y hay que ampliar la tabla |
| La **duración real** puede faltar | En ese caso, el plan termina en la última orden o llegada observada y las demás ventanas usan sus límites nominales |
| La **precisión** de las clasificaciones no está medida | Toda la validación es sintética |
| Las **reglas específicas de civilización** (Sicilians, Cumans, Romans, civs de elefantes, Hoang Rush) siguen pendientes | Esas aperturas pueden quedar como `insufficient_signals` o recibir una etiqueta genérica |

Estas limitaciones se registran, pero el motor no se amplía todavía para resolverlas.

## Funcionamiento

`classify` recibe órdenes, un catálogo por build, llegadas de edad, contexto del mapa y `duration_s` opcional. La API pasa la duración de la cabecera. Devuelve apertura, transición y plan por participante. Las etiquetas describen intenciones que las órdenes respaldan. Cada nivel lleva `execution: "not_evaluated"`. La función es pura. Los mismos argumentos generan el mismo informe y las entradas se conservan intactas.

El catálogo resuelve las líneas por civilización, los nombres y los edificios de producción. Los recuentos suman `amount` como total de la orden. Las unidades sin nombre en el catálogo se excluyen de los recuentos y generan `unknown_unit_identity`. `other_military` agrupa unidades de nombre conocido con línea sin clase, salvo las económicas y de apoyo, y genera `unclassified_military_line`. La unidad única se reconoce por el edificio Castle y se agrupa por `unit_id`. El límite `unique_unit_by_castle_building` advierte que esta aproximación puede omitir unidades de otros edificios.

**Mejoras militares (algoritmo 3).** Man-at-Arms y Crossbowman se reconocen por el ID de la tecnología, nunca por su nombre: el catálogo importado no nombra las mejoras de unidad. Para cada civ, S1 localiza la unidad mejorada, comprueba que su línea tiene la raíz esperada (Militia o Archer) y toma la tecnología de `upgrade_tech`. Hay tres resultados:

| El catálogo dice | Señal | Efecto |
|---|---|---|
| La civ tiene la mejora | `true` o `false` según conste la **orden** en la ventana | Reglas habituales |
| La civ no tiene la mejora | `false` | `opening.maa` y la alternativa de Crossbowman no se emiten |
| No permite saberlo (línea incompleta o sin árbol) | desconocida | No se emite `opening.maa` ni `opening.militia_line`; Crossbowman solo cuenta por el número de arqueros |

Una orden de mejora no demuestra que la tecnología terminara.

La tabla `MAP_CLASSES` es una curación corta de S1.1 por terreno de Random Map, con nombres de `knowledge/refdata.py` (aocref). Arabia es `land_open`, Arena y Black Forest son `land_closed`, Four Lakes es `hybrid` e Islands y Team Islands son `water`. Se evalúan mapas fuera de la tabla con `map_class_unknown`. En equipos se evalúa a cada participante por separado y se declara `team_roles_not_modelled`.

## Ventanas, evidencia y estados

- La apertura empieza al segundo 0. La llegada a Feudal separa Dark de Feudal. Feudal termina en el primer límite disponible entre el fin de la ventana, el clic de Castle y la llegada observada a Castle. Si hay llegada a Castle, se toma la última orden de avance hasta esa llegada, en línea con `age_ups`. Sin llegada a Castle se toma la primera orden registrada de avance desde Feudal, si existe.
- La transición empieza en la llegada a Castle y su límite nominal es `transition_window_s` después. Dark, Feudal y transición incluyen el comienzo y excluyen el límite nominal. Con duración positiva, la apertura y la transición terminan a más tardar al final de la grabación y el plan usa ese final. Las órdenes y llegadas posteriores se descartan. Una orden en el instante final se incluye si la grabación terminó antes del límite nominal de la ventana. `opening_window_truncated` y `transition_window_truncated` indican en `signals` que el final recortó una ventana existente. Sin llegada a Feudal o Castle, el nivel correspondiente queda en `insufficient_signals` con `window: null`.
- All-in mide del primer al último pedido militar de una secuencia sin pedidos de aldeanos, antes de la llegada a Imperial. Si hubo llegada a Castle, la primera orden del tramo debe ser anterior a esa llegada más `all_in_latest_start_s`. La evidencia registra el inicio del tramo en `military_without_villager_start.t_s` y el final en `military_without_villager_s.t_s`. Tech switch compara tramos adyacentes anclados a la llegada a Castle. Cada clase dominante debe superar a las demás de su tramo y alcanzar el mínimo de órdenes ponderadas. Si califican varios pares, la evidencia usa el de mayor recuento dominante mínimo y, en empate, el primero.
- Un requisito satisfecho aporta evidencia `for`. Un contradictor activo aporta `against`. Los recuentos usan el tiempo de la última orden incluida, las presencias el de la primera y las ausencias pueden llevar `t_s: null`. Las órdenes y llegadas aportan evidencia `observed`. La proporción `estimated` divide la suma de recursos para `military_unit` entre todos los recursos nominales valorados en Feudal, usando `views.principal.by_age_category` de I1. Si `coverage.ratio` del participante es menor que 1, el informe incluye `investment_partial_coverage` y la regla usa la proporción cuando existe. Si falta la vista o el total es cero, la regla de agresión usa las órdenes y el informe incluye `investment_unavailable`.
- `unsupported` cubre partida inutilizable, catálogo ausente o con estado distinto de `ok`, mapa de agua o híbrido y civilización desconocida. `insufficient_signals` indica ausencia de coincidencias o falta de la llegada que define la ventana. `classified` indica una etiqueta, `mixed` varias y `ambiguous` al menos una contradicción activa. `opening.drush_fc` sustituye siempre `opening.fast_castle` y `opening.drush`, incluso cuando coincide `opening.maa`. Conserva la evidencia y hereda el contradictor de Fast Castle.

## Reglas y fuentes

Las condiciones separadas por «o» son alternativas. La tabla usa los valores iniciales. `thresholds` permite sustituirlos y devuelve los valores efectivos en el informe. AO corresponde a [AoE2 Openings](https://github.com/kaankiziltug/aoe2-openings) y G al [glosario English-first](../research/competitive_glossary.md#english-first-terminología-del-producto-2026-12-10).

| Etiqueta e ID de regla | Requiere | Contradictor | Fuente |
|---|---|---|---|
| `opening.drush` | ≥3 Militia ordenadas en Dark. La grabación solo permite constatar las órdenes | | AO `drush`, G |
| `opening.fast_castle` | Clic a <540 s de llegar a Feudal y <4 Militia, Archers y Scouts sumados en la ventana de Feudal | ≥1 orden militar ponderada en Feudal | AO `fast_castle` |
| `opening.drush_fc` | Militia ordenadas en Dark y Fast Castle | El de Fast Castle | AO `drush_fc` |
| `opening.maa` | ≥2 Militia ordenadas desde el inicio hasta el final de la apertura (`opening_militia`) y orden de Man-at-Arms dentro de la ventana de Feudal | | AO `maa_rush_light`, G |
| `opening.militia_line` | ≥2 Militia en Feudal y ausencia de la orden de Man-at-Arms | | G |
| `opening.archers` | ≥2 Archers y Archery Range en Feudal | | AO `archer_rush_light` |
| `opening.scouts` | ≥2 Scouts y Stable en Feudal | | AO `scout_rush_light` |
| `opening.skirms_spears` | ≥2 Skirmishers y ≥2 Spearmen en Feudal | | AO `pike_skirm` |
| `opening.trush` | ≥3 órdenes de Watch Tower, Guard Tower o Keep en Feudal | | AO `tower_rush` |
| `transition.knights` | ≥4 Knight-line en transición | | G, umbrales de Castle de AO |
| `transition.crossbows` | ≥4 Archer-line o una orden de Crossbowman en transición | | G, umbrales de Castle de AO |
| `transition.camels` | ≥4 Camel-line en transición | | G, umbrales de Castle de AO |
| `transition.cavalry_archers` | ≥4 Cavalry Archer-line en transición | | G, umbrales de Castle de AO |
| `transition.eagles` | ≥4 Eagle-line en transición | | G, umbrales de Castle de AO |
| `transition.elephants` | ≥4 Battle Elephant-line en transición | | G, umbrales de Castle de AO |
| `transition.monks` | ≥4 Monks en transición | | G, umbrales de Castle de AO |
| `transition.siege` | ≥2 unidades de clase `siege` en transición | | G, umbrales de Castle de AO |
| `transition.unique_unit` | ≥4 unidades del mismo tipo con edificio Castle en transición | | G |
| `transition.boom` | ≥2 órdenes de Town Center en transición | Ausencia de órdenes de aldeano en la ventana | G |
| `plan.early_aggression` | Una apertura militar distinta de `opening.drush`, `opening.drush_fc` y `opening.fast_castle`, y proporción militar de Feudal ≥0,4 cuando se puede calcular | | G |
| `plan.boom` | Coincide `transition.boom` | Hereda la ausencia de órdenes de aldeano en la ventana de transición | G |
| `plan.all_in` | ≥300 s entre órdenes militares sin órdenes de aldeano antes de Imperial. El tramo empieza antes de Castle + `all_in_latest_start_s` (420 s), o en cualquier momento si falta la llegada a Castle | | G |
| `plan.tech_switch` | Cambio de la clase dominante entre dos tramos adyacentes de 300 s desde Castle, con ≥5 unidades de la dominante en cada tramo | | G |

Para Fast Castle, G propone <180 s y ninguna orden militar. S1.1 toma de AO el límite temporal y el máximo de órdenes de Militia, Archers y Scouts. La actividad militar en Feudal queda registrada como contradictor. Para Trush, G propone ≥2 torres y S1.1 usa las ≥3 de AO. Los umbrales son hipótesis pendientes de calibrar. Las variantes de Sicilians, Cumans, Romans, civilizaciones de elefantes y Hoang Rush quedan para trabajo futuro. Cambiar reglas o valores iniciales requiere incrementar `RULES_VERSION`. Cambiar el procedimiento requiere incrementar `ALGORITHM_VERSION`.

## Ejemplo sintético reproducible

Desde la raíz, con `PYTHONPATH=src`, el siguiente ejemplo construye la entrada y verifica el informe completo. `signals` guarda los tiempos y recuentos que consume `features`, incluso si ninguna regla del nivel coincide. Una ventana existente y sin órdenes de cierta clase produce 0. Una ventana ausente produce `None` para sus recuentos.

```python
from rtslab.analysis.strategy import classify, features
from rtslab.analysis.strategy_rules import DEFAULT_THRESHOLDS, MILITARY_CLASSES
from tests.test_strategy import strategy_catalog

catalog = strategy_catalog()
orders = [
    {"kind": "building", "id": 32, "player": 1, "t_ms": 620_000, "seq": 0},
    {"kind": "unit", "id": 13, "player": 1, "t_ms": 650_000, "seq": 1, "amount": 5},
]
report = classify(
    orders, catalog, "ok",
    players=[{"player": 1, "civ": "Aland"}, {"player": 2, "civ": "Aland"}],
    age_arrivals={1: {"Feudal Age": 600_000}},
    map_name="Arabia", usable=True, investment=None, thresholds=None, duration_s=650,
)

def level(status, window, labels=(), evidence=()):
    return dict(status=status, window=window, labels=list(labels),
                evidence=list(evidence), execution="not_evaluated")

def support(rule_id, signal, value, threshold, t_s):
    return dict(rule_id=rule_id, signal=signal, value=value, threshold=threshold,
                t_s=t_s, supports="for", evidence="observed")

def label(rule_id):
    return dict(id=rule_id, rule_id=rule_id)

def signals(feudal_arrival_s, dark, feudal, castle, plan, *, opening_truncated=False):
    values = dict(feudal_arrival_s=feudal_arrival_s, castle_click_s=None, castle_arrival_s=None,
                  opening_window_truncated=opening_truncated, transition_window_truncated=False)
    for window, count in zip(("dark", "feudal", "castle", "plan"), (dark, feudal, castle, plan)):
        for line in MILITARY_CLASSES:
            values[f"{window}_{line}_count"] = count if line == "scout" or count is None else 0
    return values

plan_window = dict(from_s=0.0, to_s=650.0)
expected = {
    "algorithm_version": 3,
    "rules_version": 3,
    "catalog_id": "7/synthetic@abc123abc123/s3",
    "thresholds": dict(DEFAULT_THRESHOLDS),
    "context": dict(map_name="Arabia", map_class="land_open", game_type="1v1"),
    "participants": [
        dict(
            player=1, civ="Aland",
            opening=level("classified", dict(from_s=0.0, to_s=650.0), [label("opening.scouts")], [
                support("opening.scouts", "feudal_scout", 5, 2, 650.0),
                support("opening.scouts", "stable", True, True, 620.0),
            ]),
            transition=level("insufficient_signals", None),
            plan=level("classified", plan_window, [label("plan.early_aggression")], [
                support("plan.early_aggression", "military_opening", True, True, 650.0),
            ]),
            signals=signals(600.0, 0, 5, None, 5, opening_truncated=True),
        ),
        dict(
            player=2, civ="Aland",
            opening=level("insufficient_signals", None),
            transition=level("insufficient_signals", None),
            plan=level("insufficient_signals", plan_window),
            signals=signals(None, None, None, None, 0),
        ),
    ],
    "limits": [
        "civ_specific_rules_not_modelled", "investment_unavailable",
        "orders_not_execution", "unique_unit_by_castle_building",
    ],
}
assert report == expected
assert features(report, 1)["opening_scouts"] is True
assert features(report, 1)["opening_archers"] is False
assert features(report, 2)["opening_scouts"] is None
```

## SI-2 · Coherencia estratégica experimental

La hipótesis de trabajo es que las órdenes posteriores pueden sostener una lectura de S1 o sugerir un cambio de dirección. La taxonomía procede de S1 y de [competitive_glossary.md](../research/competitive_glossary.md). Se mantienen el algoritmo 5 y las reglas 4 de S1. La interpretación es estimada. Las órdenes son observadas y los recuentos por clase son reconstruidos.

### Qué se podía saber en T

Se usa la perspectiva propia, con partida completa y catálogo válido. Para cada apertura o transición `classified` o `mixed`, T es el extremo superior de `window`. SI-2 repite `strategy.classify` dos veces para ese jugador, con órdenes hasta T inclusive y los mismos umbrales, duración, mapa y civilización.

1. Mantiene las llegadas de la partida completa para aislar el efecto de las órdenes posteriores.
2. Conserva solo las llegadas observadas y los clics de edad hasta T inclusive. Recalcula las estimaciones con `age_estimate.estimate_arrivals` y usa la cota inferior de los intervalos acotados, como S1. Una llegada numérica sin evidencia observada impide confirmar la lectura.

Por ejemplo, con clic de Castle a los 1100 s y llegada observada a los 1200,001 s, la apertura termina en el clic. Al cierre solo se puede estimar esa llegada. Las señales de Archers son `reconstructed` en T y pasan a `observed` al incorporar la llegada posterior. Aunque la etiqueta sea idéntica, SI-2 se abstiene de emitir `shifted`. También se abstiene si una estimación basada en un clic posterior cambia la evidencia en el sentido inverso.

Se comparan estado, etiquetas, ventana y evidencia del nivel. Cuando S1 escoge el último clic de Castle conocido, un clic posterior puede cambiar incluso el diagnóstico de la apertura. Si la lectura del prefijo difiere, se registra `hypothesis_window_unstable` en los límites del informe. También se descarta una apertura cuyo cierre ya se desplazó respecto a un clic válido anterior dentro de Feudal. Es una abstención conservadora que puede depender de información posterior. No se atribuye ese conocimiento al jugador. El pivot requiere estabilidad en ambos extremos. El plan, el rival y el resultado quedan fuera de la lectura.

### Evidencia y seguimiento

- Los intervalos incluyen el inicio y excluyen el final. La evidencia de la hipótesis conserva las señales de S1 con `supports`, incluidas condiciones sin instante puntual. Las órdenes del seguimiento llevan `phase=follow`. Las cancelaciones posteriores no se descuentan de la serie de órdenes emitidas que leyó S1.
- Se exige una clase dominante única vinculada a la etiqueta y una raíz verificable en el catálogo. En una mezcla se sigue la clase dominante. Si hay boom, se prioriza su lectura económica y se puede seguir por separado la clase militar. Una tecnología sin órdenes que identifiquen la línea no basta. Un empate o una raíz incierta impiden afirmar continuidad.
- El seguimiento dura `coherence_follow_s` (300 s). Para una lectura militar se exigen `coherence_units_min` (4, de `transition_unit_min`) en la clase dominante del seguimiento si hay pedidos militares. Si la línea original alcanza el mínimo, se informa `continued` aunque otra clase tenga más órdenes. Para `shifted` o `changed` la original debe quedar por debajo del mínimo y la dominante debe alcanzarlo. Se verifican la disponibilidad y la raíz común de todas las unidades de la clase de destino, también en `new_line`. Una ventana vacía, incompleta o con cantidades desconocidas no demuestra un cese. El final debe quedar cubierto por la última orden propia válida y por la duración cuando se conoce. El límite de cobertura temporal es `follow_window_incomplete`.
- En Castle se reutiliza `strategy._switch` con dos segmentos alineados en T y recortados a las ventanas originales. Se compara la transición de 420 s con los 300 s posteriores. No se busca el cambio más fuerte de la partida. Para el pivot se compara `line_root` de la apertura con el de la transición desde la llegada a Castle hasta T2. Compartir raíz tampoco demuestra haber completado una mejora.
- El boom continúa si aún se ordenan aldeanos o TC. Una transición militar requiere pedidos militares suficientes para describir el seguimiento económico. Sin pedidos de aldeanos caben un commit, un all-in o una economía ya saturada. Los recursos y la intención quedan desconocidos.

### Capacidades descartadas

Las mejoras duplicarían `finding.line_upgrade_*` y `finding.counter_upgrade_late`. Las respuestas alternativas duplicarían `finding.counter_*` y necesitarían demostrar conocimiento de órdenes rivales (K3). Usar `plan.*`, incluidas las etiquetas de all-in y early aggression, introduciría información del resto de la partida en T. Las hipótesis espaciales de torres y castle drop dependen de gates cerrados.

### Alcance de la validación

[Los escenarios de SI-2](strategy_coherence.md) verifican comportamiento funcional determinista, abstención e invariancia. **La precisión estratégica no se ha medido.** SI-3 requiere evaluación ciega con expertos y partidas independientes, separación por jugador, acuerdo entre evaluadores, cobertura de las abstenciones y precisión por etiqueta. Los ejemplos sintéticos son material de desarrollo y no sirven como evaluación independiente.
