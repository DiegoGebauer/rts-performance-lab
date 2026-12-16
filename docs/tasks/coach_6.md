# Coach 6: Coach con Civilization Intelligence ampliada y sin cuantificar combate

Delegado por Claude. Plan aprobado por el usuario el 2026-12-15 (bloque Coach 6): este encargo es el plan, implementa directamente.
Nivel: Research & Critical (motor del Coach, determinista). Modelo y esfuerzo: `gpt-6.2-sol` `medium`. Skills: `aoe2-competitive-coach`, `aoe2-domain-expert`, `aoe2-strategy-analyst` (léelas antes).
Autorizaciones concedidas: escritura solo en el worktree y TEMP; modificar los archivos de «Alcance»; ejecutar las pruebas del núcleo y de la API (`.venv-web`). Sin commits, sin red, sin instalar nada, sin leer `data/`, grabaciones ni la instalación del juego (Claude ejecuta la evaluación sobre las muestras públicas).
Contexto: [coach_engine.md](../coach_engine.md), [ci1_effects.md](../ci1_effects.md). Reuse Before Build: amplía `review.py`; no reescribas reglas existentes ni cambies sus identificadores.

## Objetivo
Aumentar la utilidad estratégica del Coach con lo que CI-1a ya sabe (disponibilidad corregida y efectos de civilización descritos ampliados) sin introducir afirmaciones que los datos no respaldan. **No se cuantifican ventajas de combate**: faltan los efectos de tecnologías y la fórmula de daño no está verificada en el juego, así que `combat_facts.py` y `declared_effects.py` **no se consumen** en el Coach. Tampoco se atribuyen bajas, resultados de combates ni tecnologías completadas: una orden sigue siendo una orden.

## Alcance y límites
Puedes modificar solo:
`src/rtslab/analysis/review.py`, `src/rtslab/analysis/review_rules.py`, `src/rtslab/analysis/civ_effects.py` (solo añadir la función de la sección 1), `src/rtslab/knowledge/availability.py` (solo añadir la función de la sección 2), `tests/test_review.py`, `tests/test_civ_effects.py`, `tests/test_availability.py`, `api/tests/test_review.py`, `api/tests/coach_fixtures.py`, y los contratos solo si cambian (regenerados con los comandos habituales).
Fuera de alcance: el catálogo y su importación, `effective_stats.py`, `combat_facts.py`, `declared_effects.py`, `effects.py`, `counters.py` (la curación no cambia), `strategy*.py`, `metrics/`, `events/`, `web/` (Claude añade los textos), dependencias y lectura de datos del juego.
El contrato HTTP y los ids de hallazgos existentes no cambian de significado; los parámetros nuevos son **aditivos**.

## Requisitos

### 1. Efectos ampliados (`civ_effects.py`, `review.py`)
Añade `effects_extended(civ, catalog) -> tuple[list[Effect], int, int]` con la **misma forma** que `effects()` pero con las viñetas que CI-1a interpreta y CI-0 no (66 frente a 45 en 188329): construye las filas desde el mismo escaneo interno, sin cambiar `effects()` ni `effects_v2()`. Los hallazgos `civ_edge`, `civ_edge_unused` y el detalle `civ_effects` de `counter_option` usan `effects_extended` en lugar de `effects`, con el mismo filtro (`COMBAT_KINDS`, sin condición «vs.», sin `free_upgrade`). `civ_effects_partial` se calcula con la nueva cobertura. Los efectos de coste, entrenamiento, línea de visión y mejoras gratuitas siguen fuera.
Las pruebas existentes de `civ_edge` y compañía siguen pasando; añade pruebas con filas nuevas (por ejemplo, un efecto de HP porcentual o de velocidad de ataque) en un catálogo sintético.

