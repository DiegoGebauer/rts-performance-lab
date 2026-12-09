# Roadmap (por prioridad, sin fechas ni compromisos)

Estado: Alpha 0.1 publicada (`v0.1.0-alpha`). Alpha 0.2 (rediseño visual, iconos locales opcionales e importador) en revisión mediante el PR #1, abierto.
`feature/alpha-03-p0` **nace de `feature/alpha-02-ui`, no de `main`**: no puede integrarse antes que el PR #1. Si Alpha 0.2 cambia durante la revisión, hay que traer esos cambios a esta rama.

Leyenda de fuentes: **[actual]** posible con lo que contiene el replay hoy · **[+KB]** requiere la base de conocimiento (costes, unidades, tecnologías) · **[nueva fuente]** requiere estado del juego que el replay no tiene.

## Visión
RTS Performance Lab debe evolucionar de herramienta de análisis visual a **entrenador personal de Age of Empires II**: identificar errores, oportunidades de mejora, decisiones estratégicas y momentos relevantes, y proponer acciones concretas para la siguiente partida. Es el destino, no el alcance actual: un diagnóstico solo puede apoyarse en datos validados.

## Dirección de producto (decidida el 2026-12-09): micro-SaaS web de entrenamiento
RTS Performance Lab será un **micro-SaaS web** de entrenamiento personalizado para AoE2. Principios no negociables: sin instalación obligatoria, sin acceso a memoria, sin inyección de código, sin captura de pantalla como requisito, sin procesos de monitorización del equipo, sin credenciales de Steam/Microsoft, sin asistencia en vivo, respeto a la privacidad y visibilidad de los jugadores, solo fuentes y métodos autorizados, análisis posterior a la partida. La **carga manual** de grabaciones es la vía inicial; la sincronización solo si hay autorización escrita.

Streamlit queda como **laboratorio interno** (sin nuevas funciones visuales; UI.3 pospuesta con su especificación intacta). El motor (`events/`, `ingest/`, `metrics/`, `knowledge/`) se reutiliza tal cual detrás de una API.

Documentos: `docs/web_architecture.md` (arquitectura, reutilización, localhost) · `docs/plan_motor_datos.md` (motor de datos) · `research/official_sources_matrix.md` (fuentes oficiales y condiciones) · `research/sage_s0_s1.md` (SAGE) · `research/proposal_world_edge.md` (contacto, **sin enviar**).

**Meta tentativa:** beta web privada (gratuita) en febrero de 2027; posible lanzamiento comercial en marzo, **condicionado** a validación técnica, legal y comercial. Marzo es una decisión go/no-go, no un compromiso: el uso comercial de contenido del juego requiere permiso de Microsoft que hoy no consta.

### Motor de datos
| Id | Incremento | Estado |
|---|---|---|
| E0 | Observaciones previas (BUILD, `amount`; sondeo de escritura) | **pospuesto**, salvo lo imprescindible para validar una hipótesis (E6/E7) |
| E1 | Cierre de partida: postgame tolerante, completitud, estabilidad, instantánea (`docs/tasks/e1_cierre_partida.md`) + protección en `service.py` (`docs/tasks/e1b_proteccion_service.md`: `ok` solo con final confirmado; estados `incompleta`, `final_no_verificado`, `no_usable`) | **aprobado e integrado en local** (ver historial de Git) |
| E2 | Versionado de parser, métricas, esquema y catálogo; reanalizar sin sobrescribir | **prioritario** |
| E3 | Índice SQLite → **capa de persistencia del repositorio** (compatible con PostgreSQL) | reevaluado: tras E2 y W0 |
| E4 | Detección automática por vigilancia de carpeta | **fuera de la ruta comercial** (choca con los principios); opción del laboratorio |
| E5 | Compatibilidad por build y `check_updates` de solo lectura | **sube de prioridad**: la web recibirá replays de cualquier parche |
| E6 | BUILD y órdenes múltiples (`amount`) | prioridad mantenida |
| E7 | PoC acotado con SAGE: S0–S1 y **S2a hechos** (10 grabaciones en `data/external/sage/`; el cuerpo se lee en 10/10; hallazgo: llegada a edades no detectable en build 175278). S2b (exports de 60 s) pendiente de autorización | prioridad mantenida; ver `research/sage_s0_s1.md` y `research/sage_s2a.md` |
| E8 | Captura visual como calibración | **fuera del MVP comercial** |

### Web
| Fase | Contenido | Estado |
|---|---|---|
| W0 | Comprobación de versiones, compatibilidad, dependencias, licencias y estructura (`docs/web_w0.md`) | **hecha; propone dependencias, sin instalar**; a la espera de tu aprobación de la lista |
| **W1** | **Subir una grabación, procesarla y ver el análisis** (`docs/tasks/w1_subir_y_ver.md`) | **especificación lista, a la espera de aprobación** |
| W2 | Vista completa, capa `views/`, privacidad por diseño (alias, sin retención), carga múltiple | planificado |
| W3 | Cuentas e historial, PostgreSQL, beta privada | planificado |
| W4 | **Coach v0** por reglas, con métricas observadas o reconstruidas y su evidencia | planificado; objetivo central |
| W5 | Sincronización autorizada | solo con autorización escrita de Microsoft/World's Edge |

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
| Unidades creadas, eliminadas y perdidas | [nueva fuente]; el replay solo tiene órdenes |
| Daño infligido y recibido | [nueva fuente] |
| Edificios destruidos y perdidos | [nueva fuente]; solo los borrados voluntarios son observables |
| Valor del ejército vivo y eficiencia de intercambios | [nueva fuente] (depende de bajas y costes) |

Opciones de nueva fuente sin decidir: pruebas acotadas de visión computacional sobre capturas manuales o canales autorizados por los titulares; gRPC sigue descartado.

## Producto y precisión
- Corrección de timings por civilización; mejora del idle TC (cancelaciones, rechazos, modelo por edificio); persistencia unificada y esquema versionado.
- Idle TC Rate: idle TC normalizado por el tiempo operativo acumulado de los centros urbanos (`docs/backlog_issues.md` #15).
- Pruebas automatizadas de interfaz y revisión visual con navegador (Playwright CLI local, `docs/dev_tools.md`).
- Iconografía: se mantiene la de Age II **solo** para el prototipo local y personal, con las restricciones de `research/licensing.md`. El diseño de iconografía propia queda aplazado y es condición previa a cualquier uso no personal.

## Entrenador personal (posterior, sobre datos validados)
Etapas, en orden:
1. Reglas estratégicas interpretables: errores, oportunidades de mejora, decisiones y momentos relevantes, con su evidencia y confianza.
2. Base de conocimiento, RAG y agentes especializados en economía, ejército, timings y estrategia.
3. Recomendaciones accionables para la siguiente partida.
4. **Feedback sobre las recomendaciones** (útil, incorrecta, aplicada o no) y personalización según errores recurrentes.
5. **Validación con jugadores experimentados**: partidas anotadas por ellos como referencia y revisión humana de las recomendaciones.

Condición común: solo citar métricas con su etiqueta observado/reconstruido/estimado; ningún agente usa métricas que el replay no contiene.

## Validación del producto
1. Uso personal.
2. Feedback de amigos y colaboradores técnicos.
3. Más adelante: jugadores de confianza de distintos niveles de ELO e investigación con la comunidad.
Todavía **no** hay encuestas públicas ni contacto con jugadores profesionales.

## Descartado por ahora
gRPC como dependencia; CaptureAge como fuente automatizada; estadísticas de combate sin fuente autorizada; uso comercial de los iconos del juego.
