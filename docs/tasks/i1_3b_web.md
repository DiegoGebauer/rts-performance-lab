# Tarea I1.3b: inversión nominal en la web (Economy y Military)

Delegado por Claude. Plan aprobado por el usuario el 2026-12-10 (decisión 72). Ejecutor: Codex `gpt-6.2-sol` `medium`, en el worktree `D:/Python/rts-performance-lab-codex`, rama `codex/i1-3`, **sobre los cambios sin commit de I1.3a**, que debes conservar. Una sola ronda de corrección. **No hagas commit.** Claude dirige el diseño (abajo) y lo valida con Playwright.

## Antes de empezar, lee
- `.claude/skills/aoe2-domain-expert/SKILL.md`, `.claude/skills/aoe2-replay-analytics/SKILL.md` («Invariantes») y `.claude/skills/aoe2-data-validation/SKILL.md` (secciones 1 y 2).
- `docs/tasks/i1_3a_api.md` (contrato `investment`) y `api/investment.py`.
- `web/components/sections.tsx`, `charts.tsx`, `metric.tsx`, `local-icon.tsx`, `match.tsx` y `ui.tsx`; `web/app/globals.css`; `web/e2e/fixtures.mjs`, `fake-api.mjs` y `screenshots.spec.ts`; `api/tests/coach_fixtures.py`.

## Parte 1. Motor y API (pequeña)
1. **Motor** (`src/rtslab/analysis/investment.py`):
   - Cada vista añade `timeline_by_category: {category: [{"t_ms", food, wood, gold, stone}]}`, con todas las `CATEGORIES`.
   - Es el acumulado **de esa categoría**, con un punto por `t_ms` en que esa categoría recibe un cargo, y lista vacía si no recibe ninguno.
   - El último punto de cada categoría coincide con `by_category`.
   - Sin otros cambios; `ALGORITHM_VERSION` sigue en 1, porque aún no se ha publicado.
   - Pruebas en `tests/test_investment.py`.
2. **API** (`api/investment.py` y `api/schemas.py`):
   - Expón `timeline_by_category` con `t_s`, igual que `timeline`.
   - En `_age_arrivals`, una llegada con milisegundos no enteros se redondea al milisegundo más cercano en vez de lanzar una excepción, porque hoy acabaría en un error 500.
   - Prueba en `api/tests/test_i1.py`.
   - Regenera `api/openapi.json` con `api/export_openapi.py` y `web/lib/api-types.ts` con `npm run gen:api`, que usa `node_modules` local, sin red.
3. **Fixtures para la web generados por la API real:**
   - En `api/tests/coach_fixtures.py`, añade `investment` a las claves exportadas y casos nuevos con catálogo sintético, construidos con el mismo flujo que los existentes (API real, `TestClient`):
     - `investReady`: 1v1 con identidad conocida y órdenes de todas las categorías en varias edades;
     - `investTeam`: 8 participantes con identidad `unknown`, uno sin órdenes;
     - `investPartial`: un ID sin coste;
     - `investNoCatalog`: estado `not_imported`;
     - `investUnavailable`: `no_orders`.
   - Regenera `web/e2e/coach-fixtures.json`.
   - Los casos existentes del fake API escritos a mano (`fixtures.mjs`) reciben un `investment` coherente con su caso, por ejemplo `unavailable` con su `reason`; nunca ceros inventados.
   - **Nada procede de partidas reales.** Nombres ficticios evidentes.

## Parte 2. Web (diseño dirigido por Claude; cíñete a él)
Sin rediseño: reutiliza `ChartBlock`, `Table`, `Detail`, `Method`, `Empty`, `EvidenceMark`, `PlayerKey`, `LocalIcon`, Recharts y los tokens existentes (`--color-food`, `--color-wood`, `--color-gold`, `--color-stone`, `--color-ember`…). Sin tokens ni tipografías nuevas. Código nuevo en `web/lib/investment.ts` (puro, con pruebas `node --test`) y `web/components/investment.tsx`. En `sections.tsx` solo se insertan los bloques.

**Idioma:**
- Títulos, rótulos, nombres de recurso, categoría y edad, en inglés: Food, Wood, Gold, Stone, Economic units, Military units, Support units, Unclassified units, Buildings, Technologies, Age-ups, Dark Age, Feudal Age, Castle Age, Imperial Age, «Coverage», «Sensitivity scenario», «Raw orders».
- Frases explicativas breves en español, como el resto de la app.
- No traduzcas nada existente.

