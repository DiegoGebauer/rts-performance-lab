# Coach y Civilization Intelligence (CI-0, CI-1a)

`review(facts, *, thresholds=None)` proyecta un informe determinista de solo lectura. Coach 8 devuelve `review_algorithm_version=8` y `review_rules_version=8`. La API adapta el análisis guardado y calcula el informe al leer con el catálogo de la build. El contrato HTTP es 8 y los análisis guardados conservan su formato 3 y su firma.

## Entradas y evidencia

- `players` contiene `player`, `civ` y `team`. `me` identifica al participante evaluado. `ages` e `idle_tc` se indexan por participante. `orders` usa filas de I1 con `t_ms` y los demás tiempos de entrada y salida están en segundos.
- `complete` indica que se puede usar el historial de órdenes para evaluar ausencias. La API lo toma de la completitud y de la validación de cabecera. Los llamadores que omiten el campo proporcionan el historial completo al pasar `orders`. Una lista vacía explícita representa un historial sin órdenes.
- Los clics, llegadas y órdenes tienen evidencia `observed`. Idle TC, el valor nominal de I1, S1, las hipótesis de counters y la exposición a efectos descritos tienen evidencia `estimated`. Los TC-s suman el tiempo ocioso estimado de los centros de la ciudad. En Castle, la comparación de Idle TC usa segundos por TC.
- Una orden registra una intención. Los hallazgos de ausencia se refieren al historial registrado. El replay carece del estado requerido para determinar unidades producidas, mejoras completadas, ataques, bajas, gasto efectivo o causas del resultado.
- `insufficient` indica que faltan órdenes y tiempos de edad para todos los participantes. Con alguna de esas señales, `limited` indica que falta S1, I1 o un catálogo K1 válido de esquema 3 o superior. `ready` indica disponibilidad de las tres fuentes. Los datos desconocidos se comunican con `null` o desactivan las condiciones que los requieren.

El duelo exige dos participantes con equipos compatibles y `duel_confirmed=true`. Un par identificado en equipos compatibles también admite la comparación de clics. Esta comparación exige dos lecturas S1 `classified` de la misma familia. Fast Castle y Drush FC comparten familia, al igual que MAA y Militia Line.

Una línea domina cuando su cantidad de unidades militares pedidas supera la de cualquier otra línea del tramo. Se suma `amount` y se usa la raíz del árbol, agrupada por la línea genérica cuando está curada. Aldeanos, otras unidades económicas y apoyo quedan fuera. Los empates y las órdenes unitarias indeterminadas impiden establecer dominancia. Un tramo empieza con la llegada a la edad, o al inicio para Dark cuando puede situarse allí, y termina en la llegada siguiente o al finalizar la partida. Si solo consta el clic siguiente, se usa como límite conservador. Las ventanas excluyen su extremo final.

## Reglas

Cada hallazgo lleva un `id`, `type`, `evidence`, `sources`, `section`, `players`, `t_s`, `params`, `verdict` y `theme`. Los veredictos `strength` e `improvement` se refieren a `me`. Los nombres y tiempos que justifican los hallazgos viajan en los parámetros.

