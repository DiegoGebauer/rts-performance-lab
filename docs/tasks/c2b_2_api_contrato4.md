# C2b.2: API contrato 4 y lanzador (encargo para Codex)

Delegado por Claude.
- **Plan aprobado** por el usuario el 2026-12-11. Visión general en `docs/tasks/c2b_competitive_coach.md`; este encargo prevalece en los detalles.
- **Ejecutor:** Codex `gpt-6.2-sol` `medium`, en el worktree `D:/Python/rts-performance-lab-codex`, rama `codex/s1`, que Claude actualiza a `feature/alpha-03-p0` antes de delegar.
- **No hagas commit.**

## Lee antes de empezar
- **Skills:** `aoe2-competitive-coach`, `aoe2-strategy-analyst`, `aoe2-replay-analytics` y `aoe2-domain-expert`.
- **Diseño del motor:** `docs/coach_engine.md` (incluye el inventario del Coach actual) y `docs/strategy_engine.md`.
- **API actual:** `api/main.py` (`get_match`), `api/schemas.py`, `api/investment.py`, `api/version.py`, `api/repo.py` y sus pruebas.

## Objetivo
1. Exponer en la API el **motor del Coach** (`rtslab.analysis.review`) y **S1** (`rtslab.analysis.strategy`), calculados **al leer** como la inversión (decisión 73).
2. Hacer que `run_web.bat` **detecte una instancia existente** y no arranque servidores duplicados.

## Parte A: contrato 4
**Respuesta de `GET /api/matches/{id}` (`MatchAnalysis`):**
- **`contract_version: "4"`.**
- **`review`:** la salida íntegra de `review(facts)`, tipada en `schemas.py`, con `params` como un diccionario de valores JSON. Incluye las versiones, los umbrales, `state`, `strategy`, `findings`, `headline`, `practice` y `limits`.
- **`strategy`:** el informe de `classify` por participante, con `experimental: true`, `rules_version`, `algorithm_version`, `thresholds` y `limits`. Debe conservar la **evidencia a favor y en contra** de cada etiqueta, porque la pestaña Strategy la mostrará en un desplegable.
- **`coach` y `findings`:** se conservan sin cambios, marcados como obsoletos en `schemas.py` y en `api/README.md`. Se retirarán en C2b.4, cuando ninguna página los use; así la web actual sigue funcionando entre incrementos.

**Construcción de `facts`:** una función pura en `api/review.py`, por ejemplo `build_facts(analysis, identity, orders, investment, strategy, catalog, catalog_state)`, con todo lo que pide `docs/coach_engine.md`:
- participantes, `me` (la identidad confirmada) y `duel_confirmed`;
- `map_name` (`header.map`) y `duration_s`;
- clic y llegada por edad;
- órdenes (las filas de inversión guardadas), Idle TC por edad (`estimated`), el informe de I1 y el de S1, y el catálogo.

**Reglas de la construcción:**
- S1 recibe el catálogo **siempre** que su estado sea `ok`, no solo en duelos confirmados; el motor ya decide qué comparar.
- Un dato que falta llega como `None`, nunca como 0.

**Firma y resultados guardados:**
- **Ningún dato guardado cambia**, así que los análisis guardados con el contrato 3 deben seguir leyéndose **sin reanalizar ni volver a subir la partida**.
- Separa la versión del **formato guardado** (la que entra en `signature()`) de la versión del **contrato de respuesta**. La firma no cambia; `StoredAnalysis` sigue aceptando `contract_version: "3"`.
- Los contratos 1 y 2 siguen dando `409 outdated_analysis`.

**Regenera:** `api/openapi.json` con `api/export_openapi.py` y `web/lib/api-types.ts` con `npm run gen:api`.

**Fixtures sintéticas** en `api/tests/coach_fixtures.py`, exportadas a `web/e2e/coach-fixtures.json` igual que hoy, y servidas por `web/e2e/fake-api.mjs`. Cada escenario lleva `review` y `strategy` calculados por los motores reales:
- duelo 1v1 con aperturas comparables y el usuario identificado;
- Fast Castle frente a Scouts;
- team game 4v4 sin identidad;
- S1 en estado `mixed`, `ambiguous` e `insufficient_signals`;
- sin catálogo;
- inversión con cobertura parcial.

**La web no cambia en esta parte,** salvo los tipos regenerados y las fixtures de e2e. Las e2e actuales deben seguir pasando.

