# Game State Engine: matriz de viabilidad (2026-12-10)

Consolida, sin repetirlas, las fases 1C–1E (`research/future_state_reconstruction.md`), `research/housed_time.md`, SAGE S0–S2c, `research/official_sources_matrix.md` y `research/competitive_glossary.md`. Añade TownBell (leída el 2026-12-10), la vía estadística con SAGE y las pruebas acotadas que faltan. Sin implementación.

## Regla de mensaje (decisión del usuario, 2026-12-10)
Nunca decir que «la grabación no permite conocer» un dato. Decir que **nuestro motor actual no puede obtenerlo o reconstruirlo de forma fiable**. El replay es una lista de comandos que el juego vuelve a simular: el estado está implícito en ella, y lo que falta es un motor capaz de reconstruirlo. Hay 10 textos que cambiar (lista en `docs/next_task.md`).

## Clases de obtención
1. **Directo:** está escrito en el replay.
2. **Reconstruible:** se deduce de forma determinista de los comandos.
3. **Catálogo:** se calcula con comandos + catálogo por build (costes, tiempos, edades).
4. **Simulación:** exige ejecutar la lógica del juego (recolección, combate, rutas).
5. **Fuente autorizada adicional:** observación manual, dataset abierto o acuerdo.
6. **Hoy no fiable:** no lo obtenemos con calidad publicable.

## Matriz por dato
| Dato | 1 Directo | 2 Reconstruible | 3 Catálogo | 4 Simulación | 5 Fuente adicional | Estado hoy | Siguiente prueba |
|---|---|---|---|---|---|---|---|
| Food / Wood / Gold / Stone collected | No | Solo una **cota inferior**: recolectado ≥ gasto aceptado − recursos iniciales ± mercado y tributos | Costes para el gasto | Exacto | Pantalla final del juego (totales, manual) · SAGE (verdad de estado) | 6 | P3, P6 |
| Resources spent | No | Órdenes con su coste | **Gasto nominal ordenado**: casi exacto en BUILD (890/900 se materializan) y RESEARCH; sobreestima en unidades (56–94 %) | Gasto efectivo | SAGE | 3 (nominal, `estimated`) | Propuesta económica |
| Floating resources | No | No sin recolección | No | Exacto | SAGE | 6 | P6 (si la cota es útil) |
| Villager count | No | Cota superior = 3 + órdenes | Duración de cola | Exacto (muertes y rechazos) | SAGE para un modelo estadístico; pantalla final (máximo) | 6 | P5 |
| Villagers per resource | No | Parcial: órdenes de recolección aldeano → objetivo; falta el tipo de objeto y no se ven muertes ni reasignaciones automáticas | — | Exacto | SAGE | 6 | P7 |
| Idle TC | No | Estimación de cola | Tiempos de cola | Exacto | SAGE (1 s) | 3 (`estimated`; error conocido) | **E6a** |
| Idle villagers | No | No (no se ve cuándo termina una tarea) | — | Exacto | SAGE · CaptureAge manual | 6 | P5 (solo si P5 funciona) |
| Housed time | No | Proxy por casas ordenadas: **falla** (1B) | Capacidad por edificio | Exacto | SAGE (edificios terminados) · pantalla manual | 6 | P8 |
| Actual military production | No | Órdenes | Tiempos | Exacto | SAGE (entidades creadas) | 1 (órdenes) | P5 |
| Army composition | No | Composición **ordenada** | Líneas y mejoras | Viva: exacto | SAGE | 2 (ordenada) | P5 |
| Technology state (mejoras de las líneas militares) | Órdenes `RESEARCH`: la orden, no la finalización | Progresión de órdenes por línea; una orden del paso n+1 implica el paso n (hipótesis por validar) | Líneas, pasos, edad, requisitos (K1); tiempos base (solo 3 verificados) | Cola, cancelaciones y bonificaciones | SAGE (estado de RESEARCH) | 2 (órdenes; sin estado) | **Technology State Engine** futuro: `docs/technology_progression.md` |
| Army value | No | Valor **nominal ordenado** | Costes | Valor vivo | SAGE | 3 (nominal) | Propuesta económica |
| Kills and losses | No | No | — | Exacto | Pantalla final (totales, manual) · SAGE (muertes) | 6 | P3 |
| Damage dealt / received | No | No | — | Exacto (ni el gRPC trae evento de daño) | SAGE (tabla de daño, 60 s) | 6 | Fuera de prioridad |

