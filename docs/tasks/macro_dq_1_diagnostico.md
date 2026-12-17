# Macro & Data Quality 1: Town Centers por edad en Idle TC (diagnóstico)

Fecha: 2026-12-19. Skills: aoe2-replay-analytics, aoe2-game-state, aoe2-data-validation. Reproducción sintética: `scripts/idle_tc_tc_count_repro.py` (no lee grabaciones ni datos privados). **El algoritmo no se modifica en este bloque.**

## Qué ocurre
`n_tcs` de cada fila de Idle TC es el número de Town Centers que recibieron órdenes de aldeanos **en toda la partida** (`len(ids)` en `metrics.idle_tc`), copiado a todas las edades. La interfaz lo mostraba por edad, y por eso aparecía el mismo total desde Dark Age.

## Reproducción (sintética)
Un TC con aldeanos durante toda la partida (A) frente a lo mismo con un 2.º TC cuya primera orden de aldeanos llega en Castle (B):

| Edad | A: n_tcs / idle_s / cota física | B: n_tcs / idle_s / cota física |
|---|---|---|
| Dark | 1 / 0,0 / 600 | **2** / 0,0 / **1200** |
| Feudal | 1 / 0,0 / 600 | **2** / 0,0 / **1200** |
| Castle | 1 / 0,0 / 600 | 2 / 475,0 / 1200 |
| Imperial | 1 / 0,0 / 200 | 2 / 200,0 / 400 |

Con la comparabilidad de `api/adapter.idle_issues`, A y B dan «los participantes tienen distinto número de TC» para **todas** las edades.

## A qué afecta
| Capa | ¿Afectada? | Por qué |
|---|---|---|
| **Presentación** | **Sí, defecto** | Un total de partida se presentaba como el de cada edad. **Corregido en este bloque** (solo web) |
| **Estimador (`idle_s` por edad)** | **No** | Cada TC acumula su cola desde su primera orden: `idle_s` de Dark y Feudal es idéntico con y sin el 2.º TC |
| **Estimador (cota física `idle_bound_s`)** | **Sí, menor** | Usa `n_tcs` × duración de la edad: en B la cota de Dark y Feudal es el doble de la real, así que `bound_exceeded` es menos exigente de lo debido en esas edades |
| **Comparabilidad de Idle TC** | **Sí** | `idle_issues` compara el total de la partida: un TC extra tardío marca como no comparables también Dark y Feudal, donde ambos jugadores tenían los mismos TC. Se pierden comparaciones válidas y el Coach cae en `insufficient` (`idle_tc_not_comparable`) |
| **Coach (umbral de Castle por TC)** | **Sí** | `_comparable_idle` divide el Idle de Castle entre `n_tcs` de la partida: con un 2.º TC que aparece después de Castle, el umbral por TC sale reducido a la mitad sin que hubiera dos TC en esa edad |

## Corrección aplicada (presentación)
Macro y Data & Methodology muestran el total una vez por participante («Town Centers with villager orders (whole game)») y, por edad, las **órdenes de construcción de Town Center** de esa edad (de la cronología, `observed`, solo con historial completo). El mensaje de comparabilidad habla de «en toda la partida». Detalle: `docs/tasks/macro_dq_1.md`.

## Propuesta para lo que afecta al algoritmo (pendiente de autorización)
1. Definir `n_tcs` **por edad**: TC con al menos una orden de aldeanos hasta el final de esa edad (llegada observada o estimada; sin llegada, desconocido). Es un dato de órdenes, no de TC existentes ni terminados.
2. Usarlo en la cota física, en `idle_issues` (comparar por edad) y en el umbral de Castle del Coach. Un TC sin órdenes de aldeanos sigue siendo invisible: límite que ya existe.
3. Versionar: `IDLE_TC_VERSION` 3 → 4 y, si el Coach cambia, `REVIEW_RULES_VERSION`/`REVIEW_ALGORITHM_VERSION`. El contrato no cambia de forma (`n_tcs` ya es una métrica por fila de edad). Las partidas guardadas piden volver a subirse.
4. Validación: pruebas sintéticas A/B, regresión frente a SAGE con `validate_idle_tc_sage.py` y las sesiones de Core KPI 1 (`docs/idle_tc_validation.md`) como verdad independiente. **No se recalibra ningún umbral**: el cambio es de definición de datos, no de valores.

## No comprobado
Ninguna partida real (no se abrió ninguna): el diagnóstico es de código y de la reproducción sintética del escenario descrito. No se midió cuántas partidas reales cambian de comparabilidad.
