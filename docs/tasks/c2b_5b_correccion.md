# C2b.5b · Corrección única (auditoría)

Delegado por Claude. Plan aprobado por el usuario el 2026-12-12: este encargo es el plan, implementa directamente.
Nivel: Feature (motores). Modelo y esfuerzo: `gpt-6-luna` `medium`.
Skills: ninguna.

El worktree ya contiene los cambios sin confirmar de `docs/tasks/c2b_5b_motores.md`. Trabaja encima: no los descartes ni los rehagas.

## Defecto
En `src/rtslab/analysis/strategy.py` (`_evaluate`), cuando hay `opening.drush_fc` y `opening.maa`, se conserva también `opening.drush`. El resultado repite la misma información: `opening.drush_fc` ya contiene las órdenes de Militia en Dark.

## Cambio
`opening.drush_fc` sustituye **siempre** a `opening.drush` y a `opening.fast_castle`, con o sin `opening.maa`. Con Man-at-Arms quedan `opening.drush_fc` y `opening.maa`. Sin `opening.drush_fc` no cambia nada (`opening.drush` + `opening.maa` siguen juntas).

## Archivos que puedes modificar
`src/rtslab/analysis/strategy.py`, `tests/test_strategy.py` (la expectativa de ese caso en `test_man_at_arms_uses_militia_orders_from_both_ages`) y `docs/strategy_engine.md` (la frase sobre `opening.drush_fc`). Nada más. No cambies versiones: las de este incremento (algoritmo 2, reglas 3) aún no están integradas.

## Pruebas
Con `PYTHONPATH=src`: `<repo principal>\.venv\Scripts\python.exe -X utf8 -m unittest tests.test_strategy tests.test_review`

Prohibido: commits, instalar dependencias, subagentes, leer datos privados.
Informa en pocas líneas: cambios y resultado de las pruebas.
