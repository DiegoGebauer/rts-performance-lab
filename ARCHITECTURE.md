# Arquitectura (v0.1.0-alpha)

Marcado: **[impl]** implementado · **[plan]** planificado, no existe.

## Principio rector
Un replay contiene comandos, no estado. Cada dato lleva su `evidence`: **observed** (está en el archivo), **reconstructed** (derivación determinista) o **estimated** (depende de supuestos). La UI nunca presenta una estimación como observación ni un dato ausente como 0. Ver `docs/adr/0001-evidencia.md`.

## Flujo
```mermaid
flowchart LR
  R[".aoe2record (solo lectura)"] --> I["ingest: SHA-256, copia a data/raw, manifiesto"]
  I --> P["events.parse: cabecera propia + cuerpo mgz.fast"]
  P --> M["metrics: órdenes, build order, edades, idle TC"]
  M --> S["service: orquesta + dedup"]
  S --> J[("data/app/results/*.json")]
  J --> U["ui/app.py (Streamlit)"]
  O[("manual_observations.json")] --> V["validation/manual"] --> U
  K["knowledge: nombres (aocref)"] --> P
  K --> M
```
Alternativa por lotes **[impl]**: `cli.py process` genera CSV en `data/processed/` (esquema en `docs/data_schema.md`). Dos caminos de persistencia conviven (CSV por lotes, JSON en la app): ver deuda técnica.

## Estructura
| Ruta | Responsabilidad | Estado |
|---|---|---|
| `src/rtslab/config.py` | `config.local.toml` + `RTSLAB_REPLAY_DIR`; rutas relativas a la raíz | impl |
| `ingest/ingest.py` | escaneo, SHA-256, copia atómica verificada, manifiesto con lock, duplicado = mismo hash | impl |
| `ingest/completeness.py` | clasificación de la evidencia de cierre y del tramo estable de observaciones | **[impl]** |
| `ingest/snapshot.py` | instantánea con SHA-256 y verificación de cambios del origen durante la copia | **[impl]** |
| `ingest/header.py` | parser propio de cabecera (mgz solo llega a save 66.6; aquí 68.9) | impl |
| `events/parse.py` | `parse_replay`: cabecera + cuerpo (`mgz.fast`) → eventos observados, estados `header_ok/parse_complete/end_confirmed/usable`, modo y resultado inferidos | impl |
| `knowledge/refdata.py` | nombres de civs/unidades/techs/mapas (aocref, dataset 33315) y duraciones nominales del TC | impl; sin costes |
| `knowledge/catalog.py`, `knowledge/aoe2techtree.py`, `scripts/import_knowledge.py` | catálogo local por build (costes y tiempos base, disponibilidad, procedencia); datos fuera de Git. Aún sin consumidores | impl (incremento 1) |
| `duel.py` | criterio único de duelo confirmado (1v1 ranked); lo usan `events`, `storage` y `ui` | impl |
| `metrics/metrics.py` | `compute`: órdenes, `build_order`, `age_ups`, `idle_tc` (estimado), `order_gaps` | impl |
| `service.py` | detectar última partida (>60 s sin modificar), `analyze` (dedup + parse + métricas + guardar), `import_raw` | impl |
| `storage/results.py` | JSON por partida en `data/app/results/` (escritura atómica) | impl |
| `storage/store.py` | CSV para el flujo por lotes | impl |
| `validation/manual.py`, `sheet.py` | comparación observado/calculado; hoja de validación | impl |
| `ui/app.py` | Streamlit: barra superior, cabecera de partida, navegación, selectores y análisis | impl |
| `ui/pages.py`, `ui/charts.py`, `ui/theme.py` | vistas por sección, gráficos Altair, CSS e identidad visual (Alpha 0.2) | impl (rama `feature/alpha-02-ui`) |
| `ui/assets.py`, `ui/render_helpers.py`, `scripts/import_assets.py` | iconos locales opcionales: resolución con fallback, render y importador reejecutable (assets ignorados por Git) | impl |
| `ui/data.py` | transformaciones puras de presentación (orden de edades, agrupación, hallazgos por reglas); no recalcula métricas del motor | impl |
| `cli.py` | `classify`, `ingest`, `process`, `sheet` (flujo de PoC) | impl |
| Líneas por civ, bonificaciones y efectos; módulo de métricas nominales | contratos en `docs/knowledge_architecture.md` | **plan** |
| RAG, agentes de coaching, visión computacional | | **plan**, sin diseño final |

## Dependencias entre componentes
`ui → service → (events, metrics, ingest, storage)`; `metrics → knowledge, events.parse.age_arrivals`; `events → ingest.header, knowledge`. Sin dependencias circulares conocidas. La UI no importa `metrics` ni `events`.

## Ingesta y deduplicación
Identidad = SHA-256 del archivo (`match_id` = primeros 16 hex). `service.analyze` calcula el hash, devuelve el resultado guardado si existe ("duplicado") y, si la partida es utilizable, copia el original verificado a `data/raw` (nunca se modifica el original ni se sobrescribe). Una partida ilegible se guarda con `status=no_usable` y sin métricas, y no se copia.

## Procedencia y calidad
Cada resultado guarda: versiones del parser/cabecera/dataset, `save_version`, `header_validated`, estados de parseo, errores, `evidence` por fila. `usable = header_ok y parse_complete`; sin eso no hay métricas. El ganador se infiere solo en 1v1 ranked con una rendición: en lobbies sin ranking dos humanos pueden ser aliados contra la IA. Al leer un resultado guardado sin duelo confirmado se descartan ganador y, si es anterior al esquema 3, ratings; el archivo no se reescribe.

## Limitaciones de las fuentes
Sin estado de juego: ver README. El postgame (78 B en las muestras) solo trae duración y ranking. `idle_tc` supone colas FIFO nominales sin cancelaciones, rechazos ni bonos de civ. El dataset `aocref` puede no cubrir el parche actual.

## Decisiones relevantes
Streamlit se mantiene; gRPC descartado como dependencia (acceso no autorizado y AGPL); CaptureAge no es fuente automatizada; sin código AGPL; análisis solo de partidas terminadas. Propuestas aún **no decididas**: `docs/architecture_review.md`.

## Puntos de extensión
Nuevas métricas = funciones puras sobre `r["events"]` en `metrics/` con `evidence` propio; KB versionada por build; nuevas pestañas de UI leyendo `res["tables"]`; otras fuentes (visión computacional) como productores de observaciones etiquetadas, nunca mezcladas sin marcar.
