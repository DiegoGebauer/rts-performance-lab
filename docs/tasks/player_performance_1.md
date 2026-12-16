Delegado por Claude. Plan aprobado por el usuario el 2026-12-16: este encargo es el plan, implementa directamente.
Nivel: Feature. Modelo y esfuerzo: gpt-6.2-sol medium.

# Player Performance Intelligence v1

## Objetivo
Dashboard longitudinal del jugador sobre el historial local: resultados por civilización, apertura, mapa, matchup,
modo y build, incertidumbre, cobertura y observaciones descriptivas. **Reuse Before Build:** la apertura y los
hallazgos salen de la misma composición que Match Review (`api/review.py: compose_review`), el agrupado de
grabaciones de una misma partida es el de `api/repo.py` (`_history_game`) y la librería de gráficos es `recharts`.

## Archivos
Nuevos: `src/rtslab/analysis/player_performance.py`, `api/performance.py`, `api/tests/performance_fixtures.py`,
`api/tests/test_performance.py`, `tests/test_player_performance.py`, `web/app/performance/page.tsx`,
`web/components/progress/*.tsx`, `web/lib/performance.ts`, `web/lib/performance.test.ts`,
`web/e2e/performance.spec.ts`, `web/e2e/performance-fixture.json`.
Modificables: `api/repo.py`, `api/main.py`, `api/openapi.json`, `web/lib/api-types.ts`, `web/lib/api.ts`,
`web/lib/messages/en.ts`, `web/lib/messages/en.test.ts`, `web/components/site-header.tsx`, `web/app/globals.css`,
`web/e2e/fake-api.mjs`, `scripts/coach_eval.py`, `api/tests/test_coach_eval.py`.

## Fuera de alcance
Parser, `events/`, `metrics/`, reglas y algoritmos de Strategy y Review, esquema o migraciones de la base,
dependencias, Capability Gates, ML, motores nuevos, cambios en páginas existentes salvo el enlace de navegación.

## Semántica (exacta)

### Partida
Una partida es un `game_id`; varias grabaciones de la misma cuentan una vez. Añade al repositorio un método que
devuelva, por partida, el `HistoryGame` existente, la clave de persona (hash del participante `me`, o `None` si no
hay hash) y su nombre si está guardado. `get_history` no cambia de comportamiento. El hash **nunca** sale por la API.

De cada partida: `played_at`; `mode` (`ranked_1v1`, `ranked_team` o desconocido); `map`; `build` (texto);
`civ` (`my_civ`); `opponent_civ` (solo duelo); `rating` (previo a la partida); `result` (`win`/`loss`/`unknown`,
el de `HistoryGame`); apertura y hallazgos, desde la grabación vigente de `game.me` (o la primera vigente):
`compose_review` con `identity.me = game.me`.

- `openings`: etiquetas de `opening` del participante `me`, solo con estado `classified` o `mixed`.
- `opening_basis`: `observed_arrival` si hay etiquetas y la llegada a Feudal de `me` está en `age_arrivals(analysis)`;
  `estimated_arrival` si hay etiquetas y no está; `unknown` en cualquier otro caso (ambiguo, señales insuficientes,
  no soportado, análisis desactualizado o ausente).
- `flags`: pares `(finding_id, verdict)` con `verdict` `improvement` o `strength` cuyo `players` incluye `me`.
  `reviewed` es verdadero si el informe está en estado `ready`.
- Sin análisis vigente (409 por firma antigua) la partida **sigue contando** para resultados, civ y mapa; no es un error.

Coste: carga cada catálogo una sola vez por petición y guarda en memoria (estado de la app) las aperturas y
hallazgos por `(match_id, firma, me, catalog_id)`. Nada se persiste.

### Filtros y valores por defecto
Parámetros `player`, `mode`, `build`, `map` (todos opcionales). `player` es una clave opaca estable para el mismo
conjunto de datos (`p1`, `p2`…, ordenadas por número de partidas y después por hash). Por defecto: la persona del
perfil configurado si aparece; si no, la de más partidas. `mode` por defecto: el modo conocido con más partidas de
esa persona (desconocido solo si no hay otro). `build` por defecto: el build conocido más alto de ese modo
(desconocido solo si no hay otro). `all` mezcla solo si se pide; `unknown` selecciona los ausentes. `map` por
defecto `all`. La respuesta repite los filtros aplicados. Un valor inexistente devuelve un conjunto vacío, no un error.
Las partidas sin identidad se excluyen y se cuentan aparte.

