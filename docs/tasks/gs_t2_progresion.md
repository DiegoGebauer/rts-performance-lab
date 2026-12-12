# GS-T nivel 2 · Progresión de órdenes tecnológicas por línea militar (#13, #14)

Delegado por Claude. Plan aprobado por el usuario el 2026-12-12: este encargo es el plan, implementa directamente.
Nivel: Feature (motores y contrato de API). Modelo y esfuerzo: `gpt-6.2-sol` `medium`.
Skill: `.claude/skills/aoe2-domain-expert/SKILL.md`. Estudio de base: `docs/technology_progression.md` (no lo rehagas).

## Autorizaciones
Autorizado: el cambio de contrato de API descrito aquí. No autorizado: commits, push, dependencias, configuración, red, leer `data/`, grabaciones o `research/_local`, tocar parser, `ingest/`, `events/`, `metrics/`, `ui/`, `analysis/{strategy,strategy_rules,review,review_rules,investment,counters}.py`.

## Semántica (obligatoria)
- Solo dos niveles: **orden de investigación observada** y **asignación reconstruida** a línea y paso con K1. Nada de completado, estimado, tiempos de investigación, bonificaciones ni tecnologías gratuitas.
- Una orden de unidad no prueba que se creara ni que esté mejorada. Ningún texto dice «upgraded», «researched», «completed», «produced» o «trained».
- Desconocido sigue desconocido. Que un paso no aparezca en el árbol no demuestra que la civ no lo tenga: no lo afirmes.

## Motor
`src/rtslab/knowledge/catalog.py`: método de consulta `lines(civ)` → líneas con al menos un paso de mejora: `{root_unit_id: [(position, unit_id), …]}`, ordenadas por profundidad (1 = primera mejora), usando `line_root`/`upgrade_step` con el mismo mapeo de civ. Catálogo con esquema < 3 o civ no listada: distinguible de «sin líneas». No cambies las consultas existentes.

`src/rtslab/analysis/progression.py` (nuevo, puro, `PROGRESSION_ALGORITHM_VERSION = 1`), a partir de las órdenes de inversión (`kind`, `id`, `player`, `t_ms`, `seq`, `amount`), el catálogo y las civs:
- El paso lleva la tecnología `catalog.upgrade_tech(unit_id)`; sin tecnología conocida, el paso se omite.
- `ordered_s`: tiempos de todas las órdenes de esa tecnología del jugador, en orden cronológico (las repetidas se conservan).
- `units_ordered`: suma de `amount` de las órdenes de unidad cuya unidad es la raíz o un paso de la línea (mismo criterio «amount total» que la composición). `ordered_units`: nombres (`refdata.obj`) de esas unidades.
- Nombre de tecnología: `refdata.tech` (el mismo que usa `military.techs`). Nombre de unidad y de línea: catálogo; si falta, `None`.
- Incluye una línea solo si tiene órdenes de unidad o de alguna de sus tecnologías. Orden de líneas: primera actividad.
- Órdenes con ID `None` o desconocido no se asignan.
- Edad del paso: edad de desbloqueo según el catálogo, o `None`.

## Contrato (versión 4 → 5)
Sección nueva `progression` en `MatchAnalysis`, calculada **al leer**. `STORED_FORMAT_VERSION`, la firma y el build order no cambian: no hay que reprocesar partidas.

- `Progression`: `status` (`ready`|`no_catalog`|`unavailable`), `reason` (mismo conjunto y mismas condiciones que `investment`; esquema de catálogo < 3 → `invalid`), `algorithm_version`, `catalog_id`, `participants`.
- Participante: `player`, `civ`, `status` (`ready`|`unknown_civ`), `lines`.
- Línea: `root_unit_id`, `name`, `evidence="reconstructed"`, `units_ordered`, `ordered_units`, `steps`.
- Paso: `position`, `unit_id`, `unit`, `tech_id`, `tech`, `age`, `ordered_s`, `evidence` (`observed` si hay órdenes; `unknown` si no).

Adaptador en `api/progression.py`; cablealo en `api/main.py`. Regenera `api/openapi.json` (`python -m api.export_openapi`) y `web/lib/api-types.ts` (`npm run gen:api`). Actualiza `api/README.md`.

## Web (`Military`, diseño Obsidian, English-first, textos en `en.ts`)
Sin paneles ni gráficos nuevos. Con `progression` lista y participante `ready`:
- En la composición de unidades, las filas cuyas unidades pertenecen a una línea (`ordered_units`) se sustituyen por **una fila por línea**: «Militia line», barra y total de órdenes de unidad. Sin órdenes de unidad: «No unit orders recorded», sin barra. Las unidades sin línea quedan como hoy.
- Bajo cada línea: estado «Upgrade ordered» / «No upgrade ordered»; una entrada por paso ordenado («Long Swordsman ordered», primer tiempo, etiqueta `observed`, icono de tecnología si existe; si hay repetidas, «N orders» con los tiempos accesibles); los no ordenados en una sola línea atenuada «Not ordered: …». La línea se etiqueta `reconstructed`.
- Una sola nota en el panel: órdenes, no investigación completada; no se descartan cancelaciones ni rechazos; solo se listan las mejoras que el catálogo registra para la civilización.
- El panel de mejoras pasa a «Other upgrades» y excluye las ya mostradas (mismo jugador, tiempo y nombre).
- Sin progresión (`no_catalog`, `unavailable`, `unknown_civ`): todo como hoy más una línea que diga por qué no hay progresión por línea.
- La tabla comparativa de tiempos y el resto de la pestaña no cambian.

## Criterios de aceptación y pruebas (todas sintéticas)
`tests/test_progression.py`: progresión normal; órdenes repetidas; civ sin una mejora (no aparece como paso); variante o sustitución de civ (p. ej. un paso final distinto en otra civ); catálogo incompleto (`requires` ausente, sin `upgrade_tech`, esquema < 3); IDs desconocidos y civ no listada; línea con mejora ordenada y sin unidades, y al revés; una orden al final de la partida no se presenta como completada (no existe campo de finalización).
API: contrato 5, sección presente, estados `unavailable`/`no_catalog`, datos guardados antes siguen leyéndose sin volver a subirlos. Actualiza las expectativas de contrato 4.
Web: pruebas unitarias de los mensajes y de la lógica de agrupación (ponla en `web/lib/`, sin JSX). Fixture nuevo `progression` en `api/tests/coach_fixtures.py` (sin alterar los casos existentes), regenera `web/e2e/coach-fixtures.json`, añade su id en `web/e2e/fixtures.mjs` (y `progression` al payload base) y `web/e2e/progression.spec.ts`, que comprueba la vista y guarda `docs/design/c2b/screens/military-progression-1920.png` a 1920×1080.

## Alcance: archivos que puedes modificar
Los citados arriba, `api/schemas.py`, `web/components/obsidian/military.tsx`, el CSS existente de la web si hace falta para estas filas, `web/lib/`, `web/e2e/`, `api/tests/`, `tests/test_progression.py`. Si necesitas otro, detente e infórmalo.

## Verificación que debes ejecutar
- `PYTHONPATH=src`: `<repo principal>\.venv\Scripts\python.exe -X utf8 -m unittest tests.test_progression tests.test_k1`
- `PYTHONPATH="src;."`: `<repo principal>\.venv-web\Scripts\python.exe -X utf8 -m unittest discover -s api/tests -t .`
- En `web/`: `npm run typecheck`, `npm run lint`, `npm run test:unit`.
No ejecutes Playwright ni la suite completa: lo hace Claude.

Informe final breve: cambios por archivo, pruebas y resultados, y cualquier desviación. Sin subagentes.
