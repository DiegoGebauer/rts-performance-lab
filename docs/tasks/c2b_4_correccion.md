# C2b.4 · Ronda de corrección (única)

Encargo para Codex en el worktree `D:\Python\rts-performance-lab-codex`, rama `codex/s1`. Parte del estado actual sin commit de C2b.4: no rehagas nada, corrige solo lo que sigue. Lee `docs/tasks/c2b_4_paginas.md` solo si necesitas contexto.

## Defectos

- **D1. Identificadores internos visibles en Match Review.** «Strategy read» muestra `insufficient_signals`, `ambiguous` y `mixed` en crudo, porque `levelMessage(read, true)` en `web/lib/messages/en.ts` devuelve `read.status` sin traducir. Esto incumple English-first: el usuario nunca ve un identificador.
  - Corrección: elimina el parámetro `exactStatus` y usa siempre `strategyStatusMessage`.
  - Adapta `web/e2e/c1.spec.ts` (caso «mixed, ambiguous and insufficient reads…») para que espere los textos del catálogo: «Mixed», «Ambiguous» e «Insufficient signals». No cambies la interfaz para satisfacer una prueba.
- **D2. `web/e2e/inventory.spec.ts` falla.** El `h3` de la columna del Build order contiene el texto de reserva del emblema (por ejemplo «BR») delante del nombre, así que `toHaveText("Opponent")` recibe «BROpponent». El emblema ya es `aria-hidden`; el defecto está en la prueba.
  - Corrección: localiza el nombre del participante con `.player-name` (o un localizador por rol equivalente) dentro de `.event-column`, en lugar del texto completo del `h3`.
- **D3. Eje Y con decimales para recuentos enteros.** En Performance, «Activity» muestra 0.5 y 1.5 en el eje de comandos por minuto. Para series de recuentos, el eje debe usar solo enteros (`allowDecimals={false}` en el `YAxis` de Recharts o equivalente en `web/components/obsidian/metric-chart.tsx`), sin afectar a las series de recursos.

## Fuera de alcance

- Nada más de la interfaz, la API, el motor ni el parser. Sin dependencias nuevas. Sin commit ni push.
- No toques `web/playwright.config.ts` salvo que sea imprescindible; si lo es, explícalo.
- No accedas a grabaciones privadas ni a `data/`.

## Verificación (una vez cada una)

1. `npm run typecheck`, `npm run lint` y `npm run test:unit` en `web/`.
2. Solo estas e2e: `npx playwright test e2e/c1.spec.ts e2e/inventory.spec.ts e2e/w1.spec.ts`. Deben pasar todas.
3. Regenera solo tres capturas con `e2e/screenshots.spec.ts` (filtra por título o ajusta temporalmente sin dejar cambios): `review-1920.png`, `review-4v4-1920.png` y `strategy-1920.png`. Comprueba en `strategy-1920.png` que la civilización ya aparece separada del nombre y que el estado de S1 no se repite.

## Criterios de aceptación

- **B1.** Ninguna vista muestra `insufficient_signals`, `ambiguous`, `mixed` ni otro identificador de estado de S1. `c1.spec.ts` pasa con los textos ingleses.
- **B2.** `inventory.spec.ts` pasa sin cambiar la interfaz.
- **B3.** El eje Y de «Activity» muestra solo enteros; los gráficos de Economy no cambian.
- **B4.** typecheck, lint, unitarias y las tres e2e indicadas pasan; las tres capturas están actualizadas.
- Actualiza `docs/tasks/c2b_4_estado.md` con el resultado de esta ronda.

Si Codex agota su cuota, conserva los cambios, anota en `docs/tasks/c2b_4_estado.md` qué quedó hecho y detente.