| ID | Tipo, fuentes y tema | Condición, veredicto y evidencia del caso |
|---|---|---|
| `finding.age_timing` | fact · métricas · timing | Al menos un clic o una llegada conocidos. Conserva `age`, `click_s` y `arrival_s`. Contexto. |
| `finding.age_followthrough` | fact · métricas, catálogo · timing | Para el usuario y cada llegada de Feudal a Imperial en una partida completa. Busca la primera orden registrada de esa edad e incluye Town Center desde Castle. Excluye avances, aldeanos y casas. Una orden de edad desconocida anterior al primer uso identificable deja el caso sin evaluar. Fortaleza hasta 45 s en Castle o Imperial (hacerlo en Feudal es lo habitual). Mejora desde 120 s, o cuando transcurrieron al menos 120 s sin uso identificable y el historial se pudo clasificar. Conserva llegada, espera, tiempo transcurrido, primera orden y espera del rival si consta. |
| `finding.age_window` | difference · métricas, catálogo · timing | En un duelo con llegadas separadas por al menos 60 s, examina las órdenes de quien llegó primero. Fortaleza si el usuario fue primero y pidió unidades militares o mejoras militares de esa edad. Expansión con Town Centers es contexto. Una ventana de Castle o Imperial clasificable de al menos 90 s sin esas acciones es mejora para quien llegó primero; en Feudal no se señala. Si llegó primero el rival, la ventana es contexto. Incluye límites, diferencia y hasta cuatro órdenes. |
| `finding.age_click_gap` | difference · métricas, S1 · timing | Con aperturas comparables y al menos 30 s de diferencia, cuenta aldeanos pedidos estrictamente antes de cada clic. Fortaleza si el usuario clicó antes con al menos tantos aldeanos. Mejora si clicó después con igual o menor cantidad. Los demás casos son contexto. Los tiempos y cantidades siguen el orden de `players`. Imperial queda como hecho de detalle. |
| `finding.line_upgrade_not_ordered` | fact · métricas, catálogo · upgrades | Mejora para la línea dominante del usuario con al menos seis unidades pedidas y 180 s de tramo. Busca tecnologías disponibles, con edad alcanzada y requisito conocido, ausentes del historial completo. Examina primero el siguiente paso de la línea y después las mejoras clave. Emite una vez por línea y devuelve hasta tres entradas con `tech_id`, `tech_name` y `unlock_age`. |
| `finding.line_upgrade_on_time` | fact · métricas, catálogo · upgrades | Fortaleza si una mejora de la línea dominante se pidió dentro de los 90 s desde la llegada a su edad de desbloqueo y se pidieron al menos seis unidades de la línea. Una por línea. Incluye edad, tecnología, hora de la orden y diferencia respecto de la llegada. |
| `finding.line_upgrade_late` | fact · métricas, catálogo · upgrades | Mejora si la primera orden de una tecnología de la línea llegó más de 300 s después de que la línea acumulara el mínimo y el árbol permitiera pedirla. Exige al menos otras seis unidades de esa línea en el intervalo. Una por línea, la de mayor cantidad adicional. |
| `finding.line_upgrade_not_ordered` / `finding.line_upgrade_on_time` con `scope = counter_progression` (Coach 9, experimental) | fact · métricas, catálogo · upgrades | Progresión de la línea de counter del usuario frente a una línea rival, solo para **Knight → Spearman** y **Archer → Skirmisher** (`PROGRESSION_FOCUS`). Se evalúa cuando el matchup es `answered`, `late`, `already_ordered` o `composition`: haber ordenado el counter antes de la amenaza no la suprime, porque las unidades se acumulan desde el principio de la partida. Con al menos seis unidades de la línea de counter y las mismas condiciones de edad, requisito y árbol que las reglas de línea dominante: una mejora ordenada a tiempo es fortaleza (`line_upgrade_on_time`); una mejora disponible y sin orden registrada es **contexto con ventana** (`line_upgrade_not_ordered`, veredicto `context`), un Key moment to review desde `max(inicio de edad, threat_s)` con un máximo de `review_window_max_s`. Los `params` añaden `scope`, `opposing_line`, `matchup_status` y `focus_line`. Si el mismo `id` y línea ya salió de la línea dominante, prevalece ese. No cuenta en `checks`. |
| `finding.counter_upgrade_late` (Coach 10, experimental) | fact · métricas, catálogo · upgrades | Solo Knight → Spearman (Pikeman) y Archer → Skirmisher (Fletching), con el matchup `answered`, `late`, `already_ordered` o `composition` y al menos seis unidades de la línea de counter acumuladas, **incluidas las anteriores a la amenaza**. Mide desde `relevant = max(inicio de la presión, instante en que la línea acumula el mínimo, llegada a la edad que desbloquea la mejora, requisitos)`: el tiempo anterior a la disponibilidad no se penaliza. Si la primera orden de la mejora llega más de `counter_response_late_s` (180 s, criterio experimental) después, es **contexto con ventana** `(relevant, orden)` acotada a `review_window_max_s`: un Key moment to review, nunca un error confirmado. No exige unidades nuevas durante la espera. No se emite si `line_upgrade_late`, `line_upgrade_on_time` o `line_upgrade_not_ordered` ya cubren esa mejora, y como mucho uno por jugador y línea rival. Los `params` no incluyen `threat_s` (usan `pressure_s`) para que la web abra el intervalo en `start_s`. Sí cuenta en `checks` (veredicto `context`). |
| `finding.counter_check` | hypothesis · métricas, catálogo · matchup | Fortaleza del usuario para una línea rival evaluada con estado `answered`. Las coincidencias restantes quedan en contexto. La comprobación del rival conserva su lectura por edad y la agrupación por líneas, raíz y opción. |
| `finding.counter_option` | hypothesis · métricas, catálogo · matchup | Mejora para `not_ordered`. También da contexto para `already_ordered`, con los recuentos y tiempos de las órdenes previas. |
| `finding.counter_late` | hypothesis · métricas, catálogo · matchup | Mejora si la primera orden de respuesta llegó más de 180 s después de `ready_s`. Incluye el desfase y las órdenes registradas en la ventana. |
| `finding.early_military_gap` | difference · métricas · military | Dos llegadas a Feudal y dos primeras órdenes de unidades militares separadas por al menos 90 s en un duelo. Mejora solo si el usuario ordenó después, no pasó de Feudal y su lectura de apertura no es de la familia Fast Castle: en partidas largas suele ser otra apertura. Los demás casos son contexto. Incluye tiempos y nombres en el orden de `players`. |
| `finding.villager_production_gap` | estimate · métricas · economy | Mejora si el Idle TC comparable del usuario supera 90 s o supera al rival por al menos 45 s. Incluye la edad y, cuando sustenta la regla, la estimación del rival. |
| `finding.villager_production_steady` | estimate · métricas · economy | Fortaleza con Feudal alcanzada e Idle TC comparable de Dark y Feudal de hasta 30 s en cada edad. Conserva ambas estimaciones por edad y las del rival cuando las dos están disponibles. |
| `finding.civ_edge` | fact · métricas, catálogo · civ | Contexto para ambos participantes de un duelo, o para el usuario en los demás casos. Combina efectos de combate descritos con órdenes a las que corresponde su valor por edad. Hasta dos efectos por participante, según la cantidad pedida. |
| `finding.civ_edge_unused` | fact · métricas, catálogo · civ | Contexto para el usuario. Un efecto de combate con objetivo accesible en una edad alcanzada, sin órdenes de sus unidades y con al menos seis órdenes de otras unidades militares contadas por cantidad. Incluye los nombres accesibles y la cantidad de otras unidades pedidas. |
| `finding.upgrade_denied` | fact · métricas, catálogo · civ | Contexto para una línea dominante con al menos seis unidades pedidas y alguna mejora clave con estado `not_available`. Hasta una línea por participante, con los nombres de las mejoras. |
| `finding.strategy_read` | hypothesis · S1 · timing | Contexto con estados y etiquetas experimentales de apertura, transición y plan. |
| `finding.feudal_military_investment_gap` | difference · I1, métricas · economy | Contexto de duelo con Feudal observada en ambos, ante una diferencia nominal militar de al menos 200 o de proporción de al menos 0,20. Si la cobertura es parcial, se requieren totales positivos de Feudal en ambos. |
| `finding.investment_overview` | estimate · I1 · economy | Contexto de duelo con cobertura completa. Selecciona el recurso con la mayor diferencia nominal si alcanza 200. |

