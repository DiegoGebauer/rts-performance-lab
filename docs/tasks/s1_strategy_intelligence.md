# S1: Strategy Intelligence, motor de clasificación de estrategia (especificación breve)

Estado: **S1.0 y S1.1 autorizados** (2026-12-11). Encargo de implementación de S1.1: `docs/tasks/s1_1_motor.md`, que prevalece en los detalles. Orden acordado: C2a (estudio) → **S1** → C2b (decisión 75).

## Objetivo
Clasificar, por participante, la **apertura**, la **transición** y la **estrategia general** de una partida mediante reglas interpretables, con evidencia para cada clasificación.
- El motor es puro, independiente de la API y de la web, y emite **identificadores estables en inglés** (`opening.scouts`), no frases.
- Es un incremento de motor, como I1.1: no tiene interfaz.

## Principios (obligatorios)
1. **No forzar una etiqueta.** Si las señales no bastan, el resultado es `insufficient_signals`. Si encajan dos etiquetas, el resultado es `mixed` o `ambiguous` con ambas. «Unknown» es una salida válida y esperada.
2. **Detectar no es ejecutar.** Las reglas leen **órdenes**, no unidades vivas ni resultados. Cada clasificación lleva `execution: "not_evaluated"`, y ningún identificador implica que la estrategia funcionara o se completara.
3. **Las reglas son hipótesis** de la capa 2, la estrategia curada (decisiones 57 y 69; `docs/knowledge_engine_v2.md`), separada del catálogo.
   - Cada regla lleva `id`, versión, fuente (AoE2 Openings, el glosario del proyecto u otra), umbrales declarados y límites.
   - Los umbrales son calibrables y no se presentan como hechos.
4. **Las reglas del juego salen del catálogo de K1**: disponibilidad por civ, `line_root`, unidad única, edad y edificio. No hay listas de unidades escritas a mano en las reglas.
5. **La evidencia es `estimated`.** Las señales que la sostienen conservan su propio nivel: las órdenes y las llegadas de edad son `observed`, y la inversión es `estimated`.

## Taxonomía inicial (identificadores; ampliable con versión)
| Nivel | Ventana | Identificadores |
|---|---|---|
| **Opening** | Dark Age y los primeros minutos de Feudal | `opening.drush`, `opening.maa`, `opening.scouts`, `opening.archers`, `opening.skirms`, `opening.trush`, `opening.fast_castle`, `opening.drush_fc` |
| **Transition** | De Feudal a los primeros minutos de Castle | `transition.knights`, `transition.crossbows`, `transition.unique_unit` (con `unit_id`), `transition.monks`, `transition.siege`, `transition.boom` |
| **Plan** (estrategia general) | Toda la partida | `plan.early_aggression`, `plan.boom`, `plan.all_in`, `plan.tech_switch` |

**Estados de cada nivel:** `classified`, `mixed`, `ambiguous`, `insufficient_signals` y `unsupported`. El último cubre mapas de agua o híbridos, partidas incompletas y builds sin catálogo.

## Señales disponibles (sin parser nuevo)
- **Contexto:** civilización, mapa (nombre y una clase `land_open`/`land_closed`/`water`/`hybrid`/`unknown`, en una tabla curada con fuente), tipo de partida (1v1 o team) y build.
- **Edades:** clic de avance y llegada (`metrics.age_ups`).
- **Órdenes** (`metrics.orders`):
  - producción agrupada por línea, con `line_root` del catálogo, y con tiempo y cantidad;
  - construcción por tipo (Barracks, Archery Range, Stable, torres, TC, Castle, Monastery);
  - investigación (Loom, Man-at-Arms, Fletching, Bloodlines, mejoras económicas…).
- **Inversión nominal por categoría y edad**, del motor I1 (`summarize`). Se usa el escenario principal; las órdenes a varios edificios siguen las reglas de I1.
- **Fuera de S1 por falta de evidencia:**
  - la posición relativa al rival (forward buildings, torres cerca del enemigo), mientras no se demuestre que la grabación permite saberlo;
  - kills, daño y unidades vivas.

