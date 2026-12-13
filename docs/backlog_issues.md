# Backlog propuesto (borradores locales de GitHub Issues; no creados)

Prioridad: P0 antes de ampliar · P1 Alpha 0.2 · P2 investigación · P3 futuro.

### 1. Rediseño visual Alpha 0.2: P1
**Problema:** la Alpha 0.1 es un explorador técnico. **Objetivo:** 8 pestañas (Resumen, Economía, Militar, Build order, Timeline, Actividad, Historial, Validación), comparación Tú/Rival, orden cronológico de edades, casas como marcas, nombres consistentes. **Dep.:** #2 (opcional), #3 para Militar. **Aceptación:** ninguna estimación sin etiqueta; ausentes como "—"; edades en orden; capturas de revisión; pruebas de transformaciones puras.

### 2. Revisión colaborativa de arquitectura: P0
**Problema:** hay propuestas sin decidir (`docs/architecture_review.md`). **Objetivo:** acordar persistencia canónica, empaquetado y manejo de errores. **Dep.:** ninguna. **Aceptación:** decisiones relevantes registradas como ADR; issues derivados; sin refactor masivo.

### 3. Base de conocimiento versionada: P1 (incremento 1 hecho)
**Hecho:** catálogo local por build con identidad, nombres, costes y tiempos base, disponibilidad, procedencia y estado por dato (`docs/knowledge_architecture.md`). **Pendiente:** contraste manual de costes en el juego (10 costes y 5 tiempos; hoy solo 3 tiempos verificados), líneas por civ, puertas y edificios sustituidos sin resolver, nombres de mejoras de unidad. **Aceptación del resto:** id o build desconocido → `None`, nunca 0; ningún alias sin equivalencia demostrada.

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

### 11. Equipos verificables y UI honesta en Team Games: P0
**Hecho (a):** rival, comparaciones y ganador solo en 1v1 ranked; en el resto, participantes neutros, también al leer resultados guardados antes. **Problema pendiente:** el parser no extrae equipos. **Objetivo (b):** leer `resolved_team_id` de la cabecera. Candidato observado: 2 bytes antes de `CIV_ANCHOR`; coherente en 12 partidas 1v1 y **una** 4v4. **Dep.:** aprobación para tocar `ingest/`/`events/`. **Aceptación:** equipos contrastados con el juego en ≥3 partidas de equipo (idealmente 2v2, 3v3 y 4v4); valor no reconocido → `None`; ningún aliado presentado como rival.

### 12. Rating de equipo tomado del leaderboard equivocado: P0 (corregido)
**Hecho:** el rating sale del único leaderboard compatible con el modo; ambigüedad, filas duplicadas o ausentes → `None`. **Pendiente:** el mapeo `number = player_id - 1` sigue sin contrastarse con el juego (`rating_mapping_validated=False`); no mostrar ratings en la UI hasta entonces.

### 13. Nombres de unidad efectivos por línea: P1
**Problema:** las órdenes usan el ID **base** de la línea (p. ej. "Militia" aunque ya sea Long Swordsman); en 13 partidas no aparece ningún ID mejorado. **Objetivo:** rotular como línea y reconstruir el miembro vigente con las mejoras pedidas. **Dep.:** #3. **Aceptación:** miembro vigente rotulado como derivado, no observado.

### 14. Semántica de `amount` con varios edificios: P1
**Problema:** no está verificado si `amount` de una orden con varios edificios es total o por edificio; afecta cantidades e inversión. **Objetivo:** partida de control contra la IA con órdenes conocidas. **Dep.:** ninguna. **Aceptación:** regla documentada y con prueba antes de sumar costes.

### 15. Idle TC Rate: P2 (futuro, sin implementar)
**Problema:** el idle TC suma segundos de todos los TC; depende de cuántos hay y desde cuándo, así que no sirve para comparar jugadores ni partidas. `n_tcs` cuenta los TC con órdenes de aldeano en toda la partida, no los operativos en cada edad. **Objetivo:** por jugador y edad, Σ segundos sin cola ÷ Σ segundos operativos acumulados de los TC. **Límites:** el replay no registra construcción terminada ni destrucción, así que el tiempo operativo también sería una estimación; hereda los supuestos de #6 y #14. **Dep.:** #6, #14. **Aceptación:** tiempo operativo definido y contrastado con observación manual; `evidence = estimated`; algoritmo actual conservado como línea base; no se presenta como calidad de gestión sin validación.

### 10. Diseño de RAG y coaching multiagente: P3
**Problema:** coaching estratégico futuro. **Objetivo:** documento de diseño (fuentes de conocimiento, agentes por área, contrato de métricas etiquetadas). **Dep.:** #3, #5. **Aceptación:** solo diseño; ningún agente cita métricas N ni sin etiqueta; evaluación y costes de LLM definidos antes de implementar.

### 16. Flujos y actividad fuera de las órdenes de producción: P2 (futuro, sin implementar)
**Problema:** el parser ya lee comandos que ninguna métrica usa. Observados en una partida real por equipos (build 188329): `DE_TRIBUTE` (cuatro recursos y destinatario), `BUY`/`SELL` (`resource_id`, `amount`), `WALL` (coordenadas de inicio y fin), `FLARE`, y comandos militares (`DE_ATTACK_MOVE`, `PATROL`, `FORMATION`, `STANCE`). **Objetivo:** tributos entre jugadores, compras y ventas en el mercado, inversión defensiva en murallas, coordinación mediante bengalas y patrones de actividad militar. **Límites:** son órdenes, no transacciones confirmadas; la escala de `amount` del mercado, el significado de `resource_id` y si el tributo incluye la comisión están sin validar. Nunca se suman a la inversión nominal de I1. **Dep.:** validación manual (CaptureAge o partida propia). **Aceptación:** cada campo contrastado antes de mostrarse; `evidence` declarada.

### 17. Idle TC: cola final y cese de producción: P2 (investigar, sin cambiar el algoritmo)
**Problema:** el modelo cuenta como inactividad todo el tiempo sin cola hasta el final de la partida. En una partida real por equipos, varios TC quedaron sin cola durante los últimos minutos (probable población máxima o fin deliberado de la producción de aldeanos) y ese tramo dominó el total. **Objetivo:** distinguir inactividad durante la expansión económica de un cese de producción posiblemente intencional (p. ej., separar `idle_tail_s` en la vista, detectar el último aldeano pedido, contrastar con población cuando haya fuente). **Límites:** la población no se observa; sin validación no se rotula como error del jugador. **Dep.:** #15. **Aceptación:** criterio contrastado con observación manual; la v2 se conserva como línea base.

### 18. `catalog_id` no identifica los hechos verificados locales: P2 (resuelto el 2026-12-13, `c3fc248`)
**Problema:** `catalog.id` combina build, fuente, commit y esquema. Los hechos verificados del catálogo (`fact()`) pueden sustituir un coste sin que el identificador cambie. Como la inversión nominal se calcula en cada lectura (decisión 73), dos respuestas con el mismo `catalog_id` podrían dar cifras distintas.
**Propuesta:** incluir en el identificador una huella de los hechos verificados. Toca `knowledge/`: requiere encargo y aprobación. Se resolverá dentro de la especificación de K2 (decisión 75).