### 2. Disponibilidad corregida (`availability.py`, `review.py`)
Añade `unlock_age(catalog, civ, kind, ident) -> str | None`: la edad de desbloqueo según el árbol; para una técnica de paso de mejora sin regla propia (CI-1a: `tech_without_rule`), la edad de la unidad que mejora (y su variante). `None` si no se puede decidir.
En `review.py`, sustituye las consultas directas de `catalog.tree_status` y `catalog.age` para **técnicas y unidades** en `_unlock`, `_known_requirement`, `_unit_access` y el cálculo de `upgrade_denied` por `knowledge.availability.resolve` y `unlock_age`, de modo que los pasos de mejora sin regla y las claves variantes cuenten como disponibles. El nombre `resolve` ya existe en `review.py` para nombres: importa con alias. Los edificios siguen con `tree_status`. Un caso que no se puede decidir (`unknown`) se trata como hoy (sin hallazgo): nunca emitas una mejora o una opción por una disponibilidad desconocida.
Prueba con un catálogo sintético donde un paso de mejora no tiene regla: antes no aparecía en `line_upgrade_not_ordered` ni como requisito, ahora sí; y uno `unknown` sigue sin aparecer.

### 3. Alternativas del árbol en la ventana de edad (`finding.age_window`)
Cuando `age_window` evalúa al usuario como quien llegó primero y la ventana (Castle o Imperial) es clasificable sin acciones militares (el caso que hoy es mejora), añade el parámetro `tree_options`: hasta cuatro unidades militares accesibles por el árbol en esa edad y al inicio de la ventana (`_unit_access`, civ del usuario), que **no** aparecen en sus órdenes de la ventana, ordenadas de forma determinista (edad de desbloqueo, luego id) y priorizando las que tengan efectos de civilización descritos (`civ_effects` con el mismo formato que en `counter_option`, valor de la edad alcanzada). Cada entrada: `unit_id`, `unit_name`, `age`, `required_tech_name`, `civ_effects`. Excluye unidades económicas y de apoyo. Si no hay ninguna, el parámetro es una lista vacía. No cambia el veredicto ni la prioridad.

### 4. Bonificación de armadura del rival frente a la línea propia (`finding.civ_edge`)
Para el hallazgo del **rival** en un duelo cuando el efecto es de armadura (`kind="armor"`) de clase `melee` o `pierce`: añade `opposes_your_line_damage` (`true`, `false` o `null`). Compara la clase del efecto con la clase de ataque principal de la línea dominante del usuario en el tramo (la de mayor cantidad pedida, ya calculada por `_dominant`): la clase 4 (cuerpo a cuerpo) o la 3 (perforante) con valor de ataque positivo, tomada de `catalog.stat(...,"attacks")` de la unidad ordenada de mayor edad de la línea. Si la línea tiene ataque en ambas clases, o en ninguna, o no hay línea dominante o catálogo, `null`. **Solo enuncia la relación; no estimes la diferencia de daño.** Pruebas: melee frente a melee `true`, melee frente a pierce `false`, línea de monjes o asedio `null`.

### 5. Abstención explícita
Añade el límite `combat_advantage_not_quantified` a `limits` siempre que el informe contenga algún hallazgo de la rama `civ` (`civ_edge`, `civ_edge_unused`, `upgrade_denied`) o `counter_option`. Nunca debe aparecer en `params` de ningún hallazgo un campo llamado `damage`, `hits`, `dps`, `win`, `kills` ni `casualties` (prueba que recorre todos los hallazgos de los informes de prueba). Una prueba comprueba que `review.py` no importa `combat_facts` ni `declared_effects`.

### 6. Versiones
`REVIEW_ALGORITHM_VERSION = 6` y `REVIEW_RULES_VERSION = 6`. Actualiza las pruebas que fijan la versión y la API (que sirve la versión) y regenera `openapi.json` y los tipos web solo si el esquema cambia (lo previsto es que no): `python -m api.export_openapi` y `npm run gen:api`; si no cambian, dilo.

## Criterios de aceptación
1. Las pruebas del núcleo (`PYTHONPATH=src`, en el worktree) y de la API (`.venv-web`, `-s api/tests -t .`) pasan sin regresiones salvo las que fijan la versión.
2. Pyright sin errores nuevos en los archivos tocados.
3. Casos sintéticos para cada sección, incluidos los negativos (`unknown`, sin catálogo, línea ambigua, sin ventana clasificable).
4. Determinismo: dos ejecuciones del mismo informe son idénticas.
5. `git diff --stat` solo muestra los archivos permitidos.
6. Sin datos del juego en el repositorio: solo fixtures sintéticos.

Prohibido: commits, dependencias, subagentes, leer `data/`, red, tocar `web/`.
Informa: cambios por archivo, pruebas y resultados, qué decidiste donde la especificación era ambigua, lo no verificado y desviaciones.
