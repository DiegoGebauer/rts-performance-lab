# Roadmap (por prioridad, sin fechas)

**P0: antes de ampliar**
1. Revisión colaborativa de arquitectura (`docs/architecture_review.md`).
2. Integración continua mínima (pruebas con fixtures sintéticos) y `pyproject.toml`.
3. Rediseño visual de Alpha 0.2: 8 pestañas, comparación Tú/Rival, corrección de orden de edades, casas, nombres (`research/phase2b_design.md`).

**P1: Alpha 0.2**
4. Base de conocimiento versionada por build: civs, unidades, tecnologías, edificios, costes, bonos (fuente candidata `aoe2techtree`, sujeta a licencia/procedencia/build).
5. Inversión económica y militar **nominal** (órdenes emitidas ≠ gasto ≠ producción).
6. Corrección de timings por civilización (esperas de cola negativas).
7. Mejora de precisión del idle TC (cancelaciones, rechazos, modelo por edificio).

**P2: investigación**
8. Visión computacional como línea experimental (5–10 capturas manuales de calibración; sin captura automática).
9. Pruebas automatizadas de interfaz.
10. Persistencia unificada y esquema versionado.

**P3: futuro**
11. RAG y coaching multiagente (economía, militar, timings) sobre métricas etiquetadas.

**Descartado por ahora:** gRPC como dependencia; CaptureAge como fuente automatizada; estadísticas de combate (kills/deaths, trade) sin fuente autorizada.
