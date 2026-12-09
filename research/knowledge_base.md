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
Commit `e56728e7…` (2026-10-27, "Implement DE Update 188329"). Equivalencia con nuestras grabaciones: ver Fase 3A.
- `data/data.json` (~1 MB): `civs` (56; listas de ids de Building/Tech/Unit por civ, `era`, `internal_name`), `data` con `Building` (40), `Tech` (201), `Unit` (255) y `unit_upgrades` (120), con `Cost`, `HP`, `Attack`, `Armours`, `TrainTime`/`ResearchTime`, `Range`, `LanguageNameId`, `internal_name`. Por id de objeto (83 = Villager, 74 = Militia). Costes y tiempos **sin validar contra el juego** (p. ej. coste de Militia 50 comida + 20 oro en el archivo).
- `data/trees/<CIV>.json` (56): nodos `units_techs` y `buildings` con `node_id` (id de objeto/tecnología), `name` en inglés, `picture_index`, `use_type` (Unit/Building/Tech), `node_type` (Unit, UnitUpgrade, UniqueUnit, Research…), `age_id`, `building_id`. Es la tabla que relaciona **nombre ↔ id ↔ icono**.
- `data/locales/<idioma>/strings.json` (17 idiomas; 1103 cadenas en inglés). Los `LanguageNameId` de `data.json` no resuelven siempre en estas cadenas (p. ej. Villager no), así que los nombres fiables salen de los árboles.
- Imágenes: `img/Unit` (315), `img/Tech` (121), `img/Building` (51), `img/Civs` (62), `img/Ages` (8), `food/wood/gold/stone.png`; PNG, nombradas por `picture_index`, **no por id de objeto** (48×48; civs 104×104; recursos 20×20). `ror/` y `chronicles/` pertenecen a otros modos.
- Inconsistencias: 2 ids con varios `picture_index` (Monk 125 con 11, Trade Cart 128 con 5; se usa el más frecuente) y diferencias de nombre con aocref (Maya/Mayans, Trebuchet/Trebuchet (Packed)).

## Fase 3A: cobertura verificada (2026-12-08)
Método: commit `e56728e7` (sigue siendo la punta de `master`), descargado sin imágenes y cruzado con las 13 grabaciones locales (12 de 1v1 y una 4v4; 5.408 órdenes). Nada de la fuente se copió al repositorio.

### Versión del juego
- La cabecera de las 13 grabaciones (`v101.103.57257.0`, save 68.9) contiene en el byte 16, como `u32`, el valor **188329**, el mismo número de update del commit. El nombre de archivo es coherente: 188329 mod 65536 = 57257 (observación, no regla documentada).
- Esto prueba que replay y fuente declaran el mismo update. **No** prueba que cada valor de la fuente sea correcto: ningún coste se ha contrastado en el juego.

### Origen de los datos
`scripts/generateDataFiles.py` lee con `genieutils-py` el DAT de una instalación del juego, las cadenas de texto y los árboles por civ. Costes y estadísticas salen de la civ 0 (Gaia): son **valores base**, sin bonos de civ ni efectos de tecnologías.

### Correspondencia de IDs
| Tipo | Resultado |
|---|---|
| Unidades | 29/29 IDs observados presentes en `data.Unit` |
| Tecnologías | 35/43 en `data.Tech`; las 8 restantes son mejoras de línea, en `unit_upgrades` (indexada por **unidad destino**; el id de tecnología va en `ID`) |
| Edificios | 21/25; faltan 4 variantes de puerta (490, 796, 800, 804): necesitan alias |
| Civs | La fuente no trae id numérico: hay que mapear por nombre (`Maya` en aocref = `Mayans`). Las civs de Chronicles quedan fuera de `data/` |
| Edad | 0 órdenes de unidad o tecnología emitidas antes de la edad que indica el árbol |
| Duraciones del TC | 9/9 de `refdata.TC_SECONDS` coinciden |
| Árbol de la civ | Tras resolver mejoras quedan 58/5.408 órdenes fuera: 46 de "Camel Scout" (1755), 8 puertas, 3 Mill de Poles (su árbol tiene Folwark) y 1 Monastery de Armenians (Fortified Church) |

**Hallazgo importante:** las órdenes de producción usan el ID **base de la línea**, no la unidad mejorada: en las 13 partidas no aparece ningún ID mejorado, y hay 161 órdenes de Militia (74) posteriores a pedir Man-at-Arms. El caso de 1755 es lo mismo: civs con camellos piden en Castle Age el id base que solo el árbol de Gurjaras declara (1755 → 329 Camel Rider). La unidad efectiva debe **reconstruirse**. Las líneas se obtienen uniendo `link_id` de los 56 árboles.

### Qué contiene y en qué forma
| Información | Forma |
|---|---|
| Costes de unidades, edificios, techs y mejoras | Estructurada (base) |
| Tiempos de entrenamiento, construcción e investigación | Estructurada (base) |
| HP, ataque, armadura, alcance, velocidad | Estructurada (base) |
| Clases de armadura y bonos de ataque | Estructurada (34 clases usadas); los nombres de clase están en `js/techtree.js` |
| Líneas y mejoras | Estructurada, requiere unir árboles |
| Disponibilidad por civ y edad; unidades únicas | Estructurada (`node_status`, `age_id`, `node_type`) |
| Bonos de civ y de equipo, descuentos, mejoras gratuitas | **Solo texto** (56/56 civs con bono de equipo; 43 mencionan descuentos de coste y 21 algo gratis, según búsqueda de patrones) |
| Efectos de tecnologías | **Solo texto**; la estructura está en el DAT y el generador no la exporta |
| Costes efectivos tras bonos, velocidad de TC por civ, efectos de equipo | Requiere **reconstrucción** y verificación |

### Restricciones de reutilización
La licencia MIT cubre el código del proyecto. Los valores, nombres y textos derivan de archivos del juego (© Microsoft) y las Game Content Usage Rules restringen la ingeniería inversa y el uso comercial: ver `licensing.md`. Propuesta: no versionar `data.json`, árboles ni textos; importarlos en local, como los iconos.
