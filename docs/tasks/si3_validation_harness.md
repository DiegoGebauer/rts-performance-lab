# Strategic Intelligence 3 — Validation Harness (especificación de delegación)

**Plan aprobado** por el usuario (bloque C de la autorización «Agent Workflow 2.1 + Engineering Maintenance + SI-3»). Esta especificación ya es ese plan: impleméntalo directamente. Delegación única a `gpt-6.3-astra` medium; una revisión independiente de solo lectura la hará otro modelo. Rama de trabajo: la del worktree (sin commits, sin operaciones remotas).

## Objetivo

Construir la **infraestructura** para evaluar, de forma reproducible e independiente, las etiquetas estratégicas (S1: apertura, transición, plan) y los hallazgos del Coach, y para preparar su futura validación competitiva con revisores humanos. **No** produce evidencia de precisión competitiva: todo lo que se ejecute aquí es sintético y construido, no medido.

## Autorizaciones concedidas

Leer el repositorio; crear y editar los archivos listados en «Alcance»; ejecutar pruebas locales con `unittest`; ampliar `tests/test_strategy_coherence.py` solo con las pruebas que falten. **No** concedidas: commit, push, dependencias nuevas, grabaciones privadas, red, MCP, subagentes, ni tocar algoritmos.

## Contexto que debes reutilizar (no repitas el diagnóstico)

- `docs/strategic_intelligence_1.md` sección 7 (método de validación) y 4.2 (horizonte de conocimiento K0–K3); `docs/strategy_coherence.md`; `docs/strategy_engine.md`; `docs/coach_engine.md`.
- Skills (lee solo el `SKILL.md` y las referencias que necesites): `.claude/skills/aoe2-strategy-analyst`, `aoe2-competitive-coach`, `aoe2-data-validation`, `aoe2-replay-analytics`, `aoe2-domain-expert`.
- Constructores y escenarios sintéticos: `tests/test_strategy.py` (`ARRIVALS, PLAYERS, UNITS, building, strategy_catalog, tech, unit`) y `tests/test_strategy_coherence.py` (`scenario`, `ARCHERS`, `BOOM`, `LAST`). Precedente de script que importa esos constructores: `scripts/make_coherence_fixtures.py`.
- Taxonomía vigente: `rtslab.analysis.strategy_rules.RULES` (apertura 12, transición 11, plan 4 etiquetas; `RULES_VERSION` 4, `strategy.ALGORITHM_VERSION` 5) y `rtslab.analysis.review_rules` (`REVIEW_RULES_VERSION`, `DEFAULT_THRESHOLDS`, `CHECK_VERDICTS`).
- `scripts/coach_eval.py` evalúa análisis guardados de partidas reales (privadas) y **no se toca**; el nuevo banco es independiente y solo sintético.

## Alcance

**Permitido (crear):**
- `src/rtslab/validation/si3_metrics.py` — funciones puras (sin E/S, sin importar `tests/`): métricas, Wilson, kappa, alfa de Krippendorff, abstención, bootstrap no (no se pide).
- `src/rtslab/validation/si3_annotations.py` — esquema y validación del formato de anotación, paquetes ciegos, comprobación de fugas, adjudicación.
- `scripts/si3_harness.py` — un único comando reproducible (ver «Entregable»).
- `validation/si3/` — datos de evaluación, **separados** de los datos operativos: `development/cases.json` (casos sintéticos y etiquetas de referencia construidas), `reserved/README.md` (vacío de datos; explica qué irá ahí y por qué nunca se versiona contenido real), `schema/` (JSON Schema o descripción tipada de los formatos), `taxonomy.json` (copia versionada de las etiquetas con `taxonomy_version`).
- `tests/test_si3_metrics.py`, `tests/test_si3_annotations.py`, `tests/test_si3_harness.py`.
- `docs/si3_validation_harness.md` (diseño, denominadores, limitaciones estadísticas, requisitos pendientes), `docs/si3_annotation_protocol.md` (protocolo para revisores), `docs/si3_synthetic_report.md` (informe de ejemplo generado).
- Pruebas que falten en `tests/test_strategy_coherence.py` (sección C4).

