# Core KPI 1: herramientas de validación de Idle TC con sesiones controladas

Delegado por Claude. Bloque autorizado por el usuario el 2026-12-17 (herramientas de validación, pruebas, documentación y push normal): este encargo es el plan, implementa directamente.
Nivel: Research & Critical (herramienta que compara una métrica con una verdad de campo; **no cambia la métrica**). Modelo y esfuerzo: gpt-6.2-sol medium.
Skills: aoe2-data-validation, aoe2-replay-analytics (lee solo sus `SKILL.md`).

## Objetivo
Dar al usuario un procedimiento reproducible para medir el error de Idle TC v3 frente a **observaciones manuales independientes** tomadas en partidas de control: sesgo, error absoluto, cobertura y discrepancias por escenario, civilización, edad y build. Idle TC no se recalibra aquí.

Contexto (léelo, no lo dupliques): `docs/p1_protocolo.md` (protocolo P1), `docs/validation_procedure.md`, `scripts/validate_idle_tc_sage.py` (evaluador contra SAGE: **no se toca ni se copia su lógica**; esta herramienta cubre lo que SAGE no tiene: cancelaciones, rechazos, housed, varios TC con reparto observado, bonificaciones de civ), `src/rtslab/metrics/metrics.py` (`idle_tc`, `IDLE_TC_VERSION`, `MIN_IDLE_S`), `src/rtslab/validation/manual.py` (reutiliza `sec`, `mmss`, `primary_idle_rows` si encajan), `scripts/p1_diagnose.py` y `scripts/spatial_report.py` (`output_path`, `write_new`: reutilízalos para las salidas).

## Archivos que puedes crear
- `src/rtslab/validation/idle_tc_obs.py`: lógica pura, sin I/O de grabaciones.
- `src/rtslab/validation/idle_tc_sessions.py`: la constante `SESSIONS` (tabla de abajo) y el generador de plantillas.
- `scripts/idle_tc_eval.py`: CLI.
- `tests/test_idle_tc_obs.py`: pruebas con datos **sintéticos**.

## Fuera de alcance
`src/rtslab/metrics/`, `events/`, `ingest/`, `analysis/`, `api/`, `web/`, Capability Gates, dependencias nuevas (solo biblioteca estándar), documentación (la escribe Claude), commits, cualquier lectura de grabaciones reales, `data/` y `research/`. Las pruebas no abren ninguna grabación.

## Formato de observaciones
CSV UTF-8 que el usuario rellena a mano. Líneas que empiezan por `#` son metadatos `# clave: valor`; líneas en blanco se ignoran. Cabecera exacta: `step,clock,tc,event,value,tag,note`.

Metadatos: `session` (obligatorio), `source` (`manual_controlled`, por defecto, o `synthetic`), `role` (`development`, por defecto, o `confirmation`), `civ`, `build`, `player` (opcional; número de jugador).

Reloj: `m:ss`, `mm:ss`, `h:mm:ss`, con décimas opcionales (`3:45.5`). Una fila con `clock` vacío se ignora y se cuenta en `skipped_rows` del informe (así se ve qué pasos de la plantilla no se hicieron). Un reloj mal formado, un evento o etiqueta desconocidos, una cabecera distinta o un `empty` sin etiqueta o sin `tc` dan `ValueError` con el número de línea.

Etiquetas (`tag`): `single`, `batch`, `multi_tc`, `age_up`, `cancel`, `civ_bonus`, `housed`, `rejected`.

