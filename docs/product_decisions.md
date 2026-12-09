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
10. El repositorio es privado; no tiene licencia abierta.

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
36. `research/proposal_world_edge.md` es un borrador que el usuario revisa personalmente; no se envía ninguna comunicación automáticamente. La accesibilidad pública de datos no se interpreta como autorización comercial; los recursos sin licencia comercial aclarada quedan fuera del producto.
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

