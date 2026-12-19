# RTS Performance Lab: estado técnico

Actualizado: 2026-12-16 (Visual 1; antes, Coach 8 y Player Performance 2). Contrastado con el repositorio local; los resultados de pruebas y validaciones son los del último bloque funcional (ver «Estado de las pruebas»). Los bloques Coach 5, PI-3a y Game State Discovery no accedieron a grabaciones privadas ni a la base local. Producto: [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md). Plan: [ROADMAP.md](../ROADMAP.md). Agentes: [agent_workflow.md](agent_workflow.md).

## Rama e integración
| Elemento | Estado |
|---|---|
| Rama activa | `feature/alpha-03-p0`, con los commits de la fase 0.3 por delante de `main`; rama por defecto del repositorio desde el 2026-12-14 (público, sin licencia), así que la portada muestra su `README.md`. Se publica en `origin` al cerrar cada bloque auditado |
| Último commit de código | Game State v4, hueco de cancelación por unidad, experimental (`10254f0`). Antes, PI-3a, órdenes netas por unidad (`bf16df3`). Antes, Coach 5 y CI-0 (`0427c70` motor y API, `6bbb9bb` web). Antes, R2a: historial local (`a18f9fc`, `cb59329`); catálogo por motor (`263e93a`), laboratorio SYNC, descartado (`4311642`), PI-1.1 (`f987b54`), PI-1 (`87c9b39`) y PI-0 (`dd5fb7c`, `a453488`) |
| Integraciones recientes | C2b.5a en `1b40afc`, C2b.5b en `c4a3730`, GS-T nivel 2 en `8632dfc`, #27 en `8e26ae4`, PoC espacial en `85272fa`, recursos y mapa en `eab46f5`, Knowledge esquema 4 en `c3fc248`, espacial fase 3 en `d908cfd`, Game State fase 1 en `ee7522f` |
| `main` | `f8a6503`, baseline de Alpha 0.1, igual que `origin/main` |
| Alpha 0.2 | `feature/alpha-02-ui` (`611b8e9`, publicada). PR #1 abierto según ROADMAP; no se consultó GitHub |
| Dependencia | La fase 0.3 nace de 0.2: no puede integrarse antes que el PR #1 |
| Worktrees | Las implementaciones de Codex van en un worktree aparte (`codex/*`) |

## Arquitectura y stack
```
.aoe2record → ingest → events.parse → metrics ─┬→ api/ (FastAPI + SQLite) → web/ (Next.js)
                                               └→ service (JSON) → ui/ (Streamlit, laboratorio)
catálogo por build (data/knowledge) → analysis/ (inversión, estrategia, revisión, progresión), al leer
```
- **Motor:** Python 3.11+ (probado 3.13), `mgz` 1.8.51, `construct` 2.8.16, `aocref` 2.0.42.
- **API:** FastAPI 0.166.0, Uvicorn 0.56.0, Pydantic 2.14.4; SQLite; worker con subproceso de análisis.
- **Web:** Next.js 16.5.1, React 19.3.1, TypeScript 5.9.3, Tailwind 4.3.5, Recharts 3.11.3, Playwright 1.65.2.
- **Laboratorio:** Streamlit 1.68.0 + pandas.
- **CI y empaquetado (Engineering Foundations 1):** `.github/workflows/ci.yml` (GitHub Actions; acciones oficiales fijadas por SHA, permisos de solo lectura, sin secretos) y `pyproject.toml` (paquete `rtslab`, Python `>=3.13,<3.14`; dependencias leídas de los tres `requirements*.lock`). Núcleo y API con Python 3.13 en Windows (obligatorio) y Linux (informativo); web con Node 26 en Linux. Sin e2e de Playwright, sin build de producción y sin grabaciones privadas. El modo comprobado de ejecución sigue siendo el checkout con `PYTHONPATH=src`; la CI no construye wheel ni sdist.
- **Agent Workflow 2.0 (2026-12-18):** el lanzador admite `gpt-6.3-astra` `medium` y `high` (no `xhigh`, `max`, `ultra` ni Persistent mode); el preflight comprueba cada par en el catálogo local de Codex y un modelo opcional no disponible no bloquea los demás; la línea `REGISTRO` informa uso (acumulativo, sin sumar), duración y modelo efectivo frente al solicitado; `dev_precheck.py --closeout` cierra cada delegación. Política y registro en [agent_workflow.md](agent_workflow.md) y [quota_log.md](quota_log.md).
- Todo local, sin APIs externas ni telemetría. Lanzadores: `setup.bat`, `run_web.bat` (web, puertos 3000/8000), `iniciar_alpha.bat` (Streamlit), `run_tests.bat`.

| Ruta | Contenido |
|---|---|
| `src/rtslab/ingest`, `events`, `metrics` | Ingesta, parser y métricas |
| `src/rtslab/knowledge` | Catálogo por build y nombres de referencia |
| `src/rtslab/analysis` | Motores puros: inversión, estrategia, revisión, progresión, counters |
| `src/rtslab/ui`, `storage`, `service.py` | Laboratorio Streamlit y su persistencia |
| `api/`, `web/` | Backend y frontend del producto |
| `tests/`, `api/tests/`, `web/e2e/` | Pruebas |
| `docs/`, `research/`, `.claude/skills/aoe2-*` | Diseño, estudios y procedimientos de dominio |

