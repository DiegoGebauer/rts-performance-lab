# Strategic coherence · Base sintética para SI-3

Antes, S1 etiquetaba cada ventana. Ahora Match Review también compara esa lectura con las órdenes que siguen. Por ejemplo, tras Archers pueden aparecer Knights y luego volver los Archers. Ambos cambios quedan en contexto. El jugador puede revisar la secuencia sin que el Coach le atribuya un motivo.

## Escenarios y mensajes

Datos sintéticos de `tests/test_strategy_coherence.py`, catálogo de prueba de esquema 3, S1 5/4 y Review 12/11. Salvo indicación contraria, Feudal comienza a los 600 s, Castle a los 1200 s y la partida dura 2400 s. Una orden propia a los 2100 s cubre el seguimiento. Archers representa una orden de Archery Range a los 640 s y cuatro Archers a los 650 s. Boom representa dos TC adicionales y un Villager en la ventana de Castle. Todas las cantidades corresponden a órdenes.

La tabla muestra el mensaje breve de cada hallazgo individual. El panel selecciona hasta tres por partida. Las comprobaciones usan el prefijo `finding.coherence_`.

| Antes · lectura de S1 | Órdenes posteriores | Después · comprobación, outcome y estado | Mensaje breve en inglés |
| --- | --- | --- | --- |
| Archers | 4 Crossbowmen a los 1200 s | opening · continued · clear | The record shows more orders for Archers. |
| Archers | 6 Archers y 7 Knights a los 1300 s | opening · continued · clear | The record shows more orders for Archers. |
| Archers | 5 Knights sin Archers a los 1300 s | opening · shifted · clear | Orders shifted from Archers to Knights. |
| Archers | Boom sin pedidos militares | opening · ceased · flagged | No military orders follow the Archers reading in this window. |
| Crossbows | 4 Archers a los 1620 s | transition · continued · clear | The record shows more orders for Archers. |
| Knights | 4 Archers a los 1700 s | transition · changed · clear | Orders shifted from Knights to Archers. |
| Knights | Solo un Villager a los 1700 s | transition · ceased · flagged | No military orders follow the Knights reading in this window. |
| Boom | Un TC o un Villager a los 1700 s | economy · continued · clear | Expansion orders continued. |
| Boom | Solo un Stable a los 1800 s | economy · ceased · flagged | No further Villager or Town Center orders appear in this window. |
| Knights | 4 Archers sin Villagers | economy · ceased · clear | Military orders continued without Villager orders. |
| Crossbows | 4 Archers y un Villager | economy · continued · clear | Villager and military orders continued. |
| Archers | Crossbows en Castle | pivot · same_line · clear | Both windows show orders from the same line (Archers). |
| Archers | Knights en Castle | pivot · new_line · clear | Orders shifted from Archers to Knights. |
| Archers | Boom en Castle | pivot · economic_path · clear | Town Center orders suggest a possible boom after Archers. |
| Archers y 6 Champi | 4 Champi en cada ventana posterior | opening y transition · continued · clear | The record shows more orders for Champi. |

En apertura y seguimiento de la transición, si la línea de origen alcanza el mínimo de cuatro unidades ordenadas, se informa `continued` aunque otra clase la supere. Las órdenes de la otra clase aparecen como evidencia en contra. Un empate en el primer puesto impide decidir. Para declarar un cambio se exige una clase dominante verificable que alcance el mínimo mientras la de origen queda por debajo.

En el caso militar sin pedidos de Villagers, el detalle indica “These orders may reflect a military commitment (possibly an all-in) or an already saturated economy. The record cannot confirm your intent.” El resultado de la partida queda fuera de la interpretación.

## Cuándo no aparece una tarjeta

| Caso | Comprobación | Salida |
| --- | --- | --- |
| Fast Castle y Archers en conflicto | opening | insufficient |
| Solo 3 unidades militares, cantidad desconocida o ventana vacía | opening | insufficient |
| Islands, civilización desconocida o partida incompleta | Todas | insufficient |
| Fin o última orden válida antes de 1500 s | opening | insufficient · follow_window_incomplete |
| Línea sin disponibilidad verificable | opening | insufficient · coherence_line_unverified |
| Boom sin transición militar | transition | no_opportunity |
| Dos Archers, clics a 900 y 1250 s, llegada a 1450 s | opening y pivot | insufficient · hypothesis_window_unstable |

## Reproducción y límites

Con `PYTHONPATH=src`, ejecutar `python -X utf8 -m unittest tests.test_strategy_coherence`. La semilla 20261219 genera 60 secuencias con llegadas y clics antes y después del cierre para comparar la hipótesis y las señales a T con las de la partida completa. Las pruebas metamórficas cambian una condición de entrada y comprueban qué debe permanecer igual. Cubren sufijos temporales, órdenes simultáneas, perspectiva simétrica, rival, plan y resultado. Los clics repetidos se prueban por separado.

Las pruebas de integración contrastan las selecciones del Coach con sus fixtures sintéticos anteriores y comparan el informe agregado de Player Performance con y sin las nuevas comprobaciones. `web/lib/coherence.test.ts` verifica selección, ventanas, las cinco partes del detalle y vocabulario. Estos controles validan el funcionamiento. La utilidad competitiva y la precisión quedan pendientes de revisión independiente en SI-3.

## Validación visual (2026-12-19)

`scripts/make_coherence_fixtures.py` genera `web/e2e/coherence-fixtures.json` con el propio motor a partir de los escenarios sintéticos de este documento (continuidad, cambio, híbrida, interrupción, evidencia insuficiente y abstención por ventana inestable). `web/e2e/coherence.spec.ts` los recorre en escritorio (1440×900) y móvil (390×844): comprobaciones de texto, detalle desplegable con teclado, intervalo en la línea de tiempo, enlace «View on map» con `from`/`to` iguales y ausencia de duplicados. Las capturas se escriben en `web/test-results/si2-coherence/` (ignorada por Git; Playwright la vuelve a crear en cada ejecución). Sin datos privados.

Cuando ninguna comprobación de coherencia pudo seguir la hipótesis (`insufficient` en alguna y el resto `insufficient` o `no_opportunity`), la lectura de estrategia muestra una nota neutra: «Strategic coherence was not evaluated … neither a positive nor a negative result». Si alguna comprobación llegó a un resultado, favorable o no, la nota no aparece.
