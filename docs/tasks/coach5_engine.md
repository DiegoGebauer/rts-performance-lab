# Coach 5 y CI-0: motor y API

Delegado por Claude. Plan aprobado por el usuario el 2026-12-14: este encargo es el plan, implementa directamente.
Nivel: Research & Critical. Modelo y esfuerzo: gpt-6.2-sol high.

## Objetivo
El informe debe dar al jugador recomendaciones accionables con evidencia de su partida: qué hizo bien, qué mejorar, cuándo, con qué evidencia, qué alternativa considerar y qué practicar. Sirve en victorias, derrotas y partidas cortas. Antes que forzar un hallazgo, no se emite.

## Archivos que puedes modificar
`src/rtslab/analysis/` (`review.py`, `review_rules.py`, `counters.py`, nuevo `civ_effects.py`), `src/rtslab/knowledge/catalog.py` (solo añadir consultas), `api/` (`schemas.py`, `review.py`, `names.py`, `main.py`, `openapi.json`, `tests/`, `README.md`), `tests/`, `docs/coach_engine.md`.

## Fuera de alcance
`web/`, `metrics/`, `events/`, `ingest/`, `knowledge/bonuses.py` e importadores, el formato almacenado y la firma de análisis, el catálogo de `data/`, dependencias, red. No leas `data/`.

## CI-0: `analysis/civ_effects.py`
Interpreta al leer `catalog.data["civ_texts"][civ]` (solo esquema 4; añade `Catalog.civ_text(civ)` respetando `_civ_names`). Reutiliza `knowledge.bonuses.lines()` para separar viñetas y ámbitos `civ` y `team` (las tecnologías únicas quedan fuera). El texto trae HTML, con este aspecto: `• <frase><br>`, secciones `<b>Team Bonus:</b>`.

Gramática cerrada, una función pura y versionada (`CIV_EFFECTS_VERSION = 1`). Formas (`a/b/c` = un valor por edad; `[edades]` = `in Castle Age`, `in Castle/Imperial Age`, `starting in Feudal Age` o nada):
- `<objetivo> +a[/b[/c]] melee|pierce armor [edades]` y `... melee and pierce armor`
- `<objetivo> +a[/b/c] attack [vs. <texto>] [edades]` (conserva `versus`; un efecto con `versus` no es un bono general)
- `<objetivo> +a[/b/c]% HP [edades]`, `<objetivo> +a[/b] range [edades]`
- `<objetivo> attack|attacks +a[/b/c]% faster [edades]`, `<objetivo> move|moves +a[/b/c]% faster [edades]`
- `<objetivo> train|trains +a[/b/c]% faster [edades]`, `<objetivo> cost|costs -a[/b]% [recurso] [edades]`
- En `a/b/c` los valores siguientes pueden venir sin `+` (`+1/2/3`) o con él (`+1/+2`).

Objetivos (tabla cerrada resuelta contra el catálogo de la civ; si una parte de una lista «A and B» o «A, B» no se resuelve, la línea entera queda sin interpretar):
- `Infantry`: unidades con clase de armadura 1. `Mounted Units`: clase 8. `Cavalry`: clase 8 sin clase 15. `Foot Archers`: clase 15 sin clase 8. `Cavalry Archers`: clase 28. (Clases en `stats["unit"][id]["armours"][i]["Class"]`.)
- `Archery Range Units`, `Stable Units`, `Barracks Units`, `Siege Workshop Units`: `catalog.building(civ, "unit", id)` es el edificio de ese nombre. `Military Units`: la unión de esos cuatro edificios y Castle.
- `<Nombre>-line`: raíz con ese nombre y sus pasos de `catalog.lines(civ)`.
- Nombre exacto de unidad (o plural con `s`/`Warriors`, si es único).

Cada efecto: `civ, scope, kind, damage (melee|pierce|None), values_by_age {edad: valor}, unit_ids, target_text, versus, status="described", source_text`. `status` es siempre `described`: sale de la descripción y no está comprobado en partida. Nunca se deduce nada que la frase no diga. Expón `effects(civ, catalog) -> (lista, líneas_totales, líneas_interpretadas)` y `value_at(effect, age)`.

## Coach 5 (`REVIEW_ALGORITHM_VERSION = 5`, `REVIEW_RULES_VERSION = 5`)
Cada hallazgo gana `verdict`: `strength`, `improvement` o `context`, y `theme`: `timing`, `upgrades`, `economy`, `military`, `matchup` o `civ`. Los params incluyen los nombres ya resueltos (`unit_name`, `tech_name`) y los tiempos en segundos que justifican el hallazgo, para que la web muestre la evidencia sin otra consulta. Los veredictos se refieren al usuario (`me`); lo del rival es `context`.