Las mejoras clave de `counters.py` llevan estado `hypothesis`. Se consultan por nombre exacto y se omiten cuando el catálogo carece de una coincidencia única. El siguiente paso usa la ruta y su tecnología registrados en K1. Los counters también son hipótesis curadas. El árbol verifica elegibilidad y las órdenes permiten comparar lo intentado.

## Umbrales

Todos los valores son hipótesis sin validación competitiva, expresados en segundos salvo donde se indica. `thresholds` admite sobrescribir claves conocidas con valores positivos finitos.

| Umbral | Valor |
|---|---:|
| `age_gap_min_s` | 30 |
| `age_use_fast_s` | 45 |
| `age_use_slow_s` | 120 |
| `age_window_min_s` | 60 |
| `age_window_idle_min_s` | 90 |
| `line_units_min` | 6 unidades pedidas |
| `line_upgrade_age_min_s` | 180 |
| `upgrade_on_time_s` | 90 |
| `counter_threat_units_min` | 6 unidades pedidas |
| `counter_response_late_s` | 180 |
| `upgrade_late_s` | 300 |
| `early_military_gap_s` | 90 |
| `idle_tc_high_s` | 90 |
| `idle_tc_gap_min_s` | 45 |
| `idle_tc_low_s` | 30 |
| `feudal_military_amount_gap_min` | 200 recursos nominales |
| `feudal_military_share_gap_min` | 0,20 |
| `investment_gap_min` | 200 recursos nominales |
| `review_window_max_s` | 600 |

