# Coach 5: Match Review

Delegado por Claude. Plan aprobado por el usuario el 2026-12-14: este encargo es el plan, implementa directamente.
Nivel: Feature. Modelo y esfuerzo: gpt-6-luna medium.

## Objetivo
Match Review debe leerse en menos de un minuto: qué se hizo bien, qué mejorar, lectura estratégica, momentos y qué practicar, con la evidencia a un clic. La API ya entrega el contrato 7 (`review.strengths`, `improvements`, `strategic`, `practice`; cada hallazgo con `verdict`, `theme`, `params`). Los params de cada regla están en `docs/coach_engine.md` y en `src/rtslab/analysis/review.py`.

## Archivos que puedes modificar
`web/components/review.tsx`, `web/components/obsidian/lanes.tsx`, `web/lib/`, `web/app/globals.css`, `web/e2e/` (no las capturas versionadas de `docs/design/`).

## Fuera de alcance
API, motores, otras páginas salvo lo imprescindible para compilar, dependencias, rediseño visual. Reutiliza `Panel`, `EvidenceTag`, `PlayerKey` y los tokens actuales.

## Estructura de Match Review (textos en inglés, en `lib/messages/en.ts`)
1. **What you did well** y **What to improve**: dos paneles (en columnas desde 900 px, apilados debajo). Máximo 2 y 3.
2. **Strategic review**: los hallazgos `strategic` y, debajo, la lectura de apertura, transición y plan con su enlace a Strategy.
3. **Key moments** (Lanes).
4. **Practice next**: máximo 2.
5. El mapa se mantiene al final. **Quita el panel «At a glance»**: esas cifras ya están en Economy, Military y Performance. Ajusta las pruebas que lo nombran.

Cada tarjeta: una frase con qué pasó y cuándo; una línea `Consider:` cuando haya alternativa; `<details>` «Evidence» con los tiempos, órdenes y cantidades de sus params, el origen (recorded orders / estimate / civilization description, not verified in game) y un límite breve cuando aplique («Orders show intent, not units produced», «The recording does not show fights»); y el `EvidenceTag`. La frase nunca atribuye la victoria o la derrota ni afirma que una unidad atacó, murió o llegó a producirse.

## Textos
`{t}` es m:ss; `{gap}`/`{delay}` son duraciones m:ss. «You» es `me`; el otro es «your opponent». Sin `me`, usa los nombres de jugador y ningún texto en segunda persona.

| Hallazgo | Frase | Consider |
|---|---|---|
| followthrough, strength | You used {age} right away: {first_name} ordered {delay} after you arrived. | — |
| followthrough, improvement | Your first {age} order came {delay} after you arrived: {first_name} at {t}. / con `delay_s` null: You ordered nothing from {age} in the {elapsed} after arriving at {t}. | Decide what {age} is for before you click up: an upgrade, a new unit or another Town Center. |
| age_window, me antes, military | You reached {age} {gap} before your opponent and used the window: {orders}. | — |
| age_window, me antes, expansion | You reached {age} {gap} before your opponent and put the window into Town Centers. | — |
| age_window, me antes, none | You reached {age} {gap} before your opponent and ordered no {age} military unit or upgrade in that window. | Turn an age lead into something: a {age} unit or upgrade, or an extra Town Center if you are booming. |
| age_window, me después | Your opponent reached {age} {gap} before you and ordered {orders / no {age} military / Town Centers} in that window. | — |
| age_click_gap, strength | You clicked {age} {gap} before your opponent with at least as many Villagers ordered ({a} vs {b}). | — |
| age_click_gap, improvement | You clicked {age} {gap} after your opponent without ordering more Villagers ({a} vs {b}). | Check what delayed the click: the openings were in the same family. |
| line_upgrade_not_ordered | You ordered {line_units} {line} units in {age} and never ordered {tech_name, …}. | Research {primer tech} once you commit to {line}, before adding more of them. |
| line_upgrade_on_time | You backed your {line} with {tech_name}, ordered {after_arrival} after reaching {age}. | — |
| counter_check, strength | You ordered {ordered_root_name} while your opponent was ordering {opposing_line}: a recognised answer. | — |
| counter_check, context | Your opponent ordered {ordered_root_name} while you were ordering {line}. | — |
| counter_option | Your opponent ordered {opposing_units} {opposing_line} units in {age} and you ordered none of the usual answers. | Options your civilization had: {unit} (needs {tech}; civ bonus: {efecto}), … |
| early_military_gap, me después | Your first military unit ({name} at {t}) came {gap} after your opponent’s ({name} at {t}). | (solo improvement) Scout early in Feudal and decide whether you need a defence before their units arrive. |
| early_military_gap, me antes | Your first military unit came {gap} before your opponent’s. | — |
| villager_production_gap | Your Town Center was idle for an estimated {idle} TC-seconds in {age}{comparación}. | Queue Villagers first, then give army orders. |
| villager_production_steady | You kept your Town Center busy through Dark and Feudal (estimated idle {x} s and {y} s). | — |
| civ_edge | {Your / Your opponent’s} {target_text}: {efecto} in {age} from the civilization bonus; {units} ordered. | (rival) Account for this bonus before taking an even fight. |
| civ_edge_unused | Your civilization also gives {target_text} {efecto} from {age}; you ordered none this game. | — |
| upgrade_denied | {Your / Your opponent’s} civilization does not get {tech_names}, which matters for a {line} plan. | — |