Umbrales nuevos (hipótesis sin validar, en `DEFAULT_THRESHOLDS`): `age_use_fast_s` 45, `age_use_slow_s` 120, `age_window_min_s` 60, `age_window_idle_min_s` 90, `upgrade_on_time_s` 90, `counter_threat_units_min` 6, `early_military_gap_s` 90, `idle_tc_low_s` 30.

«Orden militar» excluye aldeanos, `ECONOMIC_UNITS` y apoyo; cuenta `amount`.

1. `finding.age_followthrough` (metrics, catalog; theme timing). Para `me` y Feudal, Castle, Imperial con llegada conocida y partida completa: primera orden posterior a la llegada de algo (unidad, edificio o tecnología) cuya `catalog.age(civ, kind, id)` sea esa edad; desde Castle, una orden de Town Center también cuenta. Se excluyen avances de edad, aldeanos y casas. `delay ≤ age_use_fast_s` → strength; `delay ≥ age_use_slow_s` → improvement; sin ninguna orden y `duración − llegada ≥ age_use_slow_s` → improvement con `delay_s = null`. Intermedios, nada. Si alguna orden posterior no puede clasificarse por edad antes de la primera reconocida, no emitir. Params: `age, arrival_s, delay_s, elapsed_s, first_kind, first_id, first_name, rival_delay_s`.
2. `finding.age_window` (metrics, catalog; theme timing). Duelo, ambas llegadas a una edad y diferencia `≥ age_window_min_s`. Ventana entre ambas llegadas. Si `me` llegó antes: órdenes militares o mejoras militares de esa edad en la ventana → strength; si solo hubo Town Centers → context (`use="expansion"`); si no hubo nada de ambos y la ventana `≥ age_window_idle_min_s` → improvement. Si `me` llegó después → context con lo que ordenó el rival. Params: `age, start_s, end_s, gap_s, user_side, use (military|expansion|none), orders` (hasta 4, `{t_s, name, amount}`).
3. `finding.age_click_gap`: añade `villagers_at_click` (aldeanos pedidos antes de cada clic, orden de `players`). `me` antes y con al menos tantos aldeanos → strength; `me` después y con no más aldeanos que el rival → improvement; otro caso → context. Imperial sigue fuera de los destacados.
4. `finding.line_upgrade_not_ordered` (theme upgrades, improvement): generalízalo. Para la línea dominante de `me` en un tramo, `missing` = mejoras ausentes en toda la partida, disponibles para la civ, cuya edad de desbloqueo ya se alcanzó y con al menos `line_upgrade_age_min_s` de tramo: primero el siguiente paso de la línea (`catalog.lines`, `catalog.upgrade_tech`), después las mejoras clave. Un hallazgo por línea, con hasta 3 (`{tech_id, tech_name, unlock_age}`). Mantén `line_units ≥ line_units_min` y el requisito previo conocido. Las mejoras clave van en `counters.py` por **nombre** exacto del catálogo (se resuelve el id; si el nombre no existe, se ignora), con estado `hypothesis`: archer: Fletching, Bodkin Arrow, Ballistics; skirmisher: Fletching, Bodkin Arrow; cavalry_archer: Fletching, Bodkin Arrow, Thumb Ring; knight: Bloodlines, Husbandry, Scale Barding Armor, Chain Barding Armor; scout: Bloodlines, Scale Barding Armor; militia: Forging, Scale Mail Armor, Supplies, Squires; spear: Scale Mail Armor, Squires; eagle: Forging, Squires.
5. `finding.line_upgrade_on_time` (theme upgrades, strength): línea dominante con `≥ line_units_min` y una de esas mejoras pedida como máximo `upgrade_on_time_s` después de la llegada a su edad de desbloqueo. Params: `line, line_units, tech_id, tech_name, age, ordered_s, after_arrival_s`. Uno por línea.
6. `finding.counter_check`: strength si el que ordenó la respuesta es `me`; si no, context.
7. `finding.counter_option` (hypothesis, theme matchup, improvement, solo `me` en duelo): el rival pidió `≥ counter_threat_units_min` de su línea dominante en un tramo; `me` no pidió ninguna unidad de ninguna opción de `COUNTERS` para esa línea desde el inicio de ese tramo hasta el final; y al menos una opción era accesible a `me` (edad alcanzada antes del fin del tramo, árbol y requisito). Params: `age, start_s, opposing_line, opposing_units, options[{unit_id, unit_name, required_tech_name, age, civ_effects[{kind, damage, value, target_text}]}]`. Una vez por línea rival. No afirma que la línea rival atacara.
8. `finding.early_military_gap` (difference, theme military): duelo, ambos con Feudal y primera orden de unidad militar, diferencia `≥ early_military_gap_s`. `me` después y sin lectura de apertura de la familia `fast_castle` → improvement; en otro caso, context. Params: `first_s [..], first_name [..], gap_s, user_side`.
9. `finding.villager_production_gap`: improvement. `finding.villager_production_steady` (estimate, theme economy, strength): Dark y Feudal de `me` comparables, Feudal alcanzada y cada una `≤ idle_tc_low_s`. Params: `ages, idle_tc_s {edad: s}, opponent_idle_tc_s` (igual forma o null).
10. `finding.civ_edge` (fact, evidence estimated, theme civ, context; fuentes metrics y catalog): para cada jugador del duelo (o `me`), efectos de combate (armor, attack sin `versus`, HP, range, attack/move speed) con valor en una edad alcanzada y cuyas `unit_ids` pidió desde esa edad. Máximo 2 por jugador, los de más unidades. Params: `player, kind, damage, value, age, target_text, units (cantidad), unit_names, status`.
11. `finding.civ_edge_unused` (igual tipo, context, solo `me`): un efecto de combate cuyo objetivo tenía unidades accesibles en una edad alcanzada y no pidió ninguna, habiendo pedido `≥ line_units_min` de otras militares. Máximo 1. Sin juicio de error.
12. `finding.upgrade_denied` (fact, theme civ, context): línea dominante con `≥ line_units_min` y una mejora clave con `tree_status == "not_available"` para esa civ. Máximo 1 por jugador. Params: `player, line, line_units, tech_names`.

