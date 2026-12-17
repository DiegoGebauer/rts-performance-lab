# Decisiones de producto (acordadas 2026-12-06)

1. Streamlit se mantiene por ahora (sin React ni cambio de stack).
2. `frontend-design` (plugin ya instalado) se usará en el futuro rediseño.
3. `aoe2techtree` es **fuente candidata** de costes/unidades, condicionada a verificar licencia, procedencia y compatibilidad por build.
4. Navegación y explicaciones en español; terminología competitiva en inglés.
5. Base de conocimiento versionada: civilizaciones, unidades, tecnologías, edificios, costes y bonificaciones.
6. Análisis económico y militar **nominal**. No se confunden órdenes emitidas con unidades producidas; no se inventan estadísticas de combate.
7. gRPC descartado como dependencia por ahora. Visión computacional: línea experimental.
8. Objetivo futuro: RAG y coaching multiagente (sin implementar).
9. Alpha 0.2 está aprobada pero **no implementada**; se arranca tras consolidar el repositorio.
10. El repositorio es público desde el 2026-12-14 para compartir el desarrollo (antes privado); no tiene licencia abierta.

## Añadidas el 2026-12-08
11. Se mantiene la iconografía actual de Age II **solo** para el prototipo local, con las restricciones de `research/licensing.md`.
12. El diseño de iconografía propia queda aplazado.
13. Prioridad: uso personal y feedback de amigos. Sin encuestas públicas ni contacto con jugadores profesionales por ahora.
14. Agentes y RAG se incorporan después, sobre datos validados.
15. Prioridad visual militar: timeline por línea de unidad; las tablas quedan como detalle.
16. Rival, comparaciones y ganador solo con duelo confirmado (1v1 ranked). Un 1v1 sin ranking muestra participantes neutros hasta que haya evidencia de oposición.
17. Los datos del catálogo derivados del juego quedan solo en local; se versionan código, esquemas, importador, verificaciones propias y pruebas sintéticas.
18. Un parche nuevo añade un catálogo; nunca se usa el de otra versión ni se reescriben los anteriores.

## Añadidas el 2026-12-09
19. Prioridad: fortalecer el motor de datos y desarrollar el entrenador de forma progresiva. UI.3 queda pospuesta (especificación conservada). Plan: `docs/plan_motor_datos.md`.
20. SAGE se estudia como **referencia experimental de validación**, no como verdad absoluta. Antes de usarlo se verifican procedencia, licencia, estructura, compatibilidad de builds y disponibilidad de grabaciones originales. Nunca se descarga el dataset completo; descargar partidas concretas requiere autorización expresa.
21. Se aprueba planificar cambios acotados en `events/` e `ingest/` (final de partida, postgame desconocido sin ocultar errores, lectura de BUILD en nuestro build). Cada implementación lleva especificación y pruebas.
22. La captura visual durante partidas se estudia **solo** como instrumento de calibración y de análisis posterior. Sin asistencia competitiva en vivo ni mecanismos que interfieran con el juego; la aplicación debe funcionar con grabaciones históricas sin depender de capturas.
23. SQLite es el índice local de partidas, procesamiento, deduplicación, versiones y errores. Es derivado de los resultados: se conservan los existentes y no hay migraciones masivas.
24. Se aprueban consultas de solo lectura a commits públicos de `aoe2techtree` para detectar posibles actualizaciones. El catálogo nunca se actualiza de forma automática sin verificar compatibilidad.
25. Se hace una prueba de concepto pequeña con SAGE antes de desarrollar el Coach por reglas.

## Añadidas el 2026-12-09 (dirección comercial)
26. El producto es un **micro-SaaS web** de entrenamiento personalizado para AoE2. Principios no negociables: sin instalación obligatoria, sin acceso a memoria, sin inyección de código, sin captura de pantalla como requisito, sin monitorización del equipo, sin credenciales de Steam/Microsoft, sin asistencia en vivo, respeto a la privacidad y visibilidad de los jugadores, solo fuentes y métodos autorizados, análisis y recomendaciones posteriores a la partida.
27. Streamlit queda como laboratorio interno: no se desarrollan funciones visuales específicas para él. UI.3 pospuesta (especificación conservada). El desarrollo se orienta a una arquitectura web (Next.js/React/TypeScript, FastAPI, PostgreSQL futuro, procesamiento independiente), reutilizando parser, métricas, catálogo, pruebas e investigaciones. Primer incremento web: subir una grabación, procesarla y ver el análisis.
28. La **carga manual** de grabaciones es la vía inicial. La sincronización automática solo se implementa con autorización suficientemente aclarada; no se implementa ninguna integración cuya autorización no lo esté. La propuesta de contacto con Microsoft/World's Edge se prepara pero **no se envía** sin aprobación.
29. La captura visual durante partidas queda fuera del MVP comercial. E0 queda pospuesto salvo para validar una hipótesis técnica.
30. Meta tentativa: beta web privada en febrero de 2027 y posible lanzamiento comercial en marzo, condicionado a validación técnica, legal y comercial.
31. E1 aprobado para su ejecución con Codex `gpt-6.2-sol`, esfuerzo `high`. S0 y S1 de SAGE aprobados (solo metadatos; sin descargar partidas ni el dataset).

