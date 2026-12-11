# Corrección de S1.1 (única ronda)

Delegado por Claude. Plan aprobado por el usuario el 2026-12-11. Ejecutor: Codex `gpt-6.2-sol` `medium`, en el worktree `D:/Python/rts-performance-lab-codex`, rama `codex/s1`, **sobre los cambios sin commit de S1.1**, que debes conservar. **No hagas commit.** El resto de `docs/tasks/s1_1_motor.md` sigue vigente.

## Hallazgos de la auditoría
1. **Identidad desconocida contada como militar.** En `_resolve_orders`, una unidad cuyo nombre o línea no resuelve el catálogo (`unknown_id`, o `line_root` igual a `None` sin nombre) recibe `other_military`. Lo comprobé con un caso sintético: un Fast Castle limpio más una orden de unidad con ID desconocido en Feudal da `ambiguous`.
   - **Corrección:** una unidad sin nombre en el catálogo **no** es militar. Se excluye de todos los recuentos y aparece el límite `unknown_unit_identity`.
   - `other_military` queda solo para unidades con nombre conocido, que no son económicas ni de apoyo y cuya línea no tiene clase.
   - **Prueba:** el mismo caso da `classified` `opening.fast_castle` con el límite `unknown_unit_identity`.
2. **`plan.all_in` en el final de la partida.** Dejar de pedir aldeanos al saturar y seguir pidiendo ejército es normal en Castle o Imperial avanzados. Hoy se clasifica como all-in: aldeanos hasta 1500 s y Knights de 1600 a 2050 s, sin Imperial, dan `plan.all_in`.
   - **Corrección:** añade el umbral `all_in_latest_start_s` (por defecto 420). El tramo sin aldeanos debe **empezar** antes de la llegada a Castle más `all_in_latest_start_s`, o en cualquier momento si no hubo llegada a Castle.
   - La evidencia incluye el inicio del tramo. Sube `RULES_VERSION` a 2 y actualiza la tabla de `docs/strategy_engine.md`.
   - **Pruebas:** el caso anterior **no** da `all_in`. Un tramo que empieza en Feudal o poco después de llegar a Castle sí lo da.
3. **`plan.boom` ignora la contradicción de `transition.boom`.** Si la transición es `ambiguous` por boom sin aldeanos, el plan sale `classified`.
   - **Corrección:** `plan.boom` hereda el contradictor y aporta su evidencia `against`.
   - **Prueba:** TC en la ventana sin aldeanos → transición y plan `ambiguous`.
4. **Proporción militar con cobertura parcial.** `_military_share` divide solo lo valorado. Si la cobertura de valoración del participante es inferior a 1, la proporción puede estar sesgada.
   - **Corrección:** en ese caso se usa igual, pero aparece el límite `investment_partial_coverage`. Toma la cobertura de la salida de `summarize`, sin cambiar `investment.py`.
   - **Prueba:** cobertura parcial → límite presente.

## Archivos que puedes modificar
`src/rtslab/analysis/strategy.py`, `src/rtslab/analysis/strategy_rules.py`, `tests/test_strategy.py` y `docs/strategy_engine.md`.

## Comandos
```powershell
$env:PYTHONPATH="src"; D:\Python\rts-performance-lab\.venv\Scripts\python.exe -X utf8 -m unittest tests.test_strategy -v
$env:PYTHONPATH="src"; D:\Python\rts-performance-lab\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests
pyright --pythonpath D:\Python\rts-performance-lab\.venv\Scripts\python.exe src/rtslab/analysis tests/test_strategy.py
```
No definas `RTSLAB_ALLOW_PRIVATE_RECORDINGS`.

## Restricciones
Sin commits, instalaciones, red ni subagentes. No leas datos privados. No modifiques `investment.py`, `knowledge/` ni las skills.

## Informe final
Cambios por archivo, comandos con resultados y lo no verificado.