**Prohibido:** `src/rtslab/analysis/strategy*.py`, `review*.py`, `age_estimate.py`, `metrics/`, `events/`, `ingest/`, `api/`, `web/`, `scripts/coach_eval.py`, `.github/`, `config*`, umbrales, reglas del Coach, contratos, interfaz, Capability Gates, `requirements*`, `pyproject.toml`. Sin Machine Learning. Sin dependencias nuevas: solo biblioteca estándar (la Wilson, kappa y alfa se implementan a mano y se comprueban con valores calculados a mano).

## Requisitos

### C1 — Evaluación estratégica
1. **Unidad de evaluación:** `(case_id, player, level)` con `level ∈ {opening, transition, plan}`. Cada unidad tiene: referencia (`labels`: conjunto no vacío de etiquetas de la taxonomía, o `no_decision`, o `out_of_taxonomy`), predicción (`status` y `labels` de S1) y `tags` del caso.
2. **Tres tipos de unidad, informados por separado:** *simple* (referencia de una etiqueta), *mixta* (referencia con ≥2 etiquetas: acierto por conjunto exacto y, aparte, solapamiento Jaccard), *hallazgos múltiples* (hallazgos del Coach por caso: precisión y recall sobre el conjunto de identificadores esperados, sin contar hallazgos fuera del tema evaluado).
3. **Abstención:** una predicción se abstiene cuando `status` no es `classified` ni `mixed` (mantén la lista de estados en un único sitio y documéntala). La referencia `no_decision` o `out_of_taxonomy` hace que abstenerse sea correcto.
4. **Métricas por etiqueta (y macro/micro):** precisión (denominador: unidades predichas con esa etiqueta, sin abstenciones), recall (denominador: unidades cuya referencia contiene la etiqueta, contando la abstención como fallo con su motivo), F1, soporte, y la **matriz de confusión** con una fila/columna explícita `ABSTAIN` y otra `no_decision`.
5. **Cobertura** = unidades no abstenidas / unidades totales. **Precisión selectiva** = correctas / no abstenidas. **Exactitud penalizada** = correctas / unidades con referencia decidible (la abstención cuenta como no correcta). Informa siempre juntas cobertura, precisión selectiva y exactitud penalizada; un informe que muestre una sin las otras es un defecto.
6. **Anti-juego de la abstención:** un predictor que siempre se abstiene debe dar cobertura 0, precisión selectiva **indefinida** (nunca 1.0) y exactitud penalizada 0; añade baselines sencillos (siempre abstenerse; clase mayoritaria del banco) y una advertencia automática si la cobertura < 0,5 al presentar la precisión selectiva. Tasa y **motivos** de abstención desde `limits`/estado de S1.
7. **Intervalos de Wilson (z = 1,96)** para toda proporción (precisión, recall, cobertura, precisión selectiva, exactitud penalizada). Con `n = 0`: valor `null` y `not_computable: "no_units"`, nunca 0 ni 1. Con `n < 30` marca `small_sample: true`. Incluye siempre `n` y `k`. Documenta que Wilson supone ensayos independientes y que las unidades de un mismo jugador o partida no lo son: añade `independence: "not_guaranteed"` al informe y no presentes el intervalo como estimación poblacional en sintéticos.
8. **Denominadores cero y no calculables** (F1 con precisión y recall indefinidos, kappa con acuerdo esperado 1, etc.): `null` + motivo textual; ninguna división por cero ni `NaN`.
9. **Versiones:** cada informe lleva `strategy_algorithm_version`, `strategy_rules_version`, `review_algorithm_version`, `review_rules_version`, `taxonomy_version`, `bench_version`, semilla (si se usa) y un hash estable de `DEFAULT_THRESHOLDS` de ambos motores (para demostrar que no se recalibró entre ejecuciones).

