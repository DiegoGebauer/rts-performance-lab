# PI-2: señales tácticas y Coach

Evaluación descriptiva con las 30 partidas públicas SAGE (build 175278, ELO 2100–2300, Arabia). Esas partidas ya se usaron para diseñar el motor táctico, de modo que **no es una evaluación independiente**. Script: `scripts/evaluate_tactical_signals_sage.py` (solo lectura; salida local en `data/reports/`, no se versiona).

## Qué se mide y qué no
Para cada ventana candidata se pregunta si SAGE registra **daño hostil** a ≤ 25 casillas, desde 10 s antes del inicio hasta 60 s después del fin. El control nulo desplaza la ventana ±5 min. Esto mide si la ventana señala un lugar y un momento con actividad hostil real. **No mide si la etiqueta es correcta**: que haya daño cerca de una «defensive response» no prueba que fuera una respuesta defensiva. El replay solo tiene comandos.

## Resultados
| Ventana (hipótesis) | n | Con daño cerca | Control ±5 min |
|---|---|---|---|
| `defensive_response` | 643 | 0,84 | 0,47 |
| `multi_front` | 157 | 0,82 | 0,49 |
| `reinforcement` | 166 | 0,93 | 0,59 |
| `withdrawal` | 553 | 0,64 | 0,37 |
| `counter_activity` | 852 | 0,62 | 0,38 |
| `target_shift` | 757 | 0,57 | 0,35 |
| `early_aggression` | 640 | 0,50 | 0,31 |

- Todas superan el control, pero la diferencia es modesta en las que más abundan. En `reinforcement` y `defensive_response` el control ya acierta casi la mitad: en mitad de partida casi cualquier punto tiene daño cerca.
- Puntos de revisión (top 5): 137 de 150 tienen daño cerca (0,91). Es coherente con 0,89 de la validación original y por eso es la señal con puerta E1 y E2.
- Coinciden con una ventana: `counter_activity` 129 de 150, `defensive_response` 139, `target_shift` 114, `withdrawal` 107, `reinforcement` 81, `early_aggression` 50, `multi_front` 49. La coincidencia con daño cerca es de 0,88–0,98 en todas, sin que ninguna etiqueta separe a los puntos buenos de los malos.

## Enlaces a edificios
- Órdenes con objetivo identificado como edificio rival: 510 de 516 corresponden de verdad a un edificio (0,99).
- Órdenes con objetivo identificado como TC inicial del rival: 61 de 61 corresponden a un TC del rival.
- Órdenes con destino a ≤ 10 casillas de una construcción o TC rival: 16 986. La verdad de SAGE no dice qué edificio buscaba la orden, así que esta vinculación es **solo de proximidad** y se rotula así.

## Qué puede alimentar al Coach
| Señal | Valor para el Coach | Decisión |
|---|---|---|
| Punto de revisión (top 5) | Alto: es el momento a repasar, con sus órdenes como evidencia. Ya cumple «Review this moment». | Candidato a E2 (etiquetado ciego); sin recomendaciones de estrategia. |
| `defensive_response`, `reinforcement`, `multi_front` | Medio: describen qué hacía el rival cerca, pero el control ya acierta casi la mitad. | Solo como contexto del punto de revisión, nunca como hallazgo. |
| `early_aggression` | Bajo: 0,50 contra 0,31, y depende de un clic de investigación del rival. | Solo experimental. |
| `target_shift`, `withdrawal`, `counter_activity` | Bajo a medio. | Solo experimental. |
| Objetivo identificado (TC, edificio) | Alto en precisión (0,99), pero cubre pocas órdenes. | Útil para etiquetar «targeted by id» en el panel. |

**Ninguna señal justifica una recomendación estratégica accionable todavía.** Para una recomendación («refuerza esa zona») haría falta saber el resultado del contacto (bajas, daño, posición), y el replay no lo contiene. Lo que el Coach puede hacer con seguridad es **dirigir la atención**: «revisa este momento», con las órdenes del rival, su zona y si coincidió con una construcción defensiva o un cambio de producción propios. La redacción debe seguir `aoe2-competitive-coach` (sin causas ni resultados).

## Pendiente para promover algo a hallazgo
1. E1: comprobar en el build 188329 (partida de 68.9) que órdenes y puntos de revisión se reconstruyen como en 175278.
2. E2: etiquetado ciego de 3 partidas de los puntos de revisión.
3. Una validación propia de cada etiqueta de ventana (con verdad sobre intención o resultado que hoy no existe): hasta entonces permanecen como hipótesis.
