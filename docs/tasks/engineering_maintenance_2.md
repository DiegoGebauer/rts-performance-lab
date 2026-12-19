# Engineering Maintenance 2 (2026-12-19)

Bloque de mantenimiento autorizado junto con el cierre de Agent Workflow 2.1. Sin cambios de algoritmos, Capability Gates ni código de producto.

## 1. Economy: `web/e2e/i1.spec.ts:8`

**Causa: expectativa desactualizada.** El panel «Other technology orders» existe desde `9d9df78` y `e6c02d4` (2026-12-17) y se muestra siempre (con tabla o con el mensaje de vacío); la prueba seguía esperando cuatro encabezados.
**Corrección:** la lista de encabezados incluye el quinto y se conserva la validación del contenido y de la separación: la tabla «Economic technology timings» contiene solo `Loom`, la tabla «Other technology orders» no existe en ese fixture y se muestra el mensaje «No other non-military technology orders recorded.». `visual-3.spec.ts` ya cubre el caso con una tecnología no económica (Fletching) en la segunda tabla.

## 2. Tactical Map: `web/e2e/map.spec.ts:84`

**Causa: colisión de identificadores de fixtures (defecto de infraestructura de pruebas, no de producto ni de la prueba).** Los fixtures de coherencia añadidos en Strategic Intelligence 2 usaban `c3` + índice, el mismo prefijo que los fixtures del mapa (`c3…0001`–`c3…0005`). `fixtures.set` los sobrescribió: los jugadores del mapa pasaron a llamarse «Demo Azul» y «Demo Rojo», y el botón del oponente ya no se llamaba «Opponent» (la etiqueta del producto es el nombre si existe y, si no, «You»/«Opponent»).
**Corrección:** prefijo `c4` para los de coherencia y un `throw` si algún id ya existe, de modo que una colisión futura falle al cargar los fixtures. La prueba no se modificó ni se tocaron timeouts, clics ni aserciones.
**Comprobaciones:** botón, nombres accesibles y filtros de jugadores correctos con identidad esperada; el componente no tiene defecto de hidratación propio.
**Avisos del servidor web durante la suite (sin defecto de producto):**
- `The destination stream errored while writing data` (mismo `digest` en dos ejecuciones): el servidor de desarrollo de Next lo registra cuando el navegador cierra una conexión mientras aún se transmite la respuesta (la prueba termina o navega). No cambia ningún resultado.
- «A tree hydrated but some attributes… didn't match»: la única diferencia es `style="caret-color: transparent"` en un `input`, que **inyecta Playwright** al capturar pantalla (oculta el cursor por defecto); el producto no define `caret-color`.

## 3. Pyright: 106 errores globales

Diagnóstico con el entorno correcto (`.venv`, el de `pyrightconfig.json`):
- **Intérprete y entorno:** descartados. La salida es idéntica con `.venv` y con `.venv-web` (106 errores, 165 archivos) y no hay ningún `reportMissingImports`. Con un worktree sin `.venv` propio sí aparecen errores de imports (falso síntoma): se ejecuta siempre desde el repositorio principal.
- **Configuración:** correcta para su alcance (`src`, `tests`, `scripts`). `api/` no está incluido; añadirlo es una ampliación de rigor que destapa errores nuevos (24 al medirlo, 21 de imports según el entorno) y queda para un bloque propio.
- **Errores reales del código (los 106):** `reportArgumentType` 32, `reportAttributeAccessIssue` 27, `reportOptionalMemberAccess` 16, `reportOptionalSubscript` 9, `reportCallIssue` 9, `reportIndexIssue` 8, otros 5. Archivos: `tests/test_service.py` 45, `src/rtslab/events/parse.py` 39, `tests/test_assets.py` 6, `src/rtslab/ui/data.py` 3, `tests/test_import_assets.py` 3, `tests/test_ui.py` 3, `src/rtslab/service.py` 2, `src/rtslab/ui/pages.py` 2 (y 3 más). Los tres archivos con más errores (`test_service.py`, `events/parse.py`, `test_assets.py`) no se modifican desde el 2026-12-10: son anteriores a los bloques recientes.
- **Decisión:** sin cambios. No hay corrección de configuración que se justifique sin reducir el rigor, y corregir los errores reales exige tocar `events/parse.py` (zona con validación documentada) y reescribir pruebas en una cantidad amplia. Se entrega este diagnóstico antes de corregir. La referencia para auditar un bloque sigue siendo comparar los archivos tocados con la rama base; esta línea base (106) sirve para detectar regresiones globales.

## 4. Hallazgos visuales del piloto (pendientes para el bloque de experiencia visual)

Medidos con Chrome DevTools sobre fixtures sintéticos (escritorio 1440×900 y móvil 390×844). **No se corrigen aquí.**

| Id | Hallazgo | Severidad / impacto | Esfuerzo |
|---|---|---|---|
| H1 | En móvil, las etiquetas de fila de la línea de tiempo se parten a mitad de palabra (`Scout Caval|ry`, `Knigh|t`, `Spear|man`) | Media; legibilidad | S |
| H2 | Los chips de llegada de edad se solapan en Review (p. ej. «II 09:35 00:28 earlier» sobre «III 18:41»); 11 solapes en escritorio y 3 en móvil | Baja-media; legibilidad | S–M |
| H3 | Un campo de formulario sin `id` ni `name` (aviso de consola) | Baja; accesibilidad | XS |
| H4 | En Economy móvil, un control sin etiqueta se solapa con «Construction orders» (por verificar) | Baja | XS |
| H5 | Las pestañas se desbordan en móvil y «Military» queda cortada | Baja; navegación | XS |

No hay errores de red; LCP 996 ms en escritorio y 659 ms en móvil con CLS 0,00 son medidas de laboratorio, no de usuarios reales.

## 5. Verificación

Suite e2e completa: 128 pasadas, 6 omitidas (las mismas que antes), 0 fallos. Typecheck y lint de `web` sin errores. Sin cambios en Python.

**Skill delta:** `aoe2-data-validation` (sección 4b) y `aoe2-strategy-analyst` (paso 5), aprobados por el usuario; enlazan a `docs/si3_validation_harness.md` y no copian reglas. Los ids de fixtures deben ser únicos entre archivos: lo comprueba la guardia de `fixtures.mjs`.
