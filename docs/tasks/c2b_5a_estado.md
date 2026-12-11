# C2b.5a · Estado de corrección

## Cambios

- Idle TC conserva valores `m:ss` y TC-seconds; la diferencia usa «more/less» y se cubre con pruebas unitarias.
- Activity usa el panel propio de `MetricChart` y muestra el promedio de comandos por minuto con su unidad («commands/min · Not eAPM») dentro de ese panel.
- Counters presentan el nombre legible derivado de `params.counter`; la tecnología usa el helper `tech()`. El ID numérico de opción queda en texto secundario y no se inventan nombres ni iconos para unidades desconocidas.
- Las expectativas e2e de Performance usan «Villager orders».
- Se actualizaron las seis capturas de Economy, Military y Performance a 1920×1080 y 2560×1440.

## Verificación

- `npm.cmd run typecheck`: pasó.
- `npm.cmd run lint`: pasó.
- `npm.cmd run test:unit`: pasó, 22/22.
- Suites e2e `i1`, `c1`, `r1b`, `inventory` y `w1`: las 26 pruebas se mostraron como aprobadas. Playwright quedó bloqueado al cerrar los servidores de prueba y se interrumpió el proceso; no se obtuvo el resumen final ni un código de salida exitoso.
- Prueba de capturas para 1920×1080 y 2560×1440: ambas comprobaciones de viewport se mostraron como aprobadas y las seis imágenes se regeneraron. También se interrumpió el proceso al quedar bloqueado durante el cierre de servidores.
- Revisión visual de `performance-1920.png`: Activity aparece una vez en un único panel con «Not eAPM».
- Revisión visual de `military-1920.png`: el detalle «Per building» ya no se repite bajo cada unidad; la lectura alternativa vive solo en la tabla plegada «First order of each unit type» (columna «Per building scenario»).

No se modificaron motor, API ni datos privados. No se hizo commit ni push.

## Cierre por Claude (2026-12-11)
- Corrección directa de tres defectos menores: duplicación de «Per building», unidad «commands/min» en el promedio de actividad y restauración de `screenshots.spec.ts` (6 vistas, 3 resoluciones y 4v4; ejecución selectiva con `RTSLAB_SHOTS=economy,military,performance,4v4`).
- Verificación: typecheck y lint sin errores, 22 pruebas unitarias, 31 pruebas e2e (screenshots, i1, c1, r1b, inventory, w1) y `git diff --check`.
- Capturas 1920 y 2560 de economy, military y performance regeneradas; review, strategy y data no cambian.
