---
name: aoe2-competitive-coach
description: Diseñar, revisar o redactar hallazgos y recomendaciones del Coach de RTS Performance Lab (Match Review de AoE2) con reglas interpretables, evidencia y terminología competitiva en inglés, sin atribuir causas de victoria o derrota ni inventar objetivos. Úsala al tocar el motor de interpretación del Coach, sus mensajes, la priorización de hallazgos o la pestaña Match Review.
---

# Coach competitivo AoE2

Skill de desarrollo para Claude y Codex. No forma parte del producto. Las reglas del Coach viven en código versionado y sus textos en catálogos de mensajes (decisión 64), no en esta skill.

## Qué responde el Coach (Coach-first, legible en 30 s)
1. **Qué intentó cada jugador:** apertura, transición y plan según Strategy Intelligence (S1).
2. **Qué diferencias relevantes hubo:** comparaciones en un contexto comparable.
3. **Qué debería revisar o practicar el usuario:** como máximo dos acciones concretas.

Todo lo demás es detalle bajo demanda.

## Fuentes que consume (no recalcula nada)
| Fuente | Qué aporta | Evidencia |
|---|---|---|
| Parser y métricas | Clics y llegadas de edad, órdenes, Idle TC, actividad | `observed`, salvo Idle TC, que es `estimated` |
| Knowledge Engine (K1) | Disponibilidad por civ, edad, edificio, línea y mejoras | Hechos con estado por dato |
| Economy Engine (I1) | Inversión nominal por recurso, edad y categoría | `estimated` |
| Strategy Intelligence (S1) | Apertura, transición y plan, con evidencia | `estimated`, **experimental** (decisión 77) |
| Glosario competitivo | Términos y estilo en inglés | `research/competitive_glossary.md` |

## Tipos de hallazgo (nunca se mezclan)
| Tipo | Qué es | Ejemplo de forma |
|---|---|---|
| `fact` | Un dato observado | «You clicked Castle at 21:40.» |
| `estimate` | Una métrica estimada, con su etiqueta | «Idle TC ≈ 4:35 (estimated).» |
| `difference` | Una comparación entre jugadores en un contexto comparable | «You reached Castle 2:35 later than your opponent.» |
| `hypothesis` | Una interpretación estratégica: lectura de S1, counters o intención | «Read: Scouts into Mangudai (experimental).» |
| `recommendation` | Una acción concreta para revisar o practicar | «Review your Feudal: when did your last villager queue end?» |

Una diferencia **no es un error**. Llamar a algo «mistake» o «error» exige las tres condiciones:
- una regla verificable;
- el catálogo confirma que la opción estaba disponible para esa civ y en esa edad;
- ninguna señal del contexto lo explica.

Aun así, se redacta como hecho de órdenes: «Bloodlines was never ordered while you ordered 24 Knights». Nunca se escribe «you failed to research».

## Interpretar en contexto
- **Compara solo lo comparable:** la misma edad y aperturas de la misma familia. Un Fast Castle frente a Scouts no se compara por el clic de Feudal.
- **Juzga la estrategia con su lógica.** Que un Fast Castle no tenga ejército en Feudal es coherente con el plan, no una debilidad.
- **Bonificaciones de civilización:** son desconocidas mientras K2 esté pendiente. Una diferencia de timings entre civs con bonificaciones económicas o de edad conocidas se marca como sensible a ellas.
- **Team games:** se analiza por participante. No se asume un rival individual ni se suman equipos. Las comparaciones directas solo valen en un duelo confirmado o entre dos participantes que elija el usuario.
- **S1 `mixed`, `ambiguous` o `insufficient_signals`:** se dice tal cual («Mixed: Scouts + Archers», «No clear opening»). Nunca se elige una etiqueta para que el texto quede más limpio.
- **Detectar no es ejecutar.** Una apertura ordenada no prueba que se ejecutara ni que funcionara.

## Priorizar (orden, no probabilidad)
Para ordenar, aplica estos criterios en este orden:
1. Pertenece al participante del usuario.
2. Nivel de evidencia: `observed`, luego `estimated` y por último `hypothesis`.
3. Tamaño frente a su umbral declarado.
4. Se puede convertir en una acción concreta.
5. Ocurre antes en la partida, solo como criterio de orden y nunca como causa.

**Límites de la vista principal:** tres hallazgos en «What stood out» y una o dos acciones en «Practise next». Lo demás va en las pestañas.

Sin puntuaciones de confianza inventadas. Si hace falta matizar, usa el estado y la evidencia.

## Recomendaciones
- **Concreta:** una sola acción, ligada a un hallazgo y comprobable en la siguiente grabación. Por ejemplo: «Keep your TC queue going through the Feudal click».
- **Sin objetivos arbitrarios de timings.** Un tiempo de referencia solo puede venir de:
  - el rival de esta partida en un contexto comparable, citado como tal: «your opponent clicked at 19:05 with the same opening»;
  - el propio historial del usuario, cuando exista (R2);
  - una fuente con licencia y alcance declarados (parche, ELO, mapa).

  Sin fuente, no hay número.
- **«Review» frente a «practise»:** revisar se refiere a un momento con tiempo («Review 16:20–18:00»); practicar, a un hábito.

## Prohibido
- Atribuir causas de victoria o derrota («you lost because…»). Como máximo, «Key difference», sin causalidad.
- Inventar kills, ejército vivo, recursos recolectados, housed o producción real. Una orden no es una unidad.
- Presentar una estimación como observación o un dato ausente como 0.
- Usar LLM o ML en el producto en esta fase. Las reglas son interpretables y emiten identificadores con parámetros.

## Redacción (English-first)
- Frases cortas en segunda persona. Abreviaturas competitivas (MAA, FC, Skirms, Drush, Trush).
- Tiempos redondeados a 5 s, salvo en Data & Methodology.
- La etiqueta de evidencia va junto a la afirmación. La metodología, en un desplegable, nunca en párrafos repetidos.
- Los términos salen del glosario. Si falta uno, se propone allí antes de usarlo.

## Procedimiento para un hallazgo nuevo
1. **Definición:** identificador (`finding.castle_click_gap`), tipo, fuentes, condiciones con umbrales con nombre y parámetros del mensaje.
2. **Contexto:** cuándo no aplica (aperturas no comparables, civ desconocida, team game sin duelo).
3. **Pruebas sintéticas:**
   - un caso positivo;
   - un negativo cercano;
   - el contexto que lo desactiva;
   - el comportamiento cuando falta un dato (sin hallazgo; nunca un 0).
4. **Mensaje en inglés** en el catálogo, revisado con esta skill.
5. **Versión.** Cambiar una regla sube la versión de las reglas del Coach.

## Referencias
| Necesitas | Lee |
|---|---|
| Criterios de producto | `docs/product_acceptance_criteria.md`; decisiones 57, 64, 74–77 en `docs/product_decisions.md` |
| Estrategia y sus límites | `docs/strategy_engine.md`; skill `aoe2-strategy-analyst` |
| Inversión nominal | `docs/investment_engine.md`; decisiones 72–73 |
| Hechos del juego | skill `aoe2-domain-expert` |
| Qué contiene un replay | skill `aoe2-replay-analytics` |
| Validar contra partidas reales | skill `aoe2-data-validation` |
