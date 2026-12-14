# SYNC Intelligence: altas y bajas de objetos, en laboratorio

Delegado por Claude. Plan aprobado por el usuario el 2026-12-14: este encargo es el plan, implementa directamente.
Nivel: Research & Critical (ingeniería inversa). Modelo y esfuerzo: `gpt-6.2-sol` high.
Base: `docs/research/external_technology_review.md` §8.

## Objetivo
Determinar si los bloques SYNC permiten reconstruir **qué objeto apareció o desapareció, de qué jugador y en qué intervalo**, con la precisión fijada abajo. Solo laboratorio: nada se conecta a producto. No es un segundo motor de estado: debe poder complementar a Game State y Tactical.

## Archivos que puedes modificar
- `src/rtslab/ingest/sync_samples.py`: añade la lectura de las 11 palabras. `read()` conserva su salida exacta.
- `src/rtslab/analysis/sync_events.py` (nuevo, experimental; ningún motor lo importa).
- `scripts/validate_sync_sage.py` y `scripts/validate_sync_selfcheck.py` (nuevos).
- `tests/test_sync_events.py` (nuevo) y `docs/sync_intelligence.md` (nuevo: método, supuestos y límites; sin resultados).

## Fuera de alcance
API, web, Coach, `metrics/`, `events/`, motores actuales de `analysis/`, catálogos, dependencias, red, código de terceros.

## Formato (verificado por Claude en 3 grabaciones públicas, build 175278, save 67.2)
- Tras `fast.operation()` de un `Operation.SYNC` con carga de jugadores, con `end = stream.tell()`: en `end - 4 - 352` hay 88 `uint32` = 8 jugadores × 11 palabras. Devuelve el cursor a `end`.
- Palabras: 1 = `total_res` (coincide con mgz en todas las muestras); 2 = suma de `masterId`; 3 = suma de estado; 4 = carga transportada; 6 = número de objetos; 7 = suma de (x+y)×100; 8 = número de jugador; 10 = suma de IDs de instancia. 0, 5 y 9 sin identificar. Un bloque con palabra 1 = 0 no es un jugador.
- Significados 2, 3, 4, 7, 9 y 10 proceden de `aoc-mgz` PR #123 y de `aoe2kit` (solo como pista; no copies código). Si la validación interna del bloque falla (p. ej. la palabra 1 no coincide con mgz, jugador fuera de 1..8), devuelve el motivo `sync_layout_unrecognized`, sin lectura parcial.

## Hechos medidos (exploración de Claude; tú no puedes leer `data/`)
- La palabra 6 cuenta unidades y edificios vivos (tipos 70 y 80, estado ≤ 2) **más objetos efímeros del jugador**: tipo 10 (efectos, vida mediana 7 s), 30 (restos, 300 s) y 60 (proyectiles, < 1 s; IDs negativos). No cuenta el tipo 25. Con la referencia se reconstruye exacta en 71–83 % de las muestras (IDs: 69–80 %); sin efímeros, 46–55 %. Las primeras muestras coinciden exactamente. El resto no está explicado (la referencia no lista efímeros aún vivos al final y tiene resolución de 1 s).
- Una muerte es una desaparición con estado 8. Solo parte de las muertes crea a la vez un objeto efímero del mismo dueño: el recuento puede bajar al morir, o mucho después al desaparecer los restos.
- Algunas unidades (tipo 70) salen sin estado 8: no son bajas.
- Las unidades cambian de `masterId` (tareas de aldeano) ≈ 1 vez por jugador e intervalo: la suma de `masterId` **no identifica el tipo** de lo aparecido.
- Los IDs de unidades y edificios nuevos crecen estrictamente con el tiempo (contador común a todos los jugadores).
- Sin conversiones (cambios de dueño) en estas partidas: no se pueden validar aquí.
- Intervalo entre SYNC: p50 6,5 s, p95 7–9 s. Mejor desfase temporal frente a la referencia: 0 ms.
- De 1.388 intervalos por jugador: 42 % sin cambio de recuento/IDs, 32 % con varios cambios, 25 % con un cambio neto.
- Sonda ingenua (solo intervalos de un cambio neto, ID = variación de la suma): altas con ID correcto 227/241 (0,94); bajas 32/42 (0,76); cobertura ≈ 19 % de altas y ≈ 12 % de bajas.

