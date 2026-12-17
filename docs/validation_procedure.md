# Procedimiento de validación manual (3–5 partidas)

Objetivo: medir cuánto se parecen las órdenes y estimaciones del PoC a lo que muestra el juego. Hojas ya generadas en `data/validation/<match_id>.md` (4 partidas: 2 victorias, 2 derrotas). Regenerar: `PYTHONPATH=src .venv/Scripts/python -m rtslab.cli sheet <match_id>...`.

## Qué necesitas
El juego (menú Partidas guardadas / Replays; busca por la fecha del nombre del archivo, que aparece en la hoja) y, opcionalmente, CaptureAge para comparar por separado. No subas nada a servicios externos sin decidirlo.

## Pasos por partida
1. Abre el replay en el juego y activa el reloj. Anota si el reloj que ves coincide con los tiempos de la hoja (si ves otro valor, apunta la relación; el PoC asume que el reloj es el de la partida).
2. **Avances de edad** (sección 1): anota el segundo en que **empieza realmente** la investigación (barra del TC; puede ser posterior a tu clic si había cola) y el segundo en que **llega** la edad. La hoja da la orden (observada), el inicio efectivo (reconstruido) y la llegada (observada).
3. **Build order** (sección 2): avanza a cada instante y marca si en ese segundo (±2 s) se emite esa orden (aldeanos en cola, casas, campamentos). Esto valida *emisión*, no finalización.
4. **Idle TC** (sección 3): para cada hueco, ve al intervalo "desde–hasta" y cronometra cuánto tiempo el TC indicado no tenía cola ni investigación. Anota los segundos reales (cuenta también si estaba bloqueado por población, anótalo aparte).
5. **Sin órdenes económicas** (sección 4): anota qué hacías (p. ej. luchando, scouting, micro). No es inactividad.
6. Devuelve las hojas rellenadas (o capturas); el siguiente paso calcula el error.

## Criterios (provisionales)
- Avances de edad: |error| <= 2 s en click y llegada en todas las filas.
- Build order: >= 90 % de las órdenes coinciden (±2 s).
- Idle TC: error <= 10 s por edad frente a lo que mides; si se incumple, documentar causa (cancelaciones, bloqueo por población/recursos, lotes).
- Resultado y civs: coinciden con la pantalla de resultados del juego.

**Idle TC en 188329:** para una medición por escenario (varios TC, cancelaciones, rechazos, housed, edades, civilización) usa [idle_tc_validation.md](idle_tc_validation.md).
