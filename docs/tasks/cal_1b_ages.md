# CAL-1b: llegadas de edad estimadas, Idle TC acotado y `counter_option` corregido

Delegado por Claude. Plan aprobado por el usuario el 2026-12-16 (bloque de consolidación del Coach): este encargo es el plan, implementa directamente.
Nivel: Research & Critical (algoritmo con incertidumbre en métricas y Coach, determinista). Modelo y esfuerzo: `gpt-6.2-sol` `medium`. Skills: `aoe2-replay-analytics`, `aoe2-competitive-coach`, `aoe2-strategy-analyst`, `aoe2-data-validation` (léelas antes).
Autorizaciones concedidas: escritura solo en el worktree y TEMP; modificar los archivos de «Alcance» (incluido `src/rtslab/metrics/metrics.py`, cuyo cambio de Idle TC aprueba expresamente el usuario); ejecutar las pruebas del núcleo y de la API (`.venv-web`); regenerar contratos solo si cambia un esquema (no debería). Sin commits, sin red, sin instalar nada, sin leer `data/`, `config.local.toml`, grabaciones ni bases reales.
Contexto: [coach_engine.md](../coach_engine.md), [cal_1a_eval.md](cal_1a_eval.md) (el procedimiento de evaluación ya existe: `scripts/coach_eval.py`, `compose_review`). Reuse Before Build: amplía lo existente; no crees motores nuevos.

## Evidencia que motiva el encargo (agregados locales; sin partidas individuales)
En 72 partidas 1v1 propias (188329, 68.9), 41 no traen mensajes de «llegada a edad», pero todas conservan los **clics de avance** (órdenes `RESEARCH` de Feudal/Castle/Imperial). Con 46 partidas que sí traen ambos (384 avances):
- La llegada nunca precede a `clic + tiempo nominal` salvo dos civilizaciones: **Malay** («Advancing to the next Age is +66% faster»: hasta −50 s) y **Persians** («Town Centers… work +5/10/15/20% faster in Dark/Feudal/Castle/Imperial Age»: hasta −26 s; la investigación de una edad ocurre en la anterior). Tiempos nominales: Feudal 130 s, Castle 160 s, Imperial 190 s.
- Sin la tolerancia de reloj hay 4 avances (de 384) con la cota inferior 1–2,6 s por encima de la llegada; con ella, ninguno. En una partición temporal (ajuste con la primera mitad, prueba en la segunda) la espera máxima ajustada fue 56 s y la cobertura del intervalo con 90 s fue 192/192.
- El retraso sobre el nominal (cola del TC) tiene mediana 0 s, p90 21 s en Feudal y máximo 86 s.
- Con varios clics del mismo avance (66 casos), el primero está más cerca de la llegada que el último en 45 casos frente a 21.
- Las cancelaciones cercanas **no** predicen nada: el 19 % de las llegadas confirmadas tienen una cancelación entre clic y llegada, y ninguno de los avances sin llegada (22) tenía una en su ventana; 18 de ellos se explican porque la partida terminó antes de `clic + nominal`.
- Sin llegadas, el Idle TC atribuye a «Dark Age» todo el tiempo restante de la partida; hay filas que superan la cota física que incluye el periodo de investigación.
Estas cifras fijan las constantes de abajo; son una muestra (un jugador, 1200–1360 de ELO), no una validación general.

## Alcance y límites
Puedes modificar solo:
- Nuevo `src/rtslab/analysis/age_estimate.py` y `tests/test_age_estimate.py`.
- `src/rtslab/metrics/metrics.py` (solo `compute`, `idle_tc` y constantes; no `orders`, `age_ups` ni los demás cálculos), `api/adapter.py` (solo `idle_by_age`, `idle_issues` y el paso de tablas), `api/version.py` si hace falta, y las pruebas afectadas.
- `src/rtslab/analysis/strategy.py` (solo `classify` y la degradación de evidencia de la sección 4).
- `api/review.py` (`build_strategy`, `build_facts`, `compose_review`), `src/rtslab/analysis/review.py` y `review_rules.py` (secciones 5 y 6).
- `scripts/coach_eval.py` (sección 7) y `api/tests/`.
Fuera de alcance: `events/` y el parser, `game_state*`, `investment.py` (el resumen de inversión sigue usando solo llegadas observadas), el catálogo, `web/` (Claude escribe los textos), contratos HTTP (`schemas.py`: no añadas campos), cualquier Capability Gate.
Los parámetros nuevos de hallazgos son **aditivos**; los ids y el significado de los hallazgos existentes no cambian.