## Añadidas el 2026-12-09 (segunda ronda)
32. E1 se integra en local con una protección mínima en `service.py`: `status="ok"` solo con final confirmado. Estados diferenciados y conservados con su motivo: `incompleta` (sin postgame), `final_no_verificado` (postgame ilegible o incoherente con la duración) y `no_usable` (ilegible). No se elimina información ni se ocultan errores; los resultados antiguos no se reescriben.
33. SAGE S2a: se descargan solo las 10 grabaciones candidatas (revisión fijada, hashes verificados) a `data/external/sage/`, separadas de los datos del producto y fuera de Git. Uso local, personal y no comercial; no se redistribuyen ni forman parte del producto. Exports y dataset completo: no sin nueva autorización.
34. Arquitectura web aprobada como dirección candidata (Next.js, React, TypeScript, Tailwind, FastAPI); el motor Python es independiente del frontend; SQLite en desarrollo local, PostgreSQL a evaluar para la persistencia comercial. W0 aprobado como comprobación; no se instala ni se ejecuta W1 sin aprobación.
35. Seguridad del producto desde el diseño: las grabaciones subidas son archivos no confiables (límites de tamaño y descompresión, tiempos máximos, parser aislado, validación de entradas, separación de datos entre usuarios). No se conservan originales ni datos identificativos de rivales cuando no sean necesarios.
36. La propuesta de contacto (privada, en `research/_private/`) es un borrador que el usuario revisa personalmente; no se envía ninguna comunicación automáticamente. La accesibilidad pública de datos no se interpreta como autorización comercial; los recursos sin licencia comercial aclarada quedan fuera del producto.
37. Siguiente hito de producto: una web en localhost donde subir una grabación, procesarla y ver sus resultados. En paralelo, mejora de métricas y preparación del entrenador. Meta tentativa: beta privada gratuita en febrero de 2027; comercialización condicionada a validación técnica, legal y de usuarios.

## Añadidas el 2026-12-09 (tercera ronda)
38. Se aprueban E1/E1b y su integración local, SAGE S2a y W0. Se aprueba instalar las dependencias de `docs/web_w0.md` §3 con la política de §6 (versiones exactas, ruedas binarias cuando existan, `--ignore-scripts`, locks versionados, auditoría); `.venv-web` y `web/` se crean sin tocar el entorno del laboratorio. Si aparecen incompatibilidades, vulnerabilidades relevantes o dependencias inesperadas, se detiene e informa.
39. W1 se ejecuta en dos encargos secuenciales con Codex `gpt-6.2-sol` medium: W1-API (`docs/tasks/w1a_api.md`) y W1-Web (`docs/tasks/w1b_web.md`). Si W1-API no supera la auditoría no se avanza a W1-Web. Antes de aceptar subidas no confiables se comprueban límites de tamaño, descompresión, memoria y tiempo, y el aislamiento del parser. Sin assets del juego, sin autenticación, pagos, nube ni sincronización. Nada se integra sin aprobación.
40. SAGE S2b aprobado: solo los exports de 60 s de las 10 candidatas (6,84 MB en Parquet), sin exports de 1 s ni partidas adicionales; fuera de Git y separados del producto. No se modifica el parser para soportar SAGE sin una especificación aprobada.
41. Visión del Coach: sin una única forma correcta de jugar; recomendaciones adaptadas a nivel/ELO, estilo, civilización, mapa y matchup, estrategia, fortalezas y debilidades, historial y objetivos. Audiencia inicial 800–1600 de ELO. Nivel de habilidad ≠ estilo estratégico. El primer Coach usa reglas verificadas e interpretables antes de cualquier ML; sin número de clusters fijado arbitrariamente. Líneas futuras registradas en `ROADMAP.md`; no se implementan.
42. El envío de la propuesta a World's Edge se pospone hasta contar con una demostración web y una primera versión demostrable del Coach. Mientras tanto no se envía nada ni se dedica más tiempo a propuestas comerciales. Se mantienen privacidad, juego limpio y fuentes autorizadas.
43. Las dos pruebas de la UI que fallan en el entorno local con `assets/` y datos reales (`test_history_chart_filters_duels_and_uses_ascending_dates` y `test_global_team_selection_limits_build_columns_and_survives_navigation`) son **preexistentes** (fallan igual antes de E1) y se registran sin ocultarlas; pasan en un checkout limpio. Quedan pendientes de volverlas herméticas (laboratorio Streamlit, baja prioridad).

## Añadidas el 2026-12-09 (cuarta ronda)
44. Se aprueban W1-API, W1-Web y SAGE S2b. W1 se valida con una grabación real de build 188329 (solo Claude, en memoria, sin datos para Codex) y se integra en local en `feature/alpha-03-p0` con commits separados de código y documentación.
45. SAGE S2c aprobado: exports de 1 s de un máximo de 3 partidas (170 MB), solo como investigación local y referencia experimental. Se descargaron 3 (53,5 MB), fuera de Git. No se presupone que los datos del build 175278 equivalgan al 188329. No se modifica ningún algoritmo ni se descargan más partidas sin una especificación aprobada.
46. ELO: variable fundamental del Coach. El jugador conoce el suyo; para el rival se evalúa mostrarlo por rangos para reducir el riesgo de reidentificación; nunca se muestra como observado un rating desconocido. **Estado:** W1 devuelve y muestra el rating exacto de ambos participantes cuando el postgame lo trae; la web aún no sabe cuál es "mi" jugador. Se corrige en W2 (selector "mi jugador" y rango para el rival).
47. En adelante se pide autorización expresa antes de acceder a las grabaciones privadas para investigaciones nuevas.
48. Visión del motor de recomendaciones: cinco dimensiones (Player, Skill, Civilization y Matchup Intelligence, y Recommendation Engine). Cada recomendación se valida contra civilización, parche, edad y requisitos; se separan errores observados, hipótesis, alternativas y objetivos; sin causalidad inventada. Registrado en `ROADMAP.md`; no se implementa todavía.
49. Prioridades tras cerrar W1: fiabilidad del motor de datos, compatibilidad entre parches e idiomas, validación de métricas económicas y militares, base de conocimiento de civilizaciones y primeras recomendaciones interpretables. Siguiente tarea propuesta: E6a (corrección acotada de `idle_tc`, ver `research/sage_s2c.md` §10), sin aprobar.


