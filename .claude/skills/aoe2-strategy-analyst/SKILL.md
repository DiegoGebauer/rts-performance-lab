---
name: aoe2-strategy-analyst
description: Diseñar, revisar o explicar reglas de clasificación de estrategia en AoE2 (apertura, transición, plan general) en RTS Performance Lab con reglas interpretables, versionadas y con evidencia, sin forzar etiquetas ni confundir intención con ejecución. Úsala al tocar src/rtslab/analysis/strategy*.py, al revisar una salida de Strategy Intelligence o al proponer una regla nueva.
---

# Análisis de estrategia AoE2

Skill de desarrollo para Claude y Codex. No forma parte del producto, del Knowledge Engine ni del recomendador. Las reglas viven en el código versionado (`src/rtslab/analysis/strategy_rules.py`), no en esta skill.

## Invariantes
- **Una grabación registra órdenes.** Una estrategia detectada es una **intención ordenada**, no una ejecución. Cada clasificación lleva `execution: "not_evaluated"`: no afirmes que una apertura «funcionó», «se completó» o «causó» un resultado.
- **No se infieren causas de victoria o derrota.** El motor no recibe el resultado de la partida ni lo usa.
- **Sin probabilidades inventadas.** No hay puntuaciones de confianza. El grado de apoyo se expresa con la evidencia a favor y en contra y con el estado: `classified`, `mixed`, `ambiguous`, `insufficient_signals` o `unsupported`.
- **No forzar etiquetas.** Sin señales suficientes, el resultado es `insufficient_signals`. «Unknown» es una salida correcta.
- **Capas separadas:**
  - las reglas del juego (líneas, disponibilidad por civ, edificio de producción) salen del catálogo (`aoe2-domain-expert`);
  - las reglas de estrategia son hipótesis de la capa 2 (decisiones 57, 69 y 75).
- **Lo ausente no es 0.** Un dato que falta es desconocido.

## Niveles
| Nivel | Pregunta | Ventana |
|---|---|---|
| Apertura (`opening.*`) | ¿Qué preparó para la Dark Age y los primeros minutos de Feudal? | Dark Age y una ventana configurable de Feudal |
| Transición (`transition.*`) | ¿A qué pasó al llegar a Castle? | Ventana configurable desde la llegada a Castle |
| Plan (`plan.*`) | ¿Qué patrón general siguió la partida? | Toda la partida |

Cada nivel se clasifica por participante. En team games no hay estrategia de equipo, y el rol (flanco o pocket) no está modelado.

## Procedimiento para una regla nueva o modificada
1. **Hipótesis y fuente.** Escribe la hipótesis en una frase, con su fuente: `research/competitive_glossary.md`, AoE2 Openings (abajo) u otra con licencia compatible.
2. **Señales.** Expresa la regla solo con señales disponibles:
   - órdenes de producción por línea (`line_root`), de construcción y de investigación;
   - el clic y la llegada de cada edad;
   - el contexto (civ, mapa, tipo de partida);
   - la inversión nominal de I1.
   Si una señal requiere el estado del juego (unidades vivas, daño, posiciones respecto al rival), no la uses: decláralo como límite.
3. **Umbrales configurables** con nombre (`DEFAULT_THRESHOLDS`), nunca literales sueltos.
4. **Condiciones de la regla:**
   - `requires`, las que activan la etiqueta;
   - `contradicts`, la evidencia en contra que la vuelve ambigua.

   Cada condición produce un elemento de evidencia con la señal, el valor, el umbral, el tiempo y si apoya (`for`) o contradice (`against`) la etiqueta.
5. **Pruebas sintéticas** (`tests/test_strategy.py`): un caso positivo, un negativo cercano, uno ambiguo y uno sin señales. Propiedades metamórficas **por etiqueta**, no globales: órdenes irrelevantes, permutar órdenes simultáneas o cambiar las del rival no alteran la lectura; una contradicción aislada degrada la hipótesis, pero acumular más puede sustituirla por otra lectura legítima, así que no se afirma «misma etiqueta degradada» (límites en `docs/si3_validation_harness.md`).
6. **Versión.** Cambiar una regla o un umbral por defecto sube `RULES_VERSION`. Cambiar el procedimiento sube `ALGORITHM_VERSION`.
7. **Validación.** Antes de mostrar la regla como fiable, contrástala con partidas reales que el usuario etiquete y autorice (`aoe2-data-validation`). Da la precisión por etiqueta y las confusiones.

## AoE2 Openings (revisado el 2026-12-11; `research/aoe2_referencias_externas.md`)
- **Licencia:** MIT. Si se adapta código, conservar el aviso. Las reglas adaptadas citan su `rule` original.
- **Procedencia:** son las reglas que usaba AoE2Meta sobre más de medio millón de partidas 1v1 ranked de Random Map. No documenta el parche, el ELO ni cómo obtuvo los umbrales. Son **hipótesis**.
- **Sus decisiones de diseño, y cómo las tratamos:**

  | AoE2 Openings | Nosotros |
  |---|---|
  | La primera regla que coincide gana | Se evalúan todas y se declaran las mezclas |
  | Cambia de edad con el **clic** | Usamos la **llegada** observada y el clic solo para los timings |
  | Suma `amount` | Igual: `amount` es el total de la orden, como el escenario principal de I1 |
  | Un único nivel, sin transición ni plan | Tres niveles |
  | Reglas por civ (Sicilians, Cumans, Romans, civs de elefantes) | Fuera de la versión 1 |

## Salidas como variables de modelos futuros
Las salidas podrán servir de variables a modelos de ML, que no se implementan aquí. Para eso deben cumplir:
- identificadores estables en inglés;
- resultado determinista;
- versiones (`algorithm_version`, `rules_version`, `catalog_id` y los umbrales efectivos) dentro de la salida;
- `None` cuando el dato no se puede determinar, nunca 0 ni `False`.

## Referencias
| Necesitas | Lee |
|---|---|
| Diseño del motor | `docs/strategy_engine.md` |
| Especificación y criterios | `docs/tasks/s1_strategy_intelligence.md` |
| Terminología y reglas del glosario | `research/competitive_glossary.md` (English-first) |
| Órdenes, edades y trampas del replay | skill `aoe2-replay-analytics` |
| Datos del árbol por civ | skill `aoe2-domain-expert` |
