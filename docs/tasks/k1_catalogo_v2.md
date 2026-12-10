# K1: catálogo v2 (reglas del juego por civ) y mensajes del motor

Delegado por Claude. Plan aprobado por el usuario el 2026-12-10 (`docs/next_task.md`, `docs/knowledge_engine_v2.md`). Ejecutor: Codex `gpt-6.2-sol` `medium`, en el worktree `D:/Python/rts-performance-lab-codex`, rama `codex/k1-e6a`. Esa rama ya contiene **E6a sin commit**: no toques sus archivos salvo donde se indica. **Una sola ronda de corrección. No hagas commit.**

## Objetivo
1. El catálogo guarda, por build y **por civ**, la edad de desbloqueo, el edificio, el requisito, las relaciones entre unidades y mejoras, y las sustituciones de edificios.
2. El Coach toma esas reglas del catálogo. Las tablas manuales duplicadas de `api/coach_rules.py` se retiran solo donde el catálogo da un sustituto fiable. Lo desconocido sigue desconocido.
3. Ningún texto afirma que la grabación «no permite» conocer un dato: se dice que el motor actual no puede obtenerlo o reconstruirlo de forma fiable.

## Fuente (comprobada por Claude, compuerta K-P1)
Commit fijado `e56728e76b7d` de aoe2techtree (`builds.json`). Además de `data/data.json` (que ya se lee), cada `data/trees/<CIV>.json` tiene `buildings` y `units_techs`, listas de nodos con:

| Campo | Significado | Ejemplo |
|---|---|---|
| `node_id`, `use_type` (`Unit`, `Tech`, `Building`), `name` | Identidad emitida por el replay | `77`, `Unit`, `Long Swordsman` |
| `age_id` | Edad en ese árbol: 1 Dark, 2 Feudal, 3 Castle, 4 Imperial | Armenians 2, Franks 3 |
| `building_id` | Edificio que lo produce o investiga | Bow Saw: 562 (Lumber Camp) en Franks, 1808 (Mule Cart) en Armenians |
| `link_id`, `link_node_type` | Nodo previo y tipo de relación: `UnitUpgrade` (mejora de línea), `Unit` (unidad derivada), `Research` (tecnología previa), `BuildingTech`/`BuildingNonTech` (sin requisito aparte del edificio), `RegionalUnit`, `UniqueUnit` | Long Swordsman → 75/`UnitUpgrade`; Bow Saw → 202/`Research` |
| `node_status` | `ResearchedCompleted` (disponible), `NotAvailable` (el árbol la marca como no disponible), `ResearchRequired` (disponible tras una investigación; p. ej. Guard Tower) | Lumber Camp `NotAvailable` en Armenians |

La tecnología de cada mejora de unidad está en `data.json` → `data.unit_upgrades[<unidad destino>].ID` (p. ej. destino 75 → tech 222 Man-at-Arms; 77 → 207). Casos de control verificados: Armenians tienen Long Swordsman en Feudal, Two-Handed y Champion en Castle, Spearman en Dark y Pikeman en Feudal; Fortified Church (1806) en lugar de Monastery (104); Mule Cart (1808) con Lumber y Mining Camp `NotAvailable`. Franks: valores estándar (Long Swordsman 3, Pikeman 3, Bow Saw en 562).

**No tienes red ni acceso a `data/`.** Trabaja con fixtures sintéticos mínimos con esta forma. Claude ejecutará la importación real y auditará Armenians.

## Archivos que puedes modificar
- `src/rtslab/knowledge/aoe2techtree.py`, `src/rtslab/knowledge/catalog.py` (`SCHEMA = 2`), `scripts/import_knowledge.py` solo si hace falta, y pruebas de `knowledge` (`tests/test_knowledge*.py` o uno nuevo `tests/test_k1.py`).
- `api/coach.py`, `api/coach_rules.py`, `api/tests/coach_fixtures.py`, `api/tests/test_c1.py` o uno nuevo `api/tests/test_k1.py`, `web/e2e/coach-fixtures.json` (regenerado con el comando de `api/README.md`) y las aserciones e2e afectadas.
- Textos de datos ausentes: `api/adapter.py` (lista `UNAVAILABLE` o equivalente, líneas 24–30), `api/coach.py`, `web/components/sections.tsx` (líneas 140 y 147), `web/components/idle-tc.tsx` (solo el texto de la línea 23; el resto del archivo es de E6a) y `src/rtslab/ui/pages.py:157`.

## Fuera de alcance
`metrics/`, `events/`, `ingest/`, los cambios de E6a (`idle_tc`, versionado, aviso de versión), nuevos gráficos, rediseño, navegación, inglés (C2), bonificaciones (K2), counters nuevos.

