Delegado por Claude. Plan aprobado por el usuario el 2026-12-19: este encargo es el plan, implementa directamente.
Nivel: Research & Critical (seguridad del procesamiento de archivos no confiables). Modelo y esfuerzo: gpt-6.3-astra medium.
Skills: aoe2-data-validation (solo su regla de datos privados; no se usan grabaciones).

## Objetivo
Auditar y endurecer la recepción y el procesamiento de grabaciones no confiables de la API local, con correcciones defensivas acotadas, antes de una beta privada. **Reuse Before Build:** el diseño ya tiene límites de subida y cabecera (`api/validation.py`), subproceso con Job Object en Windows y `rlimit` en POSIX (`api/sandbox.py`, `api/analysis_child.py`, `api/windows_job.py`), barrido de temporales (`api/worker.py`) y pruebas (`api/tests/test_api.py`: subidas inválidas y troceadas, límite de cabecera, timeout y memoria con proceso real, limpieza, salida excesiva). No los reescribas ni dupliques sus pruebas: léelos y amplía lo que falte.

## Qué revisar (cuatro áreas)
1. **Recepción:** límites efectivos de tamaño (Content-Length, troceado, sobrecarga multipart), validación de formato y contenido, nombres y rutas (el nombre nunca debe llegar a una ruta, a un log ni a una respuesta), archivos inválidos, vacíos, truncados, cancelados o con desconexión.
2. **Procesamiento:** límites de descompresión (cabecera ya acotada: comprueba si el hijo vuelve a descomprimir sin cota y qué la limita), memoria y tiempo, aislamiento del subproceso, diferencias Windows/Linux, liberación de recursos ante errores y timeouts.
3. **Privacidad:** temporales eliminados en TODOS los estados (subida rechazada, cancelada, cabecera inválida, duplicado, análisis correcto, fallido, reintento, timeout, memoria, salida excesiva, parada del servidor, reinicio con restos); contenido sensible en logs, excepciones y respuestas de la API (nombres de jugador, nombre de archivo, rutas locales, texto de excepciones); registros de acceso del servidor (`run_web.bat` no pasa `--no-access-log` y `api/README.md` sí).
4. **Validación:** solo fixtures sintéticos.

## Hipótesis a CONFIRMAR o descartar con evidencia (prueba o lectura de código citada)
- H1 (POSIX): el hijo no fija `RLIMIT_CORE` (un volcado de memoria con datos de la grabación podría quedar en disco) ni `RLIMIT_CPU`.
- H2 (POSIX): si el proceso padre muere, el hijo (sesión propia) sigue vivo sin límite de pared; en Windows `LIMIT_KILL_ON_CLOSE` ya lo cubre. Evalúa `RLIMIT_CPU` y, solo si es sencillo y seguro con hilos, `PR_SET_PDEATHSIG` desde el propio hijo (stdlib `ctypes`, sin `preexec_fn`).
- H3: no hay tope de trabajos en cola ni de subidas simultáneas (agotamiento de disco). **No lo corrijas** si exige un código de error o un estado HTTP nuevos (cambia el contrato): descríbelo con una propuesta.
- H4: en Windows, `source.unlink` en el `finally` de `POST /api/uploads` puede fallar con `PermissionError` si `validate_header` sigue leyendo tras una cancelación, y el archivo queda hasta el siguiente barrido. Comprueba si el barrido lo recoge y si hay un camino más robusto.
- H5: otros estados de limpieza o fugas de información que encuentres. Cada deficiencia confirmada necesita primero una prueba de regresión sintética que falle sin la corrección.