## Añadidas el 2026-12-09 (quinta ronda: recuperar el rumbo del producto)
50. Tras probar W1, el usuario concluye que la web es una herramienta de extracción y no una plataforma de análisis. Se aprueba la auditoría de producto (privada, en `research/_private/`) y el roadmap **R1 → R2 → R3 → R4** (`ROADMAP.md`). Cada incremento entrega valor visible al jugador; se recuperan primero las funcionalidades de Streamlit; que la API funcione o que las pruebas pasen no basta como criterio de terminado. Hallazgos descriptivos y comparaciones desde R1, sin esperar al Coach completo. La corrección de métricas es prioridad técnica paralela (E6a no se ejecuta sin aprobación).
51. R1a (contrato v2 de la API) y R1b (análisis web) se ejecutan secuencialmente con Codex `gpt-6.2-sol` medium, con auditoría de Claude y parada antes de integrar. R1 solo se da por terminado tras comparar la web con Streamlit, capturas de todas las secciones, validación en Full HD, QHD, ultrawide y 4K, y lista de pendientes explicada. Solo datos sintéticos o muestras públicas previamente autorizadas; para grabaciones privadas nuevas se pide autorización expresa.
52. Identificación del jugador: el Profile ID se guarda **localmente** una sola vez y el motor intenta reconocerlo en cada grabación; si no es fiable, el usuario selecciona manualmente su participante. Es una ayuda de presentación, no autenticación ni verificación de identidad. Los identificadores de los demás participantes no se persisten en claro. El rating exacto se mantiene durante el desarrollo privado en localhost; la política de presentación, retención y privacidad del rating rival se revisa antes de la beta.
53. Subida múltiple o de carpeta iniciada voluntariamente por el usuario: aprobada conceptualmente para R2; **no es la experiencia comercial definitiva**, que sigue siendo buscar jugadores por nombre o Profile ID, consultar información actualizada y sincronizar partidas nuevas mediante fuentes autorizadas. Se mantiene una arquitectura de proveedores online desacoplada; no se implementa ninguna integración externa sin autorización suficiente.
54. Gráficos: **Recharts** para las visualizaciones convencionales (3.11.3, MIT; 37 paquetes nuevos MIT/ISC/BSD-3, sin scripts de instalación, 0 vulnerabilidades según `npm audit`, comprobado el 2026-12-09) y **SVG propio** solo cuando aporte valor real (timeline estratégico). Sin otras bibliotecas sin justificación. Idle TC **no se presenta como cota inferior**: sigue `estimated` con sus limitaciones; hay que distinguir órdenes, unidades producidas, inversiones nominales y estado efectivo del ejército. No se modifican algoritmos de métricas sin especificación aprobada.
55. El contacto con World's Edge sigue pospuesto hasta contar con una demostración web y un Coach funcional.
56. Se conserva la visión de cinco dimensiones del Coach (decisión 48) y las futuras recomendaciones contextualizadas por civilización, matchup, árbol tecnológico y competencias.
57. **Coach-first** (2026-12-10): la métrica principal de producto es que el jugador obtenga conclusiones útiles en 30–60 s. La primera sección de una partida es el Informe del Coach; las estadísticas y gráficos de R1 se conservan como detalle secundario. Los elementos del Informe distinguen hecho, diferencia descriptiva, error verificado, hipótesis estratégica y recomendación; una diferencia no se convierte automáticamente en error, Idle TC estimado no sostiene diagnósticos y las alternativas militares se validan contra el árbol de la civ y la build o se presentan como hipótesis por explorar.
58. Identificación: la perspectiva de la grabación (`owner`) es el candidato automático, sin asumir que coincide con quien sube el archivo; se confirma con un clic y el perfil se recuerda guardando solo el hash del participante. El ganador se muestra con independencia de la identidad y nunca se inventa sin rendición.
59. Nombres de los jugadores: visibles solo en el entorno privado de localhost, guardados únicamente en la base SQLite local y fuera de logs, fixtures, Git y servicios externos.
60. Iconos de aoe2techtree ya importados en `assets/`: solo uso privado no comercial, servidos por la API en localhost con atribución y rutas seguras; nunca en `web/public`, Git, paquetes distribuibles ni despliegues comerciales; SVG propios como alternativa.
61. SAGE sigue como referencia experimental. No se construyen benchmarks por Elo o civ sin evaluar representatividad y cobertura, ni se usa un rango de Elo muy superior como referencia directa de otro. La investigación sobre recursos recolectados, reparto de aldeanos, población, ejército efectivo, daño, bajas y housed sigue abierta: no se declara imposible ni se presupone que gRPC sea la única vía.
62. Integración de R1 y C1 aprobada tras la prueba del usuario con una partida real de Armenians contra Byzantines (2026-12-10): identidad, resultado e iconos correctos; análisis militar y de build order mejorados; el Informe sigue siendo extenso, la terminología no suena natural para un jugador competitivo y Técnica no merece una pestaña principal. Commits locales `e8699c2` (código) y `182a8dc` (documentación), sin push.
63. Mensaje sobre datos ausentes: decir que **el motor actual no puede obtenerlos o reconstruirlos de forma fiable**, nunca que la grabación no permite conocerlos. No se acepta como conclusión definitiva que una métrica sea imposible; gRPC no es la única alternativa. Matriz: `research/game_state_engine.md`.
64. **English-first** para el producto comercial; el español queda como opción futura. Las reglas analíticas emiten identificadores y el idioma vive en catálogos de mensajes. Terminología competitiva natural (MAA, Skirms, Scouts, Drush, Fast Castle, Boom, All-in, Idle TC, Housed, Floating Resources, Power Spike, Tech Switch, Age-up Timing): `research/competitive_glossary.md`. La documentación interna sigue en español.
65. **Match Review** (sustituye al Informe): entender la partida en unos 30 s, con resultado, estrategia propia y rival, hasta tres diferencias relevantes, qué funcionó, qué revisar y uno o dos objetivos. Con nombres, iconos, colores y comparaciones directas, sin textos repetitivos ni precisión temporal innecesaria.
66. Navegación futura: **Match Review · Economy · Military · Strategy · Performance**. Técnica pasa a **Data & Methodology**, sin eliminar información. No se desarrolla otro rediseño completo todavía.
67. Knowledge Engine: separar reglas verificables del juego (por civ y build) del conocimiento estratégico contextual, y no mantener indefinidamente tablas manuales duplicadas (`docs/knowledge_engine_v2.md`). Economía: la inversión nominal nunca se confunde con gasto efectivo, recursos disponibles ni recolectados (`docs/economy_engine_proposal.md`).
68. **K1 y E6a integrados** en `feature/alpha-03-p0` (2026-12-10) como commits separados: `da3bb15` (E6a) y `3c3cb5f` (K1), sin push. Catálogo de conocimiento en esquema 3; los catálogos anteriores (`-s1`, `-s2`) y los análisis almacenados se conservan.
69. **Órdenes de monjes en el análisis de counters** (ampliación de alcance de K1, aprobada). Cuentan para detectar la línea predominante del rival, junto con las órdenes militares. Que predominen las órdenes de monjes no prueba que haya monjes en el ejército. Caballería ligera aparece solo como **alternativa contextual por explorar** (hipótesis), nunca como respuesta universal, y solo si el catálogo de la civ y la build confirma la unidad, su edad ya alcanzada y la mejora necesaria.
70. **Idle TC v2 es experimental.** Se mantienen explícitas sus limitaciones:
    - validado con seis jugadores de SAGE, sin evaluación independiente;
    - equivalencia entre builds pendiente (P1);
    - sin modelar bonificaciones de civilización, cancelaciones, órdenes rechazadas ni housed;
    - el reparto entre edificios es una hipótesis.
    
    Nunca se presenta como cota inferior.