## Requisitos

### 1. Estimador (`age_estimate.py`, puro, sin E/S)
- Constantes: `CLOCK_TOLERANCE = 1.02` (el reloj del replay llega a correr un 1,4 % más rápido que el nominal en las civilizaciones sin bonificación: velocidad implícita máxima observada 1,0143 en 356 avances), `NOMINAL_S` (reutiliza `refdata.TC_SECONDS` para Feudal/Castle/Imperial), `MAX_QUEUE_WAIT_S = 90` (máximo observado 86 s), `AGE_SPEED_BY_CIV` = {`Malay`: {Feudal: 1.66, Castle: 1.66, Imperial: 1.66}, `Persians`: {Feudal: 1.05, Castle: 1.10, Imperial: 1.15}} (efectos descritos por el catálogo y **corroborados por observación**, no verificados en el juego; documenta ambas fuentes en el docstring).
- `estimate_arrivals(clicks, observed, civs, duration_ms) -> list[AgeEstimate]`:
  - `clicks`: `{(jugador, edad): [t_ms, ...]}` (órdenes observadas de avance); `observed`: `{(jugador, edad): arrival_ms}`; `civs`: `{jugador: nombre|None}`; `duration_ms`: `int|None`.
  - Solo estima los `(jugador, edad)` con clic y **sin llegada observada**.
  - `f_max` = velocidad máxima de la civilización para esa edad (1.0 si no está en la tabla; **1.66 si la civilización es desconocida**, para que la cota inferior siga siendo válida).
  - `lo_ms = primer_clic + NOMINAL/(f_max × CLOCK_TOLERANCE)`; `hi_ms = último_clic + NOMINAL + MAX_QUEUE_WAIT_S` (la cota superior no usa `f_max`: sin bonificación es el caso más lento).
  - `status`: `not_reached` si `duration_ms` existe y `lo_ms > duration_ms`; `possibly_not_reached` si `lo_ms <= duration_ms < hi_ms`; `bounded` en otro caso (o si no hay duración y no hay indicio contrario).
  - `AgeEstimate` (dataclass congelada): `player`, `age`, `click_first_ms`, `click_last_ms`, `n_clicks`, `lo_ms`, `hi_ms`, `status`, `speed_factor_max`.
  - Las cancelaciones **no** son entrada (la evidencia anterior muestra que no aportan); documéntalo.
  - Determinista, ordenada por `(jugador, edad)`.
- `usable(estimates) -> {jugador: {edad: lo_ms}}`: **solo** las `bounded`. Las `possibly_not_reached` y `not_reached` no se usan como frontera.
- Constante `IDLE_ESTIMATED_BOUNDARY_ISSUE` y `IDLE_BOUND_EXCEEDED_ISSUE` (textos en español para `issues`, definidos aquí y reutilizados por `adapter.py` y `review.py`).

### 2. Idle TC v3 (`metrics.py`)
- `IDLE_TC_VERSION = 3` (cambia la firma; las filas guardadas pasan a «stale»: es el mecanismo vigente).
- `compute`: estima con `estimate_arrivals` a partir de las órdenes `RESEARCH` de avance (`res` con `is_age_up`), las llegadas observadas de `age_ups` y las civilizaciones de `r["players"]`; devuelve además la tabla `age_estimates` (filas con `player`, `age`, `status`, `lo_ms`, `hi_ms`, `n_clicks`).
- `idle_tc` usa como frontera de edad la llegada observada y, si falta, la `lo_ms` de una estimación `bounded` (sin `eff_start`: la cola se modela como una orden normal). Una edad sin ninguna de las dos **no se crea**: el tiempo posterior pertenece a la última edad con frontera, como hoy, pero ya no habrá una edad con clic sin frontera absorbiendo la partida.
- **Cota física por fila** (edad `a` de un jugador con `n` TC): `cota = n × (E_hi − S_lo) − R`, donde `S_lo` es el menor inicio posible de la edad (0 en Dark; la llegada observada o `lo_ms` de la estimación en las demás), `E_hi` el mayor final posible (llegada observada, `hi_ms` de la estimación, o el fin de la partida si es la última edad con frontera) y `R` el tiempo de investigación mínimo de la edad siguiente (`NOMINAL/(f_max × CLOCK_TOLERANCE)`) si su clic cae dentro de la ventana, o 0. Tolerancia 1 s. Si `idle_s > cota`: la fila sale con `idle_s`, `idle_inner_s` e `idle_tail_s` en `None` y `bound_exceeded=True`.
- Cada fila gana `boundary` (`"observed"` o `"estimated"`, según las fronteras de su ventana) y `idle_bound_s`.
- Sin llegadas ni clics el resultado es idéntico al de la v2 (prueba de regresión).