## Archivos que puedes modificar
`api/validation.py`, `api/main.py`, `api/sandbox.py`, `api/analysis_child.py`, `api/windows_job.py`, `api/worker.py`, `api/settings.py` (solo validaciones de valores; sin variables de entorno nuevas), `run_web.bat` (solo `--no-access-log` si confirmas la brecha) y pruebas nuevas en `api/tests/test_security_hardening.py` (archivo nuevo; puedes añadir pruebas en `api/tests/test_api.py` solo si es indispensable, sin modificar las existentes).
## Fuera de alcance (no tocar)
`src/` (parser, métricas, motores, Capability Gates), `web/`, `api/openapi.json`, `api/schemas.py` y `api/errors.py` (el contrato de la API y sus códigos de error no cambian), dependencias, CI, documentación (la actualiza Claude), autenticación, infraestructura, despliegue, cambios visuales, servicios externos. No elimines, omitas ni debilites pruebas ni protecciones existentes. No definas `RTSLAB_ALLOW_PRIVATE_RECORDINGS`, no leas `data/`, grabaciones ni `config.local.toml`: usa solo bytes sintéticos construidos en las pruebas y carpetas temporales.

## Requisitos
- Correcciones defensivas mínimas y verificables; compatibles con Windows y Linux (Python 3.13). Linux no se puede ejecutar aquí: las pruebas de lo específico de POSIX deben poder ejecutarse en Windows con `sys.modules`/`mock` (p. ej. simulando `resource` y comprobando las llamadas a `setrlimit`) y, además, correr de verdad en Linux cuando proceda; di en el informe qué quedó sin comprobar.
- Sin dependencias ni cambios de arquitectura. Respuestas de error y logs sin datos sensibles.
- Informe en tres columnas: **controles implementados** (ya existían o los añades), **comprobados** (con la prueba que lo demuestra) y **pendientes de validación** (qué falta y cómo comprobarlo), más una tabla de estados de limpieza de temporales con su evidencia.

## Criterios de aceptación
- Cada deficiencia confirmada tiene corrección y prueba de regresión que falla sin ella; las hipótesis descartadas, la razón.
- API completa: `api.tests` sin fallos nuevos (`.venv-web`), núcleo sin errores nuevos si tocas algo que lo afecte, Pyright sin errores nuevos en los archivos cambiados.
- `git diff` sin cambios en `api/openapi.json`, `api/schemas.py`, `api/errors.py`, `src/`, `web/`.

## Pruebas
Con PYTHONPATH=src desde el worktree, `<repo principal>\.venv-web\Scripts\python.exe -X utf8 -m unittest discover -s api/tests -t .` (suite de la API, obligatoria al cierre) y la prueba nueva por separado durante el desarrollo. Tipos: `pyright --pythonpath <repo principal>\.venv-web\Scripts\python.exe` sobre los archivos que cambies. Nunca en el repositorio principal.
Autorizaciones: solo las de este encargo; sin commits.
Prohibido: commits, instalar dependencias, subagentes, leer datos privados, definir RTSLAB_ALLOW_PRIVATE_RECORDINGS, llamar a servicios externos.
Informa: cambios por archivo, hallazgos (confirmados y descartados con evidencia), pruebas y resultados, lo no verificado y desviaciones.

## Resultado
Implementado por Codex (`gpt-6.3-astra` medium, efectivo medium; 1 ejecución más 1 ronda de corrección) y revisado de forma independiente por Codex (`gpt-6.2-sol` medium, solo lectura, worktree sin cambios antes y después). Contrato (`openapi.json`, `schemas.py`, `errors.py`), `src/`, `web/`, dependencias y Capability Gates sin cambios. API: 113 correctas y 5 omitidas en Windows (cuatro de paridad por falta de pandas y la prueba real de Linux); Pyright sin errores.

**Hipótesis.** H1 (sin `RLIMIT_CORE` ni `RLIMIT_CPU` en POSIX), H2 (el hijo sobrevive al servidor en POSIX), H4 (borrado de la subida bloqueado en Windows tras una cancelación) y H5 (registro de acceso en `run_web.bat`) confirmadas y corregidas con prueba de regresión. H3 (sin tope global de trabajos ni de subidas simultáneas) confirmada y **no corregida**: exige un código de error y un estado HTTP nuevos (cambio de contrato). La segunda descompresión de la cabecera (`src/rtslab/ingest/header.py`) no tiene cota propia; la limitan la validación previa de 64 MiB y los límites del subproceso, y no se tocó el parser.

