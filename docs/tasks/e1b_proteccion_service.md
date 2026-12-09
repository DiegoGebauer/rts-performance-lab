# Tarea E1b: protección mínima en `service.py` (sin final confirmado no es un análisis válido)

Delegado por Claude. **Aprobación del usuario: APROBADA el 2026-12-09** (protección mínima en `service.py` con pruebas específicas; estados diferenciados; sin eliminar información ni ocultar errores). Si esta línea dice PENDIENTE, no modifiques nada y dilo.

Modelo: `gpt-6-luna`, esfuerzo `medium`. Rama: `codex/e1-cierre-partida` (continúa E1; **no hagas commit**). Contexto: `docs/tasks/e1_cierre_partida.md` (E1, ya implementado en esta rama) y `docs/plan_motor_datos.md`.

## Objetivo
Que `service.analyze` solo marque `status="ok"` (análisis válido que alimenta historial y métricas) cuando el final de la partida está **confirmado**, y que distinga y **conserve** tres casos que hoy se confunden o se guardan como válidos: grabación **incompleta**, grabación con final **no verificable** y grabación **ilegible**.

## Archivos que puedes modificar (y ningún otro)
- `src/rtslab/service.py`.
- `src/rtslab/ui/data.py`: solo `match_label` y una función auxiliar nueva de texto de estado (ver requisito 4).
- `src/rtslab/ui/app.py`: solo los dos mensajes que hoy tratan `status != "ok"` (el aviso tras analizar y el error al abrir una partida no válida).
- `tests/test_service.py` y `tests/test_ui.py`: **solo añadir** pruebas; no cambies ni borres las existentes.

## Fuera de alcance
Todo lo demás. En particular `events/`, `ingest/` (E1 ya está hecho: **no lo modifiques**), `metrics/`, `storage/`, `knowledge/`, `config.py`, `cli.py`, el cálculo de métricas, el formato de las tablas, el historial (`history_frame` sigue mostrando solo `ok`), reescribir resultados ya guardados, migraciones y dependencias. No hay datos reales: todas las pruebas son sintéticas.

## Requisitos
1. **Clasificación.** En `analyze`, tras `parse_replay`, llama a `assess(meta)` (`rtslab.ingest.completeness`). Mapa de estados:

   | `assess().state` | `status` guardado | Significado |
   |---|---|---|
   | `complete` | `"ok"` | final confirmado |
   | `awaiting_end` | `"incompleta"` | grabación incompleta: cuerpo legible, sin postgame (puede seguir escribiéndose o haber terminado de forma anómala) |
   | `end_unverified` | `"final_no_verificado"` | final que no se puede verificar: postgame ilegible o su tiempo no coincide con la duración |
   | `unreadable` | `"no_usable"` (valor actual) | cabecera o cuerpo no interpretables |

2. **Qué se guarda en cada caso (no se elimina información ni se ocultan errores):**
   - Todos los casos guardan el resultado con `meta` íntegro (incluye `errors`, `postgame_status`, `postgame_error`), `players`, `file`, `sha256`, `size`, fechas y versión.
   - Campo nuevo de primer nivel `completeness = {"state": <str de assess>, "reasons": [<str>, ...]}` en **todos** los resultados nuevos (también `ok`).
   - Solo `ok` calcula `tables`, `calibration`, `action_counts`, `activity` y `timeline_extra`. Los otros tres dejan `tables={}`, `action_counts=[]`, `activity=[]`, `calibration=None` (como `no_usable` hoy); **no llames a `compute`** en ellos.
   - Copia verificada a `data/raw` (`I.ingest`): para `ok` y `final_no_verificado` (el archivo está entero y podrá reanalizarse cuando el parser entienda su postgame); **no** para `incompleta` ni `no_usable` (comportamiento actual de `no_usable`; una grabación incompleta puede seguir cambiando).
