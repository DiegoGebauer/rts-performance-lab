Delegado por Claude. **Ronda única de corrección de R1 (a y b), dentro del plan aprobado el 2026-12-09.** Modelo `gpt-6.2-sol`, esfuerzo `medium`. Trabajas en el worktree actual (rama `codex/r1b-web`), que contiene R1a (`api/`) y R1b (`web/`) sin commit. Lee `docs/tasks/r1a_api.md` y `docs/tasks/r1b_web.md` para el contexto; **sus restricciones siguen vigentes** (sin red, sin instalar, sin commits, sin datos privados, sin assets del juego).

## Contexto
Claude auditó R1: pruebas en verde, 28 capturas revisadas y una subida real de una muestra pública a través de la API real y la web. Todo funciona; estos son los defectos de producto encontrados. No hay otros cambios.

## Archivos que puedes modificar
`web/**` (excepto `package.json` y `package-lock.json`) y, solo para el punto 3, `api/findings.py` y `api/tests/**`. Nada más.

## Cambios
1. **Build order: valores por defecto como en el laboratorio.** "Agrupar aldeanos" y "Compactar casas" vienen **marcadas** (en Streamlit lo están). Se pueden desmarcar para ver las filas individuales. Actualiza las pruebas que dependan del valor anterior.
2. **Sección Timeline sin vacío.** Hoy, a 2560 px o más, la página es solo el gráfico y el resto queda en blanco. Muestra **abierto por defecto** el detalle en texto de los eventos filtrados, en **una columna por participante** (como el build order, con tiempo y evento; sin tabla técnica con `t_ms`), debajo del gráfico. Mantén el `<details>` accesible y cerrable. En el Resumen, el detalle en texto sigue cerrado.
3. **Hallazgos sin redundancia** (`api/findings.py`). Hoy "Comandos/min (no es eAPM)" repite tres veces que no es eAPM (título, detalle y limitación) y el título se repite dentro del detalle. Reglas: el **título** nombra el dato; el **detalle** da las cifras y la comparación, sin repetir el título; la **limitación** va solo en `limitation`. Ejemplo: título "Comandos por minuto", detalle "Jugador 1 (85,7) y Jugador 2 (132,2).", limitación "Cuenta todos los comandos registrados; no es eAPM." Aplica el mismo criterio al resto de hallazgos (sin cambiar sus `id`, `kind`, valores ni evidencia). Mantén la prueba de lenguaje no valorativo y que `idle_tc_peak` no contenga "cota", "mínimo" ni "subestim".
4. **Redacción de la comparación en el cliente.** Con identidad conocida y duelo confirmado, los textos en segunda persona dicen "que tu rival" (no "que Rival"): "Llegaste a Feudal 28 s antes que tu rival.", "Tu rival llegó a Castillos 79 s antes que tú.". Sin identidad, se mantiene "Jugador N".
5. **Cabecera con datos ausentes.** Cuando civilización, rating o mapa faltan por versión sin validar, la cabecera repite tres veces "El análisis no incluye este dato." Muestra `—` con el motivo en el `title`/tooltip y **una sola** nota breve en la cabecera ("Datos no disponibles en esta versión"); el banner de versión sin validar ya detalla qué falta. No ocultes que el dato falta ni lo muestres como 0.

## Aceptación
- `npm run lint`, `typecheck`, `test:unit`, `test:e2e` en verde; API: `PYTHONPATH=src;. <venv-web python> -X utf8 -m unittest discover -s api/tests -t .` y la paridad con `.venv` en verde; Pyright sin diagnósticos nuevos.
- Regenera las capturas (`web/test-results/screens/`) y confirma visualmente Resumen, Build order y Timeline a 1920 y 3840.
- Pruebas nuevas o ajustadas para los puntos 1–5.

## Informa
Cambios por archivo, resultado de cada comando, qué capturas revisaste y lo no verificado.