## Ventanas de órdenes y cobertura por regla

En un duelo con historial completo, árbol y civilización conocidos, `matchups` usa la primera ventana rival de cada línea dominante que alcanza seis unidades y tiene opciones curadas. Para el rival, una llegada de CAL-1 aporta su cota inferior al corte de ventana. `threat_s` es la hora de la orden que alcanza el mínimo. `ready_s` es el mayor entre ese tiempo y el primer acceso según el árbol y la edad. La investigación que requiera la opción no retrasa `ready_s`: ordenarla es parte de la respuesta. `threat_units` es el recuento en `threat_s`; `opposing_units`, el de toda la ventana. El replay da tiempos de órdenes y se desconoce cuándo el jugador obtuvo información sobre el ejército rival.

Para el jugador, el acceso usa la llegada observada o la cota superior de CAL-1. Una cota que interviene en la lectura activa `age_basis=estimated`. Cuenta como respuesta una unidad de las opciones o de su raíz. La fortaleza exige además que la opción ya fuera accesible al pedirla. Si ya se había ordenado antes de `threat_s`, el estado es `already_ordered`. Una línea propia dominante que ya cubre la rival queda en `composition`, también si después hubo una orden de counter fuera de plazo. La primera orden desde el umbral se clasifica como `answered` hasta 180 s desde `ready_s` y `late` por encima. Sin respuesta, 180 s bastan para `not_ordered` y un margen menor da `too_short`. Las lagunas de historial, edad, acceso o cantidades necesarias dan `unknown`.

Para una mejora de línea ordenada, `relevant_s` toma el máximo entre la orden que alcanza el mínimo acumulado de la línea, la llegada a su edad de desbloqueo y las órdenes de las tecnologías requeridas. Si falta una señal necesaria, la regla se abstiene. El recuento de uso adicional excluye las órdenes en los extremos del intervalo. Una llegada estimada da evidencia estimada al hallazgo.

`instead` resume hasta cuatro nombres de unidad por cantidad, hasta cuatro nombres de tecnologías y el número de órdenes de Town Center. Para counters empieza en `ready_s` y termina en la respuesta o a los 600 s, limitado por la duración de la partida. En `age_window` resume su propia ventana. Match Review permite enfocar el intervalo de un hallazgo o hábito en Key moments. Con el mapa visible, el control de tiempo salta al inicio.

