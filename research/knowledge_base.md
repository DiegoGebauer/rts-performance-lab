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
