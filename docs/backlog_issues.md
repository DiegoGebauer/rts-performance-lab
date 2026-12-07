# Backlog propuesto (borradores locales de GitHub Issues; no creados)

Prioridad: P0 antes de ampliar · P1 Alpha 0.2 · P2 investigación · P3 futuro.

### 1. Rediseño visual Alpha 0.2: P1
**Problema:** la Alpha 0.1 es un explorador técnico. **Objetivo:** 8 pestañas (Resumen, Economía, Militar, Build order, Timeline, Actividad, Historial, Validación), comparación Tú/Rival, orden cronológico de edades, casas como marcas, nombres consistentes. **Dep.:** #2 (opcional), #3 para Militar. **Aceptación:** ninguna estimación sin etiqueta; ausentes como "—"; edades en orden; capturas de revisión; pruebas de transformaciones puras.

### 2. Revisión colaborativa de arquitectura: P0
**Problema:** hay propuestas sin decidir (`docs/architecture_review.md`). **Objetivo:** acordar persistencia canónica, empaquetado y manejo de errores. **Dep.:** ninguna. **Aceptación:** decisiones relevantes registradas como ADR; issues derivados; sin refactor masivo.

### 3. Base de conocimiento versionada: P1
**Problema:** `aocref` solo trae nombres. **Objetivo:** `knowledge/data/<build>/` con civs, unidades (líneas y mejoras), techs, edificios, costes, bonos, `meta.json` con fuente/licencia/hash. **Dep.:** verificar licencia y build de `aoe2techtree`. **Aceptación:** prueba de cobertura (ningún id usado en partidas sin entrada); id desconocido → `None`, nunca 0; 10 costes y 5 tiempos contrastados con el juego; `verified` por entrada.

### 4. Corrección de timings según civilización: P1
**Problema:** esperas negativas de cola en avances (3 de 11 partidas, rivales). **Objetivo:** velocidad de TC por civ y tolerancia de reloj documentadas. **Dep.:** #3. **Aceptación:** sin esperas negativas inexplicadas; MAE de idle TC de la partida de validación no empeora (34.2 s/edad); cambio documentado.

### 5. Inversión económica y militar nominal: P1
**Problema:** no hay costes. **Objetivo:** Σ coste de órdenes emitidas por categoría y edad; composición pedida; mejoras de línea (Militia→…). **Dep.:** #3. **Aceptación:** rotulado "valor nominal de órdenes emitidas"; no se muestra como gasto real ni producción; sin kills/deaths.

### 6. Precisión del idle TC: P1
**Problema:** error medio ~34 s/edad; fantasma de cola. **Objetivo:** probar hipótesis de órdenes rechazadas/cancelaciones. **Dep.:** una partida con cancelación deliberada contra la IA; #4. **Aceptación:** validación sobre ≥3 partidas con observación manual; error reportado; algoritmo anterior conservado como línea base.

### 7. Investigación de Computer Vision: P2
**Problema:** housed, idle de aldeanos y recursos no están en el replay. **Objetivo:** prueba acotada con 5–10 capturas manuales. **Dep.:** ninguna. **Aceptación:** informe de viabilidad (precisión, sincronización, costes, términos); sin captura automática ni dependencias nuevas sin aprobación.

### 8. Pruebas automatizadas de interfaz: P2
**Problema:** la UI solo se probó a mano y con un script ad hoc. **Objetivo:** pruebas con `streamlit.testing` sobre resultados sintéticos. **Dep.:** #1. **Aceptación:** corren sin grabaciones privadas; cubren selección, duplicados y errores.

### 9. Integración continua con GitHub Actions: P0
**Problema:** nadie verifica entornos limpios. **Objetivo:** workflow en Windows con instalación fijada y `unittest`. **Dep.:** `pyproject.toml` (#2). **Aceptación:** verde sin datos privados; no usa secretos; no sube artefactos de datos.

### 10. Diseño de RAG y coaching multiagente: P3
**Problema:** coaching estratégico futuro. **Objetivo:** documento de diseño (fuentes de conocimiento, agentes por área, contrato de métricas etiquetadas). **Dep.:** #3, #5. **Aceptación:** solo diseño; ningún agente cita métricas N ni sin etiqueta; evaluación y costes de LLM definidos antes de implementar.
