# Tarea E1: cierre de partida (evidencia de final, postgame tolerante, estabilidad e instantánea)

Delegado por Claude. **Aprobación del usuario: APROBADA el 2026-12-09** (E1 con `gpt-6.2-sol`, esfuerzo `high`). Si esta línea dice PENDIENTE, no modifiques nada y dilo.

Modelo previsto: `gpt-6.2-sol`, esfuerzo `high` (fila "Parser, algoritmos y cálculos críticos" de `docs/agent_workflow.md`). Rama: `codex/e1-cierre-partida`, desde `feature/alpha-03-p0` con UI.2 integrada. Plan: `..\rts-performance-lab\docs\plan_motor_datos.md` (incremento E1).

## Objetivo
Que el motor pueda decidir, con evidencia y sin ocultar errores, si una grabación está terminada: (1) un postgame desconocido, ilegible o cortado deja de invalidar un cuerpo ya leído, pero el error se conserva; (2) una función pura clasifica la completitud; (3) otra decide si un archivo está estable; (4) una copia verificada del archivo que detecta que cambió mientras se leía. **Nada de esto se conecta todavía a `service` ni a la UI** (lo hacen E2 y E4).

## Antes de empezar
Lee `src/rtslab/events/parse.py`, `src/rtslab/ingest/ingest.py` (copia atómica y manifiesto: no se modifica), `tests/test_poc.py` (clase `ModeTests`: cómo se sustituye `mgz.fast` en pruebas) y, en el repositorio principal, `..\rts-performance-lab\.venv\Lib\site-packages\mgz\fast\__init__.py` (funciones `operation` y `postgame`; solo lectura).

Hechos ya verificados (no los repitas):
- `fast.postgame` lee el resto del archivo de golpe; lanza `ValueError` ante un identificador de bloque desconocido, `RuntimeError("unparsed postgame block")` ante uno conocido sin interpretar y `struct.error` ante datos cortados (`operation` lo convierte en `EOFError`).
- Hoy `parse_replay` captura esas excepciones con `fail("body", …)`: deja `parse_complete=False` y la partida queda no utilizable aunque todas las acciones ya estén leídas.
- Un archivo cortado en un límite de operación termina el bucle sin error: `parse_complete=True` y `end_confirmed=False`.
- Un identificador de operación desconocido **no** falla (`operation` devuelve `Operation.SAVE`).

## Archivos que puedes modificar (y ningún otro)
- `src/rtslab/events/parse.py` (solo lo descrito en el requisito 1).
- Nuevos: `src/rtslab/ingest/completeness.py`, `src/rtslab/ingest/snapshot.py`, `tests/test_completeness.py`, `tests/test_snapshot.py`.
- Opcional: `tests/synth_replay.py` (constructor de grabaciones sintéticas con bytes reales). Si no lo haces, usa la técnica de `ModeTests` y justifícalo en el informe.
- `tests/test_poc.py`: solo para **añadir** pruebas; no cambies ni borres las existentes.
- `ARCHITECTURE.md`: dos filas nuevas (`ingest/completeness.py`, `ingest/snapshot.py`) marcadas **[impl]**, sin tocar nada más.

## Fuera de alcance
`metrics/`, `service.py`, `storage/`, `ui/`, `knowledge/`, `ingest/header.py`, `ingest/ingest.py`, `config.py`, `cli.py`, dependencias, cualquier cambio de algoritmo de métricas, eventos o modo/resultado, y cualquier lectura de datos reales.

## Requisitos

### 1. Postgame tolerante (`events/parse.py`)
Nuevos campos en `meta`, siempre presentes:
- `postgame_status`: `"ok"` (bloque postgame leído), `"absent"` (el cuerpo termina sin bloque postgame) o `"unreadable"` (se encontró la operación postgame y falló su lectura, cualquiera que sea la causa).
- `postgame_error`: `None` o `"<Tipo>: <mensaje>"`.

Reglas:
1. Si falla la lectura **de la operación postgame**, no se llama a `fail("body", …)`: se pone `postgame_status="unreadable"`, se rellena `postgame_error`, se añade a `meta["errors"]` una entrada que empiece por `postgame:` (el error **no** se oculta) y `postgame=None`. `parse_complete` sigue dependiendo solo del resto del cuerpo (el postgame es la última operación y consume hasta el final).
2. `end_confirmed` conserva su definición y sale falso en ese caso. Con `postgame=None` el modo queda `desconocido` y no se infiere ganador ni rating (comportamiento existente).
3. Un fallo en **cualquier otra operación** se comporta exactamente como hoy (`parse_complete=False`, `usable=False`).
4. Cómo distinguir la operación postgame del resto queda a tu criterio, con dos condiciones: no cambia el camino normal de las demás operaciones y las pruebas existentes de `ModeTests` siguen pasando sin modificarlas.
5. Ningún otro campo de `meta` cambia de significado.

