Delegado por Claude. Plan aprobado por el usuario el 2026-12-19: este encargo es el plan, implementa directamente.
Nivel: Research & Critical (ronda única de corrección tras revisión independiente). Modelo y esfuerzo: gpt-6.3-astra medium.
Skills: aoe2-data-validation (solo su regla de datos privados).

## Contexto
El worktree ya contiene Security Hardening 1 sin confirmar (`docs/tasks/security_hardening_1.md`; archivos: `api/analysis_child.py`, `api/sandbox.py`, `api/validation.py`, `api/main.py`, `api/worker.py`, `run_web.bat`, `api/tests/test_security_hardening.py`). Una revisión independiente de solo lectura encontró los defectos siguientes. **Parte del estado actual del worktree; no lo reviertas ni descartes nada.**

## Defectos a corregir (cada uno con prueba de regresión que falle sin la corrección)
1. **Límite de CPU mal clasificado (media).** En `restrict_child` el límite blando y el duro de `RLIMIT_CPU` son iguales a `ceil(timeout)`. Una salida por CPU puede llegar antes que el vencimiento de pared (límite heredado menor, varios hilos, o en el mismo ciclo de sondeo) y hoy acaba como `analysis_failed` con reintento (análisis principal) o `engine_error` (motores). Corrección: el límite blando de CPU debe dejar un margen razonable sobre el plazo de pared (el reloj de pared sigue siendo el control normal) y el duro un poco más; se sigue respetando un límite heredado más restrictivo; y una terminación por `SIGXCPU` (y su señal de `SIGKILL` por límite duro, si es distinguible) debe clasificarse como `analysis_timeout`/`engine_timeout`, **sin reintento** (comprueba cómo trata `Worker.process` el reintento y reutiliza el camino de `ApiError("analysis_timeout")`). Prueba de clasificación y de ausencia de reintento, ejecutable en Windows con simulación (el estado de salida de un proceso simulado).
2. **Volcados (media).** `RLIMIT_CORE=0` no basta si `core_pattern` canaliza el volcado a un programa. Añade `PR_SET_DUMPABLE=0` (`prctl`, Linux, comprobando el resultado y fallando de forma cerrada como con `PDEATHSIG`) antes de abrir la grabación. Prueba con `ctypes` simulado.
3. **Datos en registros y trazas (media).**
   a. El parser multipart (`python_multipart`) emite avisos de `logging` con bytes de la entrada antes de que el endpoint capture el error (confirmado en memoria con un delimitador sintético). Silencia los registros de ese parser durante la recepción (o globalmente en `api/validation.py` con un nivel que los desactive, sin tocar el registro del resto de la aplicación) y prueba, capturando `logging`, que un cuerpo sintético con delimitador inválido no escribe nada del contenido.
   b. Si al reiniciar un archivo sigue bloqueado, `sweep()` (`api/worker.py`, llamado desde el `lifespan` de `api/main.py`) puede propagar un `PermissionError` con la ruta a la traza de arranque. Conserva el fallo de arranque (no lo ocultes) pero con un mensaje fijo sin rutas (`raise RuntimeError("No se pudo limpiar el almacenamiento temporal.") from None` o equivalente) y prueba.
4. **Menores (hazlos en esta misma ronda):**
   a. En `upload` (`api/main.py`), `except Exception → analysis_failed` no deja diagnóstico: añade un único `LOGGER.error("Falló la preparación de una subida.")` de texto fijo, sin datos ni traza (no uses `exc_info`). Mantén el manejo de `ApiError`.
   b. Documenta en un comentario de `api/analysis_child.py` que `PR_SET_PDEATHSIG` se asocia al hilo que lanzó el hijo (el del worker) y por qué es aceptable (permanece vivo mientras espera al hijo; el cierre hace `join`).
   c. En las pruebas de cancelación de `api/tests/test_security_hardening.py`: sustituye la espera por tiempo por sincronización explícita (eventos) y añade los dos casos que faltan: cancelación antes de que arranque el hilo de `validate_and_queue` y cancelación entre el último control y `create_job` (el archivo queda en el estado correcto: borrado si no se creó el trabajo, conservado si se creó).

## Archivos que puedes modificar
Los mismos del encargo original (sin ampliar): `api/validation.py`, `api/main.py`, `api/sandbox.py`, `api/analysis_child.py`, `api/windows_job.py`, `api/worker.py`, `api/settings.py`, `run_web.bat` y `api/tests/test_security_hardening.py`. 
## Fuera de alcance
`src/`, `web/`, `api/openapi.json`, `api/schemas.py`, `api/errors.py` (códigos y contrato sin cambios), dependencias, CI, documentación, cuotas de trabajos (H3), autenticación, infraestructura. No debilites ni omitas pruebas o protecciones existentes. Sin datos privados ni `RTSLAB_ALLOW_PRIVATE_RECORDINGS`; solo fixtures sintéticos.

## Criterios de aceptación
- Cada defecto 1 a 3 corregido con una prueba que falla sin la corrección; 4a–4c hechos.
- Suite completa de la API sin fallos nuevos (antes: 110 correctas, 5 omitidas), Pyright sin errores en los archivos cambiados, `git diff --check` limpio y sin diff en los archivos fuera de alcance.
## Pruebas
Con PYTHONPATH=src desde el worktree: `<repo principal>\.venv-web\Scripts\python.exe -X utf8 -m unittest api.tests.test_security_hardening -v` durante el desarrollo y, al cierre, `discover -s api/tests -t .`. Tipos: `pyright --pythonpath <repo principal>\.venv-web\Scripts\python.exe` sobre los archivos cambiados.
Autorizaciones: solo las de este encargo; sin commits.
Prohibido: commits, instalar dependencias, subagentes, leer datos privados, servicios externos.
Informa: cambios por archivo, pruebas y resultados, lo no verificado (Linux) y desviaciones.