Eventos (`event`; `tc` es una etiqueta de usuario como `TC1`, o vacío cuando no aplica):
| Evento | Significado | Campos |
|---|---|---|
| `empty` | La cola de ese TC se vació en ese reloj (queda inactivo hasta su siguiente orden efectiva) | `tc`, `tag` obligatorios |
| `queue` | Iconos en la cola de ese TC justo tras una orden | `tc`, `value` = número |
| `busy` | El TC reanudó la producción (solo si ninguna orden de la grabación lo explica) | `tc` |
| `stall_start` / `stall_end` | La cola tiene elementos pero no avanza; `note` = causa (`housed`, `resources`, `other`); `tc` vacío = todos | |
| `ignored` | Órdenes (clics) mías que no encolaron nada | `tc`, `value` = número de órdenes (por defecto 1) |
| `cancel` | Cancelé elementos | `tc`, `value` = unidades; `note` puede contener `age` |
| `age_start` | Empieza a avanzar la barra de la edad | `note` = `Feudal Age`/`Castle Age`/`Imperial Age` |
| `age_arrival` | Aparece el mensaje de llegada | `note` = nombre de la edad |
| `anchor` | Reloj leído justo al hacer (y pausar) el primer clic de producción | |
| `window_start` / `window_end` | Límites en que anoté **todos** los vacíos de cola | |

## Comportamiento de `evaluate(obs, analysis, *, player, tc_map=None, match_window_s=120)`
`analysis` es un `dict` con las claves que devuelve `metrics.compute` (`production_orders`, `research_orders`, `age_ups`, `idle_tc`, `idle_tc_gaps`) más `players` (lista con `number` y `civ`) y `meta` (`duration_ms`). El estimador no se modifica ni se reimplementa: se consumen sus filas y huecos tal cual (los huecos de `idle_tc_gaps` son los de la regla y exponente principales).

1. **Jugador.** `player` explícito, o el de `# player`, o el único jugador cuya `civ` coincide con `# civ`; si no es único, `ValueError` que pide `--player`.
2. **TC.** Sin `tc_map`, los TC del jugador (los de `building_ids` de sus órdenes de aldeano) se ordenan por el instante de su primera orden de aldeano (desempate por id) y se llaman `TC1`, `TC2`… Con `tc_map` (`{"TC1": 1234}`) se usa tal cual. Una etiqueta de la observación sin TC → `ValueError` que lista los TC conocidos.
3. **Órdenes ignoradas.** Cada `ignored` marca como no efectivas las `value` órdenes de producción del jugador sobre ese TC más cercanas en el tiempo a su reloj (dentro de ±5 s). Si hay menos, aviso. Un pedido parcialmente encolado (p. ej. Shift+clic con alimento para 3 de 5) **no** se marca: sigue siendo efectivo y su efecto se ve en `empty`.
4. **Segmentos observados.** Cada `empty` abre un segmento `[start, end]`: `start` = su reloj; `end` = lo primero de: el siguiente `busy` del TC; el siguiente `queue` con `value > 0` del TC; la siguiente orden efectiva (producción o investigación) del jugador sobre ese TC con `t_ms > start`; el final de la partida. `observed_idle_s = (end - start) / 1000`.
5. **Comparación con el estimador**, por segmento:
   - `engine_idle_s`: suma del solape de los huecos del estimador (jugador y TC) con `[start, end]`.
   - Hueco más cercano por su `start_ms` al `start` observado, dentro de `match_window_s`: si existe, `status = "matched"` y `start_error_s = (gap.start_ms - start) / 1000` (**estimador menos observado**; positivo = el estimador cree que la cola se vacía más tarde, es decir, infravalora la inactividad). Si no, `status = "no_engine_gap"` y `start_error_s = None`.
   - `idle_error_s = engine_idle_s - observed_idle_s` (también en `no_engine_gap`).
   - `age`: la del hueco emparejado o, si no hay, la de `age_ups` del jugador según el `start`; si no se sabe, `"unknown"`.
6. **Explicaciones, sin tocar el estimador.** Con `prev` = instante de la última orden efectiva sobre el TC anterior a `start` (o el inicio de la ventana):
   - `stall_s` y `stall_cause`: duración de los pares `stall_start`/`stall_end` del TC (o con `tc` vacío) que solapan `[prev, start]`. `error_after_stall_s = start_error_s + stall_s`.
   - `cancel_units`: suma de `cancel` del TC con reloj en `[prev, start]`. `cancel_expected_error_s = cancel_units * TC_SECONDS["Villager"]` (referencia aproximada: ignora descuento por lote y cancelaciones de edad, dilo en el informe).
   - `ignored_units`: suma de `ignored` del TC dentro del segmento.