**Defectos hallados por la revisión independiente, corregidos en la ronda única:** límite de CPU que podía clasificarse como fallo con reintento en vez de `analysis_timeout`; volcados canalizados por `core_pattern` que eludían `RLIMIT_CORE`; avisos del parser multipart con bytes de la entrada y fallo de arranque con ruta. Menores: aviso fijo ante fallos inesperados de subida, comentario sobre `PDEATHSIG` y pruebas de cancelación sincronizadas con casos nuevos.

**Controles.** Implementados y comprobados (prueba sintética): límites de archivo, cuerpo, sobrecarga y longitud declarada; cabecera de 64 MiB; limpieza de la subida en rechazo, desconexión, cancelación, duplicado, error, timeout, memoria y salida excesiva; barrido al reiniciar; Job Object, memoria, tiempo y salida acotada; avisos sin datos. **Implementados, solo simulados** (pendientes de validación en Linux real): `RLIMIT_CPU`, `RLIMIT_CORE`, `PR_SET_DUMPABLE`, `PR_SET_PDEATHSIG` y la clasificación de `SIGXCPU`; la CI de Ubuntu ejecuta la parte real, no la muerte abrupta del servidor. **Pendientes:** tope global (H3); subidas desde navegadores reales y con servidor real; `PDEATHSIG` está ligado al hilo del worker, no al proceso; sin sandbox de sistema de archivos ni de red nativos (la red solo se bloquea con un audit hook de Python y el hijo puede leer lo que el usuario del servidor lee); sin límite de tiempo de recepción lenta (lo da el servidor); `SIGKILL` externo no se distingue del límite duro de CPU.

Skill delta: ninguno.

**Publicación y CI (2026-12-19).** `81f107d` en `feature/alpha-03-p0`; ejecución 50350530478: `web`, `core` y `api` en Windows y Ubuntu pasan (Ubuntu sigue informativo). Antes de publicar: núcleo 593 (5 omitidas), API 118 (113 + 5 omitidas), paridad 4 y Pyright sin errores; `prepush_check.py` con 6 avisos, todos falsos positivos revisados (nombre de skill, identificadores H1 a H5, constantes `RLIMIT_CORE=0` y el límite de 64 MiB).

**Linux, ejecutado de verdad:** API 118 ejecutadas y 5 omitidas (cuatro de paridad por falta de pandas y la prueba de Windows del proceso nieto; deducido del recuento, porque el job de la API no es verboso). Corre `test_real_linux_limits`: el hijo comprueba en Linux real `RLIMIT_CORE=(0, 0)`, `RLIMIT_CPU` con margen, `PR_GET_DUMPABLE=0` y `PDEATHSIG=SIGKILL`. Corren también en Linux las pruebas de subida, cancelación, limpieza, desconexión y apagado, y las existentes de timeout, memoria y salida con proceso real. **Solo simulado (Windows y Linux):** clasificación de `SIGXCPU`, errores de `prctl`, el control de `getppid`. **Sin validar en Linux real:** que el hijo muera al morir el servidor, que `SIGXCPU` termine un análisis largo y que un volcado quede suprimido. **Omitida a propósito en Windows:** `test_real_linux_limits`.

**Revisión independiente: 6 de 7 resueltos.** Corregidos: límite de CPU, volcados, registros y trazas, aviso fijo ante fallos inesperados, comentario de `PDEATHSIG` y pruebas de cancelación sincronizadas con los casos que faltaban. No implementado (defensa adicional opcional, riesgo bajo, sin incidencias): rechazar `Transfer-Encoding` junto con `Content-Length`; el servidor ya normaliza las cabeceras duplicadas. Descartada tras análisis la ventana «fallo tras confirmar SQLite»: con el hilo ya iniciado, el `finally` externo no borra la entrada.

**Cierre de delegación.** Integrado y publicado; worktree `rts-performance-lab-codex` sin cambios pendientes ni procesos y disponible (stash identificado `sec-hardening-1`, verificado, junto a los de `ef-1-1` y `core-kpi-2`, ninguno eliminado).

**Actualización:** H3 (tope global de trabajos y subidas) y el séptimo punto (`Transfer-Encoding` con `Content-Length`) se resolvieron en [Security Hardening 1.1](security_hardening_1_1_capacidad.md).
