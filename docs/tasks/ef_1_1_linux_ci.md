Delegado por Claude. Plan aprobado por el usuario el 2026-12-18: este encargo es el plan, implementa directamente.
Nivel: Feature (infraestructura de pruebas que protege datos privados: criterio de privacidad, sin Fast Fix). Modelo y esfuerzo: gpt-6.2-sol medium.
Skills: aoe2-data-validation (solo su regla sobre datos privados; no se usan grabaciones).

## Objetivo
Resolver los 20 errores del job `core` de Ubuntu en GitHub Actions sin debilitar el guardián de datos privados.

## Causa verificada (no la reinvestigues)
En POSIX, `shutil.rmtree` usa `_rmtree_safe_fd`: abre cada entrada con `os.open(nombre, ..., dir_fd=fd_del_padre)`. El evento de auditoría `open` lleva solo `(path, mode, flags)`, sin `dir_fd`, así que el nombre es relativo a un descriptor y no al directorio actual. `tests/private_data.py::_hook` lo normaliza con `os.path.abspath` contra el directorio actual (la raíz del repositorio, que tiene un `data/` protegido): una carpeta temporal llamada `data` limpiada por `TemporaryDirectory` se interpreta como la carpeta privada y lanza `PermissionError: 'data'`. Windows no usa esa ruta de `rmtree`, por eso no falla allí. Los 20 errores son `test_k1`, `test_knowledge_v4` y `test_strategy_upgrades` (logs en `gh run view 50331391369 --log-failed`, job core de Ubuntu).

## Archivos que puedes modificar
- `tests/private_data.py` (el hook).
- `tests/test_private_guard.py` y, si lo prefieres, un archivo nuevo `tests/test_private_guard_posix.py` (pruebas nuevas).
## Fuera de alcance
Cualquier otro archivo de `tests/`, `src/`, `api/`, `web/`, `.github/`, dependencias y documentación (la actualiza Claude). No elimines, omitas ni debilites pruebas existentes. No desactives el audit hook ni añadas excepciones generales: una ruta privada (`data/`, `config.local.toml`, `research/_local`) accedida de forma relativa al directorio actual (`open("data")`, `open("data/raw/x")`, `os.listdir("data")`, `Path("data").glob(...)`, y lo mismo con `config.local.toml`) debe seguir bloqueada, también con el directorio actual en la raíz protegida y con rmtree de una ruta privada.

## Requisitos
1. Corrige la causa raíz: el hook no debe tratar como privado un nombre relativo a un `dir_fd`. Resuelve el destino real cuando se pueda determinar. Si no es posible desde Python, la exención debe ser mínima y verificable (por ejemplo, solo para el llamador inmediato `shutil._rmtree_safe_fd`, solo el evento `open`, solo nombres sin separadores, con degradación segura si ese símbolo no existe en la versión de Python) y documentar en el docstring el riesgo residual y por qué no abre acceso de lectura a datos privados. Evalúa qué ocurre con `rmtree(<repo raíz>)` y con `rmtree` de una ruta privada, y deja el resultado explicado.
2. Funciona en Windows y Linux (Python 3.13). No dependas de `/proc` sin alternativa.
3. Pruebas sintéticas de regresión, solo en directorios temporales y con datos inventados:
   - `TemporaryDirectory` / `shutil.rmtree` de un árbol temporal con subcarpetas `data`, `data/raw`, `config.local.toml` y `research/_local` se limpia sin error, con el directorio actual en una raíz protegida (usa `private_data.protect` sobre una raíz sintética y `os.chdir` en un `addCleanup`).
   - Siguen bloqueados: apertura y listado relativos y absolutos de `data`, `config.local.toml` y `research/_local` de la raíz sintética protegida; `rmtree` de una ruta privada protegida; el nombre relativo `data` desde fuera de un `_rmtree_safe_fd` real.
   - Una prueba que en Windows simule el evento de `os.open` con `dir_fd` llamando al hook desde el contexto mínimo que tu solución exija, y que falle sin el arreglo; en Linux, la prueba real con `rmtree`. Explica en el informe qué falla antes del arreglo y qué no pudiste comprobar sin Linux.
   - Las pruebas no deben dejar el hook ni el directorio actual alterados.

## Criterios de aceptación
- Con tu cambio, la limpieza de carpetas temporales con subcarpeta `data` no lanza `PermissionError` y las pruebas de bloqueo existentes de `tests/test_private_guard.py` pasan sin modificar.
- Los accesos privados listados arriba siguen lanzando `PermissionError`.
- Suite completa del núcleo sin errores nuevos.

## Pruebas
Con PYTHONPATH=src, desde el worktree, `<repo principal>\.venv\Scripts\python.exe -X utf8 -m unittest tests.test_private_guard` (y el archivo nuevo si lo creas), y al cierre la suite completa del núcleo con `unittest discover` en el worktree (el worktree no tiene `data/`; nunca en el repositorio principal). Tipos: `pyright --pythonpath <repo principal>\.venv\Scripts\python.exe` sobre los archivos que cambies.
Autorizaciones: solo las de este encargo; sin commits.
Prohibido: commits, instalar dependencias, subagentes, leer datos privados, definir RTSLAB_ALLOW_PRIVATE_RECORDINGS.
Informa: cambios por archivo, pruebas ejecutadas y resultados, lo no verificado (Linux) y desviaciones.

## Resultado
Implementado por Codex (`gpt-6.2-sol` medium, efectivo medium según el registro de sesión; 1 ejecución, 0 rondas) y auditado por Claude. Causa confirmada: `shutil._rmtree_safe_fd` abre los hijos por nombre relativo a un descriptor y el evento de auditoría no lo incluye. Cambio en `tests/private_data.py`: la ruta real del hijo se reconstruye con `path`, `dirfd` y `orig_entry` del llamador `shutil._rmtree_safe_fd` (comprobando por `fstat` que el descriptor es el padre) y recibe el mismo bloqueo; nuevo bloqueo del evento `shutil.rmtree` sobre rutas privadas y ancestros. Cuatro pruebas nuevas en `tests/test_private_guard.py`, sin tocar las existentes (la de simulación se omite donde `rmtree` ya usa descriptores, porque allí corre la real). Windows: 15 pruebas del guardián y núcleo 592 (5 omitidas), Pyright 0 errores. CI 50335964250: web, núcleo y API en Windows y Ubuntu pasan (núcleo 593 en ambos sistemas); Ubuntu sigue informativo. Defecto de Claude corregido: el lanzador fallaba al imprimir tildes con la salida redirigida (cp1252) y perdió su línea `REGISTRO`; se recuperó el uso del registro de sesión y se añadió la prueba. Skill delta: ninguno.