`finding.age_timing`, `finding.strategy_read`, `finding.investment_overview` y `finding.feudal_military_investment_gap` son `context`.

### Selección
El informe devuelve `strengths` (máx. 2), `improvements` (máx. 3), `strategic` (máx. 4; context de `civ_edge`, `civ_edge_unused`, `upgrade_denied`, `age_window`, `early_military_gap`, `counter_check`, `investment`) y `practice` (máx. 2), todos como prioridades; `headline` se elimina. Orden dentro de cada lista: observado, estimado, hipótesis; luego magnitud. Primero como mucho un hallazgo por `theme` y después se rellena. Si hay `age_window` y `age_click_gap` de la misma edad en la misma lista, queda `age_window`. Sin `me`: `strengths`, `improvements` y `practice` vacíos.

`practice` sale de `recommendation.practice_habit` de los `improvements`, con hábitos distintos. Hábitos: `queue_age_action` (followthrough), `use_age_window`, `match_upgrade_with_line`, `prepare_counter`, `keep_tc_queue` (Dark y Feudal), `scout_first_military` (early_military_gap), `plan_age_click` (click_gap). Cada recomendación repite en params lo necesario para redactar el objetivo (edad, línea, `tech_name`, opciones) y `verdict="context"`. `recommendation.review_window` se conserva.

`limits`: con CI disponible, sustituye `civ_specific_rules_not_modelled` por `civ_effects_described_only`; añade `civ_effects_partial` si alguna línea de las civs presentes no se interpretó. Sin esquema 4, conserva el código anterior. Los hallazgos de catálogo siguen funcionando con esquema 3.

## API
Contrato `7`: `ReviewFinding` gana `verdict` y `theme`; `Review` cambia `headline` por `strengths`, `improvements`, `strategic`. Regenera `api/openapi.json` con `api/export_openapi.py`. Actualiza las pruebas afectadas. No cambia el formato almacenado: las partidas guardadas obtienen el informe nuevo al leerse.

## Criterios de aceptación
- Cada regla tiene prueba positiva y negativa con catálogo y hechos sintéticos (civs y frases inventadas; no copies descripciones del juego al repositorio).
- Pruebas de: partida corta solo Feudal; victoria sin mejoras pendientes (hay `strengths` y puede no haber `improvements`); sin `me`; esquema 3; datos insuficientes (ninguna lista se rellena); diversidad de temas en la selección; gramática que rechaza frases no cubiertas y objetivos ambiguos.
- Determinismo: misma entrada, misma salida.
- `docs/coach_engine.md` describe la versión 5 y CI-0 (tabla de reglas, umbrales, límites).

Skills: aoe2-competitive-coach, aoe2-domain-expert.
Pruebas: con PYTHONPATH="src;.", `D:\Python\rts-performance-lab\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests` y, para la API, `D:\Python\rts-performance-lab\.venv-web\Scripts\python.exe -X utf8 -m unittest discover -s api/tests -t .`.
Tipos: `pyright --pythonpath D:\Python\rts-performance-lab\.venv-web\Scripts\python.exe` sobre los archivos cambiados.
Prohibido: commits, instalar dependencias, subagentes, leer datos privados.
Informa: cambios por archivo, pruebas ejecutadas, lo no verificado y desviaciones.
