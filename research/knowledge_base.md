# Base de conocimiento (consulta: 2026-12-06)

## Fuentes (solo metadatos verificados; contenido y esquemas NO inspeccionados aún)
| Fuente | Licencia | Último push | Uso previsto |
|---|---|---|---|
| SiegeEngineers/aoe2techtree | MIT (código) | 2026-10-27 | Árbol tecnológico, civs, bonus; **los datos de juego derivan de contenido de Microsoft** (ver licensing.md) |
| amrtgaber/aoe2-data-api | MIT | 2025-02-20 | API de datos fan; más antigua, posible desfase de parches |
| aoe2db.com, aoebuddy.com/api | No verificada | — | No consultadas; revisar ToS antes de cualquier uso |
| Datos del propio juego (`resources/`, DAT/JSON locales) | EULA del juego | — | Candidato: extraer estadísticas de tu instalación para uso personal (a investigar; no se tocó) |

## Propuesta
Base propia **versionada por parche** (`game_version` en cada fila), en YAML/JSON + Parquet: civs, bonus, techs, edades, unidades/edificios, costes, tiempos, armaduras, bonus de ataque, counters. Capas separadas:
1. **Hechos** (extraídos, verificables contra el juego).
2. **Juicio estratégico** (counters viables, builds, composiciones) autoría propia, con etiqueta de confianza y fuente.

## Reglas del motor de recomendaciones
- Solo recomendar lo disponible en ese instante: edad alcanzada, tecnologías investigadas/edificios existentes (deducidos de comandos), civ y árbol, recursos estimados con intervalo de error.
- Separar *counter teórico* (tabla de bonus) de *alternativa viable* (coste, tiempo de transición, eco disponible).
- Información conocida: solo lo exploratorio que el jugador pudo ver; si no se sabe (niebla no registrada), marcar "incierto".
- Prohibido usar el resultado final para justificar retroactivamente; evaluar decisión vs. información en el momento.

## Pendiente
Esquemas reales de las fuentes, cobertura del parche actual, y cómo mapear IDs de unidad/tecnología de mgz a la base.

## aoe2techtree como fuente candidata de la KB (Fase 2G; solo inspección, sin implementar)
Commit `e56728e7…` (2026-10-27, "Implement DE Update 188329"). Versión del juego representada: la del update 188329; **no verificada su equivalencia con nuestro build `101.103.57257.0`**.
- `data/data.json` (~1 MB): `civs` (56; listas de ids de Building/Tech/Unit por civ, `era`, `internal_name`), `data` con `Building` (40), `Tech` (201), `Unit` (255) y `unit_upgrades` (120), con `Cost`, `HP`, `Attack`, `Armours`, `TrainTime`/`ResearchTime`, `Range`, `LanguageNameId`, `internal_name`. Por id de objeto (83 = Villager, 74 = Militia). Costes y tiempos **sin validar contra el juego** (p. ej. coste de Militia 50 comida + 20 oro en el archivo).
- `data/trees/<CIV>.json` (56): nodos `units_techs` y `buildings` con `node_id` (id de objeto/tecnología), `name` en inglés, `picture_index`, `use_type` (Unit/Building/Tech), `node_type` (Unit, UnitUpgrade, UniqueUnit, Research…), `age_id`, `building_id`. Es la tabla que relaciona **nombre ↔ id ↔ icono**.
- `data/locales/<idioma>/strings.json` (17 idiomas; 1103 cadenas en inglés). Los `LanguageNameId` de `data.json` no resuelven siempre en estas cadenas (p. ej. Villager no), así que los nombres fiables salen de los árboles.
- Imágenes: `img/Unit` (315), `img/Tech` (121), `img/Building` (51), `img/Civs` (62), `img/Ages` (8), `food/wood/gold/stone.png`; PNG, nombradas por `picture_index`, **no por id de objeto** (48×48; civs 104×104; recursos 20×20). `ror/` y `chronicles/` pertenecen a otros modos.
- Inconsistencias: 2 ids con varios `picture_index` (Monk 125 con 11, Trade Cart 128 con 5; se usa el más frecuente) y diferencias de nombre con aocref (Maya/Mayans, Trebuchet/Trebuchet (Packed)).
