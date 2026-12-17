---
name: aoe2-game-state
description: Trabajar con el Game State Engine de RTS Performance Lab (algoritmos 1 a 4): qué se puede reconstruir de los comandos de una grabación AoE2 (colas, cancelaciones, órdenes netas, cotas de unidades, capacidad de población), con qué nivel de evidencia, y qué sigue siendo desconocido (población viva, recursos, housed, bajas). Úsala al tocar analysis/game_state*.py, production_modifiers.py, ingest/queue_commands.py, la proyección /production, el resumen por unidad de Military y Economy, o al proponer una magnitud que dependa del estado del juego.
---

# Estado de juego AoE2 (reconstrucción desde comandos)

Skill de desarrollo para Claude y Codex. No forma parte del producto. Detalle y cifras: `docs/game_state_engine.md`; viabilidad por dato: `research/game_state_engine.md`. Privacidad y grabaciones: `aoe2-data-validation` §1 (no se repite aquí).

## Cuándo se activa
Una tarea que lee o cambia colas de producción, cancelaciones, órdenes netas, cotas, modificadores de producción o capacidad; o que quiere una magnitud que **no es un campo** de la grabación (recursos, población viva, housed, bajas, unidades vivas).

## Alcance y límites
- Una grabación contiene **comandos, no estado**. El motor no simula el juego: representa qué se observa, corrobora, reconstruye, estima y desconoce, con `evidence` en cada fila.
- Reglas deterministas, experimentales y tras Capability Gates (`api/capabilities.py`; ninguna habilitada). No hay modelo estadístico.
- Validado solo en build 175278 / save 67.2 (SAGE, ELO alto, un mapa). En 68.9 / 188329 hay un contraste de una partida, no una validación.
- No hay: población viva, recursos, housed, órdenes rechazadas, bajas. Alrededor de un tercio de lo pedido no llega a encolarse sin dejar registro. La cota inferior cuenta unidades **creadas**, nunca vivas, y ninguna cota es garantía (`guaranteed=false`).

## Versiones: se añaden, no se reescriben
| Módulo | Algoritmo | Qué es |
|---|---|---|
| `game_state.py` | 1 | Baseline reproducible |
| `game_state_v2.py` | 2 | Colas por ítem, cancelaciones por hueco de grupo, `ordered_max`, capacidad estimada |
| `game_state_v3.py` | 3 | Cotas inferiores (cada ID cuenta para quien lo selecciona primero, pesqueros y carros de mulas) |
| `game_state_v4.py` | 4 | v3 con hueco **por unidad**; es el que usa el motor de producción de la API |

Un cambio de resultado es una versión nueva con su identidad (`queues/3+bounds/3+unit-orders/2`); los baselines no se editan y las filas guardadas piden volver a subir la grabación.

## Procedimiento para una magnitud o regla nueva
1. **Clasifica el dato** con `aoe2-replay-analytics` («Requiere reconstruir el estado») y la matriz de `research/game_state_engine.md`. Si no hay viabilidad demostrada, propón el experimento; no lo construyas.
2. **Reutiliza antes de construir:** colas y trabajos de v2/v3/v4, `ingest/queue_commands.py` (campos que `mgz` pierde: byte `extend`, IDs de `SPECIAL`, edificio productor), `production_summary.py` (ordenado, cancelado, neto, `estimated_produced`), `web/lib/net-orders.ts`.
3. **Modificadores de producción** (`production_modifiers.py`): solo se aplican los `verified_reference` (Blackwood Archer ×2, aldeano gratis de Wei). Un candidato no se aplica. Las demás bonificaciones de civ, equipo y tecnología quedan sin aplicar y se declaran.
4. **Semántica de cancelación:** el hueco ambiguo de aldeanos se marca; `extend`=1 retira una entrada y deja el neto como cota («≤», `multiple_unverified`). No presumas la semántica de `Shift`.
5. Pruebas sintéticas (constructores de `tests/`), nunca grabaciones privadas. Comparación con SAGE: `scripts/validate_game_state*_sage.py`, `compare_game_state_v4_sage.py`.
6. En la web: ordenado ≠ producido. Una cota se ve como cota; lo desconocido, como ausente, nunca como 0.

## Fuentes autorizadas
Docs y research citados arriba; muestras SAGE públicas (`data/external/sage`) y catálogo público (`data/knowledge`) como verdad de campo y costes base; observación manual del usuario (`docs/validation_procedure.md`, `docs/p1_protocolo.md`). El juego, el DAT y herramientas de terceros **no**: «Full Game State Discovery» (`research/full_game_state_discovery.md`) está cerrada: ninguna vía externa es utilizable hoy (`genie`, CaptureAge y el gRPC del juego, NO-GO; SAGE solo valida). No se reabre.

## Criterios de validación
- Separa desarrollo y evaluación; una muestra que sirvió para formar la hipótesis es exploratoria, no independiente.
- Reporta por unidad independiente: identificación del ítem (verificadas, sin verificar, contradichas), cobertura, MAE con IC por bootstrap de partidas, violaciones de cotas y regresiones por jugador. Una mejora media no compensa una regresión sin explicar.
- Los resultados derivados de grabaciones propias, agregados incluidos, no se publican.

## Errores frecuentes
- Tratar órdenes como unidades producidas, o `ordered` como `estimated_produced`.
- Aplicar Wei sin civilización declarada, o un modificador candidato.
- Mezclar builds sin declararlo o usar un catálogo de otro build.
- Presentar «≤» o una cota como valor exacto; contar ganado propio (Gaia) o pesqueros como militares.
- Editar un módulo baseline en vez de añadir versión.

- Contar entidades (p. ej. TC) de toda la partida en cada edad: incorpora retrospectivamente lo detectado después. Cuenta por edad desde la primera orden de cada una (`n_tcs_identified`, Idle TC v4) y versiona el cambio de semántica; un conteo por órdenes no prueba un edificio activo.

## Detente y consulta si
La mejora exige un campo que solo saldría del DAT o del juego, abrir una grabación sin nombrarla, abrir una Capability Gate (requiere P1-B y comprobaciones del usuario), cambiar el parser o `metrics/`, o presentar housed, recursos o bajas.

## Referencias (lee solo la que necesites)
| Necesitas | Lee |
|---|---|
| Arquitectura, límites, resultados por versión | `docs/game_state_engine.md` |
| Viabilidad por dato, housed | `research/game_state_engine.md`, `research/housed_time.md`, `research/future_state_reconstruction.md` |
| Cancelación y P1 | `docs/p1_protocolo.md`, `docs/tasks/game_state_4.md` |
| Puertas y publicación | `docs/TECHNICAL_STATE.md` (Puertas), `api/capabilities.py` |
| Qué contiene un replay | `aoe2-replay-analytics` |