`checks` registra los pares de regla y veredicto personales. Una regla aparece como `flagged` si existe el hallazgo correspondiente, `clear` si se pudo comprobar y no salió, `insufficient` si faltan datos para juzgar, y `no_opportunity` si no se dio la situación. Con varias observaciones se conserva el estado de mayor prioridad en ese orden. Las tres reglas de respuesta comparten denominador (`answered`, `late` y `not_ordered`); no haber ordenado una mejora de línea cuenta como comprobado en «a tiempo». Player Performance 2 calcula la frecuencia de cada hábito sobre `flagged + clear`. Exige cinco partidas evaluables, tres hallazgos y una frecuencia de al menos 15 %. Las tendencias también usan las partidas evaluables de cada regla.

## Selección y práctica

La prioridad ordinal global empieza en 1. Los hechos observados preceden a las estimaciones y estas a las hipótesis. Sigue la magnitud relativa al umbral, limitada a 3. Para los empates cuentan la relación con el usuario, la posibilidad de recomendar una acción, el menor tiempo conocido, el identificador y los participantes. Las recomendaciones heredan la evidencia y la magnitud del hallazgo.

`strengths` e `improvements` referencian hasta dos fortalezas y tres mejoras, respectivamente. `strategic` referencia hasta cuatro contextos procedentes de efectos de civ, mejoras denegadas, ventanas de edad, diferencias en primera orden militar, counters observados como órdenes e inversión militar en Feudal (la inversión por recurso queda solo como detalle). Cada lista elige primero un hallazgo por tema y luego completa plazas sin repetir regla. Dentro de la lista seleccionada se conserva el orden de prioridad. Una ventana de edad prevalece sobre la comparación de clics y el uso de la misma edad que competirían en esa lista.

`practice` referencia hasta dos `recommendation.practice_habit` provenientes de las mejoras seleccionadas, con hábitos distintos. Las recomendaciones llevan `verdict=context`, conservan `finding_id` y `finding_players`, e incluyen datos del caso como edad, línea, nombre de mejora y opciones. Los hábitos son `queue_age_action`, `use_age_window`, `match_upgrade_with_line`, `prepare_counter`, `keep_tc_queue` en Dark o Feudal, `scout_first_military` y `plan_age_click`. Las entradas `recommendation.review_window` siguen disponibles en `findings` con `t_start` y `t_end` para la revisión histórica. Sin identidad se vacían fortalezas, mejoras y práctica. El estado `insufficient` deja las cuatro listas vacías.

## CI-0 y límites

CI-1a amplía esta gramática y la integra en un modelo de efectos con estado y fuentes: [ci1_effects.md](ci1_effects.md).

CI-0 (`CIV_EFFECTS_VERSION=1`) lee `Catalog.civ_text(civ)` en esquema 4 y usa `knowledge.bonuses.lines()` para extraer viñetas de civilización y equipo. Las secciones de unidades y tecnologías únicas se excluyen del recuento. La gramática reconoce armadura melee o pierce, ataque, HP, alcance, velocidad de ataque, movimiento o entrenamiento y descuentos opcionalmente ligados a un recurso. La armadura doble da dos efectos y cuenta como una sola viñeta interpretada.

Los objetivos son nombres exactos o plurales inequívocos, líneas del árbol, clases de armadura y grupos por edificio de entrenamiento (`Foot Archers` excluye la clase de los skirmishers). La resolución se hace con el árbol de la civilización. Una lista con un nombre ambiguo o irresoluble queda sin interpretar. Un escalar sin edad expresa el mismo valor para cada edad. Con “in” el valor se aplica a las edades enumeradas y con “starting in” desde la edad indicada. Una serie requiere una correspondencia completa con las edades expresadas. Los descuentos conservan signo negativo y recurso. “vs.” se conserva como condición y queda fuera de los hallazgos de combate general, al igual que los efectos de entrenamiento y coste.

`effects(civ, catalog)` devuelve efectos, total de viñetas y viñetas interpretadas. Cada efecto conserva objetivo, unidades, ámbito, clase de daño, valores por edad, texto original y estado `described`. `value_at(effect, age)` devuelve el valor de esa edad o `None`. Cuando un efecto tiene distintos valores durante la partida, `civ_edge` usa el valor asociado al mayor total de órdenes y registra la primera edad con órdenes de ese grupo. El ámbito de equipo se refiere a la descripción de la civ incluida en el informe. CI-0 carece de validación en partida y sus efectos quedan fuera de I1 y de las métricas.

