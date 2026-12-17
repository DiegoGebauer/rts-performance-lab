---
name: aoe2-domain-expert
description: Responder o implementar con datos de reglas de AoE2 (disponibilidad por civilización, edad, edificio, requisitos, línea de mejoras, sustitutos, costes y tiempos base) consultando el catálogo versionado por build de RTS Performance Lab en lugar de la memoria. Úsala al escribir reglas del Coach, contras o alternativas, al revisar textos que afirman hechos del juego o al preparar I1.
---

# Dominio AoE2: reglas del juego

Skill de desarrollo para Claude y Codex. No forma parte del producto. El conocimiento del juego vive en el catálogo, no en esta skill.

## Regla principal
No afirmes de memoria un hecho que el catálogo puede responder. Si el catálogo no lo tiene, el hecho es **desconocido**: decláralo "sin verificar" o pide una fuente. Todo hecho depende del **build**: cita el build y la versión del catálogo.

## Cómo consultar
- Código: `src/rtslab/knowledge/catalog.py` (esquema 3). Obtén el catálogo con `catalog.load(build, data_dir)` y comprueba que `state == "ok"`. El Coach exige esquema 3 o superior.
- Por civilización: `available`, `tree_status`, `age`, `building`, `requires`, `line_root`, `substitutes`. Global: `fact(kind, id, field)` y `upgrade_tech(unit_id)`.
- Disponibilidad coherente: `knowledge/availability.py` (`resolve` devuelve `available`, `not_in_tree` o `unknown`; `scripts/check_availability.py` lista las inconsistencias) y `knowledge/requirements.py`.
- Efectos y estadísticas (experimental, `docs/ci1_effects.md`): `knowledge/effects.py`, `analysis/civ_effects.py`, `effective_stats.py`, `declared_effects.py` y `combat_facts.py`. Sin efectos de tecnología, las estadísticas finales salen `unknown`, nunca la base.
- Estados de un hecho (`source`, `verified_replay`, `verified_game`, `conflict`, `unknown_*`) y reglas de normalización: `docs/knowledge_architecture.md` "Consultas".
- Nombres e IDs (civ, unidad, tecnología, mapa): `src/rtslab/knowledge/refdata.py`.
- Sin datos privados: para probar, usa los fixtures sintéticos (`api/tests/coach_fixtures.py`, `tests/test_k1.py`). El catálogo importado en `data/knowledge` es público, pero no hace falta leerlo para escribir código.

## Trampas
- `not_listed` no prueba que una civ no tenga algo: los edificios sustituidos y algunas unidades regionales quedan fuera del árbol.
- Los costes y tiempos son **base**. Las bonificaciones de civ existen como texto y solo parte se interpreta (estado `described`, nunca `verified`); los efectos de las mejoras no están en el catálogo. Lo no modelado es desconocido.
- `not_in_tree` nunca afirma imposibilidad, y un requisito del árbol puede ser un enlace y no un requisito duro.
- El primer paso de una línea de mejoras puede venir como relación "Unit" en la fuente; `line_root` y `upgrade_step` ya lo resuelven (`docs/tasks/k1_auditoria.md`).
- Capa 1 (reglas del juego, con fuente) y capa 2 (estrategia curada) no se mezclan: `docs/knowledge_engine_v2.md`. Un contra o una alternativa es estrategia, es decir, una **hipótesis** que primero se valida contra el árbol de la civ, la edad alcanzada y la mejora necesaria (decisiones 57 y 69 en `docs/product_decisions.md`).
- Órdenes de monjes ≠ monjes en el ejército.

## Si falta un dato
1. Busca si una fuente autorizada y con licencia compatible lo cubre: `research/knowledge_base.md`, `research/licensing.md`, `research/aoe2_referencias_externas.md`.
2. Propón añadirlo al catálogo o a la capa curada con su fuente, su build y una prueba. No lo escribas en código, en una skill ni en un texto.
3. Hasta entonces, el producto lo muestra como hipótesis o no lo muestra.

## Terminología
Términos competitivos en inglés (English-first): `research/competitive_glossary.md`. La redacción del Match Review corresponde a la futura skill `aoe2-competitive-coach`.

## Errores frecuentes
- Afirmar de memoria una disponibilidad, un coste o un requisito, o usar un catálogo de otro build.
- Tratar un counter como un hecho (es hipótesis de la capa 2) o una estadística base como la efectiva.
- Contar el tiempo anterior a que una opción estuviera disponible (edad, civ, requisito) como retraso del jugador.

## Detente y consulta si
El dato solo saldría del DAT o del juego, exige instalar o importar un catálogo nuevo, o la fuente tiene licencia o alcance sin declarar. Propón la adición con fuente, build y prueba.
