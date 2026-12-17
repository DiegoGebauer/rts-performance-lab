# Visual 2: Tactical Map, momentos para revisar, cobertura del Coach y Data Coverage

Delegado por Claude. Plan aprobado por el usuario el 2026-12-16: este encargo es el plan, implementa directamente.
Nivel: Feature. Modelo y esfuerzo: gpt-6.2-sol medium.
Skills: aoe2-competitive-coach (solo para la redacción en inglés).

## Objetivo
Cuatro ajustes web sobre datos que la API ya entrega. Contexto y motivos: `docs/tasks/visual_1_diagnostico.md`. Diseño vigente: `docs/ui_design_system.md`.

## Archivos que puedes modificar
`web/app/`, `web/components/`, `web/lib/` (salvo `api-types.ts`), `web/e2e/`. Nada fuera de `web/`.

## Fuera de alcance
API, `src/`, algoritmos, reglas y umbrales del Coach, Capability Gates, contratos HTTP, dependencias, documentación (la escribe Claude), commits.

## Requisitos

### A. Pestaña Tactical Map
1. Ruta `/matches/[id]/map`; pestaña «Tactical Map» justo después de «Match Review».
2. El mapa sale de Match Review y vive solo en la pestaña nueva, con **todos** sus controles actuales (reproducción, capas, jugadores, ventana, acciones, densidad, orientación, lista de órdenes, ampliar) y su aviso experimental.
3. **Tiempo compartido** entre pestañas (contexto en `MatchScope`, que persiste al navegar):
   - La ventana del Coach elegida y el último instante del mapa se conservan al cambiar de pestaña.
   - Enlace directo y recarga: `?from=<s>&to=<s>` (ventana) o `?t=<s>` (instante), tanto en `/matches/[id]` como en `/map`. Valores no numéricos o fuera de la partida se ignoran.
   - En Match Review cada ventana ofrece, además de «Show a–b», «View on map» (abre el mapa en el inicio de la ventana, con ella seleccionada). El mapa ofrece «Back to review», que deja esa ventana seleccionada.
   - La marca «Map time» de la timeline refleja el instante compartido.
4. **Franja de ventanas** sobre el mapa, compacta: las mismas ventanas y **la misma numeración** que Match Review (extrae el cálculo a `web/lib/` y úsalo en ambos; no lo dupliques), con las llegadas de edad observadas como referencia. Elegir una lleva el mapa a su inicio y muestra su título y rango.
5. **Bloqueos explicados, nunca un vacío silencioso.** La pestaña existe siempre:
   - Todo `gated`: decir que las capas están bloqueadas por una Capability Gate (todavía sin confirmar para la versión del juego de esta partida), listar las capas y una nota plegada de vista previa local: reiniciar la API con `RTSLAB_WEB_EXPERIMENTAL=1` las muestra sin validar, marcadas como Experimental.
   - Parte `gated`: el mapa con lo visible y una línea plegable con las capas bloqueadas.
   - `not_computed` (con enlace a volver a subir), `failed`, `unsupported`, petición fallida (con reintento) y cargando: cada uno con su texto; reutiliza `EngineNotices` y `mapReasonMessage` donde sirvan.
   - La franja de ventanas sigue disponible aunque no haya mapa.

### B. «Key moments to review» separado de las recomendaciones
1. Recomendaciones verificables: «What to improve» y «Practice next», sin cambios de contenido.
2. Panel nuevo en el raíl, «Key moments to review»: hallazgos con intervalo y veredicto `context` (estratégicos o no) más cualquier hallazgo con intervalo que hoy cae en `additional`; sin repetir los que ya salen en mejoras, fortalezas o práctica. Orden cronológico. Cada uno: título, «Show a–b», «View on map», evidencia plegada. Sin lenguaje de juicio añadido ni consejo «Consider».
3. Va el primero del raíl cuando no hay mejoras; si las hay, justo después de «What to improve». Sin momentos, no se muestra el panel.
4. «Strategic review» conserva el contexto **sin** intervalo, matchups y lecturas de estrategia, sin duplicar lo del panel nuevo. Si queda vacío, no se muestra un panel en blanco.
5. El panel de la timeline pasa de «Key moments» a «Match timeline» para no confundir los dos nombres.
6. Con muchos momentos, muestra 4 y el resto plegado («Show N more»).

