# Roadmap (por prioridad, sin fechas ni compromisos)

Estado: Alpha 0.1 publicada (`v0.1.0-alpha`). Alpha 0.2 (rediseño visual, iconos locales opcionales e importador) en revisión mediante el PR #1, abierto.
`feature/alpha-03-p0` **nace de `feature/alpha-02-ui`, no de `main`**: no puede integrarse antes que el PR #1. Si Alpha 0.2 cambia durante la revisión, hay que traer esos cambios a esta rama.

Leyenda de fuentes: **[actual]** posible con lo que contiene el replay hoy · **[+KB]** requiere la base de conocimiento (costes, unidades, tecnologías) · **[nueva fuente]** requiere estado del juego que el replay no tiene.

## Visión
RTS Performance Lab debe evolucionar de herramienta de análisis visual a **entrenador personal de Age of Empires II**: identificar errores, oportunidades de mejora, decisiones estratégicas y momentos relevantes, y proponer acciones concretas para la siguiente partida. Es el destino, no el alcance actual: un diagnóstico solo puede apoyarse en datos validados.

## Dirección de producto (decidida el 2026-12-09): micro-SaaS web de entrenamiento
RTS Performance Lab será un **micro-SaaS web** de entrenamiento personalizado para AoE2. Principios no negociables: sin instalación obligatoria, sin acceso a memoria, sin inyección de código, sin captura de pantalla como requisito, sin procesos de monitorización del equipo, sin credenciales de Steam/Microsoft, sin asistencia en vivo, respeto a la privacidad y visibilidad de los jugadores, solo fuentes y métodos autorizados, análisis posterior a la partida. La **carga manual** de grabaciones es la vía inicial; la sincronización solo si hay autorización escrita.

Streamlit queda como **laboratorio interno** (sin nuevas funciones visuales; UI.3 pospuesta con su especificación intacta). El motor (`events/`, `ingest/`, `metrics/`, `knowledge/`) se reutiliza tal cual detrás de una API.

Documentos: `docs/web_architecture.md` (arquitectura, reutilización, localhost) · `docs/plan_motor_datos.md` (motor de datos) · `research/official_sources_matrix.md` (fuentes oficiales y condiciones) · `research/sage_s0_s1.md` (SAGE) · borradores de contacto, sin enviar, en `research/_private/` (privado).

**Meta tentativa:** beta web privada (gratuita) en febrero de 2027; posible lanzamiento comercial en marzo, **condicionado** a validación técnica, legal y comercial. Marzo es una decisión go/no-go, no un compromiso: el uso comercial de contenido del juego requiere permiso de Microsoft que hoy no consta.

## Prioridades (2026-12-10, tras integrar R1 y C1)
La limitación principal ya no es la interfaz, sino la calidad y profundidad de los datos económicos y militares. Se priorizan **datos nuevos, útiles y fiables** sobre gráficos nuevos. Ninguna fase se ejecuta sin aprobación.