### 3. Adaptador (`adapter.py`)
- `idle_by_age`: una edad cuenta como alcanzada si tiene llegada observada **o** estimación `bounded` (`tables["age_estimates"]`). Las filas con `boundary == "estimated"` añaden `IDLE_ESTIMATED_BOUNDARY_ISSUE` a sus `issues` y las que tienen `bound_exceeded` añaden `IDLE_BOUND_EXCEEDED_ISSUE`. En ambos casos `comparable=False`. El valor sigue siendo `estimated` y, si superó la cota, «sin estimación». Sin cambios de esquema.

### 4. Strategy con fronteras estimadas (`strategy.py`, `api/review.py`)
- `classify(..., estimated_arrivals=None)`: `{jugador: {edad: lo_ms}}` (solo `bounded`). Se usan **solo** donde falta la llegada observada. Para los participantes que usen alguna: la evidencia `observed` de sus señales y etiquetas pasa a `reconstructed`, y el informe añade el límite `age_arrivals_estimated`. Para participantes sin estimaciones el resultado es idéntico al actual (prueba de regresión). Sube `ALGORITHM_VERSION` en 1.
- `build_strategy` y `compose_review` calculan las estimaciones a partir de los clics del `build_order` (`kind == "age"`, `evidence == "observed"`, `what` en las tres edades), las llegadas observadas de `analysis.age_ups`, las civilizaciones de `analysis.players` y la duración de la cabecera.

### 5. Coach: estimaciones sin presentarlas como observadas (`review.py`, `build_facts`)
- `build_facts`: cada `ages[jugador][edad]` con estimación `bounded` y sin llegada observada gana `arrival_est_s = {"lo": s, "hi": s}`. **`arrival_s` sigue siendo solo observado** y las reglas que dependen de la llegada (`age_followthrough`, `age_window`, `line_upgrade_*`, `upgrade_denied`, `counter_*`, `early_military_gap`, `feudal_military_investment_gap`) no cambian: no se alimentan de estimaciones.
- `_timings` (`finding.age_timing`): si hay clic, no hay llegada observada y hay `arrival_est_s`, añade los parámetros `arrival_est_s=[lo, hi]` y `arrival_basis="estimated"`, y el hallazgo sale con `evidence="estimated"`. Sin estimación, igual que hoy.
- `_idle`: si el `issues` de la fila contiene `IDLE_ESTIMATED_BOUNDARY_ISSUE`, el hallazgo lleva `age_boundary="estimated"`. Las filas con `idle_s` en `None` por la cota no generan hallazgo. Para que las filas con frontera estimada puedan usarse, `_comparable_idle` acepta `comparable=False` **solo** cuando el único motivo son las fronteras estimadas (los demás motivos de no comparabilidad siguen descartando); en ese caso el hallazgo **no** compara con el rival (sin `opponent_idle_tc_s` ni `gap_s`) y solo puede evaluarse el umbral absoluto. Documenta este paso.
- Si el informe usa alguna estimación (Strategy o `age_timing`), añade el límite `age_arrivals_estimated`.
- `REVIEW_ALGORITHM_VERSION` y `REVIEW_RULES_VERSION` +1.