## Requisitos
- R1. Lector de las 11 palabras, sin cambiar `read()` ni sus consumidores.
- R2. Detector determinista y conservador: ante ambigüedad no emite. Dos etapas identificables en la salida (`method`): (a) un cambio por intervalo; (b) varios, usando órdenes de cola (`ingest/queue_commands.py`) e IDs conocidos de las selecciones (`ingest/unit_commands.py`). Usa el orden de IDs y la causalidad (lo referenciado antes ya existía).
- R3. Eventos `object_appeared` / `object_removed` (y `object_transferred` solo si un mismo ID sale de un jugador y entra en otro), con jugador, ID, intervalo `(a, b]`, `evidence: reconstructed`. **Nunca** se llaman producción, entrenamiento ni baja militar: aparecer no es haber sido entrenado y desaparecer no es haber muerto en combate. El tipo de objeto se deja desconocido salvo que otra fuente lo identifique.
- R4. Trata de forma explícita, o documenta como no resuelto: cambios simultáneos, transformaciones, conversiones, desaparición de restos y desfases temporales.
- R5. `validate_sync_sage.py <carpeta>`: lee `aoe2rec/sage_may2026_<prefijo>.aoe2record` y `export1s/<prefijo>/export1s_parquet.zip` (parquet dentro del zip, sin extraer a disco). Prefijos por argumento; por defecto 01328, 01864, 02280. Usa solo `entities.parquet` (`sage:windowId`, `sage:creationTime`, `sage:deletionTime`, `id`, `masterId`, `ownerId`, `state`, `type`) y `world.parquet` (`sage:windowId`, `time`). **No leas `players.parquet` ni `descriptor.json`** (contienen nombres). Semántica: `entities` es una foto por ventana de 1 s para 70/80; los tipos 10/25/30/60 solo figuran en la ventana en que se borran; `sage:deletionTime` es nulo salvo en esa ventana; `creationTime` es constante por ID.
- R6. `validate_sync_selfcheck.py <grabación>`: comprobaciones sin referencia, para cualquier versión. Lo puede ejecutar el Product Owner sobre una grabación propia: **solo cifras agregadas** y `save_version`; sin nombres, IDs de perfil, IDs de objeto ni rutas en la salida. No lo ejecutes tú sobre grabaciones reales.
- R7. Ambos validadores emiten JSON determinista.

## Criterios, fijados antes de medir (no los cambies)
Ventana: `(primera muestra, última]`. Tolerancia temporal: un evento predicho en `(a, b]` es correcto si el instante de referencia cae en `(a − 2000 ms, b + 2000 ms]`.
- Alta de referencia: ID de tipo 70 u 80 de ese jugador con `creationTime` en la ventana. Baja de referencia: tipo 70 u 80 con estado 8 y `deletionTime` en la ventana. Las salidas sin estado 8 se informan aparte.
- Precisión = predicciones correctas / predicciones. Cobertura = eventos de referencia distintos acertados / eventos de referencia.
- Por separado: altas y bajas; unidades y edificios (cobertura, y precisión según la clase de referencia del ID acertado); etapa (a) y (b); por partida y agregado.
- Errores por tipo: ID de efímero u otro objeto, dueño equivocado, fuera de la ventana temporal, ID inexistente.
- Umbrales sobre el agregado: **precisión de altas ≥ 0,95; de bajas ≥ 0,90; cobertura de altas ≥ 0,50; coherencia interna ≥ 0,95**. Altas y bajas se aprueban o rechazan por separado.
- Coherencia (R6): altas = entre las predichas cuyo ID aparece en los `ids` de algún comando, fracción sin referencia anterior a `a − 2 s` y referenciadas solo por el mismo jugador (solo `ids_source` explícito); bajas = fracción cuyo ID no aparece en ningún comando después de `b + 10 s`. Informa también cuántas no se referencian nunca.
- Complemento a Game State: entre las altas correctas, cuántas acaban referenciadas por un comando (Game State las conocería igual, más tarde), la anticipación mediana en segundos, y cuántas no se referencian nunca.

## Pruebas
- Unitarias sintéticas (bytes SYNC construidos en el test y secuencias de muestras): formato válido e irreconocible; `read()` intacto; alta y baja simples; varios cambios; ambigüedad sin emisión; efímeros y restos; transformación; transferencia; métricas del validador con una referencia sintética.
- Núcleo completo en el worktree: `PYTHONPATH=src <repo principal>\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests` (las privadas se omiten solas).
- `pyright --pythonpath <repo principal>\.venv\Scripts\python.exe` sobre `src tests scripts` (base: 109): 0 nuevos.

Skills: `.claude/skills/aoe2-replay-analytics`, `.claude/skills/aoe2-data-validation`.
Prohibido: commits, instalar dependencias, subagentes, red, leer datos privados (`data/`, `config.local.toml`, `research/_local/`, `.env`) ni incluirlos en búsquedas recursivas.
Informa: cambios por archivo según R1–R7, pruebas y resultados, supuestos no verificables sin datos, desviaciones y qué medirías si los umbrales no se alcanzan.