### C. Cobertura de reglas del Coach
1. Bajo «What to improve», una línea compacta calculada de `review.checks`: cuántas comprobaciones `flagged`, `clear`, `insufficient` y `no_opportunity`.
2. Plegado: la lista agrupada por estado, con los nombres que ya existen en `lib/messages/en.ts` para estas reglas (fortaleza o mejora según `verdict`).
3. Textos en inglés claros: «clear» significa que la comprobación se evaluó y no encontró problema (o fortaleza, según el veredicto), no que se jugó bien. Sin `checks` (identidad desconocida), no se muestra.

### D. Data Coverage
1. Sección «Data Coverage» al principio de la página Data & Methodology, compacta.
2. Seis KPI: Idle TC, Idle Villager Time, Housed Time, Eco K/D, Villagers alive over time, Military K/D.
   - Idle TC: «Estimated» si la partida trae filas de Idle TC con valor; si no, «Not available for this match» con el motivo si la API lo da (`compatibility.suppressed`). Enlace a Execution, donde está la cifra. Limitación corta: no descuenta cancelaciones, órdenes rechazadas, housed ni bonificaciones.
   - Los otros cinco: «Not available». Motivo corto de cada uno: los comandos no registran si un aldeano trabaja; la población viva no se conoce (solo hay capacidad estimada, tras puerta); las bajas no están en la grabación (Eco y Military K/D); aldeanos ordenados o estimados no restan muertes, así que no son aldeanos vivos.
3. **Ninguna cifra, gráfico ni 0** para lo no disponible. Los cinco no disponibles ocupan una lista compacta, no cinco tarjetas.
4. En Match Review, una sola línea discreta que enlace a Data Coverage («Core KPI coverage: 1 of 6 estimated» o «0 of 6»).

## Criterios de aceptación (con pruebas)
- Pruebas unitarias de la función de ventanas/numeración, el reparto de hallazgos (mejora, fortaleza, momento, estratégico; sin duplicados) y el recuento de `checks`.
- e2e: navegación Review → «View on map» → mapa en el instante y ventana correctos → «Back to review» con la ventana seleccionada; recarga con `?from&to`; parámetros inválidos.
- e2e: mapa todo `gated`, parcialmente `gated`, `not_computed`, petición fallida; en ningún caso pestaña en blanco.
- e2e: partida sin mejoras y con ventana: momentos en primer lugar con acceso al intervalo; cobertura visible.
- e2e: Data Coverage sin cifras ni ceros en los no disponibles.
- Las e2e actuales del mapa se trasladan a `/map` sin perder comprobaciones. Informa de cada aserción que cambies y por qué.
- Sin desbordamiento horizontal a 1280, 1920 y 2560. Teclado y foco visibles.
- `showcase.spec.ts` incluye capturas sintéticas de Tactical Map (con capas y bloqueado) y Data Coverage, sin escribir en `docs/` salvo que ya lo haga por variable de entorno.

## Pruebas
Fixtures sintéticos exclusivamente (`web/e2e/*fixtures*`). En `web/`: `npm run typecheck`, `npm run lint`, `npm run test:unit`, `npx playwright test`. Si no puedes ejecutar el navegador en tu entorno, dilo: las ejecuta Claude.
Archivos con CRLF (algunos con BOM): consérvalos.

## Prohibido
Commits, instalar dependencias, subagentes, leer datos privados.

## Informa
Cambios por archivo según los requisitos, pruebas ejecutadas y resultados, lo no verificado y desviaciones.

## Resultado (2026-12-16)
- Implementado por Codex `gpt-6.2-sol` `medium` en una ronda.
- Auditoría de Claude, con dos correcciones directas: una sugerencia de revisión ya no repite el intervalo de otra tarjeta, y la marca «Map time» no aparece al final de la partida si no se eligió un momento.
- En el worktree: typecheck y lint sin errores, 74 unitarias y 108 e2e (7 de captura omitidas). Capturas sintéticas generadas y revisadas, sin versionar.
- Sin comprobar: nada con partidas reales ([comprobaciones](../product_owner_checks.md)).
