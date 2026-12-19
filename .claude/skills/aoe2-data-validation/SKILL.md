---
name: aoe2-data-validation
description: Validar una métrica o un dato de AoE2 en RTS Performance Lab frente a una verdad de campo (SAGE, partida de control P1, observación manual), asignar su nivel de evidencia y respetar las reglas sobre grabaciones privadas. Úsala antes de afirmar que una métrica es correcta, al comparar versiones de un algoritmo, al analizar P1 o al escribir pruebas que usen partidas reales.
---

# Validación de datos AoE2

Skill de desarrollo para Claude y Codex. No forma parte del producto, del Knowledge Engine ni del recomendador.

## 1. Datos privados: primero
- No leas `config.local.toml`, `data/` (salvo `data/external/sage` y `data/knowledge`, públicos) ni `research/_local/`.
- Una grabación privada solo se abre si el usuario la autoriza **por nombre** en esa tarea. No listes ni busques otras para validar.
- Las pruebas con partidas reales piden sus rutas a `tests/private_data.py`. Están bloqueadas salvo que el usuario defina `RTSLAB_ALLOW_PRIVATE_RECORDINGS=1` para una ejecución concreta. **Nunca la definas tú.** Un acceso directo a `data/` desde una prueba hace fallar `tests/test_private_guard.py`.
- Para verificar cambios, ejecuta las pruebas en un worktree o en una copia limpia, no en el repositorio principal.
- Codex nunca recibe datos privados ni resultados derivados de ellos.
- Los resultados y cifras derivados de grabaciones propias, agregados y rangos incluidos, no se publican. Antes de cada push: `python scripts/prepush_check.py`, revisión manual de cada aviso y push en un paso aparte (`docs/agent_workflow.md`, «Sincronización»). Las evaluaciones reservadas y las grabaciones con rol de evaluación no se abren para diagnosticar.

## 2. Nivel de evidencia
Cada dato es `observed`, `reconstructed` o `estimated` (definiciones: `ARCHITECTURE.md`, "Principio rector"). Un dato ausente es desconocido, nunca 0. Una orden no prueba una unidad producida. Antes de subir el nivel de un dato, cita la verdad de campo que lo sostiene.

## 3. Procedimiento de comparación
1. **Verdad y alcance.** Indica la fuente, el build, el número de partidas y jugadores, el mapa, el ELO y la revisión del dataset.
2. **Mismo insumo.** Ejecuta el estimador sin modificar sobre la misma grabación, en la versión anterior y en la nueva (`git worktree` o una copia de cada commit).
3. **Error por unidad independiente.** Da el error por jugador y por edad, con su signo, y el MAE.
4. **Regresiones.** Lista cada jugador que empeora. Una mejora media no compensa una regresión sin explicar.
5. **Independencia.** Si la muestra sirvió para diagnosticar el problema, dilo: es un objetivo experimental, no una evaluación.
6. **Límites.** Enumera lo que el modelo no cubre (bonificaciones de civ, cancelaciones, órdenes rechazadas, housed…). Una estimación no es una cota inferior salvo que se demuestre.
7. **Registro.** Anota el build, los commits, `algorithm_version` y la revisión de los datos. Documenta el resultado en `research/` y las decisiones en `docs/product_decisions.md`.

## 4. Herramientas
- Idle TC frente a SAGE: `scripts/validate_idle_tc_sage.py`. Sus entradas y límites están en su docstring.
- Observación manual: `docs/validation_procedure.md`. Idle TC con sesiones controladas: `scripts/idle_tc_eval.py` y `docs/idle_tc_validation.md` (la verdad es una observación independiente, anotada antes de ver el resultado; una ronda es evidencia de diagnóstico, `role: development`; no se recalibra sin una discrepancia sistemática explicada).
- Partida de control P1: `docs/p1_protocolo.md`. El análisis solo lee los archivos que el usuario nombre.
- Lectura de grabaciones y sus trampas: skill `aoe2-replay-analytics`.

## 4b. Evaluación sintética de etiquetas y abstención
Procedimiento en `docs/si3_validation_harness.md` y `docs/si3_annotation_protocol.md`; el banco sintético prueba el procedimiento, no la precisión competitiva.
- **Denominadores explícitos.** Cobertura = respuestas / unidades; precisión selectiva = aciertos / respuestas; exactitud penalizada = aciertos / referencias decidibles. Dalas siempre juntas: abstenerse mucho no puede aparentar precisión alta, y una abstención solo es acierto ante una referencia `no_decision` o `out_of_taxonomy`.
- **Corte temporal fijado por el banco.** T se congela al construir el caso, nunca se toma de la salida del motor; S1 con solo el prefijo hasta T debe dar la misma hipótesis.
- **Paquete ciego.** Sin predicciones, etiquetas del motor, resultado ni órdenes del rival o posteriores a T; los metadatos (`civ`, `map`, `catalog`) se validan como nombres propios, sin pares «clave=valor».
- La referencia nunca procede del motor y la adjudicación es un artefacto aparte; congela y fecha las referencias antes de ejecutar el motor.

## 5. Referencias (lee solo la que necesites)
| Necesitas | Lee |
|---|---|
| Definición de verdad en SAGE y qué puede validar | `research/sage_s2c.md` §2, §7–9 |
| Resultado y límites de Idle TC v2 | `research/e6a_validacion.md`; decisión 70 en `docs/product_decisions.md` |
| Evidencia y estado de cada métrica | `docs/metrics_history_audit.md` (Matriz) |
| Viabilidad de cada dato del estado de juego | `research/game_state_engine.md` (Matriz por dato) |
| Licencias de las fuentes | `research/licensing.md` |

## Errores frecuentes
- Usar para evaluar la muestra con la que se diseñó, o sumar una mejora media que oculta regresiones.
- Citar cifras de una grabación propia en documentos versionados.
- Recalibrar un umbral con una sola partida; encadenar el check de privacidad y el push en un solo comando.

## Detente y consulta si
La verdad de campo exige una grabación no nombrada por el usuario, una evaluación reservada, o definir `RTSLAB_ALLOW_PRIVATE_RECORDINGS`.