## Salida (esquema orientativo)
```text
StrategyReport { algorithm_version, rules_version, catalog_id, context,
  participants: [ { player, civ,
    opening|transition|plan: { status, labels:[{id, rule_id, unit_id?}],
                                window:{from_s,to_s}, evidence:[{rule_id, signal, value, threshold, t_s?, supports: for|against, evidence}],
                                execution:"not_evaluated" } } ],
  limits:[ids] }
```
- En team games, cada participante se clasifica por separado, sin estrategia de equipo ni rivalidades individuales.

## Incrementos
1. **S1.0: revisión de fuentes y skill** (sin código del producto).
   - Leer el README y los archivos de reglas públicos de AoE2 Openings, sin clonar, instalar ni ejecutar nada.
   - Registrar en `research/aoe2_referencias_externas.md`:
     - cada regla, su umbral, su procedencia y su ajuste (1v1, ELO y parche);
     - cómo cuenta `amount > 1`;
     - la licencia (MIT) y la atribución necesaria si se adapta una regla.
   - Crear `.claude/skills/aoe2-strategy-analyst/SKILL.md`, con su excepción en `.gitignore`. Contenido: procedimiento para diseñar o revisar reglas de estrategia, taxonomía, prohibición de forzar etiquetas, separación entre detectar y ejecutar, y referencias.
2. **S1.1: motor y reglas.**
   - `src/rtslab/analysis/strategy.py`, puro.
   - `src/rtslab/analysis/strategy_rules.py`: tabla declarativa y versionada.
   - Pruebas con fixtures sintéticos.

## Alcance
- **Se puede tocar:** los archivos de los incrementos, `tests/test_strategy.py`, la nueva skill, su línea en `.gitignore` y la documentación (`docs/`, `research/`).
- **Fuera de alcance:** API, web, el parser, `metrics/`, `events/`, el esquema interno, Machine Learning, la evaluación del éxito de una estrategia, la estrategia de equipo, la calibración con partidas reales, K2 e I1.4.

## Criterios de aceptación y pruebas (solo datos sintéticos)
| # | Criterio | Prueba |
|---|---|---|
| A1 | Cada etiqueta de la taxonomía tiene un caso positivo y uno negativo cercano | Fixtures por etiqueta, por ejemplo `opening.maa` frente a «Militia line» sin la investigación |
| A2 | Con señales insuficientes no se etiqueta | Partida sin órdenes militares hasta el final → `insufficient_signals`, no `fast_castle` por defecto |
| A3 | Las mezclas y las ambigüedades se declaran | Scouts y Archers a la vez → `mixed` con las dos etiquetas y su evidencia |
| A4 | Cada etiqueta lleva `rule_id` y su evidencia con tiempos | Comprobación sobre todas las salidas |
| A5 | Nunca se afirma la ejecución | `execution == "not_evaluated"` en todas las salidas |
| A6 | Unidades únicas y líneas salen del catálogo | Una civ con unidad única da `transition.unique_unit` con su `unit_id`; sin catálogo → `unsupported` |
| A7 | Contexto no soportado | Mapa de agua o desconocido → `unsupported`; partida incompleta → `unsupported` |
| A8 | Team games | Ocho participantes clasificados por separado, sin agregados de equipo |
| A9 | Determinismo y versión | Misma entrada, misma salida; `algorithm_version`, `rules_version` y `catalog_id` presentes |
| A10 | Independencia | `strategy.py` no importa `api/`, `web/` ni `ui/` (test) |
| A11 | Sin regresiones | Suite del núcleo en el worktree; Pyright sin errores nuevos |

## Riesgos y validación posterior (no en S1)
- **Calibración de umbrales:** se hará con partidas reales del usuario, etiquetadas por él y con autorización por grabación. Se dará la precisión por etiqueta y se informará de las confusiones.
- **Reglas de AoE2 Openings:** están ajustadas en 1v1 y en otro parche. Cualquier diferencia con las nuestras se documenta.
- **Ejecución:** Codex `gpt-6.2-sol` `medium`, con preflight, auditoría de Claude y una ronda de corrección como máximo.
