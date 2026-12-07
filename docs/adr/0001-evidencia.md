# ADR 0001: etiquetado de evidencia y no inferir lo que el replay no contiene

**Estado:** aceptado (2026-12-06). **Contexto:** el replay solo guarda comandos; recursos, bajas, housed e idle de aldeanos no son recuperables, y varias métricas son estimaciones con error medido.
**Decisión:** cada fila de métrica declara `evidence` ∈ {observed, reconstructed, estimated}; la UI las distingue visualmente; datos ausentes se muestran como "—", nunca 0; no se calculan kills/deaths ni gasto real.
**Consecuencias:** + honestidad y validabilidad; − menos métricas "vistosas"; cada métrica nueva requiere clasificar su evidencia y, si es estimada, su error conocido.
