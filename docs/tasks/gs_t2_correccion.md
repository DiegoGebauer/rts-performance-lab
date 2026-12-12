# GS-T nivel 2 · Corrección única (auditoría)

Delegado por Claude. Plan aprobado por el usuario el 2026-12-12: este encargo es el plan, implementa directamente.
Nivel: Feature (motores). Modelo y esfuerzo: `gpt-6.2-sol` `medium`. Skills: ninguna.

El worktree contiene los cambios sin confirmar de `docs/tasks/gs_t2_progresion.md`. Trabaja encima.

## Alcance: archivos que puedes modificar
Solo `src/rtslab/knowledge/catalog.py`, `tests/test_progression.py` y `api/tests/coach_fixtures.py`.

## Criterios de aceptación y pruebas
1. `Catalog.lines(civ)` devuelve `None` (desconocido), no `{}`, cuando la civ está listada pero el catálogo no tiene su árbol de reglas. El participante queda `unknown_civ`. Añade el caso a `tests/test_progression.py`.
2. Elimina estos tres errores nuevos de Pyright sin `# type: ignore` ni cambiar comportamiento:
   - `catalog.py` ~l.177: `self.requires(...)["id"]`, «Object of type None is not subscriptable».
   - `tests/test_progression.py` ~l.77: «Cannot access attribute "pop" for class "int"».
   - `api/tests/coach_fixtures.py` ~l.212: tipo no asignable en `__setitem__`.
3. Pasan: con `PYTHONPATH=src`, `<repo principal>\.venv\Scripts\python.exe -X utf8 -m unittest tests.test_progression tests.test_k1`; con `PYTHONPATH="src;."`, `<repo principal>\.venv-web\Scripts\python.exe -X utf8 -m unittest discover -s api/tests -t .`

Prohibido: commits, dependencias, red, subagentes, datos privados. Informa en pocas líneas.
