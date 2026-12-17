# Macro & Data Quality 1: presentación de Town Centers y refinamientos de Macro y Economy

Delegado por Claude (este archivo es el encargo, no es ajeno). Plan aprobado por el usuario el 2026-12-19: este encargo es el plan, implementa directamente.
Nivel: Feature (frontend, presentación). Modelo y esfuerzo: gpt-6-luna medium.
Skills: aoe2-replay-analytics (órdenes frente a unidades), aoe2-game-state (órdenes frente a producción), aoe2-data-validation (evidencia). Diagnóstico de origen: `docs/tasks/macro_dq_1_diagnostico.md`.

## Objetivo
Corregir la presentación del número de Town Centers y hacer cuatro refinamientos de Macro y Economy, sin tocar algoritmos ni contrato. Reutiliza componentes (`MetricChart`, `ComparisonTable`, `DataTable`, `DetailPanel`, `Panel`) y el diseño vigente.

## Archivos que puedes modificar
`web/app/`, `web/components/`, `web/lib/` (salvo `api-types.ts`), `web/e2e/` (salvo `performance-fixture.json`), y **un** archivo nuevo `api/tests/test_economic_tech_names.py` (requisito 5). Nada más.

## Fuera de alcance
API, `src/`, algoritmos, Idle TC, comparabilidad y umbrales del Coach, Capability Gates, parser, contrato HTTP, dependencias, documentación (la escribe Claude), commits, subagentes, datos privados.

## Requisitos

### A. Town Centers por edad (solo presentación)
Hecho comprobado: `n_tcs` es el número de Town Centers con órdenes de aldeanos **en toda la partida**, repetido en cada edad (también en Dark Age). No es el número de TC de cada edad.
1. En «Town Center detail» de Macro (`performance.tsx`) y en la tabla de Idle TC de Data & Methodology (`data.tsx`): deja de mostrar ese total en cada fila de edad como si fuera de la edad.
2. Muestra el total **una vez por participante**, con una etiqueta clara («Town Centers with villager orders (whole game)») y una nota breve: usa este total el cálculo de Idle TC; no es el número de Town Centers de cada edad.
3. Por edad, muestra las **órdenes de construcción de Town Center** de esa edad, calculadas de `match.timeline` (eventos `kind = "build"` y `what = "Town Center"` agrupados por su `age`), con evidencia `observed` y solo si el historial es completo (`completeness.state = "complete"` y `header.header_validated`); si no, «—». Las órdenes no son TC terminados ni TC existentes: el texto habla de órdenes. Lógica en `web/lib/` con pruebas unitarias.
4. En `lib/messages/en.ts` (`idleIssueMessage`), la frase del problema «distinto número de TC» pasa a decir que los participantes usaron un número distinto de Town Centers **en toda la partida**. No cambies la clave española que llega de la API.

### B1. CPM visible por defecto en Macro
Recupera el gráfico de **commands per minute (CPM)** como panel visible y desplegado por defecto (no plegado) en Macro, tras los paneles de Idle TC y de aldeanos y antes de los hallazgos. El código anterior está en `git show 960df31:web/components/obsidian/performance.tsx` (`MetricChart` con `per_minute` y la nota de promedios). Reutilízalo. Los promedios y el conteo por tipo siguen plegados. **CPM no es APM ni EAPM**: conserva la nota existente («not EAPM») y no uses la palabra APM como etiqueta de la métrica. Son comandos registrados, no una medida de habilidad.

### B2. Órdenes acumuladas de aldeanos como gráfico comparativo
En Macro, la serie acumulada de órdenes de aldeanos (`match.economy.villager_series`) pasa de tabla a un `MetricChart` comparativo con una línea por jugador, con dos lecturas seleccionables si el componente lo permite (cantidad total y escenario por edificio, como en la tabla actual) y la evidencia que ya traen. La tabla actual queda en un desplegable. El texto habla de **órdenes**, nunca de aldeanos producidos ni vivos.

### B3. Diferencias temporales de Economy en mm:ss
En Economy, toda diferencia o desfase temporal se muestra en m:ss con signo (p. ej. «+0:40», «−0:45»), no en segundos: `economicTimingText.gap` y los textos «after reaching» de Economic technology timings, y cualquier otra diferencia temporal de la página (revísala entera). Reutiliza `formatTime`/`formatDuration` de `lib/messages/en.ts`; sin duplicar formateadores. Las cantidades que no son tiempo no cambian.