### Estadística
`Stat = {games, wins, losses, unknown, win_rate, low, high}`. Los desconocidos nunca son derrotas.
`win_rate = wins / (wins + losses)`; `low`, `high`: Wilson 95 % (z = 1.959964); los tres `null` sin decididas.
`pick_rate` de una civ = partidas con esa civ / partidas filtradas con civ conocida.
Una partida con varias aperturas cuenta en cada una (la UI dice que las filas pueden sumar más que el total).

Agregaciones: `overall`; `civs` (con `pick_rate` y, por civ, `openings`, `maps`, `opponents`, `builds`);
`openings`; `maps`; `opponents`; `civ_openings`; `builds` (ignora el filtro de build); `modes` (ignora el de modo);
`timeline` por semana ISO si las fechas abarcan 120 días o menos, si no por mes (sin fecha: fuera y contadas);
`ratings` (`played_at`, `rating`) solo si lo filtrado es de un único modo.

### Observaciones (constantes con nombre en el módulo, y devueltas en `thresholds`)
`MIN_EXPLORATORY = 5`, `MIN_CONSISTENT = 10`, `GAP = 0.15`. Para cada grupo de `civ`, `opening`, `map` y
`opponent`, compara sus decididas con **el resto** de decididas filtradas que tienen ese dato conocido y no están en
el grupo. Si el resto no llega a `MIN_EXPLORATORY`, no hay observación.
- `consistent`: grupo y resto ≥ 10, y `low > rest_rate` (fortaleza) o `high < rest_rate` (dificultad).
- `exploratory`: si no, grupo ≥ 5 y `win_rate - rest_rate >= GAP` (fortaleza) o `<= -GAP` (dificultad).
- `underused`: una civ que daría fortaleza (cualquier nivel) y cuyo `pick_rate` es menor que `1 / nº de civs jugadas`
  se emite como `underused` en lugar de `strength`.
Cada observación: `kind`, `confidence`, `dimension`, `key`, su `Stat`, `rest_wins`, `rest_losses`, `rest_rate`.
`groups_examined` cuenta los grupos comparados (se muestra: con muchos grupos, algunos destacan por azar).
Sin muestra suficiente no se emite nada.

### Hábitos recurrentes (Coach)
Por `(finding_id, verdict)`: `flagged`, `reviewed` (partidas filtradas revisadas), `share`. Solo si `flagged >= 3` y
`share >= 0.15`. Además `recent_flagged/recent_reviewed` (las 20 revisadas más recientes con fecha) y
`earlier_*` (las anteriores), ambos `null` si alguno de los dos tramos tiene menos de 10 revisadas.
Los `improvement` son posibles objetivos de entrenamiento. `flagged` es una cota inferior: las reglas callan cuando
les faltan datos.

### Cobertura y avisos
`coverage`: `library_games, unidentified, other_players, filtered_out, games, decided, unknown_result, with_civ,
opening_observed, opening_estimated, opening_unknown, outdated_analysis, reviewed, dated, rated`.
`warnings` (identificadores): `mixed_patches` (build `all` con más de uno), `mixed_modes`, `small_sample`
(decididas < 10), `outdated_analyses`, `ratings_hidden_mixed_modes`.
`versions`: algoritmo de este módulo (1) y versiones de Strategy y Review.

La API emite identificadores y números; todo texto visible vive en `web/lib/messages/en.ts`.

### Evaluación local
`scripts/coach_eval.py performance --store DIR --catalog-dir DIR --out F [--exclude-file F]` escribe el informe con
los filtros por defecto de un almacén de solo lectura (reutiliza `_open_store`); las partidas cuyo `match_id` esté en
el archivo de exclusión no entran en ninguna agregación.

## Web (`/performance`, en inglés)
Enlace "Performance" en la cabecera (también en la de una partida). Usa los tokens de `globals.css` y el estilo de
panel existente: denso y legible, texto de 13 px o más, sin tarjetas grandes ni cifras gigantes, sin desbordamiento
horizontal a 390 px.
1. Barra de filtros (jugador, modo, build, mapa) y una línea de cobertura con los avisos.
2. "What to work on": hábitos `improvement` (objetivo, `flagged/reviewed`, tendencia reciente), después fortalezas,
   dificultades y civs poco usadas, cada una con muestra, intervalo, comparación con el resto y confianza
   (`Exploratory` se dice con palabras). Estado vacío que explica cuántas partidas faltan.
