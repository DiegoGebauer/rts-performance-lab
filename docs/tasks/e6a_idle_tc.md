# E6a: corrección acotada de Idle TC

Delegado por Claude. Plan aprobado por el usuario el 2026-12-10. Ejecutor: Codex `gpt-6.2-sol` `high`, en el worktree `D:/Python/rts-performance-lab-codex`, rama `codex/k1-e6a`. **Una sola ronda de corrección. No hagas commit.**

## Objetivo
Corregir la causa demostrada de subestimación de `idle_tc`: el `amount` de una orden de cola con varios edificios se aplica hoy a **cada** TC. Idle TC sigue siendo `estimated` y **nunca** se presenta como cota inferior (decisión 54).

## Evidencia y su alcance
| Hecho | Evidencia | Alcance |
|---|---|---|
| `amount = 1` con 2–3 edificios encola **una** unidad en total | SAGE S2c: 0 de 69 órdenes aisladas subieron la cola más de 1 | **Build 175278.** En 188329 es una **hipótesis de equivalencia** (prueba P1 pendiente) |
| `amount > 1` con varios edificios | 3 órdenes, todas duplicadas en el mismo milisegundo; compatibles con «total repartido» | **Débil**: no se generaliza |
| A qué TC va cada unidad | El juego no lo documenta | **Reconstrucción estimada** |

## Estado de partida (sin modificar el motor)
| Referencia | Error actual (estimado − verdad) |
|---|---|
| SAGE, 3 partidas, 6 jugadores, build 175278 | −140,7 · −78,5 · −292,7 · −8,8 · −328,9 · −52,4 s (subestima 6/6; MAE 150,3 s) |
| Validación independiente propia (188329) | 34,2 s/edad de error medio |
| 2 partidas de desarrollo (188329) | MAE 4,5 s (una usada para diagnosticar) |

## Archivos que puedes modificar
- `src/rtslab/metrics/metrics.py`: **solo** `idle_tc`, sus constantes y una constante nueva `IDLE_TC_VERSION`.
- `tests/`: pruebas nuevas en `tests/test_e6a.py` y ajustes mínimos de pruebas de Idle TC existentes si cambian por diseño (explica cada uno).
- `api/adapter.py`, `api/schemas.py`, `api/openapi.json` (regenerado), `api/tests/`: solo para filtrar la variante principal, exponer la versión del algoritmo y marcar resultados de una versión anterior.
- `web/components/idle-tc.tsx`, `web/lib/api-types.ts` (regenerado) y la sección Técnica: solo el aviso de versión y la nota de la regla. Pruebas e2e y fixtures sintéticas afectadas.

## Fuera de alcance
`events/`, `ingest/`, el resto de métricas, `knowledge/`, el Coach, `api/coach*.py`, los textos de datos ausentes de `api/adapter.py` (líneas 24–30, son de K1), nuevos gráficos o rediseños. Ningún archivo de `data/`, ninguna grabación (privada ni de SAGE): la comparación con SAGE la hace Claude.

## Reglas del algoritmo (versión 2)
1. **`amount = 1` con varios edificios:** 1 unidad en total.
2. **`amount > 1` con varios edificios (ambiguo):** la variante principal usa el total `a` (hipótesis). Se cuenta en `ambiguous_multi_orders` y la variante de sensibilidad `per_building` da el otro extremo. Nunca se presenta como resuelto.
3. **Un solo edificio:** sin cambios (`a` unidades en ese TC).
4. **Reparto entre TC:** cada unidad va al TC cuya cola termina antes; empate → primer id de la orden. Se declara en cada fila como `multi_tc_rule="earliest_finish"` (estimación).
5. **Sensibilidad durante una versión:** se conserva la regla anterior como `multi_tc_rule="per_building"` (algoritmo 1). Se mantienen los exponentes de lote existentes (`BATCH_EXPONENTS`). La variante principal es `(batch_exponent=1.0, multi_tc_rule="earliest_finish")`.
6. Sin cambios en la resincronización en avances de edad, el tramo final, `MIN_IDLE_S`, las duraciones nominales ni la ventana de cada TC. Una orden de edad o tecnología en varios edificios conserva su comportamiento actual.
7. No se modelan rechazos, cancelaciones, housed ni bonificaciones de producción de civ (la docstring lo declara).

## Versionado
- `IDLE_TC_VERSION = 2` y cada fila de `idle_tc` e `idle_tc_gaps` lleva `algorithm_version`. Las filas sin ese campo son versión 1.
- `calibration` registra `idle_tc_version`, `multi_tc_rule` y `amount_rule_evidence="sage_build_175278"`.
- La API filtra **siempre** la variante principal (hoy solo filtra `batch_exponent == 1.0`, lo que con dos reglas duplicaría filas). Expone `algorithm_version` por fila y `stale=true` cuando el resultado guardado es de una versión anterior a la actual.
- La web muestra en Idle TC y en Técnica la versión del algoritmo. Con `stale` añade: «Calculado con la versión 1 del algoritmo. Vuelve a analizar la partida para usar la versión 2.» Nunca mezcla valores de dos versiones en una comparación.
- No se sube `RESULT_SCHEMA` si los resultados antiguos siguen siendo legibles. Si hace falta, explícalo.

