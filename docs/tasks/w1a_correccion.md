Delegado por Claude. **Plan aprobado por el usuario el 2026-12-09** (W1; esta es la única ronda de correcciones de la auditoría de W1-API). Contexto: `docs/tasks/w1a_api.md`. Modelo `gpt-6.2-sol`, esfuerzo `medium`, rama `codex/w1-api` (mismo worktree; lo ya entregado de `api/` está **sin preparar** en Git: edítalo en su sitio). Lee `AGENTS.md`.

## Hallazgos de la auditoría (medidos por Claude)
1. **Un tiempo máximo agotado se informa como `analysis_failed` y se reintenta.** Con `analysis_timeout_s=0.05` y una grabación pública real, `run_analysis` lanza bien `ApiError("analysis_timeout")`, pero en el worker el `TemporaryDirectory` no se puede borrar (el subproceso terminado aún retiene su directorio de trabajo como cwd en Windows), la excepción de limpieza **sustituye** al `ApiError`, el `except Exception` lo trata como fallo inesperado y reintenta; el segundo intento repite y acaba en `analysis_failed`. Además `test_timeout_terminates_windows_job_tree` es **intermitente**: falla con un `analysis-xxxx` sobrante en `tmp/` (1 de 3 ejecuciones del auditor).
2. **El límite de cabecera descomprimida por defecto (16 MiB) es demasiado ajustado.** Cabeceras reales de partidas de 8 jugadores descomprimen hasta **14,9 MiB**. Debe ser **64 MiB** (`Settings.max_header_inflated_bytes`; cambia también el texto del README si lo menciona). La protección sigue siendo el tope más el subproceso con memoria limitada.

## Qué corregir (solo `api/**`)
1. **Terminación determinista.** Tras `job.close()` (kill-on-close) y `process.wait()`, `run_analysis` debe **esperar a que el Job Object no tenga procesos activos** antes de volver: `QueryInformationJobObject` con `JobObjectBasicAccountingInformation` (`ActiveProcesses == 0`), con sondeo corto y tope de 5 s. Si el tope vence, no es un error del análisis: se continúa.
2. **La limpieza nunca sustituye al resultado.** En `Worker.process`, el directorio temporal se crea con `ignore_cleanup_errors=True` (o equivalente) y un intento acotado de reintento al borrar; si no se puede borrar, queda para el barrido de arranque (`sweep`), **sin** alterar el `ApiError` original ni provocar reintento. Los errores de limpieza no pueden convertirse en `analysis_failed`.
3. Subir el límite por defecto a 64 MiB y actualizar README y cualquier prueba que dependa del valor (la prueba de bomba debe seguir usando una bomba que supere el tope vigente).
4. Regenerar `api/openapi.json` si cambia algo (debe seguir siendo determinista).

## Pruebas nuevas o ajustadas
- Con el ejecutor real (`run_analysis`) y un timeout muy bajo sobre una grabación sintética válida: el trabajo termina `failed` con `analysis_timeout`, **`attempts == 1`**, sin reintento y con `tmp/` vacío o limpiable por `sweep`. Repítelo en bucle (≥ 5 iteraciones) en una misma prueba para cazar la carrera.
- `test_timeout_terminates_windows_job_tree` debe pasar **10 ejecuciones consecutivas** (indícalo en el informe).
- Una prueba en la que la limpieza del temporal falla (simúlalo) y aun así el trabajo conserva su `ApiError` original.
- Las pruebas anteriores siguen en verde; las del núcleo (`tests/`) no cambian; Pyright sin diagnósticos en `api/`.

## Comandos
`PYTHONPATH=src;. <repo principal>\.venv-web\Scripts\python.exe -X utf8 -m unittest discover -s api/tests -t .` · núcleo: `PYTHONPATH=src <repo principal>\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests` · `pyright --pythonpath <venv-web python> api`.

## Alcance y prohibido
Solo `api/**`. No toques `src/`, `tests/`, `web/`, `docs/`, `scripts/`, `requirements*.lock`, `package*.json`. Sin commits, sin instalar nada, sin subagentes, sin leer `data/` ni datos privados, sin grabaciones reales, sin red. Si algo exige salir de alcance, detente e informa.

## Informa
Cambios por archivo, pruebas y resultados (incluidas las 10 ejecuciones consecutivas), lo no verificado y desviaciones.