### 2. Completitud (`ingest/completeness.py`, función pura, sin E/S)
```python
class Completeness(NamedTuple):
    state: str                 # "complete" | "awaiting_end" | "end_unverified" | "unreadable"
    reasons: tuple[str, ...]   # motivos legibles en español

def assess(meta: dict) -> Completeness
```
- `unreadable`: no (`header_ok` y `parse_complete`). Motivo: el primer error de `meta["errors"]` si existe.
- `complete`: utilizable y `end_confirmed`.
- `awaiting_end`: utilizable y `postgame_status == "absent"`.
- `end_unverified`: utilizable en cualquier otro caso (postgame ilegible, o presente con `world_time` distinto de la duración).
- Tolera claves ausentes (valen falso/`"absent"`); nunca lanza por un `meta` incompleto.

### 3. Estabilidad (`ingest/completeness.py`, pura)
```python
def is_stable(observations, now: float, settle_s: float = 30.0, min_observations: int = 2) -> bool
```
`observations`: secuencia ordenada de `(t, size, mtime_ns)`, con `t` en segundos. Se toma el **tramo final** de observaciones consecutivas con el mismo `(size, mtime_ns)`; es estable si ese tramo tiene al menos `min_observations`, `size > 0` y `now - t_primera_del_tramo >= settle_s`. Una lista vacía, un cambio de tamaño o de `mtime_ns` en la última observación, o un `now` anterior al inicio del tramo dan falso.

### 4. Instantánea verificada (`ingest/snapshot.py`)
```python
class ChangedWhileReading(OSError): ...
class Snapshot(NamedTuple):
    path: Path; sha256: str; size: int; mtime_ns: int

def snapshot_stable(src, dst_dir, chunk: int = 1 << 20) -> Snapshot
```
- Lee `src` solo en `rb`; toma `stat` antes y después; calcula el SHA-256 mientras copia a un temporal `.part` dentro de `dst_dir` (que se crea si falta).
- Si `(size, mtime_ns)` cambian entre ambos `stat`, o los bytes copiados no igualan el tamaño inicial, borra el temporal y lanza `ChangedWhileReading`.
- Destino final `dst_dir/<sha256>.aoe2record`, con `os.replace`. Si ya existe con el mismo contenido (mismo tamaño y hash), lo reutiliza y borra el temporal; si existe con otro contenido, lanza `FileExistsError` (nunca sobrescribe).
- Ante **cualquier** excepción no queda ningún `.part` ni destino a medias. Los `OSError` de lectura (archivo bloqueado, inexistente) se propagan sin envolverlos: el llamador reintentará.

## Criterios de aceptación (pruebas)
Todas sintéticas, sin grabaciones privadas y sin red.

Postgame (`tests/test_poc.py` añadido o `tests/test_completeness.py`):
1. Bloque postgame de identificador desconocido → `usable=True`, `parse_complete=True`, `end_confirmed=False`, `postgame_status="unreadable"`, `postgame_error` no vacío, una entrada de `errors` que empieza por `postgame:`, número de eventos intacto, modo `desconocido`, sin ganador ni rating.
2. Bloque conocido sin interpretar (`RuntimeError`) y postgame cortado (`EOFError`): igual que el caso 1.
3. Fallo en una operación **no** postgame: `parse_complete=False` y `usable=False` (sin regresión).
4. Cuerpo sin postgame: `postgame_status="absent"`, `end_confirmed=False`, `usable=True`.
5. Postgame correcto con `world_time` igual a la duración: `"ok"` y `end_confirmed=True`; con `world_time` distinto: `"ok"` y `end_confirmed=False`.
6. Todas las pruebas existentes de `ModeTests` pasan **sin modificarlas**.

`assess`:
7. Los cuatro estados con sus motivos; un `meta` vacío da `unreadable` sin lanzar; `awaiting_end` y `end_unverified` no se confunden.

`is_stable`:
8. Lista vacía; una sola observación; dos iguales con menos de `settle_s`; dos iguales con `settle_s` cumplido; cambio de tamaño en la última; cambio de `mtime_ns` con el mismo tamaño; `size == 0`; reloj que retrocede (`now` anterior al tramo); un tramo estable precedido de cambios.