`{efecto}`: `+v melee armor`, `+v pierce armor`, `+v attack`, `+v% HP`, `+v range`, `attacks v% faster`, `moves v% faster`.

**Practice next** (por `params.habit`, concreto con los params):
- `queue_age_action`: When you click up to {age}, decide your first {age} order and queue it as you arrive.
- `use_age_window`: When you reach {age} first, commit the lead to one thing before your opponent arrives.
- `match_upgrade_with_line`: Next time you go {line}, queue {tech_name} once you commit.
- `prepare_counter`: When you scout {opposing_line}, pick an answer early: {primeras dos opciones}.
- `keep_tc_queue`: Keep a Villager queued at your Town Center through the age-up.
- `scout_first_military`: Scout at the start of Feudal and set up a defence before their first units.
- `plan_age_click`: Choose a Villager count for your {age} click before the game and check it afterwards.

Vacíos: fortalezas, «Nothing in this recording met the bar for a clear strength.»; mejoras, «No improvement met the bar. A recording cannot show every part of play.»; sin identidad, «Choose which player you are to get personal findings.»; práctica, el texto actual según estado. Con `state: insufficient` se mantiene el aviso actual.

## Correcciones
- **Insufficient signals:** si todos los niveles de todos los jugadores visibles son `insufficient_signals` o `unsupported`, una sola frase: «Not enough recorded orders to read openings or plans in this game.» Si no, muestra por jugador solo los niveles con lectura (classified o ambiguous), y «No clear read» si no tiene ninguno. No cambia la pestaña Strategy.
- **Key moments:** las etiquetas no se superponen. Coloca cada una según su intervalo horizontal estimado (ancho según el texto y el anclaje, también `end` cerca del borde derecho) en tres filas; si no cabe en ninguna, se omite en el gráfico y sigue en «Moments by player». Extrae la colocación a una función pura con prueba unitaria.

## Criterios de aceptación
- `npm run gen:api`; typecheck, lint, `test:unit` y la suite e2e completa sin fallos, con `web/e2e/coach-fixtures.json` y `fake-api.mjs` al contrato 7.
- Pruebas unitarias de cada texto de la tabla (incluidas las variantes) y e2e de: las cinco secciones, evidencia desplegable por teclado, colapso de Insufficient signals, partida sin identidad y vista de 390 px sin desplazamiento horizontal.
- La suite e2e reescribe capturas en `docs/design/`: no las entregues como cambios.

Skills: aoe2-competitive-coach.
Prohibido: commits, instalar dependencias, subagentes, leer datos privados.
Informa: cambios por archivo, pruebas ejecutadas, lo no verificado y desviaciones.
