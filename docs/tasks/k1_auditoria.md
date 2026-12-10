# K1: auditoría de Claude (2026-12-10)

Implementación de Codex (`gpt-6.2-sol`, `medium`) en `codex/k1-e6a`, sin commit: una ejecución y una ronda de corrección (`k1_correccion.md`). Fuente: aoe2techtree `e56728e76b7d` (el commit registrado para el build 188329). Claude descargó solo `data/` y lo importó localmente en `<data_dir>/knowledge/188329/aoe2techtree-e56728e76b7d-s3`: 255 unidades, 40 edificios, 308 tecnologías, 56 civs y 0 avisos.

## Compuerta K-P1 (antes de delegar)
La fuente contiene todos los datos pedidos, por civilización: edad (`age_id`), edificio de producción (`building_id`), requisito (`link_id` y `link_node_type`), estado en el árbol (`node_status`) y transiciones de mejora (`unit_upgrades`). Las sustituciones no vienen explícitas y se derivan.

## Defecto encontrado en la auditoría y corregido
La primera versión solo seguía la relación `UnitUpgrade`. En el árbol real, **el primer paso de cada línea usa `Unit`** (Militia→Man-at-Arms, Spearman→Pikeman, Scout→Light Cavalry, Archer→Crossbowman y otros 13 casos). Efectos de la primera versión:
- La tecnología 222 no tenía edad.
- `line_root` de Long Swordsman era 75.
- El Coach dejaba de exigir la mejora y buscaba la respuesta en el botón equivocado.

Era una regresión respecto al antiguo `BASE_BUTTON`, que no se detectó porque los fixtures sintéticos usaban `UnitUpgrade` en todos los pasos. **Corrección:**
- `upgrade_step` solo cuando la unidad destino tiene fila en `unit_upgrades`. Champi Scout, con relación `Unit` y sin esa fila, no se trata como mejora.
- El esquema sube a 3.
- Los fixtures reproducen la forma real del árbol.

## Comprobación con el catálogo real (esquema 3)
| Dato | Armenians | Franks |
|---|---|---|
| Long Swordsman / Two-Handed / Champion | Feudal / Castle / Castle | Castle / Imperial / Imperial |
| Spearman / Pikeman / Halberdier | Dark / Feudal / Castle | Feudal / Castle / Imperial |
| Tecnologías 222 / 207 / 197 | Feudal / Feudal / Feudal | Feudal / Castle / Castle |
| Requisito de 207 | tecnología 222 | tecnología 222 |
| Bow Saw (edificio, edad) | 1808 Mule Cart, Castle | 562 Lumber Camp, Castle |
| Gold Mining (edificio) | 1808 | 584 |
| Two-Man Saw | `not_available` | `not_available` |
| Lumber Camp / Mining Camp | `not_available`, sustituto derivado [1808] | `available` |
| Fortified Church 1806 | `available`, Castle | ausente |

`line_root`: 77, 75 y 74 → 74; 358 → 93; 546 → 448; 24 → 4; 6 → 7; 283 → 38; 550 → 280; Champi Scout → `None`. Para Incas, la línea de milicia y la caballería dan `None`, porque la fuente las marca `NotAvailable`. Las consultas sobre ids o civs inexistentes devuelven `None`.

## Revisión contra los criterios
- **Esquemas:** el esquema 1 sigue legible y `load` prefiere el más alto disponible.
- **Coach:** consulta la civilización evaluada. Con un catálogo de esquema anterior al 3, o sin catálogo, omite las reglas de árbol y anota «sin verificar».
- **Tablas retiradas:** `TECH_AGE`, `TECH_PREREQUISITES`, `BASE_BUTTON`, y edades y tecnologías de `COUNTER_UNITS`. Tras la corrección, su sustituto es fiable.
- **Se conservan como conocimiento curado:** `COUNTERS`, `COUNTER_METHOD`, `ECON_CONTEXT` e ids.
- **Mensajes:**
  - Las doce frases categóricas ahora atribuyen el límite al motor actual: `adapter.py` 24–29, `coach.py` (2), `idle-tc.tsx`, `sections.tsx` (2) y `pages.py`.
  - Se mantiene «Las órdenes emitidas no indican cuántas unidades se produjeron», porque describe órdenes, no un límite del motor.

## Pruebas (ejecutadas por Claude una vez, sobre la rama combinada K1 + E6a)
| Suite | Resultado |
|---|---|
| Núcleo | 147 ejecutadas: 142 OK y 5 omitidas, por requerir grabaciones |
| API (`.venv-web`) | 58 ejecutadas, OK; 4 omitidas, que son las de paridad |
| Paridad API–Streamlit (`.venv`) | 4 OK |
| Web: lint y `tsc` | OK |
| e2e (Playwright) | 39/39; cierre limpio de los servidores |

Los archivos de E6a no cambiaron durante K1. Solo cambiaron los textos autorizados en `adapter.py`, `idle-tc.tsx` y `sections.tsx` (comprobado contra el parche de E6a).

## Ampliación de alcance (aprobada por el usuario el 2026-12-10; decisión 69)
En la corrección, Codex hizo que **las órdenes de monjes cuenten para el análisis de contras** (`api/coach.py`, `responses`). La regla curada `"Monjes": ("Caballería ligera",)` ya existía, pero era inalcanzable, porque los monjes se excluyen del resumen militar. Lo usó para probar la equivalencia de Scout Cavalry. Consecuencia: si el rival ordena sobre todo monjes en un tramo, el Coach puede proponer Caballería ligera como hipótesis. La regla es razonable, pero **cambia lo que muestra el Coach y no estaba en el alcance**: el usuario la aprobó con estas condiciones: Caballería ligera es una alternativa contextual, nunca una respuesta universal; la disponibilidad se valida por civ, edad y mejora; las órdenes de monjes no prueban que haya monjes en el ejército. El texto del Coach ya cumple las tres: es una hipótesis, «Alternativa por explorar», que habla de órdenes y valida con el catálogo.

## Limitaciones
- Una sustitución solo se deriva si el edificio aparece como `NotAvailable` y comparte tecnologías. Por eso Monastery→Fortified Church no aparece: Monastery no figura en el árbol de Armenians. Queda como desconocida.
- Las bonificaciones de civilización (descuentos, velocidades, recursos gratuitos) no están en el catálogo.
- La edad de desbloqueo es la del árbol de la fuente. Un parche posterior requiere registrar otro commit.
- No se probó el Coach sobre una partida real del build 188329, porque no hay autorización para abrir grabaciones privadas. SAGE es del build 175278, sin catálogo. Conviene que el usuario repita su prueba con la partida de Armenians vs Byzantines.
- La carpeta `-s2` importada durante la auditoría quedó sin uso en `<data_dir>/knowledge/`. No se borró, porque requiere autorización. Es inocua: `load` prefiere la `-s3`.

## Veredicto e integración
Integrada el 2026-12-10 como commit `3c3cb5f`. La aplicación principal carga `188329/aoe2techtree@e56728e76b7d/s3`, comprobado con el código del repositorio principal.
