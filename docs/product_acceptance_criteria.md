# Criterios de aceptación de producto (desde 2026-12-10)

Origen: prueba personal de I1.3 con una partida real (decisión 74). Estos criterios se aplican a C2, a Strategy y a toda fase que cambie la web. **No son un encargo de rediseño:** cada fase los aplica dentro de su alcance aprobado. Prevalecen sobre la dirección visual anterior cuando la contradigan.

## Principios
- **Coach-first y English-first.** Lo principal se entiende en **30 segundos**; el detalle queda disponible bajo demanda.
- Es una herramienta de entrenamiento de AoE2, no un dashboard financiero.
- Inversión nominal ≠ recursos recolectados ≠ gasto efectivo ≠ producción real. Ningún texto, título ni gráfico los confunde.

## Navegación
| Criterio | Cómo se comprueba |
|---|---|
| N1. Pestañas principales: **Match Review · Tactical Map · Economy · Military · Strategy · Execution** (decisiones 94 y 95) | e2e: la navegación muestra solo esas seis pestañas |
| N2. Técnica pasa a **Data & Methodology**, fuera de la navegación principal y sin perder información | e2e: todo el contenido actual de Técnica es accesible desde Data & Methodology |
| N3. Informe y Resumen se consolidan en Match Review, sin bloques repetidos y con utilidad estratégica (C2) | Revisión: ningún dato aparece dos veces en Match Review |

## Economy
| Criterio | Cómo se comprueba |
|---|---|
| E1. Lo primero es una **tabla de comparación directa**: Food, Wood, Gold y Stone, el valor de cada jugador y la diferencia | e2e: la tabla es el primer bloque de datos; la diferencia solo aparece en duelos confirmados o entre dos participantes elegidos, nunca como suma de equipo |
| E2. Menos bloques: se elimina lo que repite información similar (tablas y gráficos que muestran lo mismo) | Revisión: cada bloque responde a una pregunta distinta del jugador |
| E3. Gráficos temporales con **una métrica o recurso a la vez**, elegido por el usuario, que compara a los jugadores por su color | e2e: un selector de métrica y una línea por jugador con su color |

## Military
| Criterio | Cómo se comprueba |
|---|---|
| M1. Prioridad: composición, unidades, mejoras y timings | e2e: el orden de los bloques respeta esa prioridad |
| M2. La inversión nominal militar es complementaria: aparece después o plegada | e2e: la inversión no es el primer bloque |

## Evidencia y metodología
| Criterio | Cómo se comprueba |
|---|---|
| V1. Etiqueta de evidencia (`observed`, `reconstructed`, `estimated`) junto a cada métrica | e2e: cada métrica visible lleva su etiqueta |
| V2. Sin párrafos repetidos de limitaciones; la metodología, en un desplegable por métrica o en Data & Methodology | Revisión: ningún texto de limitación aparece más de una vez por página |

## Dirección visual (estudio previo, sin implementar)
- **Base:** oscura y **neutral**, con menos amarillo y marrón.
- **Color con significado:** los colores de recurso identifican recursos, los de jugador identifican jugadores y la iconografía de AoE2 se usa cuando la evidencia lo permita. **El dorado queda reservado** para elementos especiales.
- **Referencia de simplicidad:** Actividad, con pocos elementos y utilidad inmediata.
- **Antes de implementar:** se estudia con maquetas sobre datos sintéticos y se aprueba.