71. **Skills de dominio AoE2 y protección de datos privados en pruebas** (2026-12-10).
    - Skills de desarrollo en `.claude/skills/aoe2-*`, fuente única para Claude y Codex (Codex las lee cuando su encargo las cita; el preflight no cambia). Iniciales: `aoe2-data-validation`, `aoe2-replay-analytics` y `aoe2-domain-expert`. Próximas: `aoe2-strategy-analyst` y `aoe2-competitive-coach`, que incluirá la nomenclatura competitiva. No son el Knowledge Engine ni el recomendador y no guardan datos del juego.
    - Las pruebas con partidas reales se bloquean por defecto (`tests/private_data.py`): solo se ejecutan con `RTSLAB_ALLOW_PRIVATE_RECORDINGS=1`, definida por el usuario para una ejecución concreta. El audit hook protege contra accesos **accidentales** desde Python; no es un sandbox completo (no cubre extensiones nativas, subprocesos ni código que lo desactive deliberadamente). Las reglas de privacidad siguen siendo la protección principal.
    - Solo se versiona el `SKILL.md` de las skills autorizadas (lista explícita en `.gitignore`); el resto de `.claude/` sigue ignorado.
    - AoE2 Openings es la referencia prioritaria para clasificar aperturas, con sus reglas tratadas como hipótesis por civ, mapa, ELO, parche y estilo. AoE2 Coach es referencia de estructura, sin importar sus datos. Build Order Workbench es solo conceptual (GPL-3). `mgz-fast` sigue descartado (`research/aoe2_referencias_externas.md`).