### B4. Separar las tecnologías económicas de las demás
La API no clasifica las tecnologías económicas (`is_military` es binario; `docs/tasks/visual_3.md` ya documenta la brecha). El motor identifica las económicas por su nombre inglés en `src/rtslab/analysis/production_modifiers.py` (`OTHER_ECONOMY` y los nombres de `WEI_VERIFIED`: Heavy Plow, Horse Collar, Gold Mining, Double-Bit Axe, Bow Saw, Stone Mining). Reutiliza **esa misma lista** (no añadas nombres de memoria):
1. Constante `ECONOMIC_TECHS` en `web/lib/economic-timings.ts`, con un comentario `// Contract gap:` que cite el origen y proponga exponer la categoría desde el motor.
2. Economy muestra dos paneles con el mismo componente de tabla y las mismas columnas (primera orden, edad, diferencias absoluta y relativa): **Economic technology timings** (nombres de la lista) y **Other technology orders** (las demás no militares, «not classified as economic»), este último plegado si no hay filas o secundario. Si una tecnología no está en la lista no se afirma que no sea económica: se dice que no está clasificada como económica.
3. Prueba unitaria de la partición y de que ninguna tecnología se pierde ni se duplica.
5. Un test en `api/tests/test_economic_tech_names.py` que lea `web/lib/economic-timings.ts` como texto y compruebe que cada nombre de `OTHER_ECONOMY` y de `WEI_VERIFIED` (vía `refdata.tech`) aparece en `ECONOMIC_TECHS` y viceversa (evita que las listas se desvíen). Solo lectura de ese archivo; `PYTHONPATH=src`.

## Criterios de aceptación
- Unitarias: órdenes de TC por edad (solo `observed` y con historial completo), partición económica, formato m:ss con signo (cero, negativo, ≥ 1 h no se espera).
- e2e: Macro muestra el CPM y su gráfico visibles al cargar, el gráfico de aldeanos comparativo y el total de TC una sola vez por jugador; Economy muestra los dos paneles y las diferencias en m:ss. Actualiza las aserciones de `visual-3.spec.ts` y otras que dejen de ser ciertas e informa de cada una.
- Sin desbordamiento horizontal a 1280, 1920×1080 y 2560×1440; teclado y foco visibles.
- `showcase.spec.ts`: las capturas de Macro y Economy siguen generándose (sin escribir en `docs/` salvo por variable de entorno).

## Pruebas
Fixtures sintéticos exclusivamente (amplíalos: tecnologías económicas y no económicas, órdenes de Town Center en distintas edades, `per_minute` y `villager_series`). En `web/`: `npm run typecheck`, `npm run lint`, `npm run test:unit`, e2e que toquen Macro y Economy (no toda la suite). Si el puerto 3000 está ocupado por un servidor ajeno, usa una configuración temporal de Playwright con otro puerto y el origen correspondiente en una copia temporal de `fake-api.mjs`, y no la versiones ni detengas procesos que no iniciaste. Archivos con CRLF (algunos con BOM): consérvalos.

## Prohibido
Commits, instalar dependencias, subagentes, leer datos privados, tocar `src/`, `api/` (salvo el test nuevo), el contrato o `metrics/`.

## Informa
Cambios por archivo según los requisitos, pruebas y resultados, aserciones cambiadas, lo no verificado y desviaciones.

## Resultado
Implementado por Codex (`gpt-6-luna` medium) y auditado por Claude. Typecheck, lint, 86 pruebas unitarias web, prueba Python de sincronización y e2e de Macro/Economy/inventario/capturas pasan; capturas solo con fixtures sintéticos. Correcciones de Claude: `screenshots.spec` esperaba 4 líneas (el fixture no tiene puntos de aldeanos) y un encabezado duplicado en Macro. El diagnóstico (A) concluye que el algoritmo requiere una propuesta aparte.
Skill delta: `aoe2-replay-analytics` (errores frecuentes: `n_tcs` es un total de partida).
