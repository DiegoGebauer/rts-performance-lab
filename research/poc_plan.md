# Plan de la prueba de concepto (borrador; requiere tu aprobación y autorización de instalar)

## Objetivo
Demostrar que, con replays propios y parseo local, se obtienen métricas verificables y 3 hallazgos accionables por partida.

## Alcance (10 partidas de `replay_inventory.md`)
0. **Autorización requerida**: instalar `mgz` desde un venv aislado dentro del proyecto (auditar versión/dependencias antes).
1. Parsear cabecera y cuerpo `fast` de las 10 partidas (solo lectura, copias en `data/replays` o lectura directa). Registrar versión de mgz y del juego.
2. Normalizar a tabla de eventos (Parquet): `match_id, t, player, action, entity_id, pos`.
3. Calcular: resultado y clasificación ranked 1v1, build order (emisión), age-up (clic y finalización estimada), producción de TC y idle TC estimado por edad, composición emitida.
4. Informe Markdown por partida: 3 momentos de mayor idle TC y 1 aviso de alternativa disponible.
5. Validar 3–5 partidas contra CaptureAge/visor del juego.

## Criterios de éxito (objetivos)
Fijar la muestra antes de medir. Reportar por separado: cobertura de archivos (parseados/10) y exactitud por campo (con recuento de "desconocido"), y referencia independiente. Registrar `save_version`, `log_version`, cobertura por tipo de acción y `Action.ERROR`. Idle TC: definir antes por TC, reloj y umbral único; exigir además coincidencia de los intervalos principales, no solo el total. "Tres hallazgos" pasa a "hasta tres, menos si la evidencia es insuficiente".
- >=9/10 replays parseados sin error; resultado y civs correctos en 10/10 vs. historial del juego.
- Tiempos de age-up (clic) y comandos de aldeano: coincidencia exacta con visor en muestra manual.
- Idle TC estimado: error absoluto medio <=10 s por edad o <=15 % del total frente a CaptureAge.
- Tiempo de proceso <=30 s por partida en tu equipo; 0 llamadas de red durante el parseo.
- Cada métrica del informe lleva clase (1–5) y margen de error.

## Fuera de alcance
Web, ML/LLM/RAG, daño/bajas, recomendaciones de composición (fase posterior).

## Dependencias
Python 3.13 (ya), `mgz`+`construct` (instalar con permiso), `pyarrow`/`polars` (después; pandas opcional).