7. **Edades.** Cada `age_start` se empareja por nombre de edad con `age_ups` del jugador: `age_start_error_s = (effective_start_ms - observado) / 1000` (el inicio efectivo es reconstruido). Cada `age_arrival`: `arrival_error_s = (arrival_ms - observado) / 1000`.
8. **Reloj.** `clock_offset_s` = mediana de `(instante de la grabación - reloj anotado)` sobre los `age_arrival` y los `anchor` (este último, frente a la orden de producción del jugador más cercana, tolerancia ±10 s). Aviso si hay muestras, `abs(offset) > 2` o las muestras difieren más de 2 s entre sí. Sin muestras, `None` y aviso «sin ancla de reloj». **No se corrige nada automáticamente.**
9. **Ventana.** La de `window_start`/`window_end` o, si faltan, `[primer reloj, último reloj]` de la observación. `unobserved_engine_gaps`: huecos del estimador del jugador que solapan la ventana y ningún segmento observado (posible falso positivo o vacío no anotado), con TC, inicio, fin y segundos.
10. **Resumen** (`summarize`), para el total y por `tag`, `age`, `civ` y `role`: `n`, `matched`, `coverage = matched / n`, de `start_error_s`: `mae`, `bias` (media con signo), `median`, `p90` (rango más próximo de |error|), `max_abs`; de `idle_error_s`: `sum` y `mean`; `ci95_bias` por bootstrap percentil con `random.Random(20261217)` y 2000 remuestreos **solo si `n >= 8`** (si no, `None`). Los no emparejados cuentan en cobertura y no en los errores de inicio.
11. **Informe**: `dict` con `schema_version = 1`, `kind` (`controlled_session` o `synthetic_tool_check`, según `source`), `session`, `role`, `civ`, `build`, `idle_tc_version` (leída de `metrics`), `player`, `tc_map`, `segments`, `unobserved_engine_gaps`, `age_checks`, `clock`, `warnings`, `skipped_rows`, `summary`. Es serializable a JSON.

`render_markdown(report)` (español): un **banner** inicial: si `kind == "synthetic_tool_check"`, «Comprobación del funcionamiento de la herramienta con datos sintéticos. No mide la precisión del estimador»; si no, el rol y «Evidencia de diagnóstico: una sola ronda no valida el estimador». Después, resumen, tabla por segmento, causas explicadas (cancelaciones, housed, rechazos), edades, reloj, huecos no observados y avisos.

## `aggregate(reports)`
Combina informes de varias sesiones: agrupa por `tag`, `civ`, `build`, `age` y `role`, con el mismo resumen. Nunca mezcla `synthetic_tool_check` con `controlled_session`: los sintéticos se excluyen y se avisa (si todos son sintéticos, se agrega y el banner lo dice). Veredicto **provisional** por etiqueta: `insufficient` si hay menos de 5 segmentos emparejados o menos de 2 sesiones; si no, `consistent` cuando `median(|start_error|) <= 3` s y `coverage >= 0.9`, y `discrepant` en cualquier otro caso. Un informe con `role = development` nunca produce el texto «confirmado»; el veredicto se rotula «diagnóstico». Las constantes (3 s, 0,9, 5, 2) viven en un solo lugar con un comentario del porqué: 3 s ≈ ruido de lectura del reloj (±1-2 s) más pausa.

## CLI `scripts/idle_tc_eval.py`
- `template SESSION --civ X --build N [--out ruta]`: escribe la plantilla CSV de la sesión (metadatos + una fila por evento esperado, con `clock` y `value` vacíos y la instrucción corta en `note`). Sin `--out`, imprime por consola. Sesiones: `S1`, `S2`, `S3`, `S4`.
- `players GRABACION`: lee **la** grabación indicada y lista `number`, `civ`, nº de órdenes de aldeano y reloj de la primera. Solo para que el usuario identifique su jugador.
- `run GRABACION --obs obs.csv [--player N] [--tc-map TC1=ID,TC2=ID] [--match-window 120] --out informe.json [--md informe.md]`: obtiene `analysis` con una función aparte `analysis_from_recording(path)` (parse + `compute`, como en `p1_diagnose.py`; no escribe nada) y llama a `evaluate`.
- `aggregate INFORME.json... --out resumen.md [--json resumen.json]`.
- Las salidas pasan por `output_path`/`write_new` (fuera del repositorio o dentro de `data/`; no sobrescriben). Mensajes de error en español, sin trazas.
- Sin dependencias nuevas.