### 6. `counter_option` (`review.py`)
- Cada opción lleva `available_from_s`: `max(span[0], llegada de su edad de desbloqueo del usuario)` (si esa llegada no es observada, la opción queda fuera, como hoy). Mantén el filtro actual de disponibilidad al final de la ventana.
- Calcula `threat_s`: el instante de la orden con la que la línea rival acumulada alcanza `counter_threat_units_min`. El hallazgo solo se emite si **al menos una** opción tiene `available_from_s <= threat_s`; si no, se abstiene y el informe añade el límite `counter_option_no_option_at_threat`.
- Calcula `prior_orders`: órdenes del usuario **anteriores a `span[0]`** de las unidades de las opciones (o de su misma línea en el árbol, como hace hoy `unit_in_tree`), como lista ordenada `[{"unit_id", "unit_name", "amount", "last_t_s"}]`. Si no está vacía: el veredicto pasa de `improvement` a `context` y el parámetro `prior_orders` se incluye (si está vacía, `prior_orders=[]` y todo igual que hoy).
- Parámetro nuevo `threat_s`. Ningún otro cambio de comportamiento.

### 7. Procedimiento de evaluación (`scripts/coach_eval.py`)
- Invariantes nuevos (registro de CAL-1a): `idle_exceeds_physical_bound` (sobre `facts["idle_tc"]`: usa la cota de la sección 2 con las llegadas observadas o las estimaciones; los datos antiguos pueden incumplirla) y `counter_option_option_unavailable_at_threat` (un `counter_option` `improvement` sin ninguna opción con `available_from_s <= threat_s`). Meta: `age_speed_table_matches_catalog` (compara `AGE_SPEED_BY_CIV` con las viñetas del catálogo cargado que contienen «Advancing to the next Age» o «Town Centers» + «work»; `null` si no hay catálogo).
- Subcomando `age-estimates --store DIR [--exclude-file F]`: sobre las partidas con **todas** las llegadas observadas, oculta las llegadas, estima desde los clics y compara por edad, por tipo de partida y por grupo de velocidad (Malay/Persians/resto): n, error `observada − lo` (min, p10, p50, p90, max), violaciones de la cota inferior (`lo > observada`), cobertura del intervalo `[lo, hi]`, y reparto de `status`. Además, partición temporal por `played_at`: ajusta `MAX_QUEUE_WAIT_S` con la primera mitad y mide la cobertura en la segunda. Imprime solo agregados.
- `compare --agreement`: para una ejecución `--hide-arrivals` frente a su gemela observada, acuerdo de etiquetas de estrategia por nivel y precisión/recall de (`id`, `verdict`) del oculto respecto al observado. En el texto: **acuerdo con la versión observada, no exactitud**.

## Criterios de aceptación (pruebas obligatorias)
1. `age_estimate`: intervalo con y sin cola; Malay y Persians (cota inferior menor); civilización desconocida usa 1.66; varios clics (primero/último); `not_reached`, `possibly_not_reached`, `bounded`; sin duración; `usable` solo devuelve `bounded`; determinismo.
2. Idle TC: (a) sin llegadas ni clics, idéntico a la v2; (b) con clics y sin llegadas, la edad Dark ya no absorbe la partida y aparecen las filas siguientes; (c) una fila que supera la cota sale sin valor y con `bound_exceeded`; (d) la cota no descarta un caso físicamente posible (un TC con cola larga antes del clic); (e) con llegadas observadas el resultado es el de la v2 salvo `boundary`/`idle_bound_s`.
3. Adaptador: `issues` y `comparable` según la sección 3; las filas sin estimación no cambian.
4. Strategy: identidad de salida para participantes sin estimaciones; con estimaciones, etiquetas calculadas, evidencia `reconstructed` y límite `age_arrivals_estimated`.
5. Coach: `age_timing` con intervalo estimado y `evidence="estimated"`; `arrival_s` nunca estimado; `_idle` con frontera estimada no compara con el rival; ninguna regla dependiente de la llegada cambia con una estimación (prueba con una partida sintética donde la llegada se oculta).
6. `counter_option`: opciones con `available_from_s`; abstención sin opción en el instante de amenaza; `prior_orders` degrada a `context`; sin órdenes previas todo igual que antes.
7. El procedimiento de evaluación: `age-estimates` y `compare --agreement` sobre el almacén sintético; los invariantes nuevos se disparan en un caso mínimo y no en el limpio.
8. Núcleo y API pasan completos; los contratos no cambian (si cambian, regenera y dilo); `pyright` sin errores en los archivos tocados; `git diff --check`.

