Delegado por Claude. Plan aprobado por el usuario el 2026-12-19: este encargo es el plan, ejecútalo directamente.
Nivel: Research & Critical. Modelo y esfuerzo: gpt-6.2-sol medium. **REVISIÓN INDEPENDIENTE ACOTADA, DE SOLO LECTURA.**

## Objetivo
Revisar los cambios sin confirmar del worktree (Security Hardening 1.1: control de capacidad de subidas, implementado por otro modelo) y decir si son correctos y seguros. Tú no implementas. Encargo original: `docs/tasks/security_hardening_1_1_capacidad.md` (criterios de aceptación incluidos). No repitas la auditoría general de Security Hardening 1.

## Restricciones
- **No modifiques, crees ni borres ningún archivo** ni uses `git add/stash/checkout/commit`. Solo `git diff`, `git status`, lectura de código y pruebas.
- Puedes ejecutar únicamente `api.tests.test_capacity` (PYTHONPATH=src, `<repo principal>\.venv-web\Scripts\python.exe -X utf8 -m unittest api.tests.test_capacity -v`, desde el worktree) y pruebas mínimas en memoria con `python -c`. No relances las suites completas (ya pasaron: API 125 correctas y 5 omitidas, web 86). Sin red, sin subagentes, sin datos privados.
- Archivos cambiados: `api/capacity.py` (nuevo), `api/main.py`, `api/validation.py`, `api/repo.py`, `api/settings.py`, `api/errors.py`, `api/schemas.py`, `api/openapi.json`, `web/lib/api-types.ts`, `web/lib/api.ts`, `api/README.md`, `.github/workflows/ci.yml`, `api/tests/test_capacity.py` (nuevo). `src/`, dependencias, esquema SQLite y `worker.py` no deben cambiar.

## Qué comprobar (solo esto)
1. **Atomicidad y exactitud de la reserva** (`api/capacity.py`): ¿puede superarse algún tope con subidas concurrentes? ¿Se cuenta dos veces o se pierde un trabajo en la ventana entre `create_job` y la liberación, o con el worker consumiendo trabajos a la vez? ¿La suma de `st_size` de `uploads/` es correcta (archivos en recepción excluidos y contados por su reserva; directorios o enlaces)? ¿Qué pasa con un `Content-Length` pequeño y un cuerpo mayor (reserva infravalorada) o sin `Content-Length`? ¿Se puede usar el tope de bytes o de trabajos para bloquear de forma permanente (fuga de reserva)?
2. **Liberación en todos los caminos** (`api/main.py`, `finish_upload`, `reserved`, `started`, `handoff`): rechazo por capacidad (¿se libera algo que no se reservó, o se borra un archivo ajeno?), cabecera inválida, duplicado, cancelación en cada ventana, excepción, trabajo creado, parada y reinicio. ¿Alguna doble liberación con efecto? ¿Se oculta el error original si la liberación falla?
3. **Contrato:** 429 frente a 503 (¿correcto el criterio?), `Retry-After`, `capacity_exceeded` en `schemas.py`/`errors.py`, `openapi.json` y `api-types.ts` coherentes con el código, mensaje del frontend (`web/lib/api.ts`); sin reintentos automáticos.
4. **Valores por defecto** (4 subidas, 64 trabajos, 2 GiB) frente a la carga por lotes de hasta 50 grabaciones del frontend (`web/components/upload.tsx`, que sube de una en una y espera cada trabajo) y a una beta privada: ¿razonables? ¿Algún flujo legítimo (reintentar, subir duplicados, varias pestañas) falla de forma sorprendente?
5. **`Transfer-Encoding` + `Content-Length`** (`api/validation.py`, `declared_length`): ¿rechaza solo la combinación y no las subidas troceadas legítimas sin `Content-Length`? ¿La prueba fija de verdad el comportamiento de las capas (h11, uvicorn, starlette)? ¿Se debilitó algún control existente (límite de subida, 413 frente a 400, sobrecarga multipart)?
6. **CI:** el diff de `.github/workflows/ci.yml` es solo `-v` en el paso de la API; ¿la salida verbose puede exponer información sensible?
7. **Pruebas** (`api/tests/test_capacity.py`): ¿cada una falla de verdad sin su corrección y es determinista (sin esperas por tiempo ni dependencia de plataforma)? ¿Faltan casos críticos?

## Informe (conciso, en español)
Por punto: veredicto (correcto / defecto / riesgo residual), severidad (alta, media, baja), evidencia (archivo:línea o prueba) y corrección mínima propuesta. Separa **defectos que deben corregirse antes de publicar** de **riesgos residuales aceptables**. No repitas lo que está bien. Indica lo que no pudiste comprobar.
Autorizaciones: solo lectura. Prohibido: commits, instalar dependencias, subagentes, leer datos privados, escribir archivos.