## Sesiones (`SESSIONS`)
Cada sesión: `id`, `title`, `lobby` (texto), `optional` por paso. Cada paso: `step`, `tc` (`""` si no aplica), `event`, `tag`, `value` (casi siempre vacío), `note` (instrucción corta en español). La plantilla emite las filas en este orden. Los pasos con `event = empty` sin `clock` se ignoran (el usuario no los hizo).

**S1** (Franks, Dark Age, recursos Standard, 1 TC): 
`S1-00 anchor` · `S1-01 stall_start TC1 housed` · `S1-01 stall_end TC1 housed` · `S1-01 empty TC1 housed` · `S1-02 empty TC1 single` · `S1-03 ignored TC1 rejected` · `S1-04 ignored TC1 rejected` (5 clics rápidos sin alimento) · `S1-05 queue TC1 rejected` + `S1-05 empty TC1 rejected` (Shift+clic con alimento para 2-3 aldeanos; `value` = iconos que quedaron en la cola) · `S1-06 empty TC1 batch` · `S1-07 ignored TC1 batch` + `S1-07 empty TC1 batch` (5 clics rápidos con alimento de sobra).

**S2** (Franks, Castle Age, recursos High, 3 TC): 
`S2-00 anchor` · `S2-01 empty TC1 single` · `S2-02 empty TC1 batch` · y para `S2-03` (TC1+TC2, 1 clic), `S2-04` (TC1+TC2, Shift+clic), `S2-05` (3 TC, 1 clic), `S2-06` (3 TC, Shift+clic), `S2-07` (3 TC, 3 clics rápidos): una fila `queue` y una `empty` (tag `multi_tc`) por cada TC seleccionado.

**S3** (Franks, Dark Age, recursos High, 1 TC): 
`S3-00 anchor` · `S3-01 empty TC1 single` · `S3-02 empty TC1 batch` · `S3-03 cancel TC1 cancel` (value 2) + `S3-03 empty TC1 cancel` · `S3-04 cancel TC1 cancel` (value 1) + `S3-04 empty TC1 cancel` · `S3-05 cancel TC1 cancel` (nota `age`, value 1) + `S3-05 empty TC1 cancel` · `S3-06 age_start age_up` (nota `Feudal Age`) + `S3-06 age_arrival age_up` (`Feudal Age`) · `S3-07 empty TC1 single` · `S3-08 empty TC1 batch` · `S3-09 age_start age_up` (`Castle Age`) + `S3-09 age_arrival age_up` (`Castle Age`) · `S3-10 empty TC1 single` · `S3-11 empty TC1 batch`.

**S4** (opcional; civilización con bonificación de TC, Dark Age, recursos High, 1 TC): 
`S4-00 anchor` · `S4-01 empty TC1 civ_bonus` (1 aldeano, Dark) · `S4-02 empty TC1 civ_bonus` (Shift+clic, Dark) · `S4-03 age_start age_up` + `S4-03 age_arrival age_up` (`Feudal Age`, cola vacía) · `S4-04 empty TC1 civ_bonus` (1 aldeano, Feudal) · `S4-05 empty TC1 civ_bonus` (Shift+clic, Feudal) · opcionales: `S4-06 age_start/age_arrival age_up` (`Castle Age`), `S4-07 empty TC1 civ_bonus` (1 aldeano, Castle), `S4-08 empty TC1 civ_bonus` (Shift+clic, Castle).