## Requisitos
1. **Esquema 2**, por entidad y civ: `age` (`Dark Age`…`Imperial Age`), `building` (id), `requires` (`{kind, id, relation}`), `status` del árbol (`available`, `not_available`, `requires_research`), y para cada tecnología de mejora de línea `line_from`/`line_to` (ids de unidad). Cada dato conserva `source` como estado y el valor original.
2. **Sustituciones**, derivadas y marcadas como tales: un edificio estándar `NotAvailable` en una civ cuyas tecnologías se investigan en otro edificio de esa civ (Mule Cart ↔ Lumber/Mining Camp; Fortified Church ↔ Monastery). Nada se deduce del nombre.
3. **Consultas nuevas** en `catalog.py`: `age(civ, kind, id)`, `building(civ, kind, id)`, `requires(civ, kind, id)`, `line_root(civ, unit_id)` (botón base de una línea, p. ej. 77 → 74), `upgrade_tech(unit_id)`, `substitutes(civ, building_id)`. Devuelven `None` si el dato no existe; nunca un valor por defecto ni el de otra civ o build.
4. **Compatibilidad por build:** el esquema 2 se escribe en una carpeta nueva (`…-s2`) junto a la de esquema 1, que se conserva y sigue legible. `load` usa el esquema más alto disponible para ese build. Sin fallback entre builds.
5. **Coach:**
   - Edades de desbloqueo de tecnologías y unidades, requisitos de las alternativas militares (p. ej. Pikeman requiere su mejora), botón base de cada línea y requisito previo (Hand Cart ← Wheelbarrow, Bow Saw ← Double-Bit Axe) salen del catálogo **por la civ del jugador**.
   - Se retiran de `coach_rules.py` `TECH_AGE`, `TECH_PREREQUISITES`, `BASE_BUTTON` y la edad mínima y la tecnología de `COUNTER_UNITS`. Retira cada una **solo** si sus pruebas muestran que el catálogo da el mismo valor en las civs estándar.
   - **Sin catálogo** (o sin ese dato), el Coach no usa ninguna tabla de respaldo. Omite la regla o la presenta como «sin verificar», según el caso, y lo declara en `notes`.
   - Se conservan como conocimiento estratégico curado: `COUNTERS`, `COUNTER_METHOD`, `ECON_CONTEXT` y los identificadores de unidades y tecnologías (`ECON_TECHS`, ids de `COUNTER_UNITS`), con un comentario que lo diga.
6. **Textos:** sustituir las frases categóricas por «Nuestro motor actual no puede obtener <dato> de forma fiable a partir de la grabación.» (o una variante natural por dato). «Las órdenes emitidas no indican cuántas unidades se produjeron» se mantiene: describe órdenes, no la grabación.

## Criterios de aceptación y pruebas
| # | Criterio | Prueba |
|---|---|---|
| 1 | Importación sintética de esquema 2: edad, edificio, requisito, estado y línea por civ; sin cambios en nombres, costes ni tiempos frente al esquema 1 (`catalog.diff`) | `tests/` |
| 2 | Civ de excepción sintética (forma Armenians): Long Swordsman en Feudal, Pikeman en Feudal, Bow Saw en el edificio sustituto, sustituciones detectadas. Civ estándar: valores estándar | `tests/` |
| 3 | Consultas: `None` para dato ausente, civ desconocida o build distinto | `tests/` |
| 4 | Coach con catálogo de esquema 2: mismas salidas que hoy en las fixtures estándar (`wheelbarrow`, `realShape`, `fastCastle`…) | `api/tests` |
| 5 | Coach con civ de excepción: el umbral de omisión de Bow Saw se mide en su edad de esa civ, y una alternativa Pikeman se ofrece desde Feudal en esa civ | `api/tests` |
| 6 | Coach sin catálogo: ninguna edad ni requisito inventado; nota «sin verificar» | `api/tests` |
| 7 | Test que falla si `api/` vuelve a definir tablas de edades, requisitos o botones base | `api/tests` |
| 8 | Ningún texto de `api/` ni de `web/` dice que la grabación «no permite» conocer un dato | Test de texto + e2e |
| 9 | Núcleo, API, lint, `tsc`, e2e y Pyright sin errores nuevos; E6a intacto | Ver «Pruebas» |

## Pruebas
- Núcleo: con `PYTHONPATH=src`, `D:\Python\rts-performance-lab\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests`
- API: con `PYTHONPATH=src;.`, `D:\Python\rts-performance-lab\.venv-web\Scripts\python.exe -X utf8 -m unittest discover -s api/tests -t .`
- Fixtures e2e: `& $pythonWeb -m api.tests.coach_fixtures web/e2e/coach-fixtures.json`
- Web (en `web/`): `npm run lint`, `npx tsc --noEmit`, pruebas unitarias y e2e.
- Tipos: `pyright --pythonpath D:\Python\rts-performance-lab\.venv\Scripts\python.exe src/rtslab/knowledge`

Prohibido: commits, instalar dependencias, subagentes, red, leer datos privados o grabaciones.
Informa: cambios por archivo según cada criterio, pruebas con resultados, lo no verificado y las desviaciones.
