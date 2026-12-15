# PI-3a: cancelaciones y órdenes netas por unidad

Delegado por Claude. Plan aprobado por el usuario el 2026-12-15: este encargo es el plan, implementa directamente.
Nivel: Research & Critical. Modelo y esfuerzo: gpt-6.2-sol medium.

## Problema
En una partida real, Military cuenta Centurions cuya producción se canceló, y el mapa conserva un castillo destruido. Game State ya decodifica la cancelación (`SPECIAL` orden 4) y la simula en las colas, pero su resultado guardado solo agrega aldeanos y militares, sin detalle por unidad, y la web no lo consume. La cancelación no está validada en 188329 / 68.9: la puerta `production.ordered` exige E1 y P1-B.

## Objetivo
Distinguir, por participante y unidad, cinco magnitudes que no se pueden mezclar: **órdenes emitidas**, **órdenes de cancelación observadas**, **ítems retirados (reconstruidos)**, **órdenes netas** y **producción estimada**. Integrarlas en Military, Economy y Coach solo cuando la puerta lo permita.

## Alcance
`src/rtslab/analysis/` (módulo nuevo para el resumen), `api/`, `web/`, `tests/`, `api/tests/`, `docs/game_state_engine.md`, `api/README.md`.

Fuera: no cambies los algoritmos de `game_state*.py`, `metrics/`, `events/`, `ingest/`, `investment.py` ni `strategy*.py`; no registres nada en `capabilities.CHECKS`; no relajes puertas; sin dependencias.

## Requisitos
1. **Resumen** (función pura sobre la salida de `game_state_v3.build`, sin recalcular colas):
   - Por participante y `unit_id`: `ordered` (suma de `amount` de sus órdenes), `cancelled` (entradas retiradas por una cancelación, incluidas las de hueco ambiguo), `cancelled_ambiguous` (subconjunto), `removed_with_building` (retiradas por `DELETE` del productor; no es una baja), `net_ordered = ordered − cancelled − removed_with_building`, `unqueued` (órdenes sin cola reconstruible; siguen dentro de `net_ordered`) y `estimated_produced` (trabajos completados en la simulación).
   - La unidad de `ordered`, `cancelled` y `net_ordered` es la entrada pedida, como en Military; documenta el caso de unidades dobles por entrada.
   - Por participante: `cancel_commands` (por `seq` distinto: una orden sobre varios edificios es una), `unmatched_cancellations` (sin ítem) y `net_is_upper_bound` cuando haya cancelaciones sin ítem o huecos ambiguos.
   - Lista de cancelaciones con `t_ms`, participante, `unit_id` o desconocido, estado y `order_seq`.
   - Ausente o desconocido nunca es 0.
2. **API:** añade el resumen a `ProductionData`, sube la identidad del resultado de production (las partidas anteriores quedan `reupload_required`) y regenera OpenAPI y tipos web. `production.ordered` gobierna ordered, cancelled, net y la lista; `production.estimates`, `estimated_produced`. Con `gated`, nada de esto sale de la API. Nombres de unidad resueltos al leer, como en el resto.
3. **Web** (textos en inglés en `lib/messages/en.ts`):
   - Military: panel «Cancellations and net orders» con una tabla por participante (unidad, ordered, cancelled, removed with building si es > 0, net ordered con «≤» si es cota, estimated produced si está disponible) y la línea «N cancel commands recorded; M could not be matched to a queued item». Solo unidades militares.
   - Economy: la misma tabla para Villagers.
   - Estado `experimental`: rótulo visible «Experimental · not verified on this game build». `gated`: el panel no existe. `not_computed` en modo experimental: invitación a volver a subir. Solo se muestran unidades con alguna cancelación o retirada; si no hay ninguna, una frase.
   - Aviso permanente, sin puerta, donde Military cuenta unidades: «Ordered units include orders that were later cancelled.»
   - Mapa: añade que los edificios permanecen donde se ordenaron y que la grabación no dice si fueron destruidos.
   - `DELETE` nunca se redacta como baja, pérdida ni destrucción en combate; las órdenes netas nunca como producción.
4. **Coach:** solo cuando `production.ordered` está `enabled` (no basta `experimental`), las órdenes de unidad que usa la revisión descuentan las entradas retiradas, por `seq`, y el informe añade el límite `orders_net_of_reconstructed_cancellations`. Comprueba con una prueba que el `seq` de las órdenes del análisis y el del motor identifican la misma orden; si no, no lo integres y dilo. Con `gated` o `experimental` la salida del Coach no cambia byte a byte.

## Pruebas
Sintéticas: cancelación simple, varios edificios, hueco ambiguo, sin ítem, `DELETE` del productor, unidad doble por entrada, participante sin cancelaciones, orden sin cola. API: las tres puertas inyectando `checks`, resultado antiguo (`reupload_required`) y Coach con y sin `enabled`. Web: unitarias de textos y e2e de `experimental`, `gated` y sin cancelaciones.

## Criterios de aceptación
Suites de núcleo y API, paridad, pyright sin errores nuevos en los archivos tocados, typecheck, lint, `test:unit` y e2e. La e2e reescribe capturas de `docs/design/`: no las entregues como cambios. Si tu entorno no termina alguna suite, dilo; no la des por pasada.

Skills: aoe2-replay-analytics, aoe2-data-validation.
Prohibido: commits, instalar dependencias, subagentes, leer datos privados o `data/`.
Informa: cambios por archivo, pruebas ejecutadas, lo no verificado y desviaciones.