### Economía: bloque «Nominal Investment — Estimated» (primero de la sección, a todo el ancho)
1. **Selector de participante** con las fichas existentes (`PlayerKey`). Por defecto `identity.me`; si no existe, el primero del orden de `useMatch`. En 1v1 y en team games funciona igual. No hay sumas de equipo ni el rótulo «Rival» fuera de un duelo confirmado (ya lo resuelve `useMatch`).
2. **Elemento principal: franja de recursos**, al estilo del marcador de recursos del juego.
   - Cuatro celdas en fila (2×2 en móvil), cada una con:
     - el icono local del recurso (`LocalIcon category="ui"`, con un círculo del color del recurso como alternativa);
     - el nombre en inglés;
     - la cifra principal en cifras tabulares grandes.
   - Bajo la cifra, **una barra fina segmentada por categoría**: qué parte de ese recurso fue a cada categoría. Seis tonos de un mismo matiz o patrones distinguibles, con la leyenda una vez, debajo de la franja, y `title` con valores en cada segmento.
   - Un recurso sin inversión muestra 0 solo si el estado es `ready` y la cobertura no lo explica de otro modo.
3. **Bajo la franja, una línea:** «Coste base de lo que se ordenó. No es lo gastado ni lo producido.» y `EvidenceMark` estimado. Si `coverage.partial`, un aviso visible y breve: «Parcial: N % de las órdenes tienen coste conocido».
4. **«Cumulative investment»:**
   - `LineChart` `stepAfter` del participante elegido, una línea por recurso en su color; el eje X en minutos, como `SeriesChart`.
   - `Detail` con la tabla de valores.
5. **«Investment by age»:** tabla con las filas Dark, Feudal, Castle e Imperial Age (y `Undetermined` solo si es distinta de 0), una columna por recurso y una barra en línea por celda.
6. **«Where each resource went»:** tabla de categorías × recursos de la vista principal, con la fila de cada categoría y su icono si existe.
7. **«Participants compared»** (si hay más de un participante):
   - Una fila por participante, con cuatro barras de recurso a escala común, en el orden de `useMatch`.
   - **Sin fila de total ni de equipo.** En duelo, las dos filas; en team games, todas.
8. **«Cómo se calculó»** (`Method`, plegado), que no domina la interfaz:
   - las notas de `provenance.notes`;
   - `catalog_id`, `algorithm_version` y `modifiers_applied: false`;
   - órdenes brutas frente a deduplicadas (`orders`), con los totales de la vista `raw_orders`;
   - **«Sensitivity scenario: amount × buildings»**: sus totales en una tabla aparte, con la frase «Escenario alternativo de sensibilidad: no es un máximo demostrado ni forma un intervalo con la cifra principal». Nunca como banda, rango «X–Y» ni línea discontinua junto a la principal;
   - cobertura por tipo, con `excluded` por motivo y los `unknown_ids`.

### Militar: bloque «Military investment — Estimated» (antes de los bloques existentes)
- Para el participante elegido (mismo selector y mismo valor por defecto): `timeline_by_category.military_unit` como acumulado escalonado por recurso, y una tabla por edad con `by_age_category[age].military_unit`.
- Línea fija: «Coste base de las unidades militares ordenadas. No es el valor del ejército vivo, ni la producción efectiva, ni el daño causado.»
- Sin datos militares valorados en estado `ready`: `Empty` con «Sin órdenes militares valoradas».

### Estados (en ambos bloques)
| Estado | Qué se muestra (sin cifras inventadas) |
|---|---|
| `ready` | Todo lo anterior |
| `ready` con `partial` | Lo mismo, con el aviso de cobertura |
| `no_catalog` | `Empty` con acción según `reason`: `not_imported` → importar el catálogo de esa build; `unsupported_build` → build sin catálogo compatible; `invalid` → catálogo dañado, volver a importarlo; `no_build` → la grabación no indica la build. Debajo, el número de órdenes registradas. Ninguna cifra de recursos |
| `unavailable` | `Empty` según `reason`: `incomplete`, `header_unvalidated` y `no_orders` («vuelve a subir la partida para calcularla con la versión actual») |