## Parser y formatos
- Único formato: `.aoe2record` de AoE2 DE. Cabecera con parser propio (`ingest/header.py`); cuerpo con `mgz.fast`.
- Cabecera **validada solo en `save_version` 68.9** (versión de juego `101.103.57257.0`). `mgz` 1.8.51 llega a 66.6.
- Con otra versión la API oculta civ, mapa, build, producción, Idle TC y build order, y lo avisa.
- Catálogo disponible solo para el build **188329**; sin sustitutos entre builds.
- `usable = header_ok y parse_complete`. Estados de cierre: `complete`, `awaiting_end`, `end_unverified`, `unreadable`.
- Ganador inferido únicamente con duelo confirmado (1v1 ranked) y una rendición.
- Equipos: se analizan participantes; la pertenencia verificable a equipos sigue pendiente (backlog #11).

## Clases de evidencia
| Clase | Qué incluye |
|---|---|
| **Observado** | Órdenes (unidad, investigación, construcción con posición), clic y llegada de edad, rendición, mercado, comandos por minuto |
| **Reconstruido** | Inicio efectivo y espera de cola de una edad, ganador, modo, línea militar de una orden, paso de mejora de una investigación ordenada, composición ordenada |
| **Estimado** | Idle TC, inversión nominal, lecturas de estrategia |
| **Hipótesis estratégica** | Counters, alternativas, apertura y plan (experimentales) |
| **No disponible en el producto** | Recursos recolectados o flotantes, aldeanos vivos y ociosos, producción completada, mejoras completadas, bajas, daño, valor del ejército vivo, housed, posiciones de unidades, combates. El Game State experimental solo **estima** producción creada y finalizaciones |

Una orden de producción, construcción o investigación **no** demuestra que se completara.

## Métricas disponibles
| Métrica | Evidencia | Nota |
|---|---|---|
| Civs, mapa, duración | Observado | La duración es reconstruida si el final no está confirmado |
| Resultado | Reconstruido | Solo duelo confirmado |
| Rating del postgame | Observado | Exacto para todos en localhost; política pendiente |
| Avances de edad | Observado / reconstruido | Clic y llegada observados; inicio efectivo derivado |
| Órdenes y build order | Observado | `amount` se trata como total de la orden |
| Composición militar | Reconstruido | Unidades **pedidas**, con escenario alternativo por edificio |
| Idle TC v4 | Estimado | Con llegada estimada, no comparable entre jugadores; TC identificados por edad |
| Inversión nominal | Estimado | Costes base, sin bonificaciones |
| Progresión de órdenes por línea | Observado (orden) y reconstruido (línea y paso) | Sin estado completado |
| Mercado | Observado | Comandos de compra y venta |
| Comandos por minuto | Observado | No es eAPM |

## Knowledge Engine
- Catálogo local, inmutable por build, **esquema 3**; fuente `aoe2techtree` fijada por commit en `knowledge/builds.json`; datos fuera de Git.
- Aporta por civ: disponibilidad, edad de desbloqueo, edificio, requisitos, líneas de mejora y sustituciones; costes y tiempos base.
- **Vigente en la instalación local: esquema 4**, activado el 2026-12-14 para el build 188329 (`188329/aoe2techtree@e56728e76b7d/s4:6a4e1822+v48f030cf+l2`). Solo 3 tiempos verificados (backlog #3). `catalog.load` sin puntero sigue eligiendo como mucho el esquema 3, así que un clon nuevo no lo tiene. Rollback: `scripts/knowledge.py deactivate --build 188329`.
- **Esquema 4** (`c3fc248`, 2026-12-13): datos fuera de Git.
  - Generación activa importada con la versión 1 del importador.
  - Nombres completos (255 unidades, 40 edificios, 308 tecnologías); registro de 2693 objetos con categoría; estadísticas base (alcance, alcance mínimo, visión, HP, ataque, armaduras, recarga, guarnición).
  - 281 frases de bonificación: 99 interpretadas y 34 con objetivos resueltos, todas `executable: false`. Ningún motor las aplica.
  - 11 controles de calidad: 0 errores; 2 avisos de coste sin declarar y 2786 campos desconocidos.
  - Al activarlo cambian, frente al 3: 117 nombres que faltaban, 440 prerrequisitos (el 3 lee como edificio nodos que son tecnología o unidad), 7 raíces de línea (Petard, Temple Guard y líneas Mapuche) y el ID 71 pasa a contar como Town Center en Strategy. Costes y tiempos, idénticos.
- `catalog_id` identifica también los hechos verificados locales (#18, resuelto para cualquier esquema) y la versión de las reglas de líneas (`+l2`).
- **Líneas de unidades únicas y regionales (PI-1.1):** se derivan al consultar de los enlaces `UniqueUnit`/`RegionalUnit`, sin regenerar catálogos. 133 líneas nuevas (Champi, Eagle, Elite únicas…); ninguna de las anteriores cambia. `requires()` no cambia.
- **Nombres al leer** (`knowledge/names.py`): catálogo, unidad que mejora la tecnología, objetos del esquema 4 y `refdata`; no modifica lo guardado. Los 8 identificadores de la prueba del 2026-12-14 (`tech_1351/1352/1364/1365/1366/1401/1402` y el edificio 2556, «Settlement») se resuelven con el esquema 3.
- **Activación y rollback comprobados (2026-12-14)** con el catálogo real copiado y una base temporal: `activate` y `deactivate` marcan como `catalog_changed` solo Spatial y Game State; Tactical y el análisis principal no cambian, y volver a subir la grabación recalcula. En 30 muestras públicas (otro build, PI-1.1): Investment, Strategy y Progression idénticos salvo las líneas Mapuche de Skirmisher y Spearman; Spatial reconoce más recursos iniciales. **Las 5 sugerencias de revisión se midieron sin catálogo** y Tactical sigue sin él.
- Actualización por parche: `scripts/knowledge.py` (`check`, `stage`, `diff`, `activate`, `deactivate`, `status`), manual y con activación explícita.

## Idle TC v4
- **Core KPI 2 (2026-12-20): TC identificados por edad.** Versión 4 de `metrics/metrics.py`: cada fila de edad añade `n_tcs_identified` (TC cuya primera orden modelada es anterior al fin de esa edad), `tc_active_s` y `tc_equivalent` (TC-s activos entre la duración de la edad). `n_tcs` conserva su significado histórico (total de partida). La cota física `idle_bound_s` usa solo los TC ya identificados desde su primera orden; la comparabilidad compara `n_tcs_identified` por edad (las filas v3 conservan la regla de partida) y el Coach divide el Idle de Castle entre `tc_equivalent`. `idle_s` no cambia: una fila solo puede pasar a `bound_exceeded` cuando el estimador supera la capacidad física real. Un TC identificado por órdenes no es un edificio construido ni activo. Contrato de API 9. Diagnóstico: `docs/tasks/macro_dq_1_diagnostico.md`; validación: `docs/tasks/core_kpi_2.md`.
## Idle TC v3
- `metrics/metrics.py`, versión 3 (2026-12-16): cola nominal por centro; `amount` como total repartido al TC cuya cola termina antes. Sin mensajes de llegada, separa las edades con la llegada estimada desde el clic y retira las filas por encima de la cota física ([coach_engine.md](coach_engine.md) «CAL-1»). Con llegadas observadas el resultado es el de la v2.
- Frente a SAGE (3 partidas, 6 jugadores, build 175278): MAE 150,3 → 76,6 s. No es una evaluación independiente.
- **Sigue subestimando en 6/6.** Sin cancelaciones, rechazos, housed ni bonificaciones. Nunca se publica como cota inferior (decisión 54).
- Las observaciones manuales propias (~34 s de error por edad) son de la v1 y no se han recalculado.
- **Core KPI 1 (2026-12-17): herramienta de validación con sesiones controladas.** `scripts/idle_tc_eval.py` (`template`, `players`, `run`, `aggregate`) y `validation/idle_tc_obs.py` comparan los huecos publicados por Idle TC con observaciones manuales del reloj de cola (un TC y varios, avances y cancelación de edad, cancelaciones, rechazos, housed y civ con bonificación). Informan error de inicio con signo, MAE, sesgo, cobertura, explicaciones por causa y desfase del reloj, por etiqueta, edad, civ, build y rol. **No cambia el estimador.** Procedimiento y sesiones: [idle_tc_validation.md](idle_tc_validation.md). Las pruebas son sintéticas: comprueban la herramienta, no la precisión de Idle TC, que sigue sin medirse en 188329.

## Investment Engine
- `analysis/investment.py`, `ALGORITHM_VERSION = 1`, clasificación 1. Puro; se calcula al leer a partir de órdenes guardadas.
- Valora el coste base de lo ordenado por recurso, edad y categoría. **No es gasto efectivo.**
- Órdenes a varios edificios: escenario principal `amount` total; sensibilidad `amount` × edificios. No forman un intervalo.
- Tecnologías y edificios deduplicados frente a brutos. Un coste desconocido reduce la cobertura; nunca vale 0.

## Strategy Engine (S1)
- `analysis/strategy.py`, **algoritmo 5**, reglas 4. **Experimental** (decisión 77). Detalle: [strategy_engine.md](strategy_engine.md).
- Clasifica apertura, transición y plan, con evidencia a favor y en contra y estados `classified`, `mixed`, `ambiguous`, `insufficient_signals`, `unsupported`.
- Las ventanas terminan como muy tarde al final de la grabación. Las órdenes de Militia en Dark se leen como órdenes, no como Drush, y por sí solas no implican agresión; cuentan para una apertura Man-at-Arms.
- **PI-1.1:** aperturas `champi`, `eagles` y `other_military` (órdenes sin regla: la lectura no parece completa; no cuenta como señal de agresión). `drush` se absorbe cuando hay Man-at-Arms o línea de Militia (#28).
- Man-at-Arms y Crossbowman se reconocen por el ID que da el catálogo según la civ, no por nombre (algoritmo 3). **#27 corregido técnicamente; pendiente de validación funcional por el Product Owner.** No exige regenerar el catálogo ni reprocesar partidas. Coach, Investment y Progression no cambian.
- Regresión: `tests/test_strategy_upgrades.py` crea su catálogo con el importador real de K1, con mejoras sin nombre. Son datos sintéticos: no miden precisión.
- Límites: sin reglas por civilización (incluidos Romans), unidades únicas parciales, pocos mapas clasificados, mapas de agua e híbridos sin soporte, precisión sin medir.

## Progression Engine (GS-T nivel 2)
- `analysis/progression.py`, `PROGRESSION_ALGORITHM_VERSION = 2`. Puro; agrupa por línea militar las órdenes de unidades y de investigación guardadas, con las líneas del catálogo K1 (`Catalog.lines`), por participante y civilización.
- **Las órdenes de investigación son observadas. La asignación a línea y paso es reconstruida.**
- **No se estiman ni se confirman tecnologías completadas.** El contrato y la interfaz no tienen ese estado.
- Cada línea con mejoras ordenadas lleva `segments`: unidades ordenadas antes y después de cada orden de mejora. `variant_breakdown` es `not_estimated`: **no se afirma qué variante se produjo** (queda para PI-3).
- Se calcula en cada lectura: **no requiere reprocesar partidas existentes** (formato almacenado `3`, sin cambios de firma).
- **«Not ordered» solo dice que no hay una orden registrada.** No implica que la tecnología no esté disponible ni que el jugador haya cometido un error.
- Tecnologías gratuitas y bonificaciones de civ o de equipo no se aplican: el esquema 4 solo las describe.
- Civilización o árbol fuera del catálogo: estado desconocido, nunca «sin mejoras».
- **Validación funcional inicial (2026-12-12):** en las capturas de una partida real (Teutons contra Spanish) revisadas por el Product Owner, la progresión de la línea de Militia y la orden de Man-at-Arms a las 09:56 se muestran correctamente. Una partida y una línea: **no es validación general de precisión**. Según el PO, es la partida reservada del jugador de unos 1700 ELO (1755); ahora es un caso de diagnóstico y desarrollo, **no una muestra independiente** para medir precisión estratégica.
- **Pendiente:** otras líneas, civilizaciones y partidas.
- Límites: cancelaciones y órdenes rechazadas no se distinguen; la composición oculta filas sueltas por nombre de unidad, así que dos unidades con el mismo nombre podrían dar un total corto (caso no observado); la edad de desbloqueo viaja en el contrato pero no se muestra; la tabla «Timings» sigue repitiendo algunos tiempos de mejora.

## Competitive Coach y Match Review
- **Skills de dominio (2026-12-18):** siete en `.claude/skills/` (`aoe2-domain-expert`, `-replay-analytics`, `-data-validation`, `-strategy-analyst`, `-competitive-coach`, `-game-state`, `-spatial-analysis`); registro de activación y mantenimiento en [agent_workflow.md](agent_workflow.md); evaluación en [tasks/skill_consolidation_1.md](tasks/skill_consolidation_1.md).
- **Macro & Data Quality 1 (2026-12-19):** `n_tcs` de Idle TC es un total de partida (diagnóstico en `docs/tasks/macro_dq_1_diagnostico.md`); Macro/Data lo muestran una vez por jugador con órdenes de Town Center por edad; CPM y gráfico de órdenes de aldeanos visibles en Macro; Economy en mm:ss con tecnologías económicas separadas (`ECONOMIC_TECHS`). Algoritmo de Idle TC sin cambios (propuesta pendiente).
- `analysis/review.py`, algoritmo 11 y reglas 10; contrato de API 9. **Coach 10 (2026-12-18, experimental):** `finding.counter_upgrade_late`, Key moment to review cuando la mejora de la línea de counter se ordena más de 180 s después de la presión (Knight → Spearman y Archer → Skirmisher). **Coach 9 (2026-12-17, experimental):** progresión de la línea de counter para Knight → Spearman y Archer → Skirmisher con los hallazgos de mejoras existentes (`scope = counter_progression`). Detalle: [coach_engine.md](coach_engine.md).
- **PI-1.1:** Idle TC solo se compara con filas comparables; en Castle el umbral es por Town Center; en Imperial no hay hallazgos ni consejos de aldeanos; el hábito de la cola del TC solo en Dark y Feudal; no se propone revisar tramos de más de 600 s; la diferencia de clic de Imperial queda como hecho sin recomendación.
- Emite identificadores con parámetros, evidencia, procedencia, veredicto (`strength`, `improvement`, `context`) y tema: uso de la edad alcanzada, ventaja de timing, clic de edad, mejoras de línea (ausentes o a tiempo), counters (acertados u omitidos), primera unidad militar, Idle TC (alto o bajo), bonificaciones de civilización y mejoras no disponibles.
- Entrega hasta 2 fortalezas, 3 mejoras, 4 lecturas estratégicas y 2 objetivos de práctica. No fuerza hallazgos: una partida puede no tener nada que mejorar. Se calcula al leer, así que las partidas ya guardadas muestran el informe nuevo sin volver a subirlas.
- La comprobación de un mismo counter se agrupa en un hallazgo que cita las edades.
- **CI-1a** (experimental, [ci1_effects.md](ci1_effects.md)): disponibilidad coherente (`knowledge/availability.py`: 142 pasos de mejora sin regla, 180 claves de mejora por variante y 72 enlaces de requisito señalados), modelo de efectos con estados y regla de independencia (`knowledge/effects.py`), gramática ampliada a 66 de 281 líneas (`CIV_EFFECTS_VERSION=2`) y estadísticas efectivas por escenario (`analysis/effective_stats.py`). Sin efectos de tecnologías (requieren el DAT, sin autorizar); no cambia catálogo, API, web ni Coach.
- **CI-1b** (experimental): hechos de combate por golpe (`analysis/combat_facts.py`) con la fórmula por clase y el mínimo de daño declarados como no verificados, y proveedor de efectos declarado (`analysis/declared_effects.py`). No simula batallas ni atribuye resultados; los efectos de tecnologías siguen sin fuente ([ci1_effects.md](ci1_effects.md)).
- **CI-0** (`analysis/civ_effects.py`): interpreta las descripciones de civilización del catálogo de esquema 4 (armadura, ataque, HP, alcance, velocidades y coste). Los efectos son «descritos», no verificados en juego. En el catálogo 188329 interpreta 45 de 281 líneas y 25 de 56 civilizaciones tienen algún efecto de combate; los bonus de equipo no se propagan a aliados.

## Backend, persistencia y contrato de API
- Versiones: API `1`, **contrato `6`** (tramos de progresión; `buildings` en `/map` y razón `catalog_changed`), formato almacenado `3`, esquema de resultado `4`, motor `alpha-0.2` (etiqueta sin actualizar).
- Endpoints: `POST /api/uploads`, `GET /api/jobs/{id}`, `GET /api/matches/{id}` y `/build-order`, identidad y perfil, iconos locales (solo loopback), `health`, `version`.
- `investment`, `review`, `strategy` y `progression` se calculan en cada lectura. Análisis con firma antigua: `409 outdated_analysis` (hay que volver a subir).
- SQLite en `data/web/`: partidas, trabajos, ajustes, participantes, identidad, build order, órdenes de inversión y `engine_results` (tabla nueva, no destructiva).
- Límites por defecto: 25 MiB por archivo, 60 s y 1 GiB por análisis, cabecera descomprimida de 64 MiB.
- **Agent Workflow 2.1 y Engineering Maintenance 2 (2026-12-19):** Serena MCP y Chrome DevTools MCP adoptados **bajo demanda** solo para Claude Code, con restricciones fijadas por un piloto (solo lectura y aislamiento; sin ahorro de tokens demostrado); Playwright sigue como herramienta principal y Context7 queda adoptado; todos los MCP siguen deshabilitados en Codex. Fuente única: [mcp_tools.md](mcp_tools.md). Mantenimiento: las expectativas e2e de Economy se actualizaron, la regresión del Tactical Map era una colisión de ids de fixtures (corregida con una guardia), el diagnóstico de los 106 errores de Pyright (preexistentes, de código real) queda entregado sin corregir y los hallazgos visuales H1–H5 quedan pendientes. Detalle: [tasks/engineering_maintenance_2.md](tasks/engineering_maintenance_2.md).
- **Strategic Intelligence 3 (2026-12-19; Validation Harness, solo infraestructura):** `python -X utf8 scripts/si3_harness.py` evalúa S1 (apertura, transición y plan) y las cuatro comprobaciones de coherencia del Coach sobre un banco **sintético** de 9 casos y 27 unidades, con cobertura, precisión selectiva y exactitud penalizada (la abstención nunca infla la precisión), matriz de confusión, Wilson 95 %, kappa de Cohen y alfa de Krippendorff, paquetes ciegos, adjudicación separada y baselines (abstención constante y clase mayoritaria). Sin cambios de algoritmos, umbrales, API ni UI. **Los resultados son sintéticos y no son evidencia de precisión competitiva**; el conjunto reservado está vacío y falta el etiquetado independiente real. Detalle: [si3_validation_harness.md](si3_validation_harness.md), [si3_annotation_protocol.md](si3_annotation_protocol.md), [si3_synthetic_report.md](si3_synthetic_report.md), [tasks/si3_validation_harness.md](tasks/si3_validation_harness.md).
- **Strategic Intelligence 2 (2026-12-19; Strategic Coherence Review + base sintética de SI-3, experimental):** cuatro comprobaciones de seguimiento (`finding.coherence_opening`, `_transition`, `_economy`, `_pivot`) que comparan la hipótesis de S1 (apertura y transición, conocida en T = cierre de su ventana) con las órdenes posteriores; lista propia `Review.coherence` y panel «Strategic coherence» con cinco apartados. Contexto, nunca error ni causalidad: sin plan, resultado ni órdenes rivales; se abstiene si la hipótesis no es reproducible con la información de hasta T (`hypothesis_window_unstable`, `follow_window_incomplete`, `coherence_line_unverified`). Versiones: Review 12/11, contrato 10; S1 sigue en 5; Player Performance sin cambios. Validación solo funcional; **la precisión estratégica no está medida** (SI-3). Detalle: [tasks/strategic_intelligence_2_coherencia.md](tasks/strategic_intelligence_2_coherencia.md), [strategy_coherence.md](strategy_coherence.md).
- **Strategic Intelligence 1 (2026-12-19; Discovery & Design, solo diagnóstico):** sin cambios de código, algoritmos, contratos ni gates. Conclusión: la base estratégica existe (S1, Review, Player Performance) pero no relaciona intención y ejecución en el tiempo; anti-meta y off-meta exigen una población externa no autorizada; la precisión de las etiquetas sigue sin medir. Propuesta pendiente de aprobación: SI-2 Strategic Coherence Review, SI-3 Validation Harness, SI-4 Pattern Intelligence y plan declarado. Detalle: [strategic_intelligence_1.md](strategic_intelligence_1.md).
- **Security Hardening 1.1 (2026-12-19; capacidad y protección de recursos):** `api/capacity.py` reserva de forma atómica (un `Lock`, instancia única bajo `exclusive_instance`) antes de leer el cuerpo: 4 subidas simultáneas, 64 trabajos en cola o en proceso y 2 GiB de almacenamiento temporal contando las recepciones; los tres son topes globales del servidor y responden 503 (RFC 9110) con `Retry-After: 5`; los valores admiten un lote de hasta 50 grabaciones y se ajustan con `RTSLAB_WEB_MAX_CONCURRENT_UPLOADS`, `RTSLAB_WEB_MAX_PENDING_JOBS` y `RTSLAB_WEB_MAX_PENDING_BYTES`. Una recepción tiene un plazo total (`RTSLAB_WEB_UPLOAD_TIMEOUT_S`, 120 s; 408 `upload_timeout` con `Connection: close`), la reserva se libera en cada camino (rechazo, duplicado, cancelación, error, trabajo terminado, reinicio) y un fallo al guardar el resultado de un trabajo ya no deja cuota ocupada: el trabajo se reencola (hasta 2 intentos) o `recover` lo resuelve al reiniciar. **Contrato:** nuevos códigos `capacity_exceeded` (503) y `upload_timeout` (408) en `POST /api/uploads` (OpenAPI y tipos regenerados); 429 (RFC 6585) queda reservado para una limitación por usuario futura y hoy no se emite; el frontend solo muestra su mensaje, sin reintentos automáticos. `Transfer-Encoding` junto con `Content-Length` se rechaza (400): h11, Uvicorn y Starlette conservaban ambas cabeceras. La CI de la API es verbose. Riesgos residuales: la deduplicación ocurre después de la admisión (un duplicado puede recibir 429 o 503 con la capacidad al límite), varias pestañas comparten la cuota, la parada forzada no espera a los hilos de validación ya iniciados, y no se probó con sockets reales, `httptools` ni Linux real. Detalle: [tasks/security_hardening_1_1_capacidad.md](tasks/security_hardening_1_1_capacidad.md).
- **Security Hardening 1 (2026-12-19; recepción y procesamiento de grabaciones no confiables):** la subida rechaza `Content-Length` duplicado o que no coincide con lo recibido y limita la sobrecarga multipart de forma independiente del tamaño del archivo; la limpieza de la subida tiene un único responsable aunque se cancele la petición (también en las ventanas antes de lanzar el hilo, durante `validate_header` y antes de `create_job`) y reintenta un borrado bloqueado; el parser multipart no registra bytes de la entrada, un fallo inesperado deja un único aviso fijo y un fallo de limpieza al arrancar no expone rutas; `run_web.bat` desactiva el registro de acceso; en POSIX el hijo fija `RLIMIT_CPU` (con `SIGXCPU` clasificado como `analysis_timeout` sin reintento) y `RLIMIT_CORE=0`, y en Linux `PR_SET_DUMPABLE=0` y `PR_SET_PDEATHSIG`. Contrato, `src/`, dependencias y Capability Gates sin cambios. **Comprobado:** en Windows y en la CI de Ubuntu (`81f107d`, ejecución 50350530478, los cinco jobs pasan; Linux informativo) las pruebas sintéticas de recepción, cancelación y limpieza, y en Linux real el propio hijo confirma `RLIMIT_CORE=(0, 0)`, `RLIMIT_CPU` con margen, volcados desactivados y `PDEATHSIG=SIGKILL`; **solo simulado, pendiente de validación en Linux real:** la terminación efectiva del hijo al morir el servidor, la señal `SIGXCPU` y la supresión real de un volcado; el tope global de trabajos y subidas se resolvió en Security Hardening 1.1 (más abajo). Detalle, tabla de estados de limpieza y riesgos residuales: [tasks/security_hardening_1.md](tasks/security_hardening_1.md).
- Identidad: perspectiva de la grabación o selección manual; el perfil se recuerda como HMAC.
- **Motores (PI-0):** Spatial, Tactical y Game State se ejecutan al subir, cada uno en su subproceso aislado (30 s y 1 GiB), después de guardar el análisis principal. `GET /api/matches/{id}/map`, `/tactical` y `/production` sirven sus proyecciones. Un fallo deja solo esa sección en `failed`. `RTSLAB_WEB_ENGINES=0` los desactiva.
- **Puertas:** ninguna capacidad está habilitada (el registro de comprobaciones está vacío); `RTSLAB_WEB_EXPERIMENTAL=1` las muestra marcadas. Cada una solo puede habilitarse con el mismo uso de catálogo con el que se evaluó.
- Volver a subir una grabación ya analizada ejecuta solo los motores ausentes, obsoletos, fallidos o calculados con otro catálogo.
- **Catálogo por motor:** con un esquema 4 activo lo usan Spatial y Game State; Tactical se calcula siempre sin catálogo, como en su benchmark. La vigencia y las puertas siguen la configuración efectiva de cada motor. La web distingue la ausencia de catálogo por diseño (Tactical) de una carencia (Spatial y Game State). Al activarlo, el aviso `catalog_unavailable` de Tactical sonará a carencia aunque sea por diseño (texto por ajustar).
- Contrato en `api/openapi.json` (PI-0 solo añade rutas y componentes); los tipos web se regeneran con `npm run gen:api`. Guía: [api/README.md](../api/README.md).
- El laboratorio usa otra persistencia: JSON en `data/app/results/` y CSV en `data/processed/`.
- **Historial local (R2a):** `GET /api/history`. SQLite separa la partida (`games`), el archivo y su perspectiva (`recordings`) y la versión del análisis (filas de `matches` por firma; resultados de motor anteriores en `engine_results_history`). `external_refs` queda preparada para proveedores online, sin nadie que escriba en ella. La primera apertura de una base existente la migra sin reescribir filas y deja `web.sqlite3.v0.bak`.
- **Player Performance 2:** `GET /api/performance` agrega el historial por civilización, apertura, mapa, rival, modo y build, con Wilson al 95 %. `analysis/player_performance.py` (algoritmo 2) es puro; `api/performance.py` reutiliza el agrupado de partidas de Historial y la composición de Match Review (incluidas sus cancelaciones). Aperturas y hallazgos se calculan al leer y se cachean en memoria; nada nuevo se persiste. Las partidas con análisis desactualizado cuentan para resultados, pero no para aperturas ni hábitos.
- **Identidad de partida:** el identificador de cabecera se extrae solo en `save_version` 68.9, y la partida se agrupa si coinciden identificador, build y participantes. Lo ya guardado se evalúa al volver a subir el archivo (`IDENTITY_VERSION` 2). En otra versión cada archivo forma su propia partida. No está comprobado que dos grabaciones distintas de una partida (otro jugador) compartan identificador; si no lo hicieran quedarían como dos partidas, sin mezclar datos.

## Frontend
- Rutas de partida: Match Review, `map` (Tactical Map), `economy`, `military`, `strategy`, `performance` (visible como **Macro** desde Visual 3; la ruta no cambia) y `data`; las rutas españolas antiguas redirigen.
- Textos de partida en inglés (`web/lib/messages/en.ts`). La portada y Ajustes siguen en español (backlog #17), igual que varios avisos que genera la API.
- Estudio visual y capturas sintéticas: `docs/design/`. Inventario de bloques: [web_capabilities.md](web_capabilities.md).
- Military agrupa la composición por línea, con sus mejoras ordenadas; el resto queda en «Other upgrades».
- **R2a:** subida de hasta 50 grabaciones por tanda, una a una y con estado por archivo, y página `/historial` (totales, fecha, mapa, civilizaciones, rating, resultado y enlace al análisis). La fecha sale del nombre del archivo; sin ese patrón es desconocida. Comprobada a 1366 y 390 px con API simulada.
- **`/performance` (en inglés):** filtros (por defecto, el modo más jugado y su build más reciente), hábitos del Coach, observaciones frente al resto de partidas, «Civilization meta», matriz civilización × apertura y evolución del win rate y del rating. Validada con datos sintéticos a escritorio y 390 px; pendiente de la prueba del Product Owner.
- **Coach 6 (experimental en sus parámetros nuevos):** integra la disponibilidad y los efectos de CI-1a, añade `tree_options` a la ventana de edad y `opposes_your_line_damage` a la bonificación de armadura del rival, y declara que no cuantifica combate ([coach_engine.md](coach_engine.md)).
- **Coach 8 (reglas y umbrales experimentales, contrato HTTP 8):** además de si una respuesta o mejora se ordenó, revisa cuándo. `finding.counter_late` (más de 180 s desde que la línea rival llegó al mínimo y el árbol propio ofrecía un counter) y `finding.line_upgrade_late` (más de 300 s y la línea aún en uso); `matchups` distingue respondida, tardía, sin orden, ya ordenada, cubierta por la composición, sin margen y desconocida; `checks` registra por regla si se pudo evaluar. Usa la cota superior de CAL-1 cuando falta la llegada observada, así que la evidencia es `estimated`. Los tiempos son de órdenes: no se afirma que el jugador viera al rival. Player Performance divide cada hábito por las partidas donde su regla se pudo comprobar. Detalle: [coach_engine.md](coach_engine.md).
- **Visual 1 (interfaz web, sin cambios de contrato ni de algoritmos):** sistema de diseño Obsidian compacto con «Comfortable / Compact»; «Key moments» es una timeline interactiva en espejo (edades, unidades militares y tecnologías por jugador) con zoom, agrupación, capas, ventanas del Coach numeradas y sincronización con el mapa en ambos sentidos; Match Review con raíl de revisión; la pestaña de partida «Performance» se llama **Execution** (misma ruta); Military y Player Performance en columnas. Las estimaciones de llegada no están en el contrato web: solo aparecen en las ventanas de los hallazgos que las declaran. Tras la validación del usuario: fichas de órdenes con identidad y cantidad ordenada, y paneles de Economy y Military sin estirar. **El mapa no aparece con la configuración por defecto porque sus capas están `gated`**; diagnóstico, propuesta de pestaña Tactical Map, Coach y matriz de KPI en [tasks/visual_1_diagnostico.md](tasks/visual_1_diagnostico.md). Capturas sintéticas: [design/visual1](design/visual1/README.md).
- **Match Review:** «What to improve» y «Practice next» (lo verificable desde las órdenes), «Key moments to review» (intervalos sin juicio), «What you did well», «Match timeline» y «Strategic review» (contexto sin intervalo), con la evidencia desplegable. Bajo las mejoras, una línea de cobertura de las comprobaciones del Coach (`review.checks`). Los mismos textos se usan en Military y Execution.
- **Visual 3 (2026-12-17, solo web):** Semantic Zoom del mapa (vista general, intermedia desde 2× y detalle desde 4×) con clave de acciones y sin iconos de unidad (el contrato no trae identidad de unidad por orden); Economic Technology Timings en Economy (primera orden observada por tecnología, diferencia absoluta y relativa a la llegada de edad solo si ambas son observadas y de la misma edad; **brecha de contrato:** falta la disponibilidad por civilización y la edad requerida de cada tecnología); Execution pasa a Macro (Idle TC y Town Centers primero, Commands per Minute secundario). Diagnóstico de Coach 9 sin cambios de motor: [coach_9_diagnostico.md](tasks/coach_9_diagnostico.md).
- **Tactical Map (pestaña propia desde Visual 2; el mapa es el de PI-1):** terreno, TC iniciales, recursos iniciales, órdenes de construcción y fortificación y destinos ordenados, con capas, filtros por jugador y acción, deslizador temporal, zoom e inspección. Encima, las ventanas del Coach con la misma numeración que Match Review; la ventana y el instante se comparten entre pestañas y por dirección (`?from=&to=`, `?t=`). Consume `/map` y `/tactical`; no muestra producción. Canvas 2D sin dependencias nuevas.
- **PI-1.1:** nombres y categorías de edificios con símbolos propios, TC ordenados distintos del inicial, murallas y puertas seleccionables, filtros por categoría, orientación isométrica o cenital y densidad de órdenes. Capturas sintéticas en `docs/design/pi1_1/`.
- **Las capas solo se ven con la API en modo experimental**, porque ninguna capacidad está habilitada. La pestaña existe siempre y explica cada bloqueo (`gated`, `not_computed`, `failed`, `unsupported`, petición fallida). La web no tiene interruptor propio.
- Data & Methodology empieza con **Data Coverage**: los seis KPI centrales, con Idle TC como estimado y los otros cinco como no disponibles, sin cifras. En modo experimental añade «Map engines» (versión, configuración, catálogo, puertas y límites).
- Validado para escritorio; ultrawide, 4K, tablet y móvil sin auditar (del mapa solo se comprobó que no desborda a 390 px).

## Validaciones y datasets
| Fuente | Alcance | Qué demuestra |
|---|---|---|
| Identificador de partida, 2 grabaciones propias 68.9 (build 188329) | R2a, con autorización | Un solo candidato por archivo, estable entre lecturas y distinto entre las dos partidas; en la de V-R2 cae donde estaba el identificador que confirmó el servicio. Migración, versionado y deduplicación correctos en bases temporales. No cubre otra versión ni la grabación de otro jugador |
| Game State v4 frente a v3, 30 muestras SAGE (67.2), ya expuestas | Comparación exploratoria, 2026-12-15 | Identificación 57 frente a 45 verificadas de 66 (0 contradichas); cobertura 606 frente a 221 emparejadas de 612; MAE de aldeanos 1,664 → 1,629 y de militares 1,330 → 1,037 (IC 95 % de Δ excluye 0); cotas, máximo pedido, Idle TC y Coach sin regresión. No es evaluación independiente ni valida 188329 ([detalle](game_state_engine.md)) |
| Cancelaciones, 1 grabación propia 68.9 (build 188329), con autorización | Contraste PI-3a, 2026-12-15 | Estructura sin discrepancias (3729 acciones, 0 sin decodificar). Caso observado (3 Centurions pedidos y cancelados en el mismo castillo): 3 pedidos, 3 cancelados, 0 netos. 15 cancelaciones: 6 emparejadas, 3 ambiguas (aldeanos), 6 sin ítem pendiente (cuarteles). Sobre SAGE (67.2), el hueco individual verifica 57 de 66 cancelaciones con cola a 1 s frente a 45 del hueco por grupo (ninguna solo por grupo) y empareja 606 de 612 frente a 221; es hipótesis, no cambio de motor. Una sola partida: no valida precisión, no habilita ninguna puerta; los pasos B7 a B11 de P1-B deciden la hipótesis ([detalle](game_state_engine.md)) |
| SAGE (CC0), 10 candidatas; 3 a 1 s | Build 175278, Arabia 1v1, ELO 2100–2300 | BUILD 900/900, colas 1 601/1 601, RESEARCH 251/251, edades 36/36, `amount` total; órdenes = 56–94 % de la producción real |
| SAGE, desarrollo y regresión (1 + 9) | Build 175278; ya expuestas | T1–T14, RV1 y RV2 de [tactical_engine.md](tactical_engine.md) |
| SAGE, evaluación independiente (20) | Build 175278, 8 mapas, ELO 1350–2500 | [Resultados](benchmark_results.md) y veredictos de producto, con [protocolo](benchmark_protocol.md) congelado. Ya **expuestas**: para cambios posteriores solo sirven de regresión |
| SAGE, Game State (1 de desarrollo, 9 de evaluación) | Ídem; catálogo de otro build | Hipótesis H1–H26 de [game_state_engine.md](game_state_engine.md) |
| Observaciones manuales propias | 10 partidas de desarrollo y 1 independiente | Error de Idle TC v1 |
| Pruebas del usuario con partidas reales | W1, R1, C1, I1.3, C2b.4, la partida Romans contra Lithuanians y GS-T nivel 2 | Utilidad percibida y defectos de presentación; no precisión |
| Fixtures sintéticos | S1, revisión, API y web | Comportamiento de las reglas; no precisión en partidas reales |

Sin demostrar: equivalencia entre los builds 175278 y 188329, validez para 800–1600 de ELO, precisión de S1 y del Coach. SAGE es referencia experimental y vive fuera de Git en `data/external/`.

## Estado de las pruebas
Núcleo y API: bloque Coach 8; web: Visual 2 (2026-12-16). La fila de motores es la de PI-0 y la de migración, la de R2a:

| Suite | Resultado | Registro |
|---|---|---|
| Núcleo | 532 ejecutadas, 5 omitidas, sin fallos (en el worktree) | Coach 8 |
| API | 103 ejecutadas en `.venv-web`, 4 omitidas, sin fallos (`openapi.json`, tipos web y fixtures regenerados) | Coach 8 |
| Web | typecheck y lint sin errores, 82 unitarias y 115 e2e pasan (6 de captura opcionales omitidas) | Visual 3 |
| Ruido del Coach, 30 muestras públicas | 58 informes: 44 sin nada que mejorar; mejoras restantes, 16. Mide cuántas veces salta cada regla, no su acierto ([detalle](coach_engine.md)) | Coach 5 |
| Web contra la API real, muestras públicas | Base temporal creada con el código anterior a PI-0: `not_computed` y, tras volver a subir, mapa completo. Sin modo experimental no aparece nada. Mover el deslizador tarda 22–46 ms con hasta 2 000 destinos (Edge, un equipo) | PI-1 |
| CI en GitHub Actions (`5c02695`, 3.ª ejecución; primera en `a15876a`) | Windows, obligatorio: núcleo 572 ejecutadas (5 omitidas) y paridad con Streamlit 4, API 105 (4 omitidas), sin fallos. Web: typecheck, lint, 86 unitarias y tipos generados sin deriva. Linux, informativo: API 105 sin fallos (5 omitidas, incluidas las pruebas de límites POSIX); núcleo 563 con 20 errores del guardián de privacidad de las pruebas, corregidos en `d54afa8` (ejecución 50335964250: los cinco jobs pasan, núcleo 593 en Windows y Linux, API 105) | Engineering Foundations 1 y 1.1 |
| Pyright | `src`, `tests` y `scripts`: 109 en la base; en los archivos Python cambiados del Coach, 0 diagnósticos | Coach 5 |
| Migración desde el código anterior y muestras públicas | Base temporal creada con el código previo: filas intactas, copia de seguridad, 8 partidas, duplicados reconocidos y ningún nombre en el historial. Con 67.2, mapa y civilización quedan desconocidos | R2a |
| Motores en la API, 30 muestras públicas | Subproceso aislado: máximo 3,1 s y 110 MB por motor; 91 KB comprimidos por partida; respuesta máxima 870 KB; 0 fallos; 29 `ok` y 1 `incomplete_match`; Tactical y Game State iguales al motor directo | PI-0 |

- El núcleo se ejecuta en el worktree o en una copia limpia, nunca en el repositorio principal. Las pruebas con partidas reales se omiten salvo `RTSLAB_ALLOW_PRIVATE_RECORDINGS=1`, que solo define el usuario.
- Dos pruebas de Streamlit fallan en el entorno local con assets y datos reales (decisión 43).
- Playwright: cierres bloqueados en el entorno de Codex y arranque con Webpack (backlog #18).

## Limitaciones y deuda técnica
- Cabecera propia atada a 68.9: un parche puede degradar el análisis (E5, compatibilidad por build, pendiente).
- Versionado (E2), mínimo hecho en R2a: se conservan los análisis de firmas anteriores y los resultados de motor sustituidos. La web no conserva la grabación, así que reanalizar exige volver a subirla; un análisis antiguo aparece en el historial como desactualizado.
- R2a: no hay borrado desde la interfaz, y la copia `web.sqlite3.v0.bak` contiene los mismos datos que la base (a tener en cuenta en la política de retención).
- CI en Linux (informativa por decisión; pasa desde `d54afa8`, Engineering Foundations 1.1): en POSIX `shutil.rmtree` abría las entradas con nombres relativos a un descriptor (`os.open('data', dir_fd=...)`, sin el descriptor en el evento) y `tests/private_data.py` los resolvía contra el directorio de trabajo, tomando una carpeta temporal `data` por la privada: 20 falsos positivos en `test_k1`, `test_knowledge_v4` y `test_strategy_upgrades`. El guardián reconstruye ahora la ruta real del hijo con los datos del propio `shutil` (comprobando que el descriptor es su padre) y le aplica el mismo bloqueo; además bloquea `shutil.rmtree` de una ruta privada o de un ancestro, la raíz incluida. Sin exención general, con degradación segura si cambian los nombres internos de `shutil` (fallo cerrado); sigue sin cubrir cambios concurrentes de rutas. La prueba de simulación con descriptor solo corre en Windows; en Linux la cubre la limpieza real. En Windows, cuatro pruebas comparaban una ruta temporal con su versión resuelta y fallaban con el nombre corto `RUNNER~1` del runner; la CI usa `RUNNER_TEMP`, y las pruebas siguen asumiendo rutas temporales canónicas.
- Persistencia duplicada entre web y laboratorio. CI mínima y `pyproject.toml` desde Engineering Foundations 1; los locks de Python siguen sin hashes y sin escaneo de vulnerabilidades. `README.md` y `setup.bat` aún anuncian Python 3.11 o superior, y solo 3.13 está validado.
- PI-0: sin catálogo de esquema 4 la producción no estima tipos en parte de los edificios ni capacidad; los límites por `rlimit` (no Windows) no se han ejecutado; el análisis de una subida puede alargarse hasta 90 s si los tres motores agotan su plazo.
- PI-1 y PI-1.1: el mapa no está comprobado en un dispositivo táctil y solo parcialmente con una grabación 68.9 (TC y recursos, por el Product Owner); con ×1 las casas, granjas y «otros» se distinguen poco; el color del terreno solo separa tipos; «Probable water» es una estimación a partir de los peces iniciales; sin catálogo de esquema 4 no hay alcances de fortificaciones.
- `aocref` sin licencia: sustituir antes de distribuir o comercializar.
- Defectos abiertos de las pruebas reales ([backlog C2b.5](tasks/c2b_5_estabilizacion_backlog.md)): #15–#26 y #28–#36. El #27 está corregido, pendiente de validación funcional.
- **Coach 5:** umbrales sin validar con partidas etiquetadas; no conoce recursos, bajas, combates ni posiciones; las mejoras ausentes dependen de los requisitos del catálogo (según su fuente, Husbandry exige Bloodlines, así que no se sugiere a civilizaciones sin Bloodlines).
- Calidad de datos del Knowledge Engine: resuelta en el esquema 4, activo en local. Sigue: huella de edificios desconocida, efectos de tecnologías y bonificaciones sin ejecutar, y fuentes que derivan del mismo DAT (no hay validación independiente en 188329).
- Pendientes tras C2b.5b: precisión estratégica sin validar con partidas etiquetadas; refuerzos con Skirmishers sin Spearmen sin clasificar; sin aviso de final temprano si la partida acaba antes de Feudal; la ausencia de recomendaciones se explica solo en general; cobertura visual parcial de los mensajes nuevos.
- Pendientes tras GS-T nivel 2: ver «Progression Engine».
- Dos errores de Pyright preexistentes en `api/tests/coach_fixtures.py:298` (`str | None` pasado donde se espera una ruta; uno por `__new__` y otro por `__init__`). Solo afectan a fixtures.
- El análisis del producto no consume aún tributos, murallas, bengalas ni patrones de actividad militar. El laboratorio espacial sí usa las órdenes de muralla.

## Game State Engine (experimental; en la API tras puertas, sin interfaz)
`analysis/game_state_v3.py`, **algoritmo 3** (cotas inferiores; el informe de laboratorio lo usa por defecto) sobre las colas de `game_state_v2.py`; los algoritmos 1 y 2 se conservan como baseline. Contrato, resultados y límites: [game_state_engine.md](game_state_engine.md). La API guarda una proyección (`/production`). Desde PI-3a (2026-12-15) la web muestra en Military y Economy las cancelaciones y órdenes netas por unidad, tras la puerta `production.ordered`, y el Coach descuenta esas entradas solo si la puerta está `enabled` (hoy, en ningún build). Strategy, Investment e Idle TC siguen usando órdenes brutas. Desde Game State v4 (2026-12-15, experimental) el motor de producción usa el hueco de cancelación por unidad; v3 sigue como baseline. Las subidas anteriores piden volver a subir la grabación.

| Capacidad | Evidencia | Evaluación (9 partidas SAGE 175278) |
|---|---|---|
| Cancelaciones de cola | observado (ítem afectado reconstruido) | Precisión 33/33 (18 no verificables), recall 13/14 |
| Tipo de edificio productor | observado | 1630/1630 |
| Enlace `BUILD` ↔ ID de instancia | reconstruido | 301/301; cubre 301 de 1349 entidades (sin mejora frente a la fase 1) |
| Cotas inferiores de unidades y aldeanos | reconstruido, **no garantizado** | Algoritmo 2: 26 y 40 violaciones de 1110 en las 20 independientes. Algoritmo 3: 0 en las 30, **regresión sobre datos expuestos** |
| Unidades creadas | estimado | MAE aldeanos 1,18 (fase 1: 1,38), militares 0,38 (0,78); sesgo positivo creciente |
| Máximo tras cancelaciones | estimado | 0/408 violaciones |
| Construcción cancelada | reconstruido | 5/5 |
| Capacidad de población | estimado | Mediana 0, 90 % a ≤ 10 (desarrollo: 73 %) |
| Fin de construcción y de tecnología | estimado | Como la fase 1: medianas 4,2 s y 0,8 s |
| Modificadores verificados | estimado | Blackwood ×2; Wei, aldeano gratis por mejora económica (solo en desarrollo) |

El MAE de aldeanos **no superaba su criterio tal como se registró** (1,35; pedía ≤ 1,24). Lo supera tras corregir la interpretación del hueco de cola después de ver la evaluación: ese resultado no es una prueba a ciegas.

**Rechazado:** regla de duplicados, calibración, constructores dinámicos, Idle TC experimental (MAE 55,9 s frente a 60,2 s) y `SYNC.total_res` como existencias en el último tercio.

**Desconocido:** órdenes no aceptadas, población viva, bloqueo, existencias por recurso, recolección, bajas, daño, combates y posiciones.

**Altas y bajas por `SYNC`: descartadas (2026-12-14).** En 3 partidas expuestas (67.2) las altas dan precisión 0,931 y cobertura 0,282 (umbrales 0,95 y 0,50) y las bajas, precisión 0,755 (0,90). Ningún motor lo usa; se sigue con el estimador actual. `obj_count` **no es un recuento de unidades**: incluye proyectiles, efectos y restos. La coherencia interna da 1,0 aun con errores, así que no valida nada en 68.9. Detalle: [sync_intelligence.md](sync_intelligence.md).

**Cobertura de cancelaciones (30 muestras públicas, 175278; no es precisión):** 612 comandos, 221 emparejados, 288 ambiguos (286 de aldeano) y 103 sin ítem (17 %). Ninguna ambigüedad en unidades no aldeanas.

**Sin verificar:** 68.9 / 188329 (el formato de cancelación se leyó sin discrepancias en una partida, pero la precisión no está medida), ELO fuera de 2100–2300 y mapas distintos de Arabia.

| Componente futuro | Qué necesita |
|---|---|
| Órdenes rechazadas | P1 y una señal nueva; es el principal error restante |
| Población y housed | P1 (partida D) y verificar la capacidad en 68.9 ([estudio](../research/housed_time.md)) |
| Recursos | Solo una cota inferior débil, por medir (P6) |
| Bajas, daño, combates | Fuente autorizada o simulación; sin vía actual |

## Tactical Intelligence (experimental; en la API y en el mapa tras puertas; consolidación UX del 2026-12-15: Moments compactos, Map Replay y órdenes netas, ver [product_integration.md](product_integration.md); PI-2 añade contacto, puntos de revisión, ventanas e hipótesis y enlaces a edificios en modo experimental)
`analysis/tactical.py`, `tactical_review.py` y `military.py` (**algoritmo 2**; reglas de entidad 2 opcionales como algoritmo 3), `ingest/unit_commands.py`, laboratorio `scripts/tactical_report.py`. Contrato `tactical.experimental/1`, resultados y límites: [tactical_engine.md](tactical_engine.md). La API guarda una proyección (`/tactical`); la web muestra de ella solo los destinos ordenados, en modo experimental. El Coach no la consume.

| Capacidad | Evaluación (9 partidas SAGE 175278) | Veredicto |
|---|---|---|
| Selecciones por comando, con reutilización en `MOVE`/`ORDER` | 16 de 18 acciones exactas; `SPECIAL` 815/816, `UNGARRISON` objetivos 375/383 | casi exacto; criterio 0,999 no superado en dos |
| Dueño y clase de entidades | Dueño 1243/1243; militar 290/290, aldeano 630/630, edificio 305/307; recall militar 0,72 | pasa |
| Familia de unidad | 71/71, cubre 26 % | pasa |
| Grupos de selección | Cohesión 0,86 casillas (azar 10,4) | pasa |
| Candidatas a contacto y presión | Precisión 0,55 / 0,22 / 0,41 (recall ≥ 0,99) | **no pasa** |
| Cinco momentos amplios por partida (baseline) | 0,79 con daño; baseline por volumen 0,71 | **no pasa** |
| Cinco primeros puntos de revisión (RV1) | 0,89 con daño en el instante; momentos 0,31, volumen 0,42 | pasa, **en datos ya expuestos** |
| Todos los puntos de revisión (RV2) | 0,45; inicio de episodio 0,43 | **no pasa** |

**Evaluación independiente (20 partidas):** `hostile_target/1` 0,92 / 0,88 y los 5 primeros puntos 0,89, **GO**; lista completa, presión, momentos amplios y clase del objetivo, **NO-GO**. **Adoptado** `hostile_target/1` como señal de contacto del laboratorio, con `review/1` sin cambios. Detalle: [benchmark_results.md](benchmark_results.md).
**Desconocido:** posiciones, combates, bajas, daño, tipo de la mayoría de las unidades e intenciones.
**Sin verificar:** 68.9 / 188329. Admitidos `SPECIAL` con byte 26 = 1 (significado desconocido) y el inicio Nomad, medidos solo en partidas expuestas.

## Análisis espacial
**Experimental**; la API guarda una proyección (`/map`) que la web dibuja en modo experimental; no lo consumen Strategy ni el Coach: PoC (`85272fa`), reconstrucción de recursos (`eab46f5`) y fase 3 (`d908cfd`; 2026-12-13). Contrato: [spatial_engine.md](spatial_engine.md). Resultados y límites del PoC y los recursos: [estudio](../research/spatial_intelligence_feasibility.md), §12–§16; de la fase 3: `spatial_engine.md`.
- `analysis/spatial.py`: zonas de órdenes BUILD en un 1v1, señal de tower rush y geometría de amenaza (oro, piedra y campamentos más cercanos; presión territorial como hipótesis). Con un catálogo de esquema 4 del mismo build añade el alcance base como referencia.
- `ingest/initial_objects.py` y `analysis/resources.py`: objetos iniciales desde la cabecera, depósitos, lado geométrico y relación con campamentos. Solo estado inicial.
- `ingest/start_positions.py`: TC inicial; respaldo del anterior.
- Versiones: `spatial.ALGORITHM_VERSION = 2`; modelo del mapa (`spatial_view`) 3; tabla de efectos de alcance y huella en `knowledge/overrides/range_effects.json` (build 188329).
- Validado en 175278 / 67.2: oro, piedra, reliquias, aldeanos y TC con precisión y recall 1,0 en 9 partidas. Sin catálogo, **incompletos:** bayas 0,76, madera 0,84, pastoreo 0,38, caza 0,22 de recall. Con las categorías del esquema 4 (regresión descriptiva, no independiente): bayas, madera y pastoreo 1,0; caza 0,96 de recall y 0,88 de precisión.
- Órdenes: `forward` 23/23 y 0 falsos entre 748 `home`; responder siempre `home` ya daba 97 %.
- **68.9 / 188329 sin verificar.** Pendiente la comprobación del Product Owner con `scripts/spatial_report.py` (mapa HTML con deslizador; `--diagnose`).
- **Fase 3:** terreno y elevación, áreas de alcance nominal y potencial (el efectivo es siempre desconocido), exposición de recursos, territorio, hipótesis para ambos jugadores y mapa HTML interactivo (`--html`). Alcances solo con un catálogo de esquema 4 del mismo build (`--catalog`).
- En 175278: terreno 100 % en 9 partidas; 13 de 13 fortificaciones terminadas representadas. **No mide precisión estratégica.**
- Sin obtener: posiciones de unidades a lo largo del tiempo, finalización de edificios y tecnologías, guarnición, transitabilidad, daño y bajas. `SYNC`: §13, sin ampliar.

## Próximos incrementos y dependencias
| Incremento | Depende de |
|---|---|
| Visual 1: comprobar V1–V5 en tu monitor, con iconos y partidas propias | Product Owner: [product_owner_checks.md](product_owner_checks.md) |
| Coach 8: juzgar si las señales nuevas son útiles (C8-1 a C8-5) | Product Owner: volver a subir las grabaciones y revisar [product_owner_checks.md](product_owner_checks.md) |
| Player Performance: comprobar PP1–PP4 con el historial real | Product Owner: volver a subir las grabaciones y revisar [product_owner_checks.md](product_owner_checks.md) |
| **Core KPI Coverage** (prioridad técnica posterior, 2026-12-16): Idle TC, Idle Villager Time, Housed Time, Eco K/D, aldeanos vivos y Military K/D ([disponibilidad](tasks/visual_1_diagnostico.md)) | Idle TC: herramientas de validación listas (Core KPI 1); faltan las sesiones controladas del usuario ([procedimiento](idle_tc_validation.md)). Los otros cinco: una fuente de estado completo, hoy sin vía |
| Ampliar la validación de Military (GS-T nivel 2) a otras líneas y civilizaciones | Partidas ya analizadas por el usuario |
| Validación funcional de #27 en Strategy y Match Review | Product Owner, con la partida de referencia |
| Validar S1 y Coach con partidas etiquetadas | Autorización de cada grabación |
| E5: compatibilidad por build | Antes de la beta |
| Comprobar que las grabaciones de dos jugadores de una partida se agrupan | Product Owner: una grabación de otro jugador de una partida propia |
| V-R2: fuentes online ([informe](../research/online_sources_vr2.md), 2026-12-14). Cerrada con GO técnico y sin permiso de producto. Nada integrado | R2b y R2c sin autorizar; convendría pedir permiso a World's Edge antes |
| R3 Coach v0 ampliado → R4 beta privada | Datos validados, privacidad y retención |
| Efectos verificados por civ desde el DAT (`genieutils-py`) | Autorización de dependencia y de lectura de la instalación |
| Game State Provider externo ([estudio](../research/full_game_state_discovery.md)): hoy NO-GO; contactar y vigilar `librematch/genie` | Product Owner: enviar o descartar los borradores privados (`research/_private/`) |
| Aplicar bonificaciones a cálculos | Verificación una a una y un encargo nuevo |
| Comprobar lo espacial en 188329 | Product Owner: partida de referencia y otra |
| Comprobar el informe de estado temporal v2 en 68.9 | Product Owner: una partida propia ([cómo](game_state_engine.md)). El informe v1 ya se ejecutó sin errores en una partida de 35:18 (comprobación funcional, no de precisión) |
| Habilitar el mapa y los destinos fuera del modo experimental | E1 del Product Owner en 68.9, registrada en `api/capabilities.py` |
| PI-2: puertas de contacto, puntos de revisión y mapa táctico (implementado como experimental el 2026-12-15, [diseño](product_integration.md)) | E1 y E2 (etiquetado ciego de 3 partidas); las dos capacidades nuevas no se habilitan sin E2 |
| Comprobaciones del Product Owner, en orden | [product_owner_checks.md](product_owner_checks.md) |
| Muestra independiente nueva para cotas v3, reglas de entidad 2, Nomad y revisión sobre `hostile_target/1` | Autorización de descarga y criterios fijados antes |
| Tactical: etiquetado de momentos | Product Owner ([protocolo](tactical_labeling.md)) |
| Tactical: identificar el `SPECIAL` no reconocido en 68.9 | Product Owner (`scripts/p1_diagnose.py`) |
| P1: cancelaciones, rechazos y housed | Product Owner ([protocolo](p1_protocolo.md), con `scripts/p1_diagnose.py`) |
| Game State: órdenes rechazadas y más enlaces | Resultados de P1 |
| Validar las categorías de recursos fuera de la muestra conocida | Partidas no usadas y, para la caza, separar la fauna sin comida |
| Calibrar las hipótesis espaciales | Partidas etiquetadas por una persona |
| Conectar lo espacial a Strategy y Coach | Esa comprobación y un encargo nuevo |
| GS-P | Aprobación |

## Documentación desfasada
En cada caso manda el código o el commit:
| Documento | Dice | Vigente |
|---|---|---|
| `README.md`, `ARCHITECTURE.md` | Producto Streamlit, sin análisis militar | Web + API con estrategia, inversión y revisión |
| `docs/technology_progression.md` | Estudio sin implementar | Nivel 2 integrado; estado estimado experimental en el Game State, sin conectar |
| `docs/next_task.md` | Proponer K1 | K1 integrado (`3c3cb5f`) |
| `docs/web_quickstart.md` | Informe y secciones en español | Cinco pestañas en inglés |
| `AGENTS.md` | La UI actual sigue en español | Vistas de partida en inglés; portada y Ajustes en español |
| `docs/web_architecture.md`, borrador World's Edge | No persistir nombres de rivales | La base local los guarda (decisión 59) |