## Criterios de aceptación
| # | Criterio | Prueba |
|---|---|---|
| 1 | Una orden de 1 aldeano a 2 TC suma 25 s de cola en total (no 50) y la recibe el TC que termina antes | Unitaria sintética |
| 2 | Orden individual (1 TC): resultado idéntico a la versión 1 | Unitaria + pruebas existentes |
| 3 | `amount = 3` a 2 TC: la variante principal reparte 3 en total, `per_building` encola 3 en cada uno y `ambiguous_multi_orders = 1` | Unitaria |
| 4 | Varias órdenes multi-TC seguidas: reparto por cola que termina antes y empate determinista | Unitaria |
| 5 | Avance de edad con cola en varios TC: la resincronización y `queue_resync_phantom_s` se comportan como en la versión 1 cuando no hay órdenes multi-TC | Unitaria |
| 6 | Un jugador cuya civ tiene bonificaciones de producción: mismo resultado que sin ellas (no se modelan) y la limitación consta en la docstring y en la nota | Unitaria |
| 7 | Filas con `algorithm_version`; la API devuelve una fila por jugador y edad (sin duplicados) y `stale` para resultados de versión 1 | Pruebas de la API con resultados sintéticos de ambas versiones |
| 8 | La web muestra la versión y el aviso de resultado antiguo; «estimado» y la sensibilidad siguen visibles; Idle TC nunca se rotula como cota inferior | e2e |
| 9 | Pruebas del núcleo, de la API y de la web, lint, `tsc` y Pyright sin errores nuevos | Ver «Pruebas» |

Validación que hace Claude tras tu entrega (no la repitas):
- **SAGE:** error por jugador y edad, antes y después. MAE de los 6 jugadores ≤ 90 s (objetivo **experimental**: 6 muestras de un build y un ELO, no es una evaluación independiente), y ningún jugador empeora más de 10 s. Si no se cumple, no se integra.
- **Observaciones manuales** ya registradas: se conservan como referencia. Recalcular sobre esas grabaciones requiere una autorización expresa del usuario.

## Pruebas
- Núcleo: con `PYTHONPATH=src`, `D:\Python\rts-performance-lab\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests`
- API: con `PYTHONPATH=src;.`, `D:\Python\rts-performance-lab\.venv-web\Scripts\python.exe -X utf8 -m unittest discover -s api/tests -t .`
- Contrato: `& $pythonWeb -m api.export_openapi` y la generación de tipos documentada en `api/README.md`.
- Web (en `web/`): `npm run lint`, `npx tsc --noEmit`, pruebas unitarias y e2e según `web/README.md` o `package.json`.
- Tipos: `pyright --pythonpath D:\Python\rts-performance-lab\.venv\Scripts\python.exe src/rtslab/metrics`

Prohibido: commits, instalar dependencias, subagentes, leer datos privados o grabaciones, red.
Informa: cambios por archivo según cada criterio, pruebas ejecutadas con resultados, lo no verificado y las desviaciones.

## Ampliación de alcance (Claude, 2026-12-10, dentro del objetivo aprobado)
Codex detectó en su primera ejecución, sin hacer cambios, dos huecos de esta especificación. Ambos son necesarios para cumplir lo aprobado («versiona el algoritmo… evita que resultados almacenados con la versión anterior se confundan» y «ausencia de regresiones»). Se autorizan además estos archivos:
1. **`api/version.py`**: la firma del análisis incluye la versión de Idle TC, de modo que reenviar el mismo archivo crea un análisis nuevo con la versión 2. Los análisis anteriores **se conservan** en SQLite bajo su firma y no se sirven ni se mezclan con los nuevos, como ya ocurrió con el cambio de contrato de W1 a R1. `api/repo.py` solo si hace falta para eso, sin cambiar el esquema de la base. Se documenta en `api/README.md`. El aviso `stale` de la web se mantiene para cualquier resultado sin `algorithm_version` que llegue a servirse.
2. **`src/rtslab/ui/data.py` (`idle_by_age` y cualquier otro lector de `idle_tc`) y `src/rtslab/validation/manual.py`**: elegir siempre la variante principal. Las filas sin `multi_tc_rule` ni `algorithm_version` son la variante principal de la versión 1. Sin cambios visuales en Streamlit. Prueba: valores sintéticos de dos variantes nunca se suman (el caso 75 + 50 → 125 que detectaste).
El error previo de Pyright en `metrics.py` se informa y no se corrige si no lo causa este cambio. No se sube `RESULT_SCHEMA`.