### C2 — Validación del Coach
Protocolo y formato (en `docs/si3_annotation_protocol.md` y el esquema) para que revisores independientes clasifiquen cada hallazgo en **una** categoría de exactitud: `correct_useful`, `correct_trivial`, `debatable`, `incorrect`, `insufficient_evidence`. **Separado** de la exactitud, el revisor valora la utilidad práctica de la recomendación (si la hay) en escala ordinal de 4 niveles (1 no / 4 sí) para: especificidad, oportunidad temporal, aplicabilidad, posibilidad de practicarla, coherencia con la estrategia identificada y evidencia disponible; cada una admite `not_assessable`. El agregado informa exactitud y utilidad por separado y sus denominadores; no calcula una nota global.

### C3 — Etiquetado independiente
1. **Paquete ciego** por `(case, player, level)`: contiene solo las órdenes del jugador **hasta el momento T del nivel** (extremo de su ventana de decisión, como la hipótesis «conocida en T» de SI-2), catálogo/civ/mapa y el identificador de la taxonomía. **No** contiene: predicciones o etiquetas del motor, resultado/ganador/rendición, órdenes del rival, órdenes posteriores a T, ni la referencia de otros evaluadores. Implementa `assert_blind(package)` y pruebas de fuga (temporal, entre jugadores, de predicción, de resultado).
2. **Formato de anotación** (JSON o JSONL): `annotation_id`, `case_id`, `player`, `level`, `rater_id` (seudónimo), `labels` o `no_decision`/`out_of_taxonomy`, `confidence` opcional, `taxonomy_version`, `bench_version`, `blind: true`, marca de tiempo. Los revisores trabajan **sin ver** la predicción cuando etiquetan estrategia.
3. **Acuerdo entre revisores:** kappa de Cohen (2 evaluadores, nominal) y alfa de Krippendorff nominal (≥2, con datos faltantes y `no_decision` como categoría explícita), con `null` + motivo si no es calculable. Informa el acuerdo antes de usar las etiquetas como referencia y recuerda en el informe que el acuerdo es un techo realista de la precisión.
4. **Desacuerdos y abstenciones:** lista de unidades con desacuerdo y recuento de `no_decision` por evaluador. **Evaluación separada de la adjudicación:** la adjudicación es un archivo distinto (`adjudication`: unidad, etiqueta final, adjudicador, razón, fecha) creado después y nunca por quien anotó esa unidad; la referencia para métricas es la adjudicada o, si hay acuerdo total, la coincidente. Pruebas de que el motor no puede alimentar nunca la referencia (`reference_source` ∈ `constructed|adjudicated|consensus`; `engine` es inválido).
5. **Separación `development` / `reserved`:** cada caso lleva `split`. El arnés **no** calcula ni expone métricas de la partición `reserved` salvo con una bandera explícita `--final-evaluation` que registra el uso en el informe; `development` es la única partición con casos versionados (todos sintéticos). Documenta la regla «el conjunto reservado nunca se usa para ajustar umbrales».
6. Partición por **jugador** (no por partida) y por conjunto: función y prueba que impidan que un mismo jugador/partida caiga en ambas particiones.

### C4 — Escenarios sintéticos y pruebas metamórficas
Primero **inventaría** qué cubre ya `tests/test_strategy*.py` y `tests/test_strategy_coherence.py` y añade solo lo que falte. Cubrir, como casos del banco (con referencia *construida* explícita) y, donde proceda, como pruebas: continuidad estratégica; transiciones legítimas; composiciones híbridas; interrupciones de producción; cambios tecnológicos; estrategias poco convencionales (fuera de taxonomía: la referencia es `out_of_taxonomy`, y abstenerse es correcto; **una desviación del meta no es un error**); evidencia contradictoria; información insuficiente. En el diseño del caso distingue *intención declarada* (solo metadato que el motor no ve y que nunca es referencia automática), *hipótesis estratégica* y *comportamiento observable*.
Pruebas metamórficas deterministas (S1 y coherencia): (a) añadir órdenes irrelevantes (que no pertenecen a ninguna condición de regla, p. ej. investigaciones de economía ajenas) no cambia etiqueta, ventana ni evidencia; (b) añadir o modificar información posterior a T no cambia la hipótesis en T; (c) reordenar órdenes simultáneas independientes no cambia la salida; (d) cambiar las órdenes del rival no cambia la lectura propia; (e) añadir evidencia contraria nunca sube la confianza o el estado de la lectura. Si una propiedad **falla** con el código actual, no la «arregles»: documéntala como hallazgo en el informe y márcala `expectedFailure` con el motivo.