Con esquema 4, `civ_effects_described_only` expresa el origen textual y `civ_effects_partial` indica que al menos una viñeta de las civs presentes quedó sin interpretar. Con esquema 3 rige `civ_specific_rules_not_modelled` y siguen disponibles las reglas de árbol. `catalog_unavailable`, `strategy_unavailable`, `investment_unavailable`, `investment_partial_coverage` e `idle_tc_not_comparable` indican cobertura ausente o parcial. `orders_not_execution` acompaña todo informe.

Las pruebas de `tests/test_review.py` y `tests/test_civ_effects.py` reproducen reglas y gramática con catálogos sintéticos. `api/tests/test_review.py` comprueba la paridad HTTP y la lectura de análisis guardados.

## Ensayo de ruido (2026-12-14)

58 informes de 30 partidas profesionales públicas (SAGE, 67.2), con el catálogo 188329 y la llegada a edad aproximada como clic más tiempo base. Mide cuántas veces salta cada regla, no su acierto. Tras ajustar, 44 informes quedan sin nada que mejorar; las mejoras restantes son 5 de upgrades ausentes, 5 de counters, 3 de Idle TC, 2 de uso de edad y 1 de primera unidad militar. La fortaleza más frecuente es el uso rápido de Castle (32 apariciones destacadas), esperable en ese nivel.
## Coach 6 (2026-12-15)

Coach 6 conserva los ids y el significado de las reglas de Coach 5 y añade parámetros **aditivos**. Integra Civilization Intelligence sin cuantificar combate.
- **Disponibilidad corregida:** el acceso a unidades y técnicas usa `knowledge.availability` (`resolve`, `unlock_age`). Los pasos de mejora sin regla y las claves variantes ahora cuentan: en 188329, 1323 pasos de mejora tienen edad de desbloqueo conocida frente a 1175 antes (las 56 civilizaciones ganan alguno). Una disponibilidad `unknown` sigue sin generar hallazgo.
- **Efectos ampliados:** `civ_edge`, `civ_edge_unused` y los efectos de `counter_option` usan `effects_extended` (la gramática de CI-1a). Efectos de combate utilizables: 31 frente a 27 y 27 civilizaciones con alguno frente a 25. La ganancia es modesta porque la mayoría de las líneas nuevas son condicionales («vs.»), de coste o de visión. El HP plano por edad («+5/10/15 HP») sigue fuera.
- **`finding.age_window`:** cuando el usuario llegó primero y no hubo acciones militares (la mejora de siempre), añade `tree_options`: hasta cuatro unidades militares accesibles por el árbol que no ordenó, con sus efectos de civilización descritos. Es una alternativa compatible con el árbol, no una recomendación de composición.
- **`finding.civ_edge` del rival:** si la bonificación es de armadura melee o pierce, `opposes_your_line_damage` indica si coincide con la clase de ataque principal de la línea dominante del usuario (`true`, `false`, `null` si es ambigua). Solo enuncia la relación; no estima diferencias de daño.
- **Abstención:** el límite `combat_advantage_not_quantified` acompaña los informes con hallazgos de civilización o de counters. El Coach no importa `combat_facts` ni `declared_effects`, y ningún parámetro de hallazgo lleva `hits`, `dps`, `win`, `kills` ni `casualties`. `params.damage` sigue siendo la clase de armadura del efecto (`melee` o `pierce`) y no una cantidad de daño: las pruebas lo verifican.
- **No re-medido:** el ensayo de ruido de Coach 5 fue un script puntual que no se conservó; no se repitió con Coach 6. Reconstruirlo exige rearmar el análisis de las 30 partidas.

## CAL-1: llegadas estimadas y evaluación reproducible (2026-12-16)

