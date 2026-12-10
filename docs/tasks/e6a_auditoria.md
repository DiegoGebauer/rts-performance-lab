# E6a: auditoría de Claude (2026-12-10)

Implementación de Codex (`gpt-6.2-sol`, `high`) en `codex/k1-e6a`, sin commit. Hubo dos ejecuciones: en la primera Codex se detuvo sin cambios y señaló dos huecos de la especificación; la segunda trabajó con el alcance ampliado (ver `e6a_idle_tc.md`, «Ampliación de alcance»). No hizo falta ninguna ronda de corrección.

## Hallazgos de la primera ejecución (correctos)
- La firma del análisis no incluía la versión de Idle TC: volver a subir el mismo archivo devolvía el resultado almacenado y el aviso «vuelve a analizar» no habría servido.
- Streamlit y la comparación manual filtraban solo por exponente. Con dos variantes, la comparación manual **sumaba** ambas estimaciones (75 + 50 → 125 s en un caso sintético).

## Revisión contra los criterios
| Criterio | Resultado |
|---|---|
| `amount = 1` a varios TC → un aldeano en total | ✔ `distribute` reparte `amount` unidades, una a una, al TC cuya cola termina antes |
| `amount > 1` a varios TC → total como hipótesis | ✔ `ambiguous_multi_orders` y la variante `per_building` como sensibilidad |
| Orden a un solo TC sin cambios | ✔ 500 casos sintéticos: la variante principal coincide con la v1 cuando no hay órdenes multi-TC |
| Desempate por el primer id de la orden | ✔ `min` sobre `targets` en el orden de la orden |
| Resincronización por edad, tramo final y duraciones | ✔ Lógica idéntica. Las órdenes de investigación no se reparten: se aplican a cada TC indicado, como en la v1 |
| Sin bonificaciones de civ, rechazos ni cancelaciones | ✔ Declarado en el docstring y en la nota de la web |
| Versionado | ✔ `IDLE_TC_VERSION = 2`; las filas y los huecos llevan `algorithm_version` y `multi_tc_rule`; `calibration` lleva `idle_tc_version`, `multi_tc_rule` y `amount_rule_evidence` |
| Resultados anteriores | ✔ La firma incluye `idle-tc-2`. SQLite conserva el análisis anterior, pero la API no lo sirve: responde `409 outdated_analysis` hasta que se vuelve a subir la grabación. Las filas sin versión se leen como v1 y se marcan `stale` |
| Sin duplicados en la API ni en el laboratorio | ✔ `primary_idle_rows` elige una sola regla y una sola versión; la usan la API, Streamlit y la comparación manual |
| Web | ✔ Versión visible y aviso para v1; Técnica no mezcla filas de otra versión; no aparece «cota inferior» |
| `RESULT_SCHEMA` | ✔ Sin cambios (4) |

**Pruebas declaradas por Codex:** núcleo 136 OK (5 omitidas); API 48 OK más 4 de paridad; web 9 unitarias y 39 e2e. Lint, `tsc`, Pyright y `git diff --check` limpios. Claude vuelve a ejecutar las suites una vez, sobre la rama con K1 incluido, antes de pedir la integración.

## Validación cuantitativa con SAGE
Detalle en `research/e6a_validacion.md`. MAE por jugador: **150,3 → 76,6 s** (objetivo experimental ≤ 90 s ✔). Ningún jugador empeora (4 iguales; 2 mejoran 163 y 279 s). `per_building` reproduce exactamente la v1. Siguen 6/6 subestimados: falta modelar las órdenes que no llegan a producirse.

## Observaciones no bloqueantes
- Una orden repartida con `amount = 0` no mueve la cola en la v2 (en la v1 sí). Es una orden inválida y no aparece en la muestra.
- Un 409 en un análisis antiguo obliga a volver a subir la grabación; la web ya muestra ese mensaje. Es el mismo comportamiento que tras el cambio de contrato de W1 a R1.
- Las órdenes de producción no-aldeano repartidas entre varios TC siguen la misma regla. Es coherente, porque comparten la cola del TC.

## Veredicto e integración
Integrada el 2026-12-10 como commit `da3bb15`, aprobada como **mejora experimental**. El commit pasa las pruebas por sí solo (núcleo 141, API 52), así que puede conservarse aunque se revierta K1. Se mantienen explícitas sus limitaciones (decisión 70). La nota de la web añade que la validación no es independiente.

## Incidencias de la verificación en el repositorio principal
- **Grabaciones privadas:** la suite del núcleo, ejecutada en el repositorio principal, procesó las grabaciones privadas de `data/raw` (`tests/test_service.py`, clase `Real`). No se imprimió ningún dato, pero excede la restricción del usuario. Desde ahora, las suites del núcleo se ejecutan solo en el worktree o en una copia sin `data/`.
- **`test_service.Real.test_matches_engine_and_dedup`** falla porque compara Idle TC con el CSV de la versión 1. La v2 produce cuatro variantes y otros valores, así que la falla es esperada. Debe actualizarse (comparar `per_building` con el CSV de la v1, o comprobar la versión), pero solo puede verificarse con grabaciones privadas: pendiente de autorización.
- **Dos pruebas de `test_ui.App`** fallan solo cuando existen los iconos locales. Con `RTSLAB_ASSETS_DIR` vacío pasan. Dependen del entorno, no de K1 ni de E6a.
- **`test_openapi_and_import_boundary`** falla en el repositorio principal porque `core.autocrlf=true` escribe `api/openapi.json` con CRLF y la API lo genera con LF. Fijar `api/openapi.json` con `eol=lf` en `.gitattributes` lo resolvería; no se cambió sin aprobación.