3. **Versión de esquema.** `RESULT_SCHEMA = 4`, con el comentario de qué cambia (`ok` exige final confirmado; nuevos estados; campo `completeness`). Los resultados ya guardados (esquema ≤ 3) **no se tocan ni se releen de otra forma**: se siguen leyendo igual.
4. **Interfaz mínima (laboratorio Streamlit, sin funciones nuevas):**
   - En `ui/data.py`, función `status_note(res) -> str` que devuelva un texto en español distinto por estado, que incluya los motivos (`completeness.reasons`) y los errores de `meta["errors"]` sin recortarlos de forma que se pierdan, por ejemplo: «Grabación incompleta: no se encontró el final de la partida…», «Final no verificado: …», «Partida no utilizable: …». Para resultados antiguos sin `completeness`, devuelve el texto genérico actual.
   - `match_label` añade, igual que hoy para `no_usable`, una marca breve por estado: `incompleta` → «Grabación incompleta», `final_no_verificado` → «Final no verificado» (`no_usable` y `resultado_ilegible` no cambian).
   - En `ui/app.py`, el aviso tras analizar y el error al abrir una partida no válida usan `status_note` en lugar del texto genérico. Mantén `st.warning` tras analizar y `st.error` al abrir.
5. **Dedupe y `force`.** Sin cambios de semántica: mismo SHA-256 → `"duplicado"` salvo `force=True`; `reanalyze` pasa por las mismas reglas.
6. **No cambies la firma pública** de `analyze`, `import_raw`, `reanalyze` ni el significado de `"nuevo"`/`"duplicado"`.

## Criterios de aceptación (pruebas añadidas)
Sintéticas; usa `mock.patch.object(service, "parse_replay", ...)` para devolver resultados del parser con el `meta` deseado y `mock.patch.object(service, "compute", ...)` para devolver tablas mínimas (comprueba que **no** se llama en los estados no `ok`). Un archivo temporal con bytes cualesquiera sirve de origen.
1. `complete` → `status="ok"`, `completeness.state="complete"`, tablas presentes, copia en `data/raw` con el mismo SHA-256 y entrada en el manifiesto.
2. `awaiting_end` → `status="incompleta"`, `tables={}`, `compute` no llamado, **sin** copia en `data/raw`, `meta["errors"]` y `completeness.reasons` conservados en el JSON guardado, aparece en `storage.results.history` con ese estado.
3. `end_unverified` por postgame ilegible → `status="final_no_verificado"`, `meta["postgame_error"]` y el error `postgame:` conservados, copia en `data/raw` idéntica al origen (mismo hash), `compute` no llamado.
4. `end_unverified` por `world_time` distinto de la duración (postgame legible) → mismo estado, motivo distinto del caso 3.
5. `unreadable` → `status="no_usable"` sin cambios de comportamiento respecto a hoy (las pruebas existentes lo cubren y siguen pasando); `completeness.state="unreadable"`.
6. Los cuatro estados dan cuatro `status` distintos y textos de `status_note` distintos; ninguno devuelve texto vacío.
7. Mismo archivo dos veces → `"duplicado"` y el resultado almacenado; con `force=True` se recalcula con las mismas reglas.
8. Un resultado antiguo (esquema 3, `status="ok"`, sin `completeness`) se carga con `S.load`, aparece en `history_frame` y `status_note` no falla.
9. `history_frame` no incluye `incompleta`, `final_no_verificado` ni `no_usable`; `match_label` de los dos nuevos estados contiene su marca.
10. Todas las pruebas existentes pasan **sin modificarlas**; ningún dato real; Pyright sin diagnósticos nuevos frente a la base (102).

## Pruebas
Con `PYTHONPATH=src`: `..\rts-performance-lab\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests`
Tipos: `pyright --pythonpath ..\rts-performance-lab\.venv\Scripts\python.exe`

## Prohibido
Commits, instalar dependencias, subagentes, leer datos privados, tocar archivos fuera de la lista, mejoras no pedidas, cambiar E1, reescribir resultados guardados.

## Informa
Cambios por archivo, pruebas y resultados, lo no verificado y desviaciones.

## Reversión
Revertir el commit restaura `status="ok" if usable`. Los campos y estados nuevos son aditivos; los lectores que solo comprueban `status != "ok"` los tratan como no válidos.
