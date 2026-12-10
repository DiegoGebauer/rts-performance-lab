# Motor económico: propuesta (2026-12-10, pendiente de aprobación)

Recupera `docs/investment_engine.md` (3C, 2026-12-08) y `docs/tasks/3c1_order_valuation.md`, y los actualiza con SAGE S2c. **No cambia algoritmos de `metrics/` ni `events/`.**

## Cuatro magnitudes que no se mezclan
| Magnitud | Definición | Hoy |
|---|---|---|
| **Inversión nominal** | Coste de catálogo de lo que el jugador **ordenó** | Calculable (`estimated`) |
| Gasto efectivo | Lo que el juego cobró (sin rechazos ni cancelaciones; con reembolsos) | El motor actual no puede obtenerlo de forma fiable |
| Recursos disponibles (flotación) | Stock en cada instante | El motor actual no puede obtenerlo (P6) |
| Recursos recolectados | Total recogido por recurso | Cota inferior por investigar (P6) |

La interfaz rotula siempre «Inversión nominal ordenada». Nunca «gasto», «economía» a secas ni «recursos».

## Qué cambia respecto a 3C
1. **`amount` = total de la orden** (SAGE S2c: 0 de 69 casos con `amount = 1` y 2–3 edificios subieron la cola más de una unidad). Se elimina el rango `amount … amount·n` para `amount = 1`. Para `amount > 1` con varios edificios la evidencia es débil (3 órdenes): se usa el total y se marca con `ambiguous_amount` hasta la partida de control (P1).
2. **Fiabilidad por tipo**, medida en SAGE: BUILD se materializa en un 98,9 % (890/900) y RESEARCH coincide 251/251 como orden; las unidades, en un 56–94 % (aldeanos). La vista muestra la inversión en unidades como «ordenada» y la de edificios y tecnologías como «ordenada (casi siempre efectiva)», con el dato medido y su fuente.
3. **Tipo de inversión** por edificio de producción, desde el catálogo v2 (Knowledge Engine): económica (aldeanos, TC, campamentos, granjas, mercado y sus tecnologías), militar (unidades y edificios militares, sus mejoras), tecnológica (otras investigaciones), avance de edad. Lo no clasificado se muestra como tal. Sustituye la lista provisional por nombre de `ui/data.py`.
4. **Bonificaciones de civilización:** solo las verificadas una a una (`verified_game`) y registradas como efecto estructurado en el catálogo. Sin evidencia, coste base y aviso «sin bonificaciones aplicadas». Nunca se infiere una bonificación por el nombre de la civ.

## Salida
Por participante (`player`), con su procedencia (build, `catalog.id`, cobertura):

| Dimensión | Valores |
|---|---|
| Recurso | food, wood, gold, stone (y suma «sin ponderar» como cifra secundaria) |
| Edad | Dark, Feudal, Castle, Imperial, «sin determinar» |
| Tipo | economic, military, technology, age_up, unclassified |
| Tiempo | acumulado por minuto de juego |
| Cobertura | órdenes valoradas / totales, IDs sin coste, muros sin valorar |

Se calcula al leer, en `src/rtslab/analysis/investment.py` (puro), y la API lo expone. Sin gráficos nuevos en este incremento: una tabla en Economía y su uso en el Coach («invertiste el doble que tu rival en militar en Feudal»).

## Criterios de aceptación
1. Pruebas unitarias sintéticas para cada caso límite de `docs/investment_engine.md` (repetidas, `amount`, coste desconocido, sin catálogo, team games).
2. Ninguna cifra si falta el catálogo o el build: estado `no_catalog` y motivo.
3. Cobertura ≥ 99 % de órdenes valoradas en las partidas sintéticas que reproducen la forma real; los IDs sin coste se listan.
4. **Validación con SAGE** (las 10 partidas ya descargadas: exports de 60 s, y 3 de ellas a 1 s; build 175278, con el catálogo de ese build):
   - BUILD: inversión nominal frente al coste de los edificios **iniciados** en SAGE. Error objetivo ≤ 2 %.
   - RESEARCH: frente a las tecnologías **completadas**. Error objetivo ≤ 5 %; se documenta cada diferencia.
   - Unidades: se informa la relación nominal / materializada por unidad (sin objetivo; es la magnitud de la sobreestimación).
5. **Validación con mediciones manuales:** si P3 confirma que la pantalla final muestra totales, se compara la inversión nominal con «recursos usados» de esa pantalla en 2–3 partidas propias, previa autorización.
6. Textos: «inversión nominal ordenada», sin presentarla como gasto.

## Incrementos
| # | Contenido | Depende de |
|---|---|---|
| I1 | Valorar órdenes y agregar por recurso, edad, participante y tipo (3C.1 + 3C.2 fusionados) | K1 (tipo por edificio) |
| I2 | Validación SAGE y publicación del error | I1 |
| I3 | Tabla en Economía y hallazgos del Coach | I2 |
| I4 | Bonificaciones verificadas | K2 |