## Criterios de aceptación y pruebas (`tests/test_idle_tc_obs.py`, sintéticas)
Construye un **simulador de verdad sintética** en la prueba: dado un guion de órdenes (con `vq`, `ageres`, `age_row` de `tests/test_poc.py` y el `idle_tc` real) y unos parámetros inyectados (duración real del aldeano, descuento por lote, cancelaciones, bloqueos, órdenes rechazadas), calcula cuándo se vacía realmente cada cola y genera las filas de observación. Entonces:
1. **Modelo exacto:** con verdad = supuestos del estimador, `start_error_s == 0` y `coverage == 1` en `single`, `batch` y `multi_tc` (3 TC, reparto incluido).
2. **Civ con bonificación inyectada** (aldeano de 22 s): error de inicio `+3` s en `single` y `+15` s en `batch` de 5; signo comprobado.
3. **Cancelación** de 2 unidades: `start_error_s = +50`, `cancel_units == 2`, `cancel_expected_error_s == 50`.
4. **Housed de 40 s:** `start_error_s = -40`, `stall_cause == "housed"`, `error_after_stall_s == 0`.
5. **Orden rechazada:** la orden queda marcada como no efectiva, el segmento se alarga y `idle_error_s == -25`.
6. **Edades:** `age_start_error_s` y `arrival_error_s` correctos; un reloj desplazado 3 s da `clock_offset_s` de magnitud 3 y un aviso.
7. **Cobertura:** un estimador sin hueco → `no_engine_gap`, fuera de MAE y sesgo y dentro de cobertura; huecos en la ventana sin observación → `unobserved_engine_gaps`.
8. **Análisis de formato:** archivo válido; cabecera errónea, reloj mal formado, evento o etiqueta desconocidos, `empty` sin etiqueta o sin TC: cada caso con su número de línea; filas sin reloj → `skipped_rows`.
9. **Resumen:** MAE, sesgo con signo, mediana, p90 y `max_abs` sobre valores conocidos; `ci95_bias` es `None` con n < 8 y reproducible con n ≥ 8 (misma salida en dos llamadas).
10. **Agregación:** `insufficient` con n < 5 o una sola sesión; `consistent` y `discrepant` en los umbrales; los sintéticos no se mezclan con los controlados y el banner lo dice; «confirmado» no aparece en ningún texto con `role = development`.
11. **Plantillas:** `SESSIONS` tiene S1-S4; cada paso tiene `note`; la plantilla generada se vuelve a leer con `parse_observations` sin errores y con todas las filas en `skipped_rows`; los identificadores de paso son únicos por evento.
12. **CLI:** `template`, `run` (con `analysis_from_recording` sustituida por un `mock`), `aggregate`, rechazo de una salida dentro del repositorio fuera de `data/` y de sobrescribir, mensajes de error en español.
13. La herramienta nunca abre una grabación en las pruebas; `python -m unittest` del módulo y del resto de `tests/` que ya pasaban siguen pasando; el estimador y su salida no cambian (comprueba que `compute` devuelve lo mismo antes y después con un caso sintético existente).
14. `git diff --check` limpio; Pyright sin errores nuevos en los archivos creados.

## Informe final
Por archivo según estos criterios, pruebas y resultados, lo no verificado, desviaciones y dudas. No hagas commit.

## Resultado (2026-12-17)
Implementado por Codex `gpt-6.2-sol` `medium` en el worktree y auditado por Claude. Correcciones de Claude tras la auditoría (causa conocida, dentro del alcance): `ignored` marca `value` órdenes (la especificación se afinó cuando Codex ya trabajaba), S1-05 pasa a `queue` (el lote parcial no es una orden ignorada), `template --round` identifica la ronda (`# session: S3-r1`), BOM retirado de los archivos nuevos y dos pruebas más (varias órdenes ignoradas; el procedimiento nombra cada paso de `SESSIONS`).

Verificación: 17 pruebas nuevas; suite completa en el worktree OK (5 omitidas); Pyright sin errores en los cuatro archivos nuevos; `compute` devuelve lo mismo antes y después de la herramienta (no se tocó `metrics/`). `players` y `run` se probaron de extremo a extremo con una muestra pública de SAGE y observaciones sintéticas (comprueba la tubería, no la precisión). No se leyó ninguna grabación del usuario.