## Parte B: `run_web.bat`
Comportamiento requerido (con PowerShell integrado o `curl.exe` de Windows; sin dependencias nuevas):
1. **Comprobación previa:** que existan `.venv-web\Scripts\python.exe` y `web\node_modules\.bin\next.cmd`. Si falta algo, un mensaje claro y `pause`.
2. **Puerto 8000:**
   - si `GET http://127.0.0.1:8000/api/version` responde con el JSON de esta API (por ejemplo, con los campos `api` y `contract`), **no la arranca** e informa: «API already running»;
   - si el puerto está ocupado por otro programa, se detiene con un mensaje que lo explique y `pause`;
   - **nunca** detiene procesos.
3. **Puerto 3000:**
   - si `http://localhost:3000/` responde con una página de esta web (identifícala por un marcador estable, como el título de la aplicación), no la arranca;
   - si el puerto está ocupado por otro programa, se detiene con un mensaje y `pause`.
4. **Arranque y espera:** arranca solo lo que falta, igual que hoy. Espera a que ambos respondan, con un tiempo límite y un mensaje si se supera.
5. **Navegador:** abre `http://localhost:3000` y muestra cómo cerrar los servidores (Ctrl+C en sus ventanas).
6. **Variables:** respeta las que ya estén definidas, como `RTSLAB_WEB_DATA_DIR`.

**Verificación:** solo con un `RTSLAB_WEB_DATA_DIR` temporal, nunca con `data/web`. Prueba tres casos:
- nada en marcha → arranca ambos;
- ambos en marcha → no arranca ningún duplicado;
- puerto 8000 ocupado por un servidor ajeno sintético (por ejemplo, `python -m http.server 8000` lanzado por ti) → mensaje y ningún arranque.

Al terminar, detén **solo los procesos que lanzaste**, por PID, incluidos los `node` hijos de `npm run dev`, y comprueba que 8000 y 3000 quedan libres.

**Si al empezar los puertos 8000 o 3000 están ocupados por procesos que no lanzaste, no los toques:** informa y omite esa verificación.

## Criterios de aceptación
| # | Criterio |
|---|---|
| A1 | `review` y `strategy` de la API son idénticos, campo a campo, a llamar a los motores con los mismos hechos (prueba de paridad) |
| A2 | Un análisis guardado con el contrato 3 responde con el contrato 4, incluidos `review` y `strategy`, sin reanalizar; los contratos 1 y 2 dan 409 |
| A3 | Team game sin identidad: `review.headline == []` y ninguna `difference` entre jugadores |
| A4 | Sin catálogo: `review.state == "limited"`, el límite `catalog_unavailable` y ningún `line_upgrade_not_ordered` |
| A5 | `strategy` conserva `experimental: true`, las versiones y la evidencia a favor y en contra |
| A6 | `openapi.json` y `api-types.ts` regenerados y coherentes; `npm run typecheck` pasa |
| A7 | Las fixtures de los seis escenarios existen y las e2e actuales siguen pasando |
| A8 | `api/` no contiene tablas de reglas nuevas: interpreta, no decide. Ninguna cadena visible nueva |
| A9 | `run_web.bat` cumple los tres casos de la Parte B, sin detener procesos ajenos |

## Comandos (en el worktree)
```powershell
$env:PYTHONPATH="src;."; D:\Python\rts-performance-lab\.venv-web\Scripts\python.exe -X utf8 -m unittest discover -s api/tests -t .
$env:PYTHONPATH="src"; D:\Python\rts-performance-lab\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests
cd web; npm run lint; npm run typecheck; npm run test:unit; npm run test:e2e
```
- **Líneas base:** API 69 pruebas (65 OK, 4 omitidas); núcleo 222 (217 OK, 5 omitidas); web unit 14, e2e 57.
- `w1` es inestable desde antes: repítela una vez si falla y anótalo.
- No definas `RTSLAB_ALLOW_PRIVATE_RECORDINGS`.
- Si `web/node_modules` no existe en el worktree, usa una unión de directorios (`mklink /J`) hacia la del repositorio principal y elimínala al terminar. No instales nada.

## Restricciones
- Sin commits, instalaciones, red ni subagentes.
- No toques el parser, `metrics/`, `events/`, `knowledge/` ni los motores `review*.py`, `strategy*.py` e `investment.py`.
- Sin datos privados: no leas `data/` (salvo `data/knowledge` si lo necesitas), `config.local.toml` ni `research/_local/`.

## Informe final
Cambios por archivo según A1–A9, comandos con resultados, lo no verificado y las desviaciones.
