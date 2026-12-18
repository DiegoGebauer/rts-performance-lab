Delegado por Claude. Plan aprobado por el usuario el 2026-12-19: este encargo es el plan, ejecútalo directamente.
Nivel: Research & Critical. Modelo y esfuerzo: gpt-6.2-sol medium. **REVISIÓN INDEPENDIENTE DE SOLO LECTURA.**

## Objetivo
Revisar de forma independiente los cambios sin confirmar del worktree (Security Hardening 1, implementados por otro modelo) y decir si son correctos, suficientes y seguros. Tú no implementas.

## Alcance y restricciones
- **No modifiques, crees ni borres ningún archivo** (ni siquiera de pruebas ni temporales dentro del worktree); no ejecutes `git add/stash/checkout/commit`. Solo lectura: `git diff`, `git status`, lectura de código y de pruebas.
- Puedes ejecutar únicamente: la prueba nueva (`<repo principal>\.venv-web\Scripts\python.exe -X utf8 -m unittest api.tests.test_security_hardening -v` con PYTHONPATH=src, desde el worktree) y, si necesitas demostrar un fallo, pruebas mínimas en memoria (`python -c`), nunca archivos nuevos. No relances la suite completa de la API ni el núcleo (ya pasaron: 110 correctas, 5 omitidas).
- No leas `data/`, grabaciones, `config.local.toml` ni datos privados. No uses red. Sin subagentes.
- Archivos cambiados: `api/analysis_child.py`, `api/sandbox.py`, `api/validation.py`, `api/main.py`, `api/worker.py`, `run_web.bat`, `api/tests/test_security_hardening.py` (nuevo). El contrato (`api/openapi.json`, `api/schemas.py`, `api/errors.py`), `src/` y `web/` no deben cambiar.
- Contexto de diseño: `docs/tasks/security_hardening_1.md` (encargo original, hipótesis H1 a H5 y requisitos).

## Qué comprobar
1. **Carrera de limpieza en `POST /api/uploads`** (`api/main.py`, cierre `validate_and_queue`, `handoff`, `started`, `cancelled`): ¿hay algún estado (cancelación antes de lanzar el hilo, durante `validate_header`, entre la comprobación y `create_job`, tras `create_job`, excepción en cualquier punto) en que el archivo quede huérfano, se borre un archivo de un trabajo retenido, o se borre dos veces con efecto? ¿La captura `except Exception → analysis_failed` oculta un `HTTPException` u otra excepción que antes tenía otro estado? ¿Se pierde diagnóstico sin necesidad (propón un único registro de texto fijo, sin datos, si procede)?
2. **POSIX** (`api/analysis_child.py`, `api/sandbox.py`): `RLIMIT_CORE=0`, `RLIMIT_CPU = ceil(timeout)` con mínimo del límite heredado: ¿puede un análisis legítimo (sobre todo motores y reintentos, `timeout` de 30 y 60 s) morir por CPU antes que por el reloj y convertirse en un fallo con reintento en vez de `analysis_timeout`? `PR_SET_PDEATHSIG` con `ctypes`: la señal se asocia al **hilo** del padre que lanzó el hijo (aquí el hilo del worker): ¿es un riesgo real (el hijo muere con el hilo, no con el proceso) y está bien documentado en el código? ¿El control de `getppid` es correcto en contenedores, con `start_new_session` y con el padre ya fallecido? ¿El cambio de argv del hijo rompe la ruta de `stub` o de `--engine`?
3. **Recepción** (`api/validation.py`): la regla `received - upload.size > MULTIPART_OVERHEAD` y la igualdad `Content-Length == bytes recibidos`: ¿rechazan alguna subida legítima (navegadores reales: Chrome, Firefox, Safari; nombre de archivo largo o con caracteres no ASCII; sin `Content-Length`; cuerpo troceado) o dejan pasar abuso? ¿Cabeceras `Content-Length` duplicadas o con signo, espacios, ceros a la izquierda?
4. **Privacidad:** ¿queda algún camino por el que el nombre del archivo, rutas locales, nombres de jugador o texto de una excepción lleguen a un log, una respuesta o una traza? `discard_upload` registra un aviso: ¿sin datos? `run_web.bat --no-access-log`: ¿hay otros lanzadores de uvicorn (`*.bat`, `api/README.md`, `iniciar_alpha.bat`) con la misma brecha?
5. **Pruebas** (`api/tests/test_security_hardening.py`): ¿cada una falla de verdad sin su corrección (razona qué línea revierte cada una) y no es tautológica o dependiente del orden o de la plataforma? ¿Algún mock oculta el comportamiento real? ¿Faltan casos importantes (por ejemplo cancelar entre `validate_header` y `create_job`, o `prctl` fallido)?
6. **Controles que ya existían y no se han debilitado** (límite de subida, cabecera de 64 MiB, Job Object, memoria, salida, barrido).

## Informe (conciso, en español)
Para cada punto: veredicto (correcto / defecto / riesgo residual), severidad (alta, media, baja), evidencia (archivo:línea o prueba) y la corrección mínima propuesta. Separa **defectos que deben corregirse antes de publicar** de **riesgos residuales aceptables**. No repitas lo que ya está bien. Indica lo que no pudiste comprobar (Linux).
Autorizaciones: solo lectura. Prohibido: commits, instalar dependencias, subagentes, leer datos privados, escribir archivos.