### C5 — Entregable
- Un comando: `python -X utf8 scripts/si3_harness.py` (con `PYTHONPATH=src`) que carga `validation/si3/development`, ejecuta el motor vigente sobre los casos, calcula todo y escribe el informe en JSON y Markdown (`--out DIR`, por defecto la salida estándar sin escribir en el repositorio). Debe ser **determinista** (misma entrada ⇒ mismo informe byte a byte; sin fechas ni rutas en el cuerpo).
- `docs/si3_synthetic_report.md`: informe generado, encabezado en mayúsculas: **SINTÉTICO — CASOS CONSTRUIDOS, NO EVIDENCIA DE PRECISIÓN COMPETITIVA**. Debe mostrar al menos un desacuerdo motor/referencia real del banco (si el banco no produce ninguno, añade un caso construido que lo haga) para que el informe no parezca perfecto por construcción.
- `docs/si3_validation_harness.md`: unidades, denominadores, tratamiento de abstenciones, fórmulas, limitaciones estadísticas (Wilson e independencia, tamaño de muestra: indica por fórmula, no por afirmación, que una semiamplitud de ±10 puntos para p = 0,5 exige del orden de 96 unidades por etiqueta, y que hay 27 etiquetas), y **requisitos pendientes** para validar con jugadores y partidas reales (anotadores ajenos al diseño, ≥2, taxonomía congelada antes de etiquetar, consentimiento y reglas de privacidad del proyecto, conjunto reservado, partición por jugador, tamaño de muestra, adjudicación independiente).
- Reutiliza formatos del proyecto (JSON versionado, `evidence`, `limits`); sin interfaz web ni contrato de API.

### C6 — Restricciones
No modificar algoritmos estratégicos, no recalibrar umbrales, no añadir reglas del Coach, sin ML, sin cambios de interfaz ni de Capability Gates, sin grabaciones privadas ni descargas, sin inventar etiquetas de expertos reales (todas las referencias del banco son `constructed`), sin presentar resultados sintéticos como precisión competitiva, sin nombres de jugadores, SteamID ni rutas personales. Los datos de evaluación no se mezclan con los operativos (`validation/si3/` frente a `data/`).

## Criterios de aceptación y pruebas

| AC | Criterio | Prueba |
|---|---|---|
| AC1 | Wilson correcto: valores calculados a mano (p. ej. k/n = 8/10 → [0,490; 0,943] con tolerancia 1e-3), extremos 0/n y n/n, n=0 ⇒ `null` | `test_si3_metrics` |
| AC2 | Precisión/recall/F1, matriz de confusión con `ABSTAIN` y `no_decision`, macro y micro verificadas con casos pequeños calculados a mano | `test_si3_metrics` |
| AC3 | Cobertura, precisión selectiva y exactitud penalizada; «siempre abstenerse» ⇒ cobertura 0, precisión selectiva `null`, exactitud 0; un sistema que se abstiene mucho no supera en exactitud penalizada al que responde razonablemente | `test_si3_metrics` |
| AC4 | Ninguna división por cero ni `NaN` en ningún informe (recorrido exhaustivo de campos) | `test_si3_metrics` |
| AC5 | Kappa de Cohen y alfa de Krippendorff con ejemplos de libro calculados a mano; `null` + motivo con acuerdo esperado 1 o sin pares | `test_si3_metrics` |
| AC6 | Tipos simple/mixta/hallazgos múltiples separados, con denominadores propios | `test_si3_harness` |
| AC7 | `assert_blind` rechaza paquetes con predicción, resultado, rival, órdenes posteriores a T o referencia ajena; el paquete real generado pasa | `test_si3_annotations` |
| AC8 | La referencia no puede proceder del motor; adjudicación en archivo aparte y no por el anotador de esa unidad | `test_si3_annotations` |
| AC9 | Partición por jugador sin solapamiento; `reserved` no se evalúa sin `--final-evaluation` y la bandera queda registrada | `test_si3_annotations`/`harness` |
| AC10 | El informe contiene todas las versiones y el hash de umbrales; dos ejecuciones producen salidas idénticas | `test_si3_harness` |
| AC11 | Metamórficas (a)–(e) implementadas; las que fallen están `expectedFailure` con motivo documentado | `test_strategy_coherence` / `test_si3_harness` |
| AC12 | El banco cubre las ocho categorías de C4 y contiene al menos un desacuerdo motor/referencia visible | `test_si3_harness` |
| AC13 | Los archivos prohibidos no cambian (`git diff` sin diferencias en ellos); sin dependencias nuevas | revisión |
| AC14 | Encabezado «SINTÉTICO… NO EVIDENCIA» en el informe y en los documentos; el informe de ejemplo coincide con la salida del comando | `test_si3_harness` |