## Vías hacia el estado del motor
| Vía | ¿Autorizada? | ¿Usuario instala algo? | Estado |
|---|---|---|---|
| gRPC del juego durante la reproducción | **No** (sin mecanismo autorizado; certificados de terceros; AGPL) | Sí, el juego | Descartada (1D). No es la única alternativa |
| Simular el juego por nuestra cuenta | Sí técnicamente | No | Coste muy alto y error acumulado. Solo submodelos acotados (cola de TC, capacidad) |
| Ejecutar el juego en nuestros servidores | Sin licencia para uso comercial | No | Descartada salvo acuerdo con World's Edge |
| Modelos estadísticos entrenados con SAGE (comandos → estado) | Exports CC0; derivados de CaptureAge por terceros: **revisar antes de uso comercial** | No | **Línea experimental de ML** (ver abajo); después de la reconstrucción determinista y las fuentes autorizadas |
| Pantalla final de estadísticas del juego, anotada a mano | Sí, uso personal | No (calibración interna) | Por verificar qué muestra al terminar un replay (P3) |
| CaptureAge manual (tooltips y valores) | Uso personal, no automatizado | No (calibración interna) | Pendiente desde 1E |
| Captura de pantalla durante la reproducción (estilo Squire) | Pasiva, uso personal | Sí | Solo calibración interna, nunca producto |
| Acuerdo con World's Edge o CaptureAge | Por obtener | No | Contacto **pospuesto** por el usuario |

## Terceros: anunciado frente a verificado
| Herramienta | Anuncia | Verificado por nosotros |
|---|---|---|
| TownBell (leída 2026-12-10) | 300+ métricas del flujo de comandos; Idle TC; continuidad de aldeanos; «curvas de gasto exactas por recurso»; control de mapa y atención de cámara. Dice que **no** muestra recolección ni bajas porque «los replays no las contienen», y muestra «n/a» en vez de 0. Usa aoc-mgz (MIT) y dice adaptarse a los parches «en días» | Nada medido. Sin código ni método. Su «gasto exacto» es gasto **ordenado** (como nuestra inversión nominal). Es solo una referencia funcional: valida que el gasto por recurso y la continuidad de aldeanos aportan valor |
| AoE2 Insights Pro | Idle TC, aldeanos ociosos, flotación, valor militar vivo, batallas | Estado real del motor; método no publicado. Inferencia: proceso costoso por partida |
| CaptureAge | Estado completo del motor | Cliente externo con el juego en marcha; no automatizable por términos |
| AoE2 Squire (MIT) | Ociosos, housing y flotación por **pantalla** | Diseño leído; exige app local |
| SAGE (CC0) | Estado a 1 s y 60 s | **Verificado:** BUILD 900/900, colas 1 601/1 601, RESEARCH 251/251, edades 36/36, `amount` = total, Idle TC subestimado 6/6. Solo build 175278 y ELO 2100–2300 |

## Preguntas sin respuesta y pruebas acotadas
Cada prueba es pequeña, local y sin descargas nuevas salvo donde se indica. Ninguna se ejecuta sin aprobación.