## Informe de cierre
Cambios por archivo, pruebas y resultados, tokens, lo no verificado y cualquier desviación. Si tuviste que escalar el esfuerzo, di por qué.
## Estado de la ejecución (parada ordenada el 2026-12-16)
**Hecho**
- CAL-1a (procedimiento de evaluación `scripts/coach_eval.py`, `compose_review`) auditado e integrado en `feature/alpha-03-p0`. Codex `gpt-6-luna` `medium`, 82 755 tokens. Suite API 93 OK, núcleo 488 OK. Correcciones mías: cierre de la conexión SQLite del script, `review` importado a nivel de módulo y el parche de `test_pi0` apuntando a `api.review.review`.
- Baseline de Coach 6 ejecutado en local sobre 117 partidas (E2 excluidas): `baseline_coach6.json` y `baseline_coach6_hidden.json` (con las llegadas ocultas) en la carpeta temporal de evaluación, subcarpeta `runs`.
- CAL-1b lanzado con Codex `gpt-6.2-sol` `medium` y **detenido a mitad**. Su trabajo parcial está en la rama `codex/cal-1b` del worktree (commit `wip`, **sin auditar y sin pruebas ejecutadas**): `age_estimate.py` y cambios en `metrics.py`, `adapter.py`, `strategy.py`, `review.py`, `review_rules.py`, `api/review.py` y `coach_eval.py`. Tokens consumidos: sin medir.

**Pendiente, en orden**
1. Reanudar CAL-1b: o bien continuar con Codex sobre `codex/cal-1b` indicándole que parta del commit `wip`, o bien auditarlo y terminarlo. Ejecutar núcleo, API (`.venv-web`), pyright y `git diff --check`; **no se ejecutó ninguna prueba del bloque**. Comprobar los ocho criterios de aceptación de arriba.
2. Fusionar en `feature/alpha-03-p0` (fusión normal).
3. Textos de la web (`web/lib/messages/en.ts` y su prueba): `finding.age_timing` con `arrival_est_s` («arrival estimated between …») y `finding.counter_option` con `prior_orders` y `available_from_s`; `typecheck`, `lint` y pruebas unitarias.
4. Reingesta de las 72 partidas 1v1 de al menos 10 min, **autorizada por el usuario el 2026-12-16**, en un almacén temporal **nuevo** (el actual es el baseline): `ingest_subset.py` con `reingest_keys.json`, usando el código ya fusionado y `.venv-web`.
5. Evaluación comparativa con `coach_eval.py`: `run` (con `--exclude-file` de E2), `run --hide-arrivals`, `compare`, `compare --agreement`, `age-estimates`. Medir el efecto real del Idle TC v3 (solo con la reingesta).
6. Documentación al cierre, sin informes nuevos: `docs/coach_engine.md`, `docs/TECHNICAL_STATE.md`, decisión 90 en `docs/product_decisions.md`, `docs/quota_log.md` (CAL-1a, CAL-1b) y `ROADMAP`.
7. Revisión de privacidad y push controlado de `feature/alpha-03-p0`; verificar con `git ls-remote`.
8. Informe final al usuario.

**Correcciones a lo informado antes (decir al usuario en el informe final)**
- Con la cota física que incluye el periodo de investigación, los casos demostrablemente imposibles de Idle TC son 3 y no 10; el defecto de segmentación (la edad Dark absorbe la partida sin llegadas) se mantiene.
- En el caso de `counter_option` de Feudal con opciones de Castle, la disponibilidad ya se evaluaba al final de la ventana y era legítima; lo que faltaba era indicar desde cuándo. Por eso el arreglo añade `available_from_s` y no filtra.

**Pruebas y verificaciones que faltan**
- Todas las de CAL-1b (suites, pyright, contratos sin cambios, pruebas de regresión de identidad de Idle TC y de Strategy sin estimaciones).
- Los invariantes `idle_exceeds_physical_bound`, `counter_option_option_unavailable_at_threat` y `age_speed_table_matches_catalog` sobre el almacén real reingerido.
- Validación de la hipótesis de las 72 partidas tras la reingesta y la comprobación manual de las 8 partidas de revisión y del etiquetado ciego de E2 (por el usuario).

**Datos locales necesarios para continuar (no borrar)**
Carpeta temporal `rtslab_eval` (almacén `web`, `raw`, `features.json`, `indicators.json`, `flags.json`, `e2_keys.json`, `detail_keys.json`, `exclude_e2.txt`, `reingest_keys.json`, `ingest_subset.py`, `key_to_name.json`, `runs`) y `rtslab_ci1` (registros de Codex). Las Capability Gates siguen desactivadas.
