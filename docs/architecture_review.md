# Revisión de arquitectura y deuda técnica (acotada; 2026-12-06)

**Son propuestas para discutir entre los dos desarrolladores, no decisiones.** Hechos verificados por lectura del código y ejecución de pruebas, salvo donde se indica.

## Estado general
Capas separadas y sin ciclos (`ui → service → events/metrics/ingest/storage`). Motor sin I/O de red. 31 pruebas (`unittest`), 6 de ellas con partidas reales que se omiten si faltan. Lo siguiente es lo que más afecta la colaboración.

## Hallazgos
| Pri. | Hallazgo | Detalle | Propuesta (a discutir) |
|---|---|---|---|
| P1 | Sin CI ni empaquetado | Se ejecuta con `PYTHONPATH=src`; no hay `pyproject.toml`. Nadie más que tú ha ejecutado las pruebas en un entorno limpio (**no verificado**) | `pyproject.toml` (paquete instalable en editable) + GitHub Actions con pruebas sintéticas |
| P1 | Errores de E/S no controlados en la app | `service.analyze` calcula el SHA-256 y abre el archivo fuera de un `try`: un archivo bloqueado o borrado por el juego podría tumbar la página (**por lectura, no reproducido**) | Capturar `OSError` en `analyze` y devolver `status=no_usable` con el motivo |
| P1 | Dos caminos de persistencia | `cli.process` (CSV, flujo del PoC) y `service.analyze` (JSON) repiten orquestación parse→compute y guardan en formatos distintos | Elegir uno como canónico (¿JSON/SQLite?) y derivar el otro |
| P2 | Resultados sin versión de esquema | `data/app/results/*.json` no guarda `schema_version` ni versión del motor/KB; cambiar métricas deja resultados viejos sin marca | Añadir `schema_version` y `engine_version`; reprocesar al cambiar |
| P2 | Configuración sin validación | `config.load` devuelve un dict, sin comprobar rutas ni tipos; solo `replay_dir` tiene override por entorno | Objeto de configuración con validación y mensajes claros |
| P2 | Compatibilidad por versión de juego | Validado solo con `101.103.57257.0`/save 68.9; el dataset `aocref` (33315) puede ir por detrás; `mgz.fast` falla ante bloques postgame desconocidos (Fase 1E) | Matriz de versiones soportadas, aviso en UI y pruebas por versión |
| P2 | Cobertura de pruebas | El motor tiene pruebas sintéticas, la UI y `service` solo las básicas; no hay pruebas de regresión de `compute` sobre fixtures anonimizados | Fixtures sintéticos mínimos de replay y snapshot de métricas |
| P2 | `ui/app.py` monolítico | ~170 líneas de transformaciones y vistas mezcladas en un script | Separar transformaciones puras (testeables) de las vistas al hacer la Alpha 0.2 |
| P2 | Duración nominal y bonos de civ fuera del motor | `TC_SECONDS` es fijo y sin civ (causa de esperas negativas) | KB versionada (issue de Alpha 0.2) |
| P3 | Rendimiento de historial | `history()` lee todos los JSON en cada recarga de Streamlit; con cientos de partidas se notará | Índice ligero o SQLite |
| P3 | Reproducibilidad | `requirements-ui.lock` es un `pip freeze` sin hashes ni versión de Python fijada | `pip-tools`/`uv` o `--require-hashes` |
| P3 | Solo Windows en scripts | `.bat`; el código es portable (rutas `pathlib`) | Opcional: scripts equivalentes |
| P3 | `validation/evaluate*.py` | Contenían observaciones personales codificadas; se movieron a `research/_local/` (no versionados) | Reescribir sobre `manual_observations.json` genérico |

## Hallazgos de la revisión Codex (2026-12-06; solo lectura sobre los archivos candidatos; no verificados de forma independiente)
Corregidos antes del primer commit: huellas de partidas en documentos (sustituidas por etiquetas), validación del nombre en el manifiesto y del `match_id` en resultados, `OSError` en la UI, reglas de `.gitignore` (secretos de Streamlit, certificados, archivos comprimidos).
**Pendientes (a discutir; ninguno bloquea compartir con un colaborador que usa sus propias partidas):**
- P1: `ingest/header.py` descomprime la cabecera de una vez; falta límite de tamaño expandido (riesgo con replays de terceros no confiables).
- P1: analizar una instantánea estable del archivo (hash, parseo y copia reabren el original) y temporales únicos por escritor en `storage/results.py`.
- P2: exigir evidencia positiva de final (`end_confirmed`) antes de guardar métricas; validar tamaño/forma de JSON de observaciones y de chat.
- P2: restringir `data_dir` a una ruta ignorada por Git; fijar Python probado, hashes en los lockfiles y pruebas de `service` con entrada sintética.
- P3: escritura atómica de CSV (`storage/store.py`), documentar recuperación de locks y copias huérfanas; aclarar licencia de `aocref` antes de redistribuir.
Modelo/esfuerzo: se solicitó `gpt-6.2-sol`/`medium`; Codex no pudo confirmarlos.

## Deuda conocida (resumen)
Estimador de idle TC con error medio de ~34 s/edad (una partida independiente); `my_result` y ganador solo por rendición; mapeo de rating del postgame sin validar; sin cancelaciones observadas en 11 partidas (no hay evidencia de que no existan).

## Preguntas abiertas para el colaborador
¿SQLite o JSON como persistencia canónica? ¿`pyproject` + `src` layout ya o tras Alpha 0.2? ¿Estricto en tipos (mypy) o ligero? ¿Fixtures sintéticos de replay en bytes o generadores?