| # | Pregunta | Prueba | Coste | Requiere |
|---|---|---|---|---|
| P1 | ¿`amount` con varios edificios y la cancelación de cola funcionan igual en 188329? | Partida de control de 5 min contra la IA con acciones anotadas (`docs/investment_engine.md`) | 10 min del usuario | Autorizar esa grabación |
| P2 | ¿Una versión de aoc-mgz posterior a 1.8.51 lee la cabecera 68.9? (TownBell dice usar aoc-mgz) | Leer el changelog y las versiones publicadas de aoc-mgz (solo lectura web) | 15 min | Nada; instalar requeriría otra aprobación |
| P3 | ¿Qué muestra la pantalla de estadísticas al terminar un replay en el juego (recolectado por recurso, bajas, aldeanos máximos)? | El usuario abre un replay propio, lo lleva al final y anota o captura los valores | 10 min del usuario | Nada (el usuario lo hace) |
| P4 | ¿Qué definen los tooltips de CaptureAge para Idle TC y housed? | Lectura manual del tooltip detallado | 5 min del usuario | Nada |
| P5 | (ML, experimental) ¿Un modelo simple entrenado con SAGE estima aldeanos reales y producción efectiva desde las órdenes con error útil? | Con las 10 partidas SAGE ya descargadas (60 s; 3 también a 1 s), validación cruzada por partida; comparar con la cota «3 + órdenes» | 1 día | Aprobación; sin descargas |
| P6 | ¿La cota inferior de recolección (gasto aceptado − iniciales) se acerca a lo recolectado real? | Mismas partidas SAGE: cota frente a `food_total…` real por minuto | ½ día | Aprobación |
| P7 | ¿Se puede saber a qué recurso se asigna cada aldeano con los comandos? | Inspeccionar en SAGE los comandos de recolección y su objetivo frente al estado | ½ día | Aprobación |
| P8 | ¿La capacidad desde edificios **terminados** explica la población real (housed)? | SAGE 1 s: entidades terminadas frente a `population` (S2c §6) | ½ día | Aprobación |
| P9 | ¿Hay datos SAGE más cercanos a 188329 y a ELO 800–1600? | Listar el índice del dataset (metadatos, sin descargar partidas) | 1 h | Aprobación de la consulta |

**Orden recomendado (decisión del usuario: determinista y fuentes autorizadas antes que modelos predictivos):** P3 y P4 (manuales, gratis) → P2 → P1 → P6 y P8 (reconstrucción determinista sobre SAGE ya descargado) → P7 → P5 (ML). Ninguna entrena modelos ni descarga datos todavía. Si fallan, esas métricas quedan como «el motor actual no puede obtenerlas de forma fiable».

## Línea experimental de Machine Learning (registrada el 2026-12-10, sin ejecutar)
Hipótesis: un modelo que relacione los comandos de un replay con el estado medido en SAGE podría estimar aldeanos reales, producción efectiva, recursos u ociosidad. **No está demostrado** y no se entrena nada todavía.
Condiciones para cualquier estimación futura:
1. Antes, agotar la reconstrucción determinista (P6, P8, P7) y las fuentes autorizadas (P3, P4). El modelo solo cubre lo que ellas no resuelven.
2. Incertidumbre explícita por valor (intervalo de predicción), no solo un punto.
3. Validación independiente: separación por partida y por jugador (un jugador no aparece en entrenamiento y prueba), y un conjunto reservado que no se toca hasta el final. Baseline sencillo obligatorio (p. ej. la cota «3 + órdenes» o una proporción media).
4. Análisis de generalización entre jugadores, civilizaciones, mapas, ELO y parches. Hoy SAGE cubre un build (175278), Arabia 1v1 y ELO 2100–2300: **no representa** 800–1600 ni el build 188329.
5. Etiqueta propia en la interfaz (`estimated`, «estimación estadística»), nunca «observado» ni estado real.
6. Reproducibilidad: semilla, versión de datos (revisión SAGE fijada), versión del modelo y del extractor de características.
7. Uso comercial sujeto a revisar la licencia de los datos de origen (CC0 de los exports; datos derivados del juego y de CaptureAge).

## Cota inferior de recursos recolectados: revisión
Para cada recurso *r* y cada instante *t*, por conservación:

`recolectado_r(t) = stock_r(t) − iniciales_r − entradas_r(t) + gasto_r(t) − reembolsos_r(t)`

Como `stock_r(t) ≥ 0`:

`recolectado_r(t) ≥ gasto_r(t) − reembolsos_r(t) − iniciales_r − entradas_r(t)`

