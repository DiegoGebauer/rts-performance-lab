# Knowledge Engine v2: propuesta (2026-12-10, pendiente de aprobación)

Amplía `docs/knowledge_architecture.md` (incremento 1: nombres, costes, tiempos, disponibilidad por civ). Motivo: la partida de Armenians muestra que las reglas globales fallan con las excepciones de civilización. Según la descripción de la civ, Armenians desbloquean las mejoras de la línea de milicia una edad antes (por verificar en K-P1), y el catálogo ya marca Monastery como `not_listed` para ellos (lo sustituye Fortified Church). El Coach usa hoy tablas manuales (`TECH_AGE`, `TECH_PREREQUISITES`, `BASE_BUTTON` y edades mínimas en `COUNTER_UNITS`) que repiten lo que la fuente ya tiene.

## Dos capas que no se mezclan
| Capa | Contenido | Estado de cada dato | Ejemplo |
|---|---|---|---|
| **Reglas del juego** (verificables) | Edad de desbloqueo **por civ**, requisitos, edificio de producción, coste, tiempo, disponibilidad, sustituciones, transiciones de línea, bonificaciones como efectos | `source` · `verified_replay` · `verified_game` · `conflict` | «Long Swordsman se desbloquea en Feudal para Armenians» |
| **Conocimiento estratégico** (contextual) | Counters, sinergias, arquetipos de apertura, power spikes, umbrales de coaching | `curated` con fuente, fecha, build y confianza. **Nunca** `verified` | «Skirms responden a Archers» |

El Coach consume las dos, pero solo la primera filtra qué es posible. La segunda solo genera hipótesis.

## Esquema 2 del catálogo (reglas del juego)
| Campo | Por entidad | Fuente candidata | Estado |
|---|---|---|---|
| `age` | Global y **por civ** | `age_id` de `data.json` y de los árboles por civ de aoe2techtree (hoy se descarta) | Hipótesis K-P1: los nodos de cada árbol traen su propia edad |
| `building` | Edificio de producción o investigación | Árboles por civ (`building_id`/enlaces) | K-P1 |
| `requires` | Tecnología o edificio previo | Árboles (`link_id`) y `unit_upgrades` | K-P1 |
| `line` | Transiciones origen → destino, tecnología, edad, por civ | `unit_upgrades` + árboles | Contrato ya definido |
| `replaces` | Sustituciones por civ (p. ej. Fortified Church) | Árboles por civ | K-P1 |
| `effects` | Bonificaciones de coste, tiempo y recolección | aoe2techtree solo las describe en texto; estructurarlas exige DAT (`genieutils-py`) o curación manual verificada | K-P2 |
| `build` | Compatibilidad: cada catálogo es inmutable por build | `builds.json` | Existe |

Reglas: sin fallback entre builds; nada se deduce del nombre de la civ; lo no listado no prueba imposibilidad; cada dato declara su estado.

## Qué se elimina
Tras K1, `api/coach_rules.py` conserva solo conocimiento estratégico (`COUNTERS`, `COUNTER_METHOD`, `ECON_CONTEXT`). Edades, requisitos, botón base de cada línea e IDs salen del catálogo. Si el catálogo no trae un campo, el Coach dice «sin verificar» en vez de usar una tabla de respaldo. Un test impide reintroducir tablas de reglas en la API.

## Preguntas abiertas y pruebas
| # | Pregunta | Prueba | Requiere |
|---|---|---|---|
| K-P1 | ¿Los árboles por civ del commit fijado de aoe2techtree traen edad, edificio, requisitos y sustituciones por civ? Caso de control: Armenians (milicia y Fortified Church) y una civ sin excepciones | Leer `data/trees/*.json` del commit ya fijado en `builds.json` (descarga del mismo commit que ya importamos) | Aprobación de la descarga |
| K-P2 | ¿De qué fuente estructurada salen las bonificaciones sin curarlas a mano? | Revisar licencia y viabilidad de `genieutils-py` sobre los archivos DAT de la instalación local (lectura de archivos, sin tocar el juego en ejecución) | Aprobación; posible dependencia nueva |
| K-P3 | ¿Podemos usar los datos del juego en un producto comercial? | Revisión de las Game Content Usage Rules y consulta a World's Edge (pospuesta) | Decisión del usuario |

## Incrementos
| # | Contenido |
|---|---|
| K1 | Esquema 2: `age` por civ, `building`, `requires`, `line`, `replaces` desde aoe2techtree; reimportación; el Coach los consume y se retiran las tablas duplicadas |
| K2 | Efectos de bonificaciones. **Implementado en el esquema 4 como descripción no ejecutable** (2026-12-13; `docs/tasks/knowledge_entities.md`). `catalog_id` identifica los hechos verificados locales (#18). Aplicarlas a cálculos requiere verificarlas y un encargo aparte |
| K3 | Conocimiento estratégico versionado (counters y sinergias con fuente y confianza), separado del catálogo |

## Criterios de aceptación de K1
1. `catalog.diff` entre esquema 1 y 2 sin cambios en nombres, costes ni tiempos.
2. Armenians: Long Swordsman en Feudal y Monastery sustituido. Una civ de control: valores estándar.
3. Bow Saw en Castillos, Pikeman requiere Spearman y edad de Castillos, para todas las civs que lo tengan.
4. El Coach produce los mismos resultados que hoy en las fixtures sin excepciones y corrige los casos de Armenians.
5. Sin tablas de reglas en `api/` (test).
