Delegado por Claude. **Plan aprobado por el usuario el 2026-12-09** (W1; **única ronda de correcciones de la auditoría de W1-Web**). Modelo `gpt-6.2-sol`, esfuerzo `medium`, mismo worktree y rama `codex/w1-api`. Contexto: `docs/tasks/w1a_api.md`, `docs/tasks/w1b_web.md`. La API aceptada está en el índice de Git; lo no preparado es la web. Lee `AGENTS.md`.

## Hallazgos de la auditoría (Claude, con la API real y 10 grabaciones públicas de SAGE, Edge, 960–3840 px)
Lo que funciona y **no debes tocar**: subida directa, estados, errores, duplicado, rejilla 1/2/3/4 columnas sin scroll horizontal, foco, `<Metric>`.

**Web**
1. `run_web.bat` lanza `api.main:app`, que **no existe** (la API es una fábrica). Debe ser `api.main:create_app --factory`.
2. La lista de campos suprimidos muestra nombres internos (`civ`, `map`, `game_build`, `age_ups.order_s`) porque el mapa de etiquetas usa otras claves. Las claves reales de la API son: `civ`, `map`, `game_build`, `age_ups.order_s`, `age_ups.effective_start_s`, `production`, `idle_tc`, `build_order`. Etiquétalas en español ("Civilizaciones", "Mapa", "Build del juego", "Orden de avance de edad", "Inicio efectivo del avance de edad", "Órdenes de aldeanos y casas", "Idle TC", "Build order").
3. El mismo motivo ("La versión de guardado no está validada…") aparece **10 veces** (en cada campo suprimido, en `notes` y en `warnings`). Muéstralo **una vez** por bloque de compatibilidad, con la lista de campos suprimidos (solo nombres) debajo, y descarta de `warnings`/`notes` los textos idénticos a uno ya mostrado. En grabaciones incompletas, no repitas la misma etiqueta dos veces seguidas (título, etiqueta y motivo).
4. El modo sale como `ranked_1v1` en crudo: mapea `ranked_1v1` → "1v1 clasificatoria" y `ranked_team` → "Equipos clasificatoria" (otro valor se muestra tal cual, con su insignia).
5. Las duraciones salen como `1069,203 s`: las métricas con unidad `s` se muestran como `m:ss` (p. ej. `17:49`; con horas, `h:mm:ss`); la prueba unitaria de `presentMetric` debe cubrirlo. `TC-s` no cambia.
6. La nota "órdenes emitidas, no unidades producidas" se repite en cada celda de producción: muéstrala una vez por tarjeta y no por celda (mantén la insignia de evidencia de cada celda).

**API (`api/adapter.py`, `api/tests`)**
7. `rating` devuelve **`0` observado** cuando el postgame no trae rating (grabaciones públicas de SAGE): un dato ausente no puede ser 0. Un rating `<= 0` o ausente → `value: null`, `evidence: "unknown"`, nota "El postgame no incluye rating.".
8. `IdleTC.comparable` se calcula como `idle.value is not None and not issues`, así que **una edad no alcanzada hace no comparable a toda la tabla**. La comparabilidad depende solo de `issues` (misma lógica que `ui/data.py::idle_comparable`): `comparable = not issues` en todas las filas de la tabla; el valor ausente de una edad no alcanzada ya queda como `unknown`. Añade una prueba con un jugador que no llega a la última edad y sin incidencias (debe seguir `comparable: true`). Regenera `api/openapi.json` si cambia el esquema (no debería).

## Pruebas
- Web: `npm run typecheck`, `lint`, `test:unit` (añade los casos 4–5 si afectan a funciones puras), `gen:api` reproducible, `build`, y la suite Playwright con el servidor simulado (actualiza los casos del servidor simulado que dependan de los textos cambiados; añade uno de modo/duración/suprimidos sin duplicados). El simulado debe devolver `villager_orders` con evidencia `observed` y la nota, como la API real.
- API: `PYTHONPATH=src;. <repo principal>\.venv-web\Scripts\python.exe -X utf8 -m unittest discover -s api/tests -t .` (18 deben seguir en verde, más las nuevas) y Pyright sin diagnósticos en `api/`.
- Si Playwright se cuelga al cerrar los servidores, usa `RTSLAB_E2E_REUSE_SERVERS=1` con servidores lanzados aparte y ciérralos después; informa cómo lo hiciste.

## Alcance y prohibido
Solo `web/**` (salvo `package*.json`), `run_web.bat` y, para los puntos 7–8, `api/adapter.py` y `api/tests/**` (+ `api/openapi.json` si procede). Sin commits, sin instalar nada, sin subagentes, sin leer `data/`, sin grabaciones reales, sin red. Si algo exige salir de alcance, detente.

## Informa
Cambios por archivo, pruebas y resultados, lo no verificado y desviaciones.