Ejecuta: `PYTHONPATH=src ./.venv/Scripts/python.exe -X utf8 -m unittest discover -s tests` (o el intérprete del repositorio principal indicado en tu encargo), Pyright de los archivos nuevos (`pyright --pythonpath <repo principal>\.venv\Scripts\python.exe`) y `git diff --check`.

## Informe final esperado
Cambios por archivo según los AC, pruebas y resultados, lo no verificado, desviaciones y propiedades metamórficas que fallan. No hagas commit.

## Resultado (2026-12-19)

**Implementación:** `gpt-6.3-astra` medium (efectivo, coincide); 10 min 3 s, un intento, 2 182 587 de entrada (2 118 517 en caché) / 21 332 de salida / 1 021 de razonamiento. Sin subagentes ni MCP. 629 pruebas del núcleo, Pyright de los archivos nuevos 0, informe reproducible byte a byte, archivos prohibidos sin cambios.

**Revisión independiente acotada de solo lectura** (`docs/tasks/si3_review.md`): `gpt-6.2-sol` medium (efectivo, coincide); 4 min 42 s, 961 962 de entrada (891 375 en caché) / 11 678 de salida / 2 556 de razonamiento; worktree idéntico antes y después (huella `aa3eb5e0…`). Confirmó Wilson, F1 macro/micro, kappa y alfa recalculados por separado, los denominadores y la reproducibilidad (dos ejecuciones, mismos 64 221 bytes). Defectos: (1, alta) T se tomaba de la salida de S1 sobre el caso completo y una orden tardía lo movía; (2, media) `assert_blind` aceptaba metadatos con pares «clave=valor»; (3, baja) la ejecución por stdout podía crear `__pycache__`; (4, media) las propiedades metamórficas (b) y (e) se sobreafirmaban. Riesgo residual: procedencia de las referencias construidas.

**Correcciones (Claude, directas, sin segunda ronda de Codex; defectos con causa conocida en código nuevo del arnés):** (1) T se congela en el banco (`cutoffs_ms`) y el arnés exige que S1 con solo el prefijo hasta T dé la misma hipótesis (`cutoff drift`); prueba `test_cutoff_is_frozen_in_the_bank` con un Castle y un Archer tardíos. (2) Los metadatos `catalog`, `civ` y `map` deben cumplir un patrón de nombre propio (sin `=`, `;`); prueba con tres cadenas contaminadas. (3) `sys.dont_write_bytecode = True` antes de importar. (4) Se afirma la propiedad por etiqueta y no la global: un Scout deja `fast_castle` en ambiguous, cuatro la dejan en insufficient_signals; aserción nueva y párrafo de límites en `docs/si3_validation_harness.md`. La procedencia de las referencias se documenta como riesgo residual. Núcleo final: **630 pruebas, 5 omitidas, 0 fallos**; las 27 unidades conservan ventana y etiquetas y el informe versionado no cambió.

**No verificado:** la ruta de escritura de `--out` fue comprobada por mí (Markdown idéntico al informe) pero no por Sol; la procedencia histórica de las referencias; todo lo que exige partidas reales.

**Skill delta:** ninguno aplicado. Propuesta: `aoe2-data-validation` (denominadores de abstención, T fijado por el banco y no por la predicción, paquete ciego con metadatos validados) y `aoe2-strategy-analyst` (las propiedades metamórficas por etiqueta, no globales). Se aplicarán solo con autorización.
