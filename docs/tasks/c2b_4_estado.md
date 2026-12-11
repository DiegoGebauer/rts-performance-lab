# C2b.4 · Estado del worktree

Fecha de ejecución: 2026-12-11. Rama `codex/s1`. Cambios sin commit.

## Implementado

- Match Review prioriza hallazgos y práctica, muestra la lectura experimental, los momentos clave y tres métricas comparativas.
- Economy muestra recursos, una serie seleccionable y categorías. Mercado, cobertura, sensibilidad y órdenes de construcción quedan plegados.
- Military muestra composición por unidad, timings, mejoras, counters, acumulado de órdenes e inversión militar. El contrato no expone raíces de líneas en la composición, así que la agrupación queda pendiente. Las primeras órdenes se marcan por tipo de unidad.
- Strategy muestra apertura, transición y plan con sus ventanas y evidencia en ambas direcciones. El Build order conserva filtros, agrupación y paginación.
- Performance contiene aldeanos, Idle TC estimado y actividad; la API no expone huecos de órdenes ni una serie individual por TC. Quedan accesibles el número de TC, las incidencias y los parámetros disponibles.
- Data & Methodology conserva contexto, procedencia, sensibilidad, evidencia, límites, avances y timeline. El armazón de partida y el pie usan el catálogo inglés.
- El contrato 4 ya expone `review` y `strategy` sin `coach` ni `findings` de primer nivel. OpenAPI, tipos y fixtures sintéticas regenerados.

## Verificación inicial

| Comprobación | Resultado |
|---|---|
| Lint y typecheck | Correctos tras retirar las últimas referencias al contrato anterior. |
| Unitarias web | 15 de 17 en la suite. Las dos expectativas obsoletas del Build order se actualizaron y pasaron en la comprobación focalizada. |
| API | 58 ejecutadas, 4 omitidas, sin fallos. |
| Núcleo | 222 ejecutadas, 5 omitidas, sin fallos. |
| Playwright | Turbopack agotó el tiempo de arranque. Con Webpack corrieron 35 casos, 30 pasaron y 5 fallaron. Los 7 de `w1` pasaron. |
| Capturas | 14 PNG en `docs/design/c2b/screens/`. Se verificaron dimensiones, centrado, ancho máximo, desbordamiento y altura de gráficos. La comprobación a 1366×768 quedó sin PNG. |

## Ronda de corrección

| Criterio | Cambio y resultado |
|---|---|
| B1 | `web/lib/messages/en.ts` y `web/components/review.tsx` usan el catálogo inglés para los estados de S1. `web/e2e/c1.spec.ts` verifica «Mixed», «Ambiguous» e «Insufficient signals». |
| B2 | `web/e2e/inventory.spec.ts` busca `.player-name` dentro de `.event-column` para verificar el nombre del participante. El caso pasa. |
| B3 | `web/components/obsidian/metric-chart.tsx` admite configurar los decimales por serie. `web/components/obsidian/performance.tsx` usa marcas enteras para el recuento de comandos. Se comprobaron en el navegador las marcas 0, 1, 2, 3, 4 y 0, 15, 30, 45, 60 con dos partidas sintéticas. Las series de recursos conservan la configuración de decimales. |
| B4 | Typecheck, lint y las 17 unitarias pasaron. Los 12 casos de `c1.spec.ts`, `inventory.spec.ts` y `w1.spec.ts` pasaron en una sola corrida. |

Se regeneraron `review-1920.png`, `review-4v4-1920.png` y `strategy-1920.png` en `docs/design/c2b/screens/`. En la captura de Strategy, la civilización aparece debajo del nombre y cada lectura muestra su estado una vez. Los hashes de las otras 11 capturas coinciden con los anteriores. Se restauró `web/e2e/screenshots.spec.ts` tras quitar los filtros temporales.

La primera invocación de capturas encontró el servidor sintético de la corrida e2e ocupando el puerto. La captura se completó reutilizando esos servidores locales. La comprobación adicional del eje dentro de esa corrida falló después de guardar las dos capturas de 1v1 por un localizador incorrecto de Recharts. La comprobación directa posterior del eje pasó con el localizador corregido.

## Pendiente

La suite e2e completa queda fuera de esta ronda y A3 y A10 siguen pendientes de confirmación integral. La portada y Ajustes quedan fuera de la traducción. Las auditorías específicas de ultrawide, 4K, tablet y móvil siguen pospuestas.
