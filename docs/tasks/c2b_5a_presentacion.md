# C2b.5a · Correcciones de presentación tras la prueba real

Encargo para Codex (`gpt-6-luna`, `medium`) en el worktree `D:\Python\rts-performance-lab-codex`, rama `codex/s1`, partiendo del commit `2a0fd31`. Backlog de origen: `docs/tasks/c2b_5_estabilizacion_backlog.md`.

## Autorizaciones y límites

- **Este encargo es el plan ya aprobado por el usuario** (2026-12-11, «C2b.5a»). Implementa directamente, sin presentar un plan ni esperar otra aprobación. Si algo es ambiguo o necesita una autorización que no consta, detente e infórmalo.
- Escribes solo en el worktree. Sin commit ni push. Sin dependencias nuevas ni descargas. Sin red. No accedes a grabaciones privadas ni a `data/`.
- **Alcance: solo `web/`** (componentes, mensajes, pruebas). No modifiques el parser, `src/`, los motores, el contrato de la API ni `api/`. Si un punto exige cambiar un algoritmo o el contrato, **no lo hagas**: déjalo anotado en el informe y en `docs/tasks/c2b_5a_estado.md`.
- **Conserva el diseño Obsidian.** No rediseñes páginas, no muevas bloques ni añadas gráficos. No dupliques tablas ni gráficos. Aplican las reglas de `docs/tasks/c2b_4_paginas.md`: English-first, ningún identificador técnico en crudo, ausente = «—», evidencia visible.
- Lee los mensajes de `web/lib/messages/en.ts` y reutiliza sus helpers.

## Cambios

1. **Economy · «Where it went».** Incluye la fila «Military units» (hoy `economy.tsx` filtra `military_unit`) para que las categorías sumen el total nominal con cobertura completa. Si la inversión militar ya se muestra en otra parte de la misma pestaña, enlaza o reutiliza el dato sin duplicar una tabla.
2. **«You’s».** Una función de posesivo en el catálogo devuelve «your»/«Your» para el jugador propio (el nombre mostrado «You») y `Name’s` para los demás. Úsala en `recorderMessage`, en el mensaje de counters y en cualquier plantilla `${name}’s`.
3. **«Counters and availability».** Sin «Unit #N» ni «technology #N» como texto principal.
   - Resuelve nombres con datos que el payload ya trae (por ejemplo, eventos con identificador y nombre de unidad o tecnología). **No crees en `web/` una tabla de nombres.**
   - Si el nombre no está en el payload, muestra la etiqueta de la línea o del counter que ya emite el mensaje y deja el identificador solo como dato secundario en el detalle. Anota en el informe qué opciones no se pudieron resolver: pedirá que el motor o la API incluya los nombres (C2b.5b).
   - Añade el icono local (`LocalIcon`) cuando haya nombre; reserva textual si no.
4. **Iconos de tecnologías.** Restituye `LocalIcon category="techs"` en «Military upgrades», en la tabla de hitos de Military y donde se nombre una tecnología con nombre conocido. Sin icono, reserva textual.
5. **`amount` total como estimación principal.** En «Units ordered» muestra solo el total como cifra principal (hoy aparece «5 or 3»). La lectura alternativa (por edificio) queda en el detalle plegado, con su nombre («Per building») y su evidencia. La barra usa el total. Retira `alternateAmount` si queda sin uso.
6. **Promedio de comandos por minuto.** Muéstralo junto al gráfico «Activity» de Performance (hoy está en una tabla plegada): una línea con el valor de cada jugador y la aclaración «Not eAPM». Sin tabla duplicada: mueve o reutiliza.
7. **Idle TC con formato temporal.** En Performance (y donde se muestre Idle TC fuera de Data & Methodology) formatea el valor como tiempo `m:ss` y conserva la unidad «TC-seconds» en el encabezado o en la etiqueta («TC-time (TC-seconds)»), con evidencia «estimated». Un valor de TC-segundos no es tiempo real de inactividad: no lo llames «idle time» sin la unidad. Los valores desconocidos siguen como «—».
8. **«Villager orders».** Sustituye «Villager production» y cualquier texto que llame producción a las órdenes de aldeanos (catálogo, encabezados, e2e). Añade una prueba unitaria que recorra el catálogo y falle si un texto asocia «production», «produced» o «trained» con aldeanos.

## Pruebas (una vez cada una; sin repeticiones)

- Unitarias: posesivo; suma de categorías = total con cobertura completa y sin la fila militar duplicada; el catálogo de textos no contiene «Villager production»; formato `m:ss` de Idle TC.
- Ejecuta `npm run typecheck`, `npm run lint` y `npm run test:unit`.
- e2e: **solo** `e2e/i1.spec.ts`, `e2e/c1.spec.ts`, `e2e/r1b.spec.ts`, `e2e/inventory.spec.ts` y `e2e/w1.spec.ts`, adaptando las expectativas que cambien por los textos nuevos. No ejecutes la suite completa.
- Capturas **solo a 1920×1080 y 2560×1440** y solo de Economy, Military y Performance del escenario 1v1 (`economy-1920`, `economy-2560`, `military-1920`, `military-2560`, `performance-1920`, `performance-2560`). No tomes otras capturas ni audites otros anchos.

## Criterios de aceptación

- **A1.** Las categorías visibles de «Where it went» suman el total nominal con cobertura completa; «Military units» aparece.
- **A2.** Ningún texto contiene «You’s».
- **A3.** «Counters and availability» no muestra «Unit #N» ni «technology #N» como texto principal; los nombres se resuelven solo con datos del payload, sin tabla nueva en `web/`.
- **A4.** Las tecnologías con nombre conocido muestran su icono local en Military.
- **A5.** «Units ordered» muestra el total como cifra principal; la alternativa por edificio solo en el detalle.
- **A6.** El promedio de comandos por minuto es visible junto a «Activity», con «Not eAPM».
- **A7.** Idle TC se muestra como `m:ss` con «TC-seconds» conservado y evidencia «estimated»; ninguna etiqueta lo presenta como tiempo real.
- **A8.** Ningún texto llama producción a las órdenes de aldeanos.
- **A9.** typecheck, lint, unitarias y las cinco e2e indicadas pasan; las seis capturas están actualizadas; no hay otros archivos modificados fuera de `web/` y de `docs/tasks/c2b_5a_estado.md`.

Al terminar escribe `docs/tasks/c2b_5a_estado.md` con lo hecho, las pruebas, lo no resuelto (en especial las opciones de counter sin nombre) y cualquier punto que requiera tocar un motor o el contrato. Informe breve.

Si Codex agota su cuota: conserva los cambios, anota en `c2b_5a_estado.md` qué quedó hecho y detente.