### Calidad
- Contraste AA, foco visible (el existente), `prefers-reduced-motion` respetado, sin desbordamiento horizontal a 390, 1280, 1920 y 3840 px de ancho.
- Gráficos `aria-hidden` con su tabla de valores accesible, como hoy.
- Formato numérico con el mismo `Intl.NumberFormat("es-CL")` que el resto.

## Pruebas
- **Núcleo y API:** las de la Parte 1, más las suites completas.
- **Unitarias** (`web/lib/investment.test.ts`):
  - participante por defecto;
  - orden y nombres de categorías y edades;
  - mensajes por `status`/`reason`;
  - porcentaje de cobertura;
  - que ninguna función de presentación genere un rango entre los dos escenarios.
- **E2E** (`web/e2e/i1.spec.ts`) con los fixtures de la Parte 1:
  - **paridad**: las cifras de la franja, de la tabla por edad y de la comparación coinciden con los números del JSON del fixture (vista `principal`);
  - el cambio de participante actualiza las cifras;
  - team game con 8 participantes y sin total de equipo;
  - partial con su aviso;
  - no_catalog y unavailable sin cifras de recursos;
  - el bloque militar y su línea fija;
  - el escenario de sensibilidad solo dentro de «Cómo se calculó»;
  - sin desbordamiento;
  - capturas en `web/test-results/screens/i1/` (Economía y Militar a 1280 y 1920, y Economía a 390, para `investReady`, `investTeam` y `investNoCatalog`).
- Las e2e existentes siguen pasando.

## Comandos (PowerShell, desde el worktree)
```powershell
$env:PYTHONPATH = 'src;.'
D:\Python\rts-performance-lab\.venv-web\Scripts\python.exe -X utf8 -m unittest discover -s api/tests -t .
D:\Python\rts-performance-lab\.venv-web\Scripts\python.exe -X utf8 -m api.tests.coach_fixtures web/e2e/coach-fixtures.json
$env:PYTHONPATH = 'src'
D:\Python\rts-performance-lab\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests
pyright --pythonpath D:\Python\rts-performance-lab\.venv-web\Scripts\python.exe api
cd web; npm run gen:api; npm run lint; npm run typecheck; npm run test:unit; npm run test:e2e
```
Líneas base con I1.3a sin commit:
- API: 68 OK, 4 omitidas;
- núcleo: 179 OK, 5 omitidas;
- Pyright en `api`: 3 errores;
- web: lint y typecheck limpios, y 9 pruebas unitarias OK.

## Archivos que puedes modificar
- `src/rtslab/analysis/investment.py` y `tests/test_investment.py` (solo el punto 1).
- `api/investment.py`, `api/schemas.py`, `api/openapi.json`, `api/tests/test_i1.py` y `api/tests/coach_fixtures.py`.
- `web/lib/api-types.ts` (solo generado), `web/lib/api.ts` (solo si los tipos lo exigen), nuevos `web/lib/investment.ts`, `web/lib/investment.test.ts` y `web/components/investment.tsx`.
- `web/components/sections.tsx`: solo insertar los dos bloques.
- `web/app/globals.css`: solo reglas nuevas para estos componentes, al final.
- `web/e2e/`: `fixtures.mjs`, `fake-api.mjs`, `coach-fixtures.json` (regenerado) y el nuevo `i1.spec.ts`. Las e2e existentes, solo si el contrato v3 lo obliga.

## Fuera de alcance
- Otros componentes o secciones, rediseños, `web/public/**`, `metrics/`, `events/`, `service.py` y `src/rtslab/ui/`.
- Tributos, mercado y murallas (I1.4).
- Dependencias nuevas.

## Restricciones
- Sin commits, sin instalar nada, sin subagentes, sin red.
- Sin leer datos privados (`data/`, `config.local.toml`, `research/_local/`, grabaciones, `assets/`). Nunca definas `RTSLAB_ALLOW_PRIVATE_RECORDINGS`.
- Si el navegador de Playwright no arranca en el sandbox, informa sin esquivar las pruebas.
- Si algo del diseño es ambiguo, elige la opción más sobria y dilo en el informe.

## Informe final
Cambios por archivo según los criterios, comandos con resultados, rutas de las capturas, lo no verificado y las desviaciones.