3. "Civilization meta" (referencia conceptual, diseño propio): dispersión con x = pick rate, y = win rate (0–100 %),
   tamaño = partidas, líneas en el pick rate medio y en el win rate global, cuatro cuadrantes rotulados en términos
   relativos, cada punto identificado (emblema local con `CivEmblem`/`LocalIcons` si está habilitado, si no dos
   letras, y nombre), puntos con menos de 5 decididas en hueco, control "min. games" (1, 3, 5; por defecto 3),
   tooltip con V/D/desconocidas, win rate, intervalo y muestra. Los nombres no deben solaparse de forma ilegible:
   rotula solo cuando quepa y deja el resto al tooltip y a la tabla.
4. Tabla ordenable de civilizaciones junto al gráfico (alternativa accesible; teclado). Elegir una civ, en el gráfico
   o en la tabla, abre su detalle: aperturas, mapas, rivales y builds (con "not enough patches to compare" si hay uno).
5. Matriz civilización × apertura: win rate y n por celda, color según diferencia con el win rate global, atenuada
   con menos de 5 decididas; leyenda; desplazamiento propio si no cabe.
6. Evolución: win rate por periodo con banda de Wilson y, aparte, rating. Sin datos suficientes (< 2 periodos), texto.
Nota visible: la apertura es una clasificación de órdenes, no ejecución; `observed`/`estimated` se refiere a la
llegada a Feudal; el resultado es reconstruido (rendición); ninguna diferencia de win rate prueba causa.

## Pruebas y aceptación
- `tests/test_player_performance.py`: Wilson con valores conocidos (5/10 → 0.2366–0.7634; 0 decididas → null),
  desconocidos fuera del denominador, filtros por defecto que no mezclan build ni modo, `pick_rate`, multiapertura,
  comparación con el resto y cada umbral (justo por debajo y en el límite), `underused`, hábitos y tramos, timeline.
- `api/tests/test_performance.py`: almacén sintético (reutiliza `coach_fixtures.py`/`test_history.py`): dos
  grabaciones de una partida cuentan una, análisis desactualizado sigue contando resultado, hash ausente de la
  respuesta, contrato estable, exclusión en el subcomando.
- `performance_fixtures.py` genera `web/e2e/performance-fixture.json` con el agregador real y datos sintéticos
  (`python -m api.tests.performance_fixtures <salida>`), con varias civs, dos builds y observaciones de cada tipo.
- Web: `npm run typecheck`, `lint`, `test:unit` en `web/`. El e2e lo ejecutará Claude (necesita puertos locales);
  escríbelo igualmente: filtros, selección de civ por teclado, estado vacío, sin overflow a 390 px.
- `api/openapi.json` con `python -m api.export_openapi` y tipos con `npm run gen:api`.

Skills: aoe2-strategy-analyst.
Pruebas: con `PYTHONPATH=src;.`, `<repo principal>\.venv-web\Scripts\python.exe -X utf8 -m unittest api.tests.test_performance api.tests.test_coach_eval api.tests.test_history` y, para el módulo puro,
`<repo principal>\.venv\Scripts\python.exe -X utf8 -m unittest tests.test_player_performance`.
Tipos: pyright --pythonpath <repo principal>\.venv-web\Scripts\python.exe
Prohibido: commits, instalar dependencias, subagentes, leer datos privados.
Informa: cambios por archivo, pruebas ejecutadas, lo no verificado y desviaciones.


## Cierre (2026-12-16)
Implementado por Codex y auditado por Claude, que corrigió:
- El dashboard no aplicaba las cancelaciones que sí aplica Match Review (omisión de este encargo).
- Una partida ilegible hacía fallar todo el informe.
- Las fortalezas recurrentes no se mostraban; las tablas de detalle no tenían intervalo.
- Civilizaciones con igual historial quedaban superpuestas en un punto: ahora comparten punto rotulado.
- La matriz oculta por defecto las civilizaciones con menos de 3 partidas.
- Presentación móvil y orden de las observaciones.

Los resultados sobre datos propios quedan fuera de Git, en `data/private_eval/`.