CAL-1 introdujo Review 7, Strategy 5 e Idle TC 3. La firma cambió entonces por Idle TC. En Coach 8 cambia el contrato HTTP. La composición sigue leyendo los análisis guardados con la firma vigente.

**Llegadas estimadas** (`analysis/age_estimate.py`). Sin mensaje de llegada, el clic de avance da un intervalo: cota inferior `primer clic + nominal / (bonificación × 1,02)` y superior `último clic + nominal + 90 s`. Estados `bounded`, `possibly_not_reached` y `not_reached`; solo `bounded` se usa. Una civilización desconocida aplica la bonificación mayor. Las bonificaciones de Malay y Persians salen del catálogo y no están verificadas en el juego. Las cancelaciones no son entrada.

**Dónde se usan.**
- Idle TC: la cota inferior separa las edades y la investigación vacía la cola modelada desde el último clic. Las filas llevan `issues`, no son comparables con el rival y solo evalúan el umbral absoluto (`age_boundary="estimated"`). Una fila por encima de la cota física (con la investigación de la edad siguiente, si se alcanzó) queda sin valor.
- Strategy: evidencia `reconstructed`, límite `age_arrivals_estimated`, señales de tiempo sin valor; una cuota militar desconocida no basta para `plan.early_aggression`.
- `finding.age_timing`: `arrival_est_s` y `arrival_basis="estimated"`, con evidencia `estimated`. `arrival_s` sigue siendo solo observado.
- Las reglas de seguimiento de edad, ventana de edad, mejora ausente o a tiempo y primera orden militar siguen requiriendo las llegadas observadas que correspondan. Coach 8 usa CAL-1 en las comprobaciones nuevas de respuesta y de mejora tardía.

**Procedimiento de evaluación 3** (`scripts/coach_eval.py`, solo lectura sobre un almacén temporal):
1. Ingerir las grabaciones autorizadas en un almacén temporal nuevo y fijar la identidad.
2. `run --store … --catalog-dir … --label … --out …` (con `--exclude-file` para las partidas reservadas).
3. `compare --a baseline --b candidata`: cobertura, hallazgos que aparecen o desaparecen y cambios en partidas con todas las llegadas (regresión).
4. `age-estimates`: error e intervalo del estimador sobre llegadas conocidas, con partición temporal y clics huérfanos.
5. `run --hide-arrivals` y `compare --agreement` (solo en partidas con llegadas). **No recalcula el Idle TC**, que se calcula al ingerir: para validarlo hay que reanalizar las grabaciones sin los mensajes en otro almacén temporal.

`run` conserva `checks`, `matchups` y los tiempos y parámetros de fortalezas y mejoras. `report` imprime los agregados de comprobaciones por regla y los matchups por estado. Los invariantes comprueban la correspondencia de `flagged` con los hallazgos y los umbrales de tiempo y cantidad. `compare` admite ejecuciones del procedimiento 2 y avisa de la diferencia de versión. Las ejecuciones se guardan fuera del repositorio junto con el baseline.

La frecuencia de un hallazgo no mide precisión ni utilidad, y el acuerdo con la versión observada no es exactitud.

**Límites.** Evaluado en local con partidas de un solo jugador, ya expuestas al diseño: no es evaluación independiente y sus cifras no se publican. La estimación puede sobrestimar el Idle TC si hubo cola antes del avance. Un clic cancelado sin reintento puede darse por alcanzado. La cuota militar e Investment siguen sin usar estimaciones. Los scripts de validación con SAGE no contemplan una fila de Idle TC sin valor.

## Coach 9: progresión de counters (2026-12-17, experimental)

