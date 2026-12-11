# C2b.5a · Ronda de corrección (única)

Encargo para Codex (`gpt-6-luna`, `medium`) en el worktree `D:\Python\rts-performance-lab-codex`, rama `codex/s1`, sobre los cambios sin commit de C2b.5a. **Este encargo es el plan ya aprobado por el usuario: implementa directamente.** Mismos límites que `docs/tasks/c2b_5a_presentacion.md`: solo `web/`, sin commit, sin push, sin dependencias, sin datos privados, sin rediseñar. Los puertos 3000 y 8100 están libres para las e2e.

## Defectos hallados en la auditoría

- **D1. Diferencia de Idle TC con redacción de hora.** `idle` usa `format: "time"` y `formatDifference(…, "time")` escribe «00:45 later/earlier», que describe un instante y no una duración de TC-segundos.
  - Corrección: añade un formato `"duration"` en `ComparisonRow` y en `formatDifference` que escriba «more» o «less» («00:45 more»). Úsalo en Idle TC. Los hitos con hora siguen con `"time"`. Cubre la redacción con una prueba unitaria.
- **D2. Panel anidado en «Activity».** `MetricChart` ya renderiza su propio `Panel` con el título «Activity»; Codex lo envolvió en otro `Panel` con el mismo título.
  - Corrección: quita el `Panel` envolvente y pasa el promedio de comandos por minuto («name: N · Not eAPM») a `MetricChart` mediante una propiedad opcional (por ejemplo `note`) que se renderice dentro de su panel, junto al gráfico. Sin duplicar el título ni crear tarjetas anidadas.
- **D3. Etiquetas de counters inventadas.** El código lee `option.unit_name`, `option.tech_name`, `params.counter_label` y `params.line`, campos que el contrato no tiene, y por eso muestra «Unit».
  - Corrección: elimina esa lectura. Usa `params.counter` (el identificador de la opción del motor: `skirmisher`, `mangonel`, `cavalry`, `spear`, `camel`, `pikeman`, `monk`, `archer`, `upgraded_militia`, `light_cavalry`) y tradúcelo con un catálogo de mensajes en `web/lib/messages/en.ts` («Skirmishers», «Mangonels», «Cavalry», «Spearmen», «Camels», «Pikemen», «Monks», «Archers», «Upgraded militia», «Light cavalry»; reserva legible para un id desconocido). Es texto de interfaz, no una regla del juego. Para la tecnología requerida usa el helper `tech()` ya existente (nombre conocido por id o «the upgrade»).
  - El identificador numérico queda como dato secundario en `caption`, nunca en la frase principal. No muestres iconos de unidad ni de tecnología cuando el nombre no se conoce.
- **D4. e2e sin adaptar.** `e2e/inventory.spec.ts:56` y `e2e/r1b.spec.ts:27` esperan «Villager production». Cámbialas a «Villager orders». Revisa cualquier otra expectativa afectada por los textos nuevos de C2b.5a.

## Verificación (una vez cada una)

1. `npm run typecheck`, `npm run lint`, `npm run test:unit`.
2. e2e solo de `i1`, `c1`, `r1b`, `inventory` y `w1`.
3. Capturas solo a 1920×1080 y 2560×1440 de Economy, Military y Performance (1v1): `economy-1920`, `economy-2560`, `military-1920`, `military-2560`, `performance-1920`, `performance-2560`. Comprueba en `performance-1920` que «Activity» tiene un solo panel y en `military-1920` que «Units ordered» no rompe su cuadrícula con el detalle «Per building».

## Criterios de aceptación

- **B1.** La diferencia de Idle TC dice «more/less» y los valores siguen en `m:ss` con «TC-seconds».
- **B2.** «Activity» muestra un solo panel con el promedio de comandos por minuto y «Not eAPM».
- **B3.** «Counters and availability» muestra nombres legibles de la opción de counter y de la tecnología conocida; sin «Unit», «#N» ni identificadores en la frase principal.
- **B4.** typecheck, lint, unitarias y las cinco e2e pasan; las seis capturas están actualizadas.
- Actualiza `docs/tasks/c2b_5a_estado.md` con el resultado.

Si Codex agota su cuota: conserva los cambios, anota el estado en `c2b_5a_estado.md` y detente.