`snapshot_stable`:
9. Copia correcta: hash, tamaño y contenido iguales; el original queda con el mismo hash, tamaño y `mtime_ns` y no se abrió para escritura.
10. Cambio simultáneo del origen (provócalo, por ejemplo, desde un `mock` que modifique el archivo durante la lectura): `ChangedWhileReading`, sin `.part` ni destino.
11. Destino existente con el mismo contenido: se reutiliza; con otro contenido (créalo tú antes: un archivo llamado `<sha256>.aoe2record` con contenido distinto): `FileExistsError`, el preexistente intacto y sin `.part`.
12. Origen inexistente o ilegible: `OSError` propagado y nada creado.

Generales:
13. Suite completa en verde (solo se omiten las pruebas que requieren grabaciones privadas); sin dependencias nuevas; Pyright sin diagnósticos nuevos frente a la base (archivos nuevos sin errores).
14. `git diff` limitado a los archivos permitidos; ningún cambio en el resultado de `metrics/`, ni en la estructura de las tablas.

## Pruebas
Con `PYTHONPATH=src`: `..\rts-performance-lab\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests`
Tipos: `pyright --pythonpath ..\rts-performance-lab\.venv\Scripts\python.exe`

## Prohibido
Commits, instalar dependencias, subagentes, leer datos privados, tocar archivos fuera de la lista, mejoras no pedidas, conectar estas piezas a `service` o a la UI.

## Informa
Cambios por archivo según estos criterios, pruebas y resultados, lo no verificado, cómo distinguiste la operación postgame y desviaciones.

## Auditoría de Claude (después, no la hace Codex)
Diff contra esta especificación; suite completa y Pyright; y, **con permiso del usuario en ese momento**, comparar en memoria (sin guardar nada) los eventos y las tablas de las grabaciones locales antes y después del cambio para demostrar que no varían.

## Reversión
Un único commit sobre la rama de la fase. Sin cambios de esquema ni de datos; los campos nuevos de `meta` son aditivos. `git revert` restaura el comportamiento anterior.

## Resultado y auditoría (2026-12-09)
Ejecutado por Codex `gpt-6.2-sol`, esfuerzo `high`, con preflight completo, en `codex/e1-cierre-partida` (sin commit; no integrado).
- **Archivos:** solo los siete permitidos (`events/parse.py`, `ingest/completeness.py`, `ingest/snapshot.py`, `tests/test_poc.py`, `tests/test_completeness.py`, `tests/test_snapshot.py`, `ARCHITECTURE.md`).
- **Pruebas:** suite completa 125 OK, 5 omitidas (requieren grabaciones privadas); `ModeTests` sin modificar. Pyright: 102 diagnósticos, igual que la base; cero en los archivos nuevos. Verificado de forma independiente por Claude.
- **Comparación con grabaciones reales (autorizada el 2026-12-09; solo lectura en memoria, dos procesos):** 14 grabaciones, 45.673 eventos. Eventos, jugadores, postgame, chat, tablas y calibración **idénticos** antes y después de E1; `meta` idéntico salvo los campos nuevos y `parse_seconds` (tiempo de ejecución). Las 14 son `complete`. Originales y resultados guardados sin cambios (hash del conjunto igual antes y después).
- **Casos sobre bytes reales (copias truncadas en carpeta temporal):** archivo completo → `complete`; cortado 20 B dentro del postgame → `end_unverified`; cortes en mitad del cuerpo o la cabecera → `unreadable`. `awaiting_end` exige un corte justo en un límite de operación (no se produce con cortes arbitrarios); aparece en una grabación real de SAGE sin postgame (`research/sage_s2a.md`).
- **E1b (`docs/tasks/e1b_proteccion_service.md`):** protección en `service.py` implementada por Codex `gpt-6-luna` medium. Suite 133 OK (5 omitidas), Pyright 100 (base 102). En real: 14/14 `ok` con tablas idénticas a los resultados guardados (la única diferencia es un resultado antiguo de esquema 2, corregido a propósito en el esquema 3); variantes truncadas → `final_no_verificado` (con error conservado y copia en `raw`) y `no_usable`.
- **Suite en el repositorio principal (con `assets/` y datos reales locales):** 133 pruebas, 2 fallos de la UI (`test_history_chart_filters_duels_and_uses_ascending_dates` y `test_global_team_selection_limits_build_columns_and_survives_navigation`). **Preexistentes:** fallan igual con el código anterior a E1 (`75d51f2`) en el mismo entorno; dependen de tener iconos y datos reales locales (en un checkout limpio pasan las 133). Cerrar UI.2 se validó en el worktree, no aquí. Pendiente: volver esas dos pruebas herméticas (laboratorio Streamlit; baja prioridad).
