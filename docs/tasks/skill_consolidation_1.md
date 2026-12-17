# Skill Consolidation 1 (2026-12-18)

Bloque de documentación: sin cambios de algoritmos, frontend, parser, permisos, Capability Gates ni configuración global. Lo hace Claude directamente (sin delegación a Codex).

## Inventario final
| Skill | Estado | Tamaño | Se activa al… |
|---|---|---|---|
| `aoe2-domain-expert` | Actualizada | 4,4 KB | Consultar o escribir reglas con disponibilidad, costes, requisitos, contras (catálogo; efectos CI-1) |
| `aoe2-replay-analytics` | Actualizada | 5,9 KB | Diseñar o revisar una métrica de `metrics/` o `events/`; interpretar qué contiene una grabación |
| `aoe2-data-validation` | Actualizada | 4,7 KB | Validar con verdad de campo, tocar datos privados, publicar (`prepush_check.py`) |
| `aoe2-strategy-analyst` | Revisada, **sin cambios** (S1 sigue vigente) | 5,5 KB | Tocar `strategy*.py` o reglas de apertura, transición y plan |
| `aoe2-competitive-coach` | Actualizada (era la más obsoleta) | 7,8 KB | Tocar `review*.py`, `counters.py`, mensajes del Coach, Key moments, cobertura, o añadir un hallazgo (con su registro en contrato y catálogo web) |
| `aoe2-game-state` | **Nueva** | 6,1 KB | Tocar `game_state*.py`, colas, cancelaciones, órdenes netas, cotas, `/production`, o pedir una magnitud que exige estado del juego |
| `aoe2-spatial-analysis` | **Nueva** | 6,2 KB | Tocar `spatial*.py`, `tactical*.py`, recursos, `map.*`/`tactical.*`, `web/lib/map.ts` o el Tactical Map |

## Qué estaba desactualizado
- **Coach:** hablaba de «tres hallazgos en What stood out» y no conocía Key moments to review, el veredicto `context`, la cobertura (`checks`), la progresión de counters, el registro de un identificador nuevo (contrato, catálogo web, fixtures, versiones), ni los errores aprendidos en Coach 9 y 10.
- **Domain expert:** decía que las bonificaciones «no están en el catálogo»; CI-1 añadió disponibilidad coherente y un modelo de efectos experimental.
- **Replay analytics:** remitía el estado a un documento de investigación y creía que las cancelaciones no se obtenían; ahora las decodifica `ingest/queue_commands.py`.
- **Data validation:** faltaban las herramientas de Core KPI 1 y las reglas de publicación (`prepush_check.py`, cifras de grabaciones propias, evaluaciones reservadas).

## Madurez de las dos candidatas (no creadas)
| Candidata | Procedimientos consolidados | Decisión |
|---|---|---|
| `aoe2-combat-analysis` | Parcial: la cadena de counters y su progresión ya vive en `aoe2-competitive-coach` y `aoe2-domain-expert`; `combat_facts.py` es teórico (golpes necesarios, fórmula sin verificar en el juego) y no hay un proveedor de efectos de tecnología verificado ni resultados de combate | **No crear todavía.** Se crea cuando exista un proveedor `verified` de `TechEffects` o un KPI de combate que repita un procedimiento propio |
| `aoe2-player-modeling` | Parcial: Player Performance v1 (agregación, Wilson, hábitos) está especificado en `player_performance_1.md`, pero no hay fase de ML, fuentes de características ni un segundo bloque que repita el procedimiento | **No crear todavía.** Se crea con el segundo bloque sobre el historial del jugador o con la primera tarea de características para ML, coordinada con `ml-system-design-review` |

## Posibles redundancias (vigiladas, no eliminadas)
- Reglas de privacidad: la fuente es `AGENTS.md`; `aoe2-data-validation` §1 las resume y las demás skills remiten a ella.
- Evidencia y «orden ≠ unidad»: aparecen en varias skills por ser invariantes; cada una las aplica a su dominio y enlaza, sin repetir tablas.
- `aoe2-replay-analytics` y `aoe2-game-state` comparten la frontera «requiere reconstruir el estado»: la primera clasifica el dato y la segunda construye.
- `aoe2-competitive-coach` (8 KB) es la más larga; si crece, el detalle del registro de un identificador nuevo pasaría a una referencia bajo demanda.

## Procedimiento de mantenimiento
En `docs/agent_workflow.md`, «Mantenimiento de las skills (ligero)».

## Skill delta
Este bloque: ver inventario. Rutas citadas por las skills comprobadas con `git ls-files` (solo las privadas, que no se leen, quedan fuera por diseño).
