# Coach 9: diagnóstico de la ausencia de un momento de revisión sobre la progresión a Pikeman

Fecha: 2026-12-17. Alcance autorizado: solo diagnóstico y reproducción sintética; el algoritmo no se modifica.
Reproducción: `scripts/coach9_progression_repro.py` (fixtures sintéticos de `tests/test_review.py`; no lee grabaciones ni datos privados).

## Escenario
Spearmen ordenados antes (8 en la Feudal), presión posterior de Knights del rival (6 en 1350 s) y una orden de Pikeman posterior a la presión (+470 s tras la llegada a Castle, que la desbloquea), sin más Spearmen mientras tanto. Resultado: **ningún hallazgo** sobre la progresión (caso D).

## Reproducción (algoritmo 9, reglas 8; umbrales vigentes)
Umbrales relevantes: `line_units_min` 6, `upgrade_on_time_s` 90, `upgrade_late_s` 300, `counter_response_late_s` 180, `review_window_max_s` 600. Llegada a Castle: 1230 s; amenaza: 1350 s.

| Caso | Orden de Pikeman | Hallazgo de la línea Spearman |
|---|---|---|
| A | ninguna | `line_upgrade_not_ordered`, contexto con ventana (Coach 9) |
| B | +50 s tras la llegada (antes de la amenaza) | `line_upgrade_on_time`, fortaleza (Coach 9) |
| C | +150 s (entre 90 s y 300 s) | ninguno |
| **D** | **+470 s, sin más Spearmen** | **ninguno** |
| E | +470 s, con 8 Spearmen más durante la espera | `line_upgrade_late`, mejora (regla existente) |
| F | +470 s, con 5 Spearmen más | ninguno |
| G | 2000 s (fuera de la ventana de 600 s), sin más Spearmen | ninguno |
| H | Knights bajo el mínimo (5) | ninguno (no hay matchup) |
| I / J | sin Pikeman con 6 / 5 Spearmen | hallazgo con 6, ninguno con 5 |
| K | sin llegada a Castle conocida | ninguno (matchup `unknown`) |
| L | una orden de tecnología sin identificar | ninguno (información insuficiente) |

## Causa
**Es una regla (un hueco entre dos reglas), no el umbral, la dominancia, la falta de evidencia ni la versión.**

1. La progresión de Coach 9 (`_counter_progression`) solo distingue dos estados: mejora **sin orden registrada** (contexto con ventana) y mejora **a tiempo** (≤ 90 s desde la llegada a la edad que la desbloquea). Una orden que existe pero llegó tarde no es ni lo uno ni lo otro: en D la orden de Pikeman existe, así que `_missing_upgrade` no la señala, y 470 s la sacan de `upgrade_on_time_s`.
2. La única regla que juzga una orden tardía, `line_upgrade_late`, exige además al menos 6 unidades **más** de esa línea ordenadas durante la espera (`units_meanwhile`). Con los Spearmen ordenados antes de la espera no hay unidades que contar (D frente a E). Es coherente con que las órdenes no prueban unidades presentes ni en combate, pero deja fuera justo el caso «counter antes, mejora después de la presión».
3. Ninguna regla compara la orden de la mejora con el momento de la **amenaza** (`threat_s`) del matchup: el dato existe y Coach 9 ya lo usa para abrir la ventana, pero no para medir cuándo se reaccionó con la mejora.

Descartado con la reproducción: **dominancia** (el hallazgo de Coach 9 no la exige; en A e I aparece con otra línea dominante), **umbral de unidades** (con 8 unidades el mínimo de 6 se cumple; F y J solo muestran su efecto esperado), **evidencia** (K y L: la falta de datos produce silencio, como se diseñó) y **versión** (el algoritmo es el 9 en todos los casos). Sí aplica un aviso fuera del motor: un informe guardado con el algoritmo 8 no contiene ni A; se renueva volviendo a subir la partida. No he podido comprobar la versión del informe de la partida real, que no abro.

No se fuerza una recomendación por la derrota ni se ajusta ningún umbral a una partida: el resultado de la partida no entra en ninguna regla, y los umbrales se reutilizan sin cambios.

## Propuesta de mejora (sin implementar)
**Momento de revisión «mejora de la línea ordenada tras el inicio de la presión»**, dentro de la progresión de Coach 9:

- **Condición:** matchup `answered`, `late`, `already_ordered` o `composition` (como hoy), al menos 6 unidades de la línea de counter acumuladas (como hoy) y la primera orden de la mejora **posterior a `threat_s`**, con un retraso mayor que `counter_response_late_s` (180 s, umbral existente) medido desde `max(threat_s, llegada a la edad que la desbloquea)`.
- **Salida:** contexto con ventana `(inicio, orden)`, acotada a `review_window_max_s`, un Key moment to review; nunca un error confirmado, sin afirmar que la mejora no se investigó ni que decidió el combate.
- **No exige** unidades nuevas durante la espera, porque la pregunta es cuándo se reaccionó con la mejora ante la presión observada, no si seguían produciendo. Por eso no es `line_upgrade_late` con otro umbral.
- **Cubre** D y G (acotando la ventana); C queda en silencio (reacción dentro de 180 s) y E sigue en la regla existente (se evita el duplicado como hoy).
- **Sin umbrales nuevos**; versión del algoritmo 10 y reglas 9.

**Qué requiere** (por eso no se hace ahora): el mensaje existente de `finding.line_upgrade_late` dice «You ordered N more units in that interval», falso con `units_meanwhile = 0`. Dos vías:

| Vía | Cambio | Coste |
|---|---|---|
| 1 (recomendada) | Un identificador nuevo, p. ej. `finding.counter_upgrade_timing`, con su mensaje en el catálogo | Contrato de API (esquema y OpenAPI) y catálogo web: encargo propio con autorización |
| 2 | Reutilizar `finding.line_upgrade_late` con `scope = counter_progression` y una rama de mensaje distinta | Solo catálogo web (frontend), sin contrato; el mismo `id` mezcla dos semánticas |

**Validación antes de generalizar:** pruebas sintéticas de C–G; una comprobación manual del usuario en partidas propias sin presentar la regla como validada; no generalizar a partir de una sola partida ni ajustar `counter_response_late_s` con ella. La lectura de partidas reales sigue pendiente de autorización.

## Lo que no se comprobó
La partida real que originó la consulta. El diagnóstico se basa en la reproducción sintética del escenario descrito.