| Término | ¿Lo conocemos? | Efecto si se ignora |
|---|---|---|
| **Gasto** | Solo el **ordenado**. Una orden rechazada no cobra y una cancelada reembolsa. Usar el ordenado puede **romper** la cota (darla por encima de la verdad) | La cota deja de ser válida |
| Gasto seguro | Solo los avances de edad con llegada observada están cobrados con certeza. Edificios (98,9 % en SAGE) y tecnologías son casi seguros, no seguros | Cota válida pero débil |
| Recursos iniciales | Dependen de la configuración de la partida y de la civ (bonificaciones de inicio) | Error fijo |
| Mercado | `BUY`/`SELL` se observan; el precio es reconstruible si se conocen las reglas y la secuencia completa, pero no si la transacción se ejecutó | Entradas omitidas → cota inflada |
| Tributos | Comando observado con cantidad; comisión según tecnologías; solo en partidas por equipos | Ídem |
| Bonificaciones de civ | Descuentos (cambian el gasto real), tecnologías gratuitas, recursos al avanzar de edad o al investigar | Gasto mal valorado o ingresos omitidos |
| Otros ingresos | Reliquias, comercio (carretas, cocas), ingresos por combate o por edificios especiales según la civ: no se observan como comando | Ingresos omitidos → cota inflada |

Conclusión: una cota **estrictamente válida** solo admite gasto seguro e ingresos acotados, y será débil. Con gasto ordenado es una **estimación con intervalo**, no una cota. P6 mide en SAGE cuánto se viola o se aleja de la verdad por minuto, y por qué término. Se rotula «recolectado al menos (estimado)» solo si P6 muestra que no se viola en ninguna partida.

## Límites
Sin acceso a memoria, inyección, elusión, scraping no autorizado ni asistencia en vivo. Sin aplicaciones externas para los usuarios. SAGE es referencia experimental, no verdad absoluta, y no representa todavía a 800–1600 ni al build 188329.

## Fase 1: reconstrucción temporal (2026-12-13)
Implementada y medida; contrato y resultados en [../docs/game_state_engine.md](../docs/game_state_engine.md). Actualiza esta matriz solo en lo experimental:
- **Reconstruible y validado en 175278:** ID de instancia de parte de los edificios, edificio terminado por su uso, cotas inferiores de unidades creadas.
- **Estimable y validado en 175278:** unidades creadas (cola nominal), fin de construcción y de tecnologías.
- **Sin cambios (clase 6):** población viva, existencias, bajas, daño.
- **`SYNC`:** `obj_count` y `total_res` rechazados como estado más allá del primer tercio; los demás campos no tienen unidad interpretable.
- **Pruebas:** P5 sigue sin ejecutar y no hizo falta ML para superar los baselines; P1, P3, P4, P6, P7 y P8 siguen abiertas. P1 gana prioridad: las órdenes rechazadas o canceladas son el principal error de las colas.

## Fase 2: cancelaciones y modificadores (2026-12-13)
Resultados y límites en [../docs/game_state_engine.md](../docs/game_state_engine.md). Lo medido en 175278 / 67.2 sobre el formato y el juego (sin verificar en 68.9):

- **Payload de las acciones** tras la cabecera `<bh` (jugador, longitud), little endian. `DE_QUEUE`: nº de edificios h@0, tipo de productor h@6, unidad h@8, cantidad h@10, IDs u32 desde @16. `SPECIAL`: nº u32@0, objetivo@4, x@8, y@12, `ffffffff`@16, hueco u32@20, orden u8@24, `00 00 01 00`@25, IDs desde @29. `UNGARRISON`: longitud `21 + 4n`, IDs al final.
- **Cancelar sí se graba** (`SPECIAL` orden 4, también investigaciones). **Rechazar no:** cada acción de la grabación corresponde a un comando ejecutado, y no hay registro de que el juego no lo aceptara.
- **Cola:** grupos de ítems iguales consecutivos; con varios edificios la cantidad es el total y cada unidad va a la cola más corta.
- **Rechazos:** en la partida de desarrollo un 30–37 % de las unidades pedidas no llegó a encolarse. Una orden idéntica a < 500 ms de otra rechazada falla el 82 % de las veces (22 unidades), pero como regla general empeora la estimación (precisión 0,63 en evaluación).
- **IDs** crecientes con la creación (0 inversiones en 311 entidades).
- **`SYNC.total_res`** se parece a la suma de existencias de ~0,5 s antes; la coincidencia baja del 96 % en el primer tercio al 84 % en el último. Un valor constante de 450 en las primeras muestras es compatible con existencias reales.
- **Modificadores:** Blackwood Archer, 2 unidades por entrada; Wei, un aldeano por mejora económica.

Sigue en clase 6 (desconocido): población viva, existencias por recurso, bajas y daño. Sin evidencia todavía: Conscription, bonos de equipo y Elite Blackwood.