72. **I1: inversión nominal, escenarios de `amount` y validación con partidas reales** (2026-12-10).
    - P1 queda como experimento opcional, solo para discrepancias que las partidas reales no expliquen. La validación manual con CaptureAge (cuatro momentos de una partida del usuario) no bloquea I1.
    - I1.1 e I1.2 se implementan en `src/rtslab/analysis/investment.py`, puro e independiente de la API y la web (`docs/tasks/i1_inversion_nominal.md`, que sustituye a 3C.1).
    - Órdenes a varios edificios: escenario **principal estimado** `amount` = total (respaldo: SAGE, build 175278; misma regla que Idle TC v2) y escenario **alternativo de sensibilidad** `amount` × edificios. No forman un intervalo garantizado y el alternativo no es un máximo demostrado. Ni la equivalencia entre builds ni `amount > 1` están confirmadas.
    - Se distinguen órdenes **brutas** y **deduplicadas** (tecnología: un cargo por jugador y tecnología, en la última orden; edificio: un cargo por jugador, tipo y posición, en la primera). Una repetición no se interpreta como cancelación, rechazo ni construcción duplicada.
    - Costes base del catálogo, `modifiers_applied=False`. Inversión nominal ordenada ≠ gasto efectivo. Un coste desconocido reduce la cobertura; nunca vale 0.
    - Futuras capacidades, sin implementar: tributos, mercado, murallas, bengalas y patrones de actividad militar (`docs/backlog_issues.md` #16).
    - Idle TC: en una partida real por equipos, la cola final tras dejar de pedir aldeanos dominó el resultado. Distinguir inactividad durante la expansión de un cese de producción posiblemente intencional queda para investigar (#17); el algoritmo no cambia.

73. **I1.3: inversión nominal en la API y la web; coherencia del cálculo al leer** (2026-12-10).
    - Se integra I1.3a (contrato 3) e I1.3b (bloques «Nominal Investment — Estimated» en Economía y Militar). Encargos: `docs/tasks/i1_3a_api.md`, `docs/tasks/i1_3b_web.md` y `docs/tasks/i1_3b_correccion.md`.
    - **El análisis solo guarda órdenes** (`investment_orders`), que no dependen del catálogo ni del algoritmo de inversión. La inversión se calcula **en cada lectura** con el motor y el catálogo vigentes. No se guarda ningún valor derivado que pueda quedar desfasado, y cada respuesta declara con qué se calculó: `algorithm_version`, `catalog_id` y `modifiers_applied`.
    - **Firma del análisis:** incluye `inv-{ALGORITHM_VERSION}`. Un cambio del algoritmo obliga a volver a subir la partida, aunque las órdenes guardadas no cambien. Es una decisión conservadora y simple, que puede relajarse cuando haga falta. La firma **no incluye** el catálogo. Reimportarlo cambia los resultados en la siguiente lectura, y `catalog_id` lo deja visible.
    - **Límite conocido:** `catalog_id` (build, fuente, commit y esquema) no identifica los hechos verificados localmente, que pueden sustituir un coste. Si esos hechos cambian, dos lecturas con el mismo `catalog_id` pueden dar cifras distintas (`docs/backlog_issues.md` #18).
    - **Resultados antiguos:** se conservan y responden `409 outdated_analysis`.

74. **Feedback de producto tras probar I1.3** (2026-12-10).
    - I1.3 funciona y se integra; **la experiencia visual no queda aprobada como definitiva**.
    - El feedback pasa a ser criterio de aceptación de las próximas fases (`docs/product_acceptance_criteria.md`):
      - Economy empieza por una tabla de comparación directa.
      - Los gráficos temporales muestran una métrica a la vez.
      - Military prioriza composición, mejoras y timings.
      - Técnica pasa a Data & Methodology.
      - Las etiquetas de evidencia van junto a las métricas.
      - Las limitaciones no se repiten.
      - Se estudia una paleta oscura neutral, con el dorado reservado.
    - No se implementa ningún rediseño sin un encargo aprobado.

75. **Orden de C2, S1 y K2 para evitar trabajo duplicado** (2026-12-11).
    - **Orden:**
      1. **C2a**, solo estudio visual y maquetas: Obsidian, Castle Steel y Dark Medieval, con datos sintéticos (`docs/design/c2a/`).
      2. **S1 Strategy Intelligence**, solo motor (`docs/tasks/s1_strategy_intelligence.md`): aperturas, transiciones y estrategia general con reglas interpretables, evidencia y estados `mixed`, `ambiguous` e `insufficient_signals`, sin presuponer la ejecución.
      3. **C2b**: unifica Match Review, Economy, Military, Strategy y Performance, con Data & Methodology fuera de la navegación principal. Incorpora los resultados de S1 y los hallazgos del motor de inversión (absorbe I1.4).
    - **Motivo:** no rehacer toda la interfaz antes de tener inteligencia estratégica suficiente.
    - **K2 sigue pendiente** hasta comprobar las fuentes de las bonificaciones y sus licencias (K-P2, K-P3). Su especificación incluirá la reproducibilidad del catálogo: `catalog_id` debe identificar también los hechos verificados locales (`docs/backlog_issues.md` #18). Los cálculos no cambian hasta entonces.

76. **Dirección visual: Obsidian** (2026-12-11, tras el estudio C2a).
    - **Base:** fondo oscuro neutral gris azulado. Se mantienen los colores de jugador y de recurso, y el dorado queda reservado para elementos especiales.
    - **Identidad AoE2:** escudos reales de las civilizaciones e iconografía local del juego. Se sirven desde la instalación del usuario (`LocalIcon`) y nunca se incluyen en el repositorio. Su uso comercial sigue condicionado a K-P3.
    - Castle Steel y Dark Medieval quedan descartadas. El estudio se conserva en `docs/design/c2a/` como referencia.

77. **S1 Strategy Intelligence integrado como experimental** (2026-12-11).
    - S1.0: skill `aoe2-strategy-analyst` y revisión de AoE2 Openings (MIT; sus reglas se tratan como hipótesis).
    - S1.1: motor puro `src/rtslab/analysis/strategy.py`, con reglas versionadas (`RULES_VERSION = 2`) y umbrales configurables. Clasifica apertura, transición y plan, con evidencia a favor y en contra, y estados `mixed`, `ambiguous` e `insufficient_signals`, sin probabilidades. Ver `docs/strategy_engine.md`.
    - **Es experimental** hasta validarlo con partidas reales etiquetadas por el usuario.
    - **Limitaciones registradas, sin ampliar todavía el motor:**
      - el cese temprano de aldeanos es una señal de posible all-in, no una confirmación;
      - la detección de unidades únicas es parcial;
      - las clases de mapa requieren ampliación;
      - debe usarse la duración real de la partida cuando esté disponible;
      - la precisión no está medida;
      - las reglas por civilización siguen pendientes.

78. **El frontend del producto es el actual; los informes HTML experimentales son herramientas de laboratorio** (2026-12-13).
    - Se conservan el frontend Next.js, el diseño Obsidian, la navegación y la arquitectura de producto.
    - Los informes de `scripts/*_report.py` sirven para investigar, diagnosticar y validar. No son un frontend alternativo ni reemplazan al producto.
    - Los motores espaciales, temporales y tácticos se integran en FastAPI y en el frontend actual cuando sus capacidades superan su validación.

79. **Catálogo de esquema 4 activo, SYNC cerrado y rama por defecto** (2026-12-14).
    - El esquema 4 del build 188329 está activado en la instalación local. Spatial y Game State lo usan; Tactical se calcula sin catálogo por diseño y la web lo dice así.
    - SYNC queda descartado como fuente de altas y bajas. Se conserva el experimento con sus resultados negativos y no se investiga más este detector.
    - `feature/alpha-03-p0` es la rama por defecto en GitHub. `main` no se modifica ni se fusiona.
80. **R2a: historial local e identidad de partida** (2026-12-14).
    - V-R2 queda cerrada con GO técnico para la grabación propia reciente; las restricciones de uso de las fuentes online siguen vigentes.
    - Partida, perspectiva, archivo y versión del análisis se guardan por separado. El SHA-256 identifica el archivo; la partida se agrupará solo si coinciden identificador de cabecera, build y participantes.
    - El extractor del identificador se entrega apagado hasta validarlo con una grabación real.
    - La grabación subida no se conserva: reanalizar exige volver a subirla. Cambiarlo es una decisión de privacidad y retención.
    - R2b, R2c, sondeo y servicios cloud siguen fuera.
81. **R2a cerrado: identificador de partida activo en 68.9** (2026-12-14).
    - Validado con dos grabaciones propias autorizadas expresamente; sin red y sin publicar identificadores.
    - Sustituye al punto «apagado» de la decisión 80. Otra `save_version` exige su propia validación y subir `IDENTITY_VERSION`.
    - La agrupación de perspectivas de jugadores distintos no se declara validada.
82. **La prioridad pasa a recomendaciones accionables: Coach 5 y CI-0** (2026-12-15).
    - Match Review muestra fortalezas, mejoras, lectura estratégica, momentos y práctica; las estadísticas quedan en sus pestañas y se retira «At a glance».
    - Una recomendación exige evidencia de la partida. Si no la hay, no se rellena.
    - Las bonificaciones de civilización se interpretan desde las descripciones del catálogo como efectos «descritos», no verificados en juego. No hay simulador de combate.
    - `genieutils-py` y la lectura de la instalación del juego siguen sin autorizar. Sin integración online, SYNC ni Machine Learning en este bloque.
83. **Production Intelligence por evidencia y búsqueda de estado real** (2026-12-15), a raíz de dos límites vistos en una partida real: un castillo destruido que sigue en el mapa y Centurions cancelados que Military cuenta.
    - Se distinguen órdenes emitidas, comandos de cancelación observados, entradas retiradas, órdenes netas y producción estimada. Nada de ello es producción confirmada, y un `DELETE` no es una baja.
    - El mapa no puede saber si un edificio fue destruido: se dice en pantalla.
    - El Coach solo descuenta cancelaciones con la puerta `production.ordered` en `enabled`.
    - Estado real de partida: hoy sin vía (NO-GO a integrar `genie`, gRPC o automatizar CaptureAge). Vía: permiso de CaptureAge y World's Edge, colaboración con SAGE y vigilancia de `genie`. No se crea todavía una interfaz de proveedor.
84. **Game State v4: hueco de cancelación por unidad, experimental** (2026-12-15). Las cancelaciones de SAGE (67.2) cuadran mejor con el índice por unidad que con el de grupo, y 6 cancelaciones de una partida de 68.9 solo caben así. La nueva versión se implementa sin retirar la anterior.
    - `game_state_v4` es v3 con `cancel_slots="unit"`; v3 queda como baseline. El motor de producción de la API usa v4; las filas anteriores piden volver a subir.
    - La comparación con SAGE usa muestras ya expuestas: es exploratoria. Ninguna puerta (`CHECKS`) se activa hasta completar P1-B en 188329, y las métricas actuales no se sustituyen.
    - `Shift` al cancelar: el byte `extend` se guarda y marca la cancelación como `multiple_unverified`; no se le atribuye semántica sin evidencia.
    - Referencia técnica de terceros (`librematch/genie`, AGPL/GPL): solo orientó la hipótesis; no se leyó su código ni se incorpora.
85. **PI-2: el mapa como herramienta de revisión táctica, solo experimental** (2026-12-15). El Product Owner autorizó llevar a la interfaz lo que el motor táctico ya calcula, sin validación adicional.
    - Capacidades nuevas `tactical.windows` y `tactical.building_links` con origen `experimental`: nunca quedan `enabled`. `CHECKS` sigue vacío y las puertas de contacto y puntos de revisión mantienen E1 y E2.
    - Las ventanas (agresión, respuesta, refuerzo, cambio de objetivo…) se publican siempre como `hypothesis` y `not_validated`, ocultas por defecto y con nombres neutros en la interfaz. Con las muestras SAGE ya expuestas superan al control desplazado, pero eso mide actividad hostil cerca, no que la etiqueta sea cierta.
    - El enlace de un edificio con órdenes hostiles separa «por id» (solo TC iniciales; 61 de 61) de «proximidad» (estimado). No se afirma que una orden atacara un edificio.
    - Ninguna señal justifica aún una recomendación estratégica en el Coach: lo seguro es dirigir la atención («Review this moment»). Ver [evaluación](pi2_coach_signals.md).
86. **Consolidación UX tras la prueba del Product Owner** (2026-12-15). El mapa se mantiene como herramienta de revisión; la información redundante pasa a detalle.
    - Las cancelaciones sirven a la composición, la inversión y la timeline: la vista neta es experimental dentro de Military y Economy, bruta por defecto, y la tabla queda como detalle cerrado. No sustituye métricas fiables ni abre puertas.
    - Map Replay reproduce solo la evolución temporal de los datos registrados; no inventa posiciones ni combates.
    - Match Review usa el ancho de pantalla en 1080p y 1440p (`--page-width` fluido).
    - Conteos de pruebas: el núcleo tiene 444 pruebas descubiertas en Game State v4 y en PI-2; la API pasó de 85 a 87 (+2). Los informes de Codex contaban «pasadas» (sin omitidas) y los de Claude «ejecutadas».
87. **CI-1a: disponibilidad coherente y modelo de efectos** (2026-12-15). Base determinista para estadísticas por civilización, edad y escenario de mejoras, sin simulador ni resultados.
    - `verified` exige una observación independiente del DAT; dos fuentes del mismo DAT o de los mismos textos no cuentan. Una mejora sin efectos conocidos devuelve `unknown`, nunca la estadística base.
    - Los efectos que dependen del rival se declaran como no aplicados en lugar de omitirse en silencio.
    - Los efectos de tecnologías y los nombres de las clases de armadura dependen del DAT: pendiente de autorización específica de `genieutils-py` y de leer el archivo de la instalación. Sin Capability Gates nuevas.
    - Registrado como pendiente: sincronizar las órdenes netas con Key moments, Investment, Strategy y Coach.
88. **CI-1b: hechos de combate y lectura del DAT** (2026-12-15). La lectura del DAT con `genieutils-py` no se ejecuta: las reglas de contenido de Microsoft prohíben la ingeniería inversa para acceder a los assets, el EULA publicado no la regula y Advanced Genie Editor, distribuido con el juego, no documenta exportación. Se avanza con un proveedor de efectos declarado y experimentos controlados en el Scenario Editor.
    - Un ataque de una clase que el defensor no lista no aplica; la alternativa de armadura 0 se conserva y se contrasta en el juego (E8). La fórmula por clase y el mínimo de daño son `described`.
    - Sin simulador, sin tiempos de combate ni resultados; los escenarios con mejoras sin efectos conocidos son `unknown`.
89. **Coach 6** (2026-12-15). Aprovecha Civilization Intelligence sin cuantificar combate.
    - Disponibilidad y efectos de CI-1a integrados; ventanas de edad con alternativas del árbol; bonificación de armadura del rival relacionada con la clase de ataque de la línea del usuario. Parámetros aditivos, ids sin cambios.
    - El Coach no consume `combat_facts` ni el proveedor declarado: faltan efectos de tecnologías y la fórmula de daño no está verificada en el juego. El límite `combat_advantage_not_quantified` lo declara.
    - El Knowledge Catalog sigue siendo único por build; el proveedor declarado es provisional y no una segunda base permanente.
    - La investigación de extracción del DAT queda cerrada hasta aclarar las condiciones de uso. El borrador de World's Edge (no enviado) pide ahora una fuente estructurada autorizada y las condiciones de actualización y de uso comercial.
90. **CAL-1: cobertura sin mensajes de llegada** (2026-12-16). Una llegada estimada desde el clic puede separar edades y orientar la estrategia, pero nunca se presenta como confirmada ni alimenta las reglas que exigen una llegada observada.
    - Ante un dato desconocido sobre fronteras estimadas se abstiene.
    - Las cifras de evaluación sobre grabaciones propias permanecen en local; el repositorio publica código, fixtures sintéticos y metodología.
91. **Incidente de publicación y revisión previa al push** (2026-12-16). Una especificación de CAL-1 se publicó con cifras agregadas derivadas de grabaciones propias, sin nombres ni identificadores. Se retiraron de la versión actual; siguen en el historial porque el usuario decidió no reescribirlo por ahora. Causa: la revisión previa buscaba identificadores, no cifras. Corrección: `scripts/prepush_check.py` y los puntos 4–6 de «Sincronización» en `docs/agent_workflow.md`.
92. **Player Performance v1: describir antes de recomendar** (2026-12-16). El rendimiento personal se resume con métodos interpretables, sin ML:
    - Los resultados desconocidos nunca son derrotas; no se mezclan builds ni modos salvo que se pida.
    - Un grupo se compara con el resto de las partidas propias; `consistent` exige 10+ y que el intervalo de Wilson excluya al resto, `exploratory` 5+ y 15 puntos. Se muestra cuántos grupos se compararon.
    - Los hábitos salen de los hallazgos del Coach y son una cota inferior de frecuencia, no una medida de acierto.
    - Una diferencia de win rate no se presenta como causa. Los umbrales no se ajustan para que aparezcan observaciones.
93. **Coach: una señal temporal es algo que revisar, no un error demostrado** (2026-12-16).
    - El retraso se mide entre órdenes y solo cuenta desde que la respuesta era entrenable; nunca se afirma que el jugador viera al rival.
    - Con edad estimada se usa la cota que reduce los hallazgos.
    - Cada hábito se divide por las partidas donde su regla se pudo comprobar; «sin hallazgo» y «sin datos» se muestran por separado. Sustituye la cota inferior de la decisión 92.
    - Los umbrales se fijan antes de medir y no se mueven para producir más recomendaciones. La utilidad la valida el jugador, no la frecuencia.
94. **Visual 1** (2026-12-16).
    - La identidad es Obsidian con el ámbar reservado para el tiempo y la timeline enfrentada de la maqueta original.
    - La pestaña individual «Performance» pasa a **Execution**; «Performance» queda para el historial longitudinal. Sustituye el nombre de las decisiones 66 y 74.
    - La timeline solo dibuja órdenes y llegadas observadas; las estimaciones se ven únicamente en las ventanas del Coach, con trazo discontinuo.
95. **Mapa, momentos y cobertura** (2026-12-16).
    - El mapa vive en la pestaña **Tactical Map**, sincronizada con las ventanas del Coach, y explica sus bloqueos en lugar de ocultarse. Sustituye las cinco pestañas de la decisión 66.
    - Un momento para revisar no es una recomendación: solo se recomienda lo verificable desde las órdenes.
    - Lo no disponible se declara sin cifras ni ceros, en poco espacio.
    - **Core KPI Coverage** (Idle TC, Idle Villager Time, Housed Time, Eco K/D, aldeanos vivos y Military K/D) queda como prioridad técnica posterior; no abre motores ni investigaciones sin un encargo.
96. **Idle TC: validar antes de recalibrar** (2026-12-17).
    - Core KPI 1 entrega la herramienta de validación (`idle_tc_eval.py`), no un cambio del estimador. Reutiliza los huecos que ya publica Idle TC v3 y el protocolo P1; no duplica `validate_idle_tc_sage.py`.
    - La verdad es una observación manual independiente (reloj de cola vacía), anotada antes de ver el resultado. Las pruebas sintéticas validan la herramienta y se rotulan así en los informes; nunca se presentan como precisión.
    - Una ronda es evidencia de diagnóstico (`role: development`). Recalibrar exige una discrepancia sistemática explicada y una segunda ronda independiente (`role: confirmation`); el veredicto por escenario es provisional (mediana del error de inicio ≤ 3 s, cobertura ≥ 90 %, ≥ 5 segmentos de ≥ 2 sesiones).
97. **Coach 9: revisar la progresión del counter, sin ids ni umbrales nuevos** (2026-12-17).
    - Haber ordenado un counter antes de la amenaza no invalida la revisión de sus mejoras posteriores. Knight → Spearman y Archer → Skirmisher son hipótesis curadas, experimentales y no generalizadas.
    - Una mejora disponible sin orden registrada es un **Key moment to review** (contexto con ventana), no un error confirmado. Reutiliza hallazgos, umbrales y contrato existentes; no cambia el frontend ni los gates.
98. **Visual 3: Semantic Zoom, Economic Technology Timings y Macro** (2026-12-17).
    - El mapa muestra más detalle al ampliar, pero sigue mostrando destinos de órdenes, no posiciones; los iconos de unidad quedan fuera mientras el contrato no traiga la identidad de la unidad.
    - Las mejoras económicas se comparan por su orden, nunca como recursos recogidos ni mejoras completadas. La disponibilidad por civilización y la edad requerida no están en el contrato: la ausencia se muestra como «No order recorded» con esa nota, y ampliar el contrato es un encargo aparte.
    - «Execution» pasa a «Macro» (la ruta `/performance` se conserva) y Commands per Minute pasa a información secundaria.
99. **Coach 9: diagnóstico de la ausencia de revisión de una mejora tardía** (2026-12-17).
    - Es un hueco entre reglas, no un umbral: una mejora ordenada tarde tras la presión no genera hallazgo si no hubo unidades nuevas de la línea durante la espera. Se propone un Key moment to review medido desde la amenaza, con el umbral existente de 180 s; requiere un identificador nuevo o un mensaje distinto, así que queda pendiente de autorización. No se modificó el algoritmo.
100. **Coach 10: Late Counter Upgrade** (2026-12-18).
    - Un hallazgo nuevo, `finding.counter_upgrade_late`, mide la orden de la mejora desde la presión, la acumulación de la línea y la disponibilidad por edad y civilización, con el umbral existente de 180 s como criterio experimental. Es un Key moment to review, no un error confirmado, y no atribuye causalidad a la derrota.
    - Los momentos de revisión no se agregan como hábitos de Rendimiento del jugador.
101. **Skill Consolidation 1** (2026-12-18).
    - Se crean `aoe2-game-state` y `aoe2-spatial-analysis`; se actualizan `aoe2-competitive-coach`, `aoe2-domain-expert`, `aoe2-replay-analytics` y `aoe2-data-validation`; `aoe2-strategy-analyst` sigue vigente. `aoe2-combat-analysis` y `aoe2-player-modeling` se evaluaron y no se crean todavía por falta de procedimientos consolidados.
    - Procedimiento ligero de mantenimiento en `docs/agent_workflow.md`: la skill guarda procedimientos, errores frecuentes y criterios de detención, y enlaza a la documentación técnica en vez de copiarla.
102. **Macro & Data Quality 1** (2026-12-19).
    - Diagnóstico: `n_tcs` de Idle TC es el total de Town Centers con órdenes de aldeanos en toda la partida, repetido en cada edad. Era un defecto de presentación (corregido) y además afecta a la comparabilidad por edad, a la cota física y al umbral de Castle del Coach. `idle_s` por edad no cambia. El algoritmo **no se modifica**: propuesta en `docs/tasks/macro_dq_1_diagnostico.md`, pendiente de autorización.
    - Macro y Data muestran el total una vez por jugador y, por edad, las órdenes de construcción de Town Center (`observed`, solo con historial completo). Macro recupera CPM visible por defecto (no es APM ni EAPM) y compara las órdenes acumuladas de aldeanos en un gráfico. Economy muestra las diferencias en mm:ss y separa las tecnologías económicas (lista del motor, copiada y verificada por una prueba) de las no clasificadas.
103. **Core KPI 2: Town Centers identificados por edad** (2026-12-20).
    - Idle TC pasa a la versión 4: `n_tcs_identified`, `tc_active_s` y `tc_equivalent` por edad; `n_tcs` conserva el significado de total de partida. No se recalibra ningún umbral ni cambia `idle_s`.
    - La cota física solo cuenta los TC identificados desde su primera orden. Decisión de diseño: prevalece la cota físicamente correcta, aunque una fila que antes se publicaba pase a `bound_exceeded` si el estimador supera la capacidad real (la v3 solo la publicaba por tener la capacidad inflada).
    - La comparabilidad es por edad y el Coach divide el Idle de Castle entre `tc_equivalent` (Coach: algoritmo 11, reglas 10; contrato 9). Un TC identificado por órdenes no es un edificio construido ni activo.
