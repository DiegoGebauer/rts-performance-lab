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