| Orden | Id | Qué | Documento | Estado |
|---|---|---|---|---|
| 1 | **K1** | Catálogo v2: edad por civ, edificio, requisitos, líneas y sustituciones; el Coach deja de usar tablas manuales; mensajes «el motor actual no puede…» | `docs/tasks/k1_catalogo_v2.md`, `docs/tasks/k1_auditoria.md` | **integrado (2026-12-10, `3c3cb5f`)**; catálogo esquema 3 |
| 1 (paralelo) | **E6a** | Corrección acotada de Idle TC (`amount` total) | `docs/tasks/e6a_idle_tc.md`, `docs/tasks/e6a_auditoria.md` | **integrado como experimental (2026-12-10, `da3bb15`)**; MAE SAGE 150,3 → 76,6 s |
| 2 | **GS-P** | Game State Engine. **Fases 1 (reconstrucción temporal) y 2 (cancelaciones y modificadores verificados) integradas como experimentales** (2026-12-13; `docs/game_state_engine.md`). **Game State v4 (2026-12-15, `10254f0`): hueco de cancelación por unidad, experimental; comparación con SAGE en `docs/game_state_engine.md`; falta P1-B para validarlo en 188329.** **PI-3a (2026-12-15, `bf16df3`): cancelaciones y órdenes netas por unidad tras puertas.** Quedan P1 en 68.9 (herramienta lista), P3 y P4 (manuales), P6 y P8; fuentes de estado real en `research/full_game_state_discovery.md` | `research/game_state_engine.md` | pendiente de aprobación |
| 2b | **TI-1 / TI-2** | Tactical Intelligence: actividad militar en el espacio y el tiempo; puntos de revisión | `docs/tactical_engine.md`, `docs/benchmark_results.md` | **experimental; evaluado en 20 partidas independientes (2026-12-13)**: la variante de objetivo rival y los 5 primeros puntos pasan; la lista completa y la presión no. Siguiente: comprobación en 68.9 y etiquetado antes de integrar **PI-2 (2026-12-15): contacto, puntos de revisión, ventanas e hipótesis y enlaces a edificios en el mapa, solo experimental; E1 y E2 pendientes ([evaluación](docs/pi2_coach_signals.md)).** |
| — | **SI-F0** | Spatial Intelligence, fase 0: estudio de viabilidad | `research/spatial_intelligence_feasibility.md` | **documentado (2026-12-12)** |
| — | **SI-F1** | PoC espacial: geometría de órdenes BUILD, posiciones iniciales experimentales e informe con mapa | `docs/spatial_engine.md`, `docs/tasks/spatial_poc.md` | **integrado como experimental (2026-12-13, `85272fa`)**, validado en build 175278; sin conectar a Strategy ni Coach hasta comprobarlo en 188329 |
| — | **SI-F2** | Recursos y mapa iniciales, depósitos, geometría de amenaza y mapa con deslizador | `docs/spatial_engine.md`, `docs/tasks/spatial_resources.md` | **integrado como experimental (2026-12-13, `eab46f5`)**; oro y piedra cumplen en 175278, bayas, madera y animales incompletos; 188329 sin verificar |
| — | **SI-F3** | Terreno, alcances, exposición de recursos, territorio, hipótesis y mapa interactivo | `docs/spatial_engine.md`, `docs/tasks/spatial_threat_territory.md` | **integrado como experimental (2026-12-13, `d908cfd`)**; sin verificar en 68.9 ni medido contra estrategia |
| 3 | **I1–I3** | Inversión nominal por recurso, edad, participante y tipo; validación SAGE; tabla en Economía y hallazgos del Coach | `docs/economy_engine_proposal.md`; decisiones 72–73 | **I1.1–I1.3 integrados (2026-12-10)**; I1.4 (hallazgos del Coach) integrado dentro de C2b (decisión 75) |
| 4 | **C2** | Match Review en 30 s, terminología competitiva en inglés, navegación Match Review · Economy · Military · Strategy · Performance; Técnica → Data & Methodology sin perder información | decisiones 64–66 y 74; criterios en `docs/product_acceptance_criteria.md` | tras K1 e I1; sin rediseño completo |
| 4a | **C2a** | Estudio visual: tres direcciones con maquetas sintéticas | `docs/design/c2a/` | **aprobado (2026-12-11): Obsidian** con escudos de civ e iconos locales (decisión 76) |
| 4b | **S1** | Strategy Intelligence: motor de aperturas, transiciones y estrategia general | `docs/tasks/s1_strategy_intelligence.md` | **S1.0 y S1.1 integrados como experimentales (2026-12-11, decisión 77)**; validación con partidas reales etiquetadas pendiente. **#27 corregido (2026-12-13, `8e26ae4`; algoritmo 3)**, pendiente de validación funcional del usuario |
| 4c | **C2b** | Interfaz unificada con S1 e inversión (absorbe I1.4): motor de revisión, contrato 4, armazón Obsidian y cinco pestañas | decisión 75; `docs/tasks/c2b_*.md` | **C2b.1–C2b.4 integrados (2026-12-11)**; probado por el usuario con una partida real (aprueba Obsidian, distribución, ancho y navegación) |
| 4d | **C2b.5** | Estabilización tras la prueba real: presentación y mensajes (**5a**), motores S1 y de revisión (**5b**), estudios (5c) | `docs/tasks/c2b_5_estabilizacion_backlog.md`, `docs/tasks/c2b_5a_presentacion.md`, `docs/tasks/c2b_5b_motores.md` | **5a integrada (2026-12-11, `1b40afc`); 5b integrada (2026-12-12, `c4a3730`)**; 5c sin autorizar |
| 4e | **GS-T** | **Technology State Engine**: progresión de las líneas militares (órdenes, estado estimado, estado confirmado). Prioridad elevada por el usuario; el nivel 2 (progresión de órdenes) se representa primero (#13, #14) | `docs/technology_progression.md`, `docs/tasks/gs_t2_progresion.md`, `docs/tasks/gs_t2_correccion.md`; componente del Game State Engine (`research/game_state_engine.md`) | **nivel 2 integrado (2026-12-12, `8632dfc`; contrato 5, Progression Engine 1)**; validación funcional inicial con una partida real (2026-12-12), no de precisión; estados estimado y confirmado sin implementar |
| — | **K2** | Entidades, estadísticas, bonificaciones descriptivas, controles de calidad y actualización por parche | `docs/knowledge_architecture.md`, `docs/tasks/knowledge_entities.md` | **integrado (2026-12-13, `c3fc248`; esquema 4 sin activar)**; bonificaciones sin ejecutar |
| 5 | **R2** | Historial; división R2a–R2d y V-R2 | «Dirección futura: automatización de partidas» | tras C2b.5; **R2a cerrado (2026-12-14); V-R2 cerrada; R2b–R2d sin autorizar** |
| 6 | **PP** | **Player Performance Intelligence** → Personalized Coaching: agregaciones del historial propio con incertidumbre y hábitos del Coach | `docs/tasks/player_performance_1.md` | **v1 integrada (2026-12-16)**: descriptiva, sin ML. Siguiente: validación del usuario; después, objetivos de entrenamiento con seguimiento y enlace a las partidas donde ocurre cada hábito (sin autorizar) |
| 6a | **Coach 8** | Momento de la respuesta y de las mejoras, comprobaciones por regla y denominador correcto en los hábitos | `docs/tasks/coach_timing_1.md` | **integrado como experimental (2026-12-16)**. Siguiente: que el usuario juzgue la utilidad de las señales; ajustar reglas solo con ese juicio y partidas distintas de las usadas para diseñarlas |
| 6b | **Visual 1** | Consolidación visual para una versión demostrable: diseño compacto, timeline interactiva y jerarquía de Match Review | `docs/tasks/visual_1.md` | **integrado (2026-12-16)**. Siguiente: comprobación del usuario en su monitor. La interfaz sigue mezclando español (Inicio, Historial, Ajustes) e inglés (partida) hasta un encargo de traducción |

Auditoría de métricas: `docs/metrics_history_audit.md` (sin regresiones de cálculo; tres capacidades no expuestas en la web).

### Motor de datos
| Id | Incremento | Estado |
|---|---|---|
| E0 | Observaciones previas (BUILD, `amount`; sondeo de escritura) | **pospuesto**, salvo lo imprescindible para validar una hipótesis (E6/E7) |
| E1 | Cierre de partida: postgame tolerante, completitud, estabilidad, instantánea (`docs/tasks/e1_cierre_partida.md`) + protección en `service.py` (`docs/tasks/e1b_proteccion_service.md`: `ok` solo con final confirmado; estados `incompleta`, `final_no_verificado`, `no_usable`) | **aprobado e integrado en local** (ver historial de Git) |
| E2 | Versionado de parser, métricas, esquema y catálogo; reanalizar sin sobrescribir | **mínimo hecho con R2a** (se conservan análisis y resultados de motor anteriores) |
| E3 | Índice SQLite → **capa de persistencia del repositorio** (compatible con PostgreSQL) | reevaluado: tras E2 y W0 |
| E4 | Detección automática por vigilancia de carpeta | **fuera de la ruta comercial** (choca con los principios); opción del laboratorio |
| E5 | Compatibilidad por build y `check_updates` de solo lectura | **sube de prioridad**: la web recibirá replays de cualquier parche |
| E6 | BUILD y órdenes múltiples (`amount`) | prioridad mantenida. SAGE S2c: `amount` es el **total** de la orden (69/69 casos con `amount = 1` y 2–3 edificios suben la cola como máximo 1); `idle_tc` lo aplica a cada TC y **subestima** el Idle TC en 6/6 jugadores (−9 a −329 s). Ver **E6a** |
| E6a | Corrección acotada de `idle_tc` (`amount` como total de la orden con reglas de reparto declaradas como estimación), validada con las 3 partidas de S2c. **Especificada:** `docs/tasks/e6a_idle_tc.md` (error medio objetivo ≤ 90 s desde 150 s). **Idle TC sigue siendo `estimated`: no se publica como cota inferior** porque SAGE (3 partidas, otro build) no demuestra que siempre subestime | **implementado (Idle TC v2; v3 en CAL-1, decisión 90)**: SAGE MAE 150,3 → 76,6 s (objetivo experimental, no evaluación independiente; `research/e6a_validacion.md`). Integrado (`da3bb15`). Siguiente: **P1** (`docs/p1_protocolo.md`) |
| E7 | PoC acotado con SAGE: S0–S1, **S2a, S2b y S2c hechos** (`research/sage_s2c.md`; `data/external/sage/`). Validado en build 175278: BUILD 900/900, colas 1 601/1 601, `RESEARCH` 251/251, llegadas de edad 36/36; `amount` total; Idle TC subestimado; órdenes = 56–94 % de la producción real. `age_ups` vacío = anonimización del chat. Pendientes: `maxPop` no interpretable (housed), daño y bajas sin evaluar, idioma del anuncio de edad, **equivalencia con el build 188329 sin demostrar**. Sin más descargas sin especificación | prioridad mantenida |
| E8 | Captura visual como calibración | **fuera del MVP comercial** |

### Web
| Fase | Contenido | Estado |
|---|---|---|
| W0 | Comprobación de versiones, compatibilidad, dependencias, licencias y estructura (`docs/web_w0.md`) | **hecha y aprobada**; dependencias instaladas el 2026-12-09 (`.venv-web`, `web/`, locks; ver `docs/web_w0.md` §8) |
| **W1** | **Subir una grabación, procesarla y ver el análisis**: W1-API (`docs/tasks/w1a_api.md`) y W1-Web (`docs/tasks/w1b_web.md`), Codex `gpt-6.2-sol` medium; arranque: `docs/web_quickstart.md` | **integrado en local** (commit `36f5468`): API 20/20, web 13/13, `run_web.bat` verificado desde el repositorio principal; validado con una grabación real de build 188329 (edades, producción, Idle TC y evidencia coinciden con el resultado ya validado). Abierto: el rating de ambos jugadores se muestra con su valor exacto (ver decisión 46). **Insuficiente como producto** (5 tablas, sin gráficos): auditoría privada en `research/_private/`; se corrige con R1 |
| **R1** | **Partida completa** (recuperar Streamlit, mejor): R1a contrato v2 de la API (`docs/tasks/r1a_api.md`) y R1b análisis web con gráficos (`docs/tasks/r1b_web.md`), Codex `gpt-6.2-sol` medium, secuenciales. Incluye identificación del jugador (Profile ID local o selección manual), hallazgos descriptivos y comparaciones, Recharts (3.11.3, MIT) + SVG propio para el timeline | **integrado (2026-12-10)**: `docs/tasks/r1_auditoria.md`; probado por el usuario con partidas reales |
| **C1** | **Identidad, resultado e Informe del Coach v0** (`docs/tasks/c1_identidad_resultado_coach.md`, corrección `docs/tasks/c1_correccion.md`), Codex `gpt-6.2-sol` medium sobre R1 | **integrado (2026-12-10)**: `docs/tasks/c1_auditoria.md`; reglas corregidas directamente por Claude; evaluado por el usuario con una partida real (identidad, resultado e iconos correctos; Informe aún extenso y terminología poco natural) |
| **R2** | **Mi historial**: repositorio con versiones, subida múltiple y de carpeta iniciada por el usuario (no es la experiencia comercial definitiva), dashboard con ELO propio, V/D, civilización y mapa; arquitectura de proveedores online desacoplada y sin integraciones. Propuesta de división en R2a–R2d (ver «Dirección futura: automatización de partidas») | aprobado como dirección; división R2a–R2d y V-R2 aprobada como dirección; **R2a integrado** (historial, subida múltiple); dashboard y proveedores online sin ejecutar |
| **R3** | **Hallazgos y Coach v0**: reglas verificadas, perfil de competencias, objetivos, alternativas; cinco dimensiones del Coach | aprobado como dirección; objetivo central |
| **R4** | **Beta privada gratuita**: privacidad y retención (incluida la política del rating rival), borrado, versionado y compatibilidad mínimos, explorador interno de civilizaciones | aprobado como dirección |
| ~~W2~~ | Sustituida por R1–R2 (vista completa, `mi jugador`, carga múltiple) | **absorbida** |
| W3 | Cuentas, PostgreSQL | **tras R4**, solo si la beta lo exige |
| ~~W4~~ | Coach v0 | **absorbido en R3** |
| W5 | Sincronización autorizada | solo con autorización escrita de Microsoft/World's Edge |

## Dirección futura: automatización de partidas (registrada el 2026-12-11)
La carga manual de grabaciones es una solución temporal de la Alpha, no la experiencia definitiva. El objetivo es que el usuario pueda:
- buscar y asociar su perfil de Age of Empires II;
- consultar su historial de partidas;
- obtener automáticamente las grabaciones disponibles mediante **fuentes autorizadas**;
- analizar automáticamente las partidas terminadas;
- consultar resultados sin volver a cargar ni procesar una partida ya analizada.

La **carga manual se mantiene** como alternativa para partidas privadas o no disponibles online.

**Límites.** Sin endpoints privados, sin scraping no autorizado, sin monitorización del juego ni del equipo, y sin credenciales de Steam o Microsoft. Valen los principios de la dirección de producto (arriba) y la decisión 53. Nada de esto se implementa sin aprobación.

**División de R2 (aprobada como dirección el 2026-12-11; su implementación no está autorizada):**

| Id | Incremento | Depende de | Notas |
|---|---|---|---|
| **R2a** | **Perfil e historial local**: asociar el perfil propio a partir de las partidas ya cargadas (Profile ID local o selección manual), un repositorio versionado por partida, deduplicación para no reprocesar lo ya analizado, subida múltiple o de carpeta iniciada por el usuario, y un historial con ELO, V/D, civilización y mapa | C2b.5a; E2 (versionado) | Sin red. Es el R2 actual sin la parte online |
| **R2b** | **Descubrimiento online**: buscar un perfil y consultar su historial de partidas mediante una fuente autorizada | V-R2 favorable | Solo metadatos de partidas y perfil, con la privacidad y la visibilidad de cada jugador |
| **R2c** | **Adquisición de grabaciones**: obtener las grabaciones disponibles de partidas terminadas mediante una fuente autorizada | V-R2 favorable; R2b | Solo lectura; la carga manual sigue disponible |
| **R2d** | **Procesamiento automático**: cola de análisis de las partidas nuevas, con reanálisis versionado y sin duplicados | R2a; R2c (o carga manual) | Reutiliza el worker de la API; sin procesos en el equipo del jugador |
| **V-R2** | **Investigación de viabilidad técnica y permisos de acceso** (separada de la implementación): fuentes, términos de uso, permisos escritos necesarios, límites de uso, privacidad y retención | — | Usa `research/official_sources_matrix.md` y los borradores privados de contacto. Su resultado decide si R2b y R2c existen y cómo; se registra como decisión |

**V-R2 investigada el 2026-12-14** ([informe](research/online_sources_vr2.md)): metadatos y grabaciones accesibles en la API comunitaria sin permiso de producto; una grabación propia descargada fue idéntica al archivo local; ninguna fuente da estado de partida. El siguiente bloque y los cambios propuestos (informe, §12) **esperan tu decisión**.

R2a no depende de V-R2 y puede avanzar sola. R2b y R2c no empiezan sin un resultado favorable de V-R2 y la autorización correspondiente (W5).

## P0: antes de ampliar
1. Revisión colaborativa de arquitectura (`docs/architecture_review.md`) y del PR de Alpha 0.2.
2. ~~Partidas de equipo: no presentar aliados como rivales ni ratings 1v1 como ratings de equipo~~ (hecho; verificar la pertenencia a equipos sigue pendiente, backlog #11).
3. Integración continua mínima (pruebas sintéticas) y `pyproject.toml`.
4. Hardening pendiente de la revisión Codex: límite de tamaño al descomprimir la cabecera; análisis sobre instantánea estable del archivo y final confirmado antes de guardar métricas (cubiertos por E1 y E4).

## Base de conocimiento (versionada por build)
Propuesta técnica y plan incremental: `docs/knowledge_architecture.md`. Cobertura de la fuente: `research/knowledge_base.md`.
1. Catálogo mínimo: IDs, costes y tiempos **base** y disponibilidad por civ (hecho); edad y líneas de mejora por civ (pendiente).
2. Modificadores de civilización y equipo (descuentos, mejoras gratuitas), curados y verificados.
3. Efectos de tecnologías, clases de armadura y bonos de ataque; counters (juicio estratégico, separado de los hechos).
Reglas: id o build desconocido → `None`, nunca 0 ni otro parche.

Los **Quality Gates** del catálogo y la **actualización controlada por parche** existen desde el esquema 4 (`scripts/knowledge.py`; `docs/knowledge_architecture.md`, «Esquema 4 local»).

## Visualización militar 1v1
| Elemento | Fuente |
|---|---|
| Timeline por línea de unidad, con los iconos de Age II ya importados | [actual] (línea base pedida) + [+KB] (agrupación) |
| Cantidades **solicitadas** a lo largo del tiempo | [actual]; pendiente verificar `amount` en órdenes a varios edificios |
| Tecnologías militares vinculadas a las unidades beneficiadas | [+KB] (mejoras de línea; efectos de herrería y otras requieren curación) |
| Separación por edades y transiciones de composición | [actual] + [+KB] |
| Tablas como detalle secundario (el gráfico es la vista principal) | [actual] |

## Inversión económica y militar nominal
Valor de **órdenes emitidas**, nunca gasto real. Todo es [+KB].
- Costes de unidades, tecnologías y edificios; acumulado en el tiempo.
- Distribución por comida, madera, oro y piedra.
- Comparación entre jugadores y, más adelante, entre equipos.
- Inversión específica en asedio.
- Descuentos y bonificaciones de civilización (hasta curarlos, la cifra se rotula "coste base").
- Tecnologías compartidas contabilizadas una sola vez por jugador (por id de tecnología).

## Contexto estratégico
| Elemento | Fuente |
|---|---|
| Árbol tecnológico por civ; mejoras disponibles y no disponibles; unidades únicas | [+KB] |
| Bonificaciones individuales y colectivas; mejoras gratuitas | [+KB] curado (en la fuente solo son texto) |
| Aperturas (Drush, MAA, Scouts, Archers, Fast Castle, otras) y transiciones | [actual] + [+KB]; reglas con resultado marcado como heurística |
| Clasificación de composiciones militares por edad | [actual] pedida / [+KB] línea efectiva; la composición viva requiere [nueva fuente] |
| Posibles power spikes y alternativas estratégicas | [+KB] + juicio propio con confianza declarada; solo opciones disponibles en ese instante |

## Team Games
- Soporte de 2v2, 3v3 y 4v4.
- Identificación **verificable** de equipos: hay un campo candidato en la cabecera, visto en una sola partida de equipo (backlog #11).
- Perspectiva individual y colectiva; resultado colectivo.
- Inversión militar por equipo y jugador [+KB]; composiciones complementarias; coordinación de timings.
- Comercio y transferencias: [actual] compra/venta en mercado; tributos y rutas comerciales sin verificar.
- Flank y Pocket: solo si se pueden derivar de forma verificable (posiciones iniciales sin parsear).

## Métricas que requieren investigación adicional
Ninguna está disponible hoy; no se muestran como 0 ni se aproximan sin etiqueta.
| Métrica | Estado |
|---|---|
| Housed time y frecuencia de houseo | [nueva fuente]; solo cotas débiles con órdenes (`research/housed_time.md`) |
| Idle Eco e Idle TC real | [nueva fuente]; hoy solo idle TC **estimado** |
| Recursos recolectados y acumulados | [nueva fuente] |
| Unidades creadas, eliminadas y perdidas | [nueva fuente]; el replay solo tiene órdenes. Los agregados `SYNC` se midieron y **no bastan** (2026-12-14, `docs/sync_intelligence.md`) |
| Daño infligido y recibido | [nueva fuente] |
| Edificios destruidos y perdidos | [nueva fuente]; solo los borrados voluntarios son observables |
| Valor del ejército vivo y eficiencia de intercambios | [nueva fuente] (depende de bajas y costes) |

Opciones de nueva fuente sin decidir: pruebas acotadas de visión computacional sobre capturas manuales o canales autorizados por los titulares; gRPC sigue descartado.

## Producto y precisión
- Corrección de timings por civilización; mejora del idle TC (cancelaciones, rechazos, modelo por edificio); persistencia unificada y esquema versionado.
- Idle TC Rate: idle TC normalizado por el tiempo operativo acumulado de los centros urbanos (`docs/backlog_issues.md` #15).
- Pruebas automatizadas de interfaz y revisión visual con navegador (Playwright CLI local, `docs/dev_tools.md`).
- Iconografía: se mantiene la de Age II **solo** para el prototipo local y personal, con las restricciones de `research/licensing.md`. El diseño de iconografía propia queda aplazado y es condición previa a cualquier uso no personal.

## Competitive Intelligence (objetivos prioritarios, registrados el 2026-12-14; sin implementar)
Origen: la prueba funcional de PI-1; el producto describe lo ocurrido pero no propone una alternativa. Se construyen sobre lo existente (Strategy, revisión, Tactical, Game State, Investment y catálogo), sin una arquitectura paralela. Ninguno inventa bajas, daño, recursos recolectados, resultados de combate ni causas de derrota.

| Objetivo | Pregunta | Señales disponibles | Falta |
|---|---|---|---|
| **Rush Effectiveness** | ¿La apertura agresiva produjo señales compatibles con una ventaja, y se aprovechó? | Timing, destinos de órdenes militares, presión potencial, respuestas defensivas, interrupciones productivas estimadas, inversión nominal y transición posterior | Criterios fijados antes, muestra etiquetada y explicaciones alternativas junto a cada lectura |
| **Civilization Intelligence** | ¿Qué cambia en este matchup? | Disponibilidad, edad, requisitos, costes y estadísticas base del catálogo (esquema 4) | Bonificaciones verificadas una a una; hoy `executable: false` |
| **Strategic Transition Intelligence** | ¿Cuándo pudo considerarse una transición, y con qué evidencia? | Composición ordenada por ambos, líneas y mejoras, counters curados, inversión y edad | No basta detectar un Tech switch: hay que evaluar oportunidades anteriores razonables sin usar información que el jugador no tenía |

Orden sugerido: Civilization Intelligence alimenta a las otras dos.

**Estado (2026-12-15):** CI-0 (efectos descritos de civilización) y el primer Coach con fortalezas, mejoras y práctica están integrados ([coach_engine.md](docs/coach_engine.md), decisión 82). Siguiente: que el Product Owner lo pruebe con partidas propias ([comprobaciones](docs/product_owner_checks.md)); después, verificar efectos desde el DAT, que requiere autorizar `genieutils-py`. CI-1a (2026-12-15) ya amplió la gramática a 66 de 281 líneas, corrigió la disponibilidad y dejó el modelo de efectos y las estadísticas efectivas listos para recibir los efectos de tecnologías ([ci1_effects.md](docs/ci1_effects.md)). Pendiente registrado: sincronizar las órdenes netas con Key moments, Investment, Strategy y Coach.

## Entrenador personal (posterior, sobre datos validados)
**Visión de producto (decidida el 2026-12-09):** no existe una única forma correcta de jugar AoE2. El entrenador adaptará sus recomendaciones a: nivel de habilidad y ELO · estilo de juego · civilización · mapa y matchup · estrategia de la partida · fortalezas y debilidades individuales · historial de rendimiento · objetivos de entrenamiento. **Nivel de habilidad y estilo estratégico son cosas distintas** y no se confunden. Audiencia inicial de validación: aproximadamente **800 a 1600 de ELO**, sin excluir otros niveles; se quiere ayudar tanto a quien comete errores fundamentales como al jugador competitivo que optimiza decisiones.

El **primer Coach usa reglas verificadas y recomendaciones interpretables**, antes de incorporar Machine Learning. Nada de esto se implementa todavía.

Etapas, en orden:
1. Reglas estratégicas interpretables: errores, oportunidades de mejora, decisiones y momentos relevantes, con su evidencia y confianza.
2. Base de conocimiento, RAG y agentes especializados en economía, ejército, timings y estrategia.
3. Recomendaciones accionables para la siguiente partida, **contextualizadas** (nivel, civilización, mapa, matchup, estilo).
4. **Feedback sobre las recomendaciones** (útil, incorrecta, aplicada o no), evaluación de su utilidad y personalización según errores recurrentes.
5. **Validación con jugadores experimentados**: partidas anotadas por ellos como referencia y revisión humana de las recomendaciones.

### Motor de recomendaciones: cinco dimensiones (decidido el 2026-12-09; sin implementar)
El Coach combinará cinco dimensiones y no impondrá una forma universal de jugar: ofrecerá **alternativas** según el contexto.
1. **Player Intelligence:** ELO, estilo habitual, historial, fortalezas, debilidades, experiencia y objetivos individuales.
2. **Skill Intelligence:** competencias económicas, militares, temporales y estratégicas (producción, exploración, ejecución de aperturas, transiciones, adaptación).
3. **Civilization Intelligence:** árbol tecnológico, unidades, mejoras, bonificaciones, costos, tiempos de producción e investigación y limitaciones de cada civilización **según el parche**.
4. **Matchup Intelligence:** interacción entre civilización propia y rival, mapa, aperturas, composiciones, counters, ventanas de poder y transiciones posibles.
5. **Recommendation Engine:** generación, **validación** y priorización de recomendaciones personalizadas.

Reglas de producto:
- Cada recomendación comprueba que las unidades y tecnologías sugeridas están **disponibles para la civilización y compatibles con el parche** analizado, y considera la edad alcanzada, los requisitos tecnológicos y la viabilidad económica **solo cuando hay evidencia suficiente**.
- Se distinguen: **errores observados**, **hipótesis estratégicas**, **alternativas de juego** y **objetivos de entrenamiento**.
- Estilo habitual del jugador ≠ estrategia de una partida concreta; ELO ≠ estilo. Sin número fijo de clusters. No se inventan métricas ni se atribuye causalidad a correlaciones entre decisiones y resultados.
- Incorporación progresiva: reglas verificadas → perfiles de competencias → clasificación de estrategias → clustering → recomendación personalizada. Se evaluará más adelante un **grafo de conocimiento** (civilizaciones, unidades, tecnologías, bonificaciones, counters, estrategias). El catálogo tecnológico versionado es la base para validar las recomendaciones.
- Acompañar la evolución del jugador, de los fundamentos a la optimización competitiva. Audiencia inicial de validación: ~800–1600 de ELO, sin excluir otros niveles.
- **ELO:** variable fundamental. El jugador ve el suyo; el del rival se mostraría **por rangos** para reducir el riesgo de reidentificación (decisión 46). Un rating desconocido nunca se muestra como observado.

Líneas de investigación futuras (sin número de grupos fijado de antemano, sin implementar):
- Ingeniería de características por partida y por jugador.
- Clasificación de aperturas y estrategias por partida.
- Caracterización del estilo habitual del jugador.
- Clustering exploratorio (el número de grupos **no se decide arbitrariamente**; se explora y se valida).
- Recomendaciones contextualizadas por nivel, civilización, mapa y matchup.
- Feedback de usuarios y evaluación de la utilidad de las recomendaciones.

Condición común: solo citar métricas con su etiqueta observado/reconstruido/estimado; ningún agente usa métricas que el replay no contiene.

## Validación del producto
1. Uso personal.
2. Feedback de amigos y colaboradores técnicos.
3. Más adelante: jugadores de confianza de distintos niveles de ELO e investigación con la comunidad.
Todavía **no** hay encuestas públicas ni contacto con jugadores profesionales.

## Descartado por ahora
gRPC como dependencia; CaptureAge como fuente automatizada; estadísticas de combate sin fuente autorizada; uso comercial de los iconos del juego.