Reutiliza los estados de matchup, las reglas de mejoras de línea y todos los umbrales de Coach 8; no añade identificadores, umbrales ni campos de contrato. Distingue, con lo que ya existe: counter seleccionado (`counter_check`, `already_ordered`, `composition`), counter a tiempo o tarde (`counter_check` fortaleza, `counter_late`), mejora ordenada (`line_upgrade_on_time` con `scope = counter_progression`), ventana que merece revisión (`line_upgrade_not_ordered` con `scope = counter_progression` y veredicto `context`) e información insuficiente (sin hallazgo: el matchup queda `unknown`, o falta historial completo, cantidades, edad o requisito). Solo órdenes: no se afirma producción, mejoras completadas, bajas, recursos ni resultados de combate. Los dos escenarios son hipótesis curadas sin validación competitiva, y no se generaliza desde una sola partida. `REVIEW_ALGORITHM_VERSION = 9`; `REVIEW_RULES_VERSION = 8`.

## Coach 10: Late Counter Upgrade (2026-12-18, experimental)

Cierra el hueco diagnosticado en [coach_9_diagnostico.md](tasks/coach_9_diagnostico.md): una mejora de la línea de counter ordenada tarde respecto a la presión, aunque las unidades se ordenaran antes. Reutiliza la progresión de Coach 9 y el umbral `counter_response_late_s`; no añade umbrales. Redacción no causal: habla de órdenes y de disponibilidad en el árbol, no de unidades presentes, completadas ni de combates, y propone una alternativa concreta (ordenar la mejora en cuanto esté disponible y ambas líneas alcancen sus umbrales). `REVIEW_ALGORITHM_VERSION = 10`; `REVIEW_RULES_VERSION = 9`. El contrato HTTP sigue en 8: solo se amplía el enum `verdict` de `ReviewCheck` con `context`. Los momentos de revisión (`context`) no cuentan como hábito ni como cobertura en Rendimiento del jugador. Pruebas: las 12 variantes del diagnóstico (`scripts/coach9_progression_repro.py`) como tabla de regresión.

## Core KPI 2: denominador de Idle por TC (2026-12-20)

La regla `finding.villager_production_gap` y las demás que leen Idle TC usan, en Castle, el Idle por TC. Hasta Review 10 el denominador era `n_tcs`, el total de partida: un 2.º TC que aparecía después de Castle reducía a la mitad el umbral efectivo. Desde el algoritmo 11 es `max(tc_equivalent, 1)`, con `tc_equivalent` = TC-segundos activos desde la primera orden de cada TC entre la duración de la edad. Si falta (análisis con Idle TC v3), conserva `n_tcs`; si faltan ambos, la comprobación queda `insufficient`. **Ningún umbral cambia** (`DEFAULT_THRESHOLDS` idéntico) ni ningún texto. La comparabilidad con el rival se evalúa por edad con `n_tcs_identified`. Un TC identificado por órdenes no es un edificio construido ni activo. Detalle: `docs/tasks/core_kpi_2.md`.

## Strategic coherence · Review 12, reglas 11

La selección `coherence` reúne hasta tres prioridades propias, una por comprobación, primero los casos con ventana de revisión. Se añade tras ordenar las demás secciones para conservar sus prioridades. Cada hallazgo es una hipótesis experimental con tema `coherence`, evidencia `estimated` y veredicto `context`. No alimenta recomendaciones, práctica ni hábitos de Player Performance.

| Comprobación | Seguimiento claro | Cuándo se abre una ventana de revisión |
| --- | --- | --- |
| `finding.coherence_opening` | Misma línea o cambio de clase dominante | Cese de órdenes militares |
| `finding.coherence_transition` | Continuidad o cambio de clase tras Castle | Cese de órdenes militares |
| `finding.coherence_economy` | Continuidad de expansión o lectura de aldeanos con pedidos militares | Solo si tras boom cesan tanto los aldeanos como los TC |
| `finding.coherence_pivot` | Misma raíz, nueva raíz o trayectoria económica | Nunca |

Una lectura `clear` también genera un hallazgo. Solo `flagged` lleva `params.review`, que comparte la selección de intervalo del timeline y Tactical Map. `insufficient` y `no_opportunity` quedan en cobertura sin tarjeta. Los límites de abstención se conservan en `Review.limits`. Véanse [integridad temporal](strategy_engine.md#si-2--coherencia-estratégica-experimental) y [escenarios sintéticos](strategy_coherence.md).
