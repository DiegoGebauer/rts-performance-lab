# Game State Engine: reconstrucción temporal (experimental, algoritmos 2 y 3)

Fase 1 integrada el 2026-12-13 (`ee7522f`, algoritmo 1) y fase 2 el mismo día (algoritmo 2). La API y la web consumen proyecciones del algoritmo 3 según sus puertas de publicación. PI-3a incorpora el resumen por unidad a Military y Economy. El Coach puede descontar entradas retiradas con la puerta validada. Especificaciones y criterios, fijados antes de medir: [tasks/game_state_1.md](tasks/game_state_1.md) y [tasks/game_state_2.md](tasks/game_state_2.md). Antecedentes: [../research/game_state_engine.md](../research/game_state_engine.md).

Un replay contiene comandos, no estado. El motor no simula el juego: representa en el tiempo qué se **observa**, qué se **corrobora**, qué se **reconstruye**, qué se **estima** y qué es **desconocido**.

## Arquitectura
| Pieza | Función |
|---|---|
| `analysis/game_state.py` | Algoritmo 1, sin cambios: es el baseline reproducible |
| `analysis/game_state_v2.py` | Algoritmo 2: `build(...)` calcula transiciones una vez (*event sourcing*); `state_at(state, t)` consulta un instante; `tc_idle(state)` es un Idle TC experimental |
| `analysis/production_modifiers.py` | Registro de efectos sobre la producción, cada uno `verified_reference` o `candidate`. Solo se aplican los verificados |
| `ingest/queue_commands.py` | Campos que `mgz` pierde o lee mal, con validación estricta de la estructura |
| `ingest/sync_samples.py` | Muestras periódicas de `SYNC` (`obj_count`, `total_res`) |
| `scripts/game_state_report.py` | Inspección: consola, HTML autónomo y JSON; compara algoritmo 1 y 2 |
| `scripts/p1_diagnose.py` | Cronología local de una partida de control ([p1_protocolo.md](p1_protocolo.md)) |
| `scripts/validate_game_state_sage.py`, `validate_game_state2_sage.py` | Hipótesis H1–H10 y H11–H26, con desarrollo y evaluación separados |

Reglas deterministas. No se usa un modelo estadístico: con 10 partidas de un solo build no habría forma de evaluarlo de forma independiente.

## Lo que añade el algoritmo 2
Las colas simulan cada ítem (unidad o investigación) en su edificio:

| Comando | Qué se sabe (medido en 175278 / 67.2) | Uso |
|---|---|---|
| `SPECIAL`, orden 4 | Quitar de la cola: edificio y **hueco** (grupo de ítems iguales consecutivos) | Cancelación observada; el ítem afectado es reconstruido |
| `DE_QUEUE` | Incluye el **tipo de edificio productor**, que `mgz` descarta | Valida selecciones y enlaces |
| `SPECIAL`, `UNGARRISON` | `mgz` lee mal sus IDs (desplazados un byte) | IDs corregidos |
| `DELETE` | Sobre una cimentación es el `cancelbuild` del juego | Construcción cancelada; la cola del edificio se vacía |

- **Hueco ambiguo:** el juego elige al azar aldeano o aldeana (83/293) y no los agrupa, así que un tramo de *n* aldeanos ocupa entre 1 y *n* huecos. Se usa el número esperado, (*n*+1)/2, y la cancelación se marca `ambiguous_slot`.
- **Modificadores verificados:** Blackwood Archer (2579) produce 2 unidades por entrada; Wei recibe un aldeano al terminar cada mejora económica medida (202, 55, 14, 13, 203, 278). La civilización se declara con `--civ`: no se puede leer de la cabecera en 67.2.
- **Cota superior** `ordered_max`: pedidas × unidades por entrada + gratuitas − canceladas. `ordered` se conserva aparte, sin ajustar.
- **Cota inferior por orden de IDs:** el juego asigna IDs crecientes, así que una unidad con ID menor que el de un edificio existía antes de que se ordenara. Es retrospectiva.
- **Capacidad de población:** centros iniciales más edificios con finalización estimada (casa 5, TC 5, castillo 20, tope 200). Estimada; población viva y housed siguen desconocidos.
- **Tecnologías:** se fechan como en la fase 1 (orden más duración). Una cancelación de investigación queda como `possible_cancellation` y no niega la finalización.

## Algoritmo 3: cotas inferiores (2026-12-13)
`analysis/game_state_v3.py` reutiliza las colas del algoritmo 2 y solo cambia las cotas. Los algoritmos 1 y 2 conservan sus números.

Causas medidas de las violaciones en el [benchmark](benchmark_results.md): pesqueros y exploradores que construyen contados como aldeanos, carros de mulas contados como unidades, unidades convertidas atribuidas al nuevo dueño y 2 casos de orden de IDs. La referencia marca además los trebuchet como edificios, lo que infla las violaciones de unidades.

| Regla | Efecto |
|---|---|
| Cada ID cuenta solo para quien lo selecciona primero | Conversiones |
| Construir una trampa de pesca, un puesto avanzado o un donjon no prueba que sea aldeano | Pesqueros y exploradores |
| Un ID existía cuando se referenció él o cualquier ID posterior | Sustituye al ancla de edificios enlazados |
| Cada `BUILD` de carro de mulas sin enlazar resta una unidad | Carros |

**Ninguna cota es una garantía** (`guaranteed=false`, evidencia `reconstructed`, en todas las versiones). La atribución por entidad no es fiable cuando hay carros de mulas: el recuento los resta, pero no se sabe cuál de los IDs es el carro.

Cada fila lleva además `reliability` (horizonte 0–10 / 10–20 / 20+ minutos, órdenes sin estimar y cancelaciones sin ítem). Es descriptiva: no hay corrección numérica. En las 30 partidas expuestas, las cancelaciones sin ítem acompañan a un error aproximadamente doble a partir de los 20 minutos ([cifras](benchmark_results.md#correcciones-posteriores-regresión)). El informe muestra el intervalo (cota – máximo ordenado) con la estimación dentro.

## Capacidades y evidencia
| Dato | Evidencia |
|---|---|
| Órdenes de construcción, investigación, producción y cancelación | observado |
| ID de instancia de parte de los edificios; ítem afectado por una cancelación | reconstruido |
| Edificio terminado por su uso; edad alcanzada | corroborado |
| Cotas inferiores de unidades y aldeanos (no garantizadas) | reconstruido |
| Unidades creadas, fin de construcción y de tecnología, capacidad, `ordered_max` | estimado |
| Órdenes rechazadas, población viva, bloqueo, existencias por recurso, bajas, daño, combates, posiciones | **desconocido** |

## Resultados de la fase 2
Referencia SAGE (CC0), build **175278**, Arabia 1v1, ELO 2100–2300; catálogo del build **188329**. Desarrollo: `01328`. Evaluación: las otras 9 partidas. Las hipótesis que necesitan resolución de 1 s usan 2.

**Hubo cambios después de ver la evaluación.** La primera ejecución usó el algoritmo tal como se especificó; la auditoría corrigió tres cosas y volvió a ejecutar. Los umbrales no se movieron, pero la segunda columna **ya no es una prueba a ciegas**:
1. Hueco de aldeanos: índice de grupo con recorte al último → número esperado de grupos (desvía de la especificación).
2. Tecnologías: se fechaban con la cola simulada → orden más duración (la especificación omitió la decisión de la fase 1).
3. Oráculo de H12: la referencia informa el edificio por edad (10, 86, 30) y el comando el base (87, 101, 104).

| Id | Hipótesis | Antes de corregir | Final | Veredicto |
|---|---|---|---|---|
| H11 | Las cancelaciones decodificadas son reales | precisión 33/33 (18 no verificables), recall 13/14 | igual | **Pasa** |
| H12 | `building_type` es el productor | 1431/1630 | 1630/1630 | **Pasa** (oráculo corregido) |
| H13 | Más enlaces que la fase 1 | 301/301, cobertura 0,223 | igual | **Falla:** precisión intacta, ningún enlace más |
| H14 | Cota inferior por orden de IDs | 0/408 violaciones | igual | **Pasa** |
| H15 | v2 mejora a v1 | aldeanos 1,35 frente a 1,38; militares 0,38 frente a 0,78 | aldeanos 1,20; militares 0,38 | Militares **pasa**. Aldeanos: **falló como se registró** (0,98·v1, pedía ≤ 0,90) y pasa solo tras la corrección 1 |
| H16 | Regla de duplicados (< 500 ms = rechazado) | aldeanos 1,58, militares 0,57 (peor) | 1,62 / 0,57 | **Falla**; desactivada |
| H17 | Calibración α | militares 2,06 | 2,06 | **Falla**; no se usa |
| H18 | Blackwood produce dos | MAE militar 0,37 frente a 1,11 | igual | **Pasa** (una partida de evaluación, ya conocida) |
| H19 | `ordered_max` es cota superior | 0/408 | igual | **Pasa** |
| H20 | Modificadores candidatos | n = 0 | n = 0 | **Sin datos**; no se aplican |
| H21 | Constructores dinámicos | MAE 10,6 s frente a 6,9 s | igual | **Falla**; desactivados |
| H22 | Construcción cancelada | 5/5 | igual | **Pasa** |
| H23 | Investigación cancelada no termina | 1/1; MAE de fin 18,5 s frente a 6,1 s | 1/1; 5,9 s | n = 1, y en desarrollo 0/2: **evidencia insuficiente** |
| H24 | Capacidad estimada | mediana 0, 90 % a ≤ 10 | igual | **Pasa** (en desarrollo falló: 73 %) |
| H25 | `total_res` son las existencias | tercios 96 / 89 / 84 % | igual | **Falla**; señal experimental |
| H26 | Idle TC experimental | MAE 55,9 s frente a 60,2 s | igual | **Falla**; Idle TC v2 no se toca |

Error de la producción estimada por tramo de 10 min en evaluación (MAE, fase 1 → fase 2):

| Grupo | 0–10 | 10–20 | 20+ |
|---|---|---|---|
| Aldeanos | 0,33 → 0,28 | 1,87 → 1,67 | 3,11 → 2,61 |
| Militares | 0,02 → 0,01 | 0,75 → 0,29 | 3,08 → 1,71 |

El sesgo sigue siendo positivo y creciente: quedan las órdenes que el juego no aceptó, que la grabación no marca.

**Ablación (MAE aldeanos / militares, evaluación):** completo 1,20 / 0,38; sin cancelaciones 1,36 / 0,70; sin modificadores 1,20 / 0,47. Cómputo: unas décimas de segundo por partida.

### Tras aceptar `SPECIAL` con byte 25 = 1 (`e9ac128`, 2026-12-13)

Las tablas anteriores son las de la fase 2, sin este cambio. Al repetir el validador, los `SPECIAL` no reconocidos de `02117` y `02684` pasan de 2 a 0, y las dos cancelaciones nuevas retiran un aldeano que estaba en cola (no son falsas). Precisión 33/33 y recall 13/14 sin cambios.

| Estimación (evaluación) | Antes | Después |
|---|---|---|
| H15, MAE de aldeanos | 1,201 | 1,179 |
| H16 (desactivada) | 1,620 | 1,642 |
| H17 (no se usa) | 1,198 | 1,205 |
| H19, mediana cota/verdad | 1,121 | 1,114 |

### Evaluación independiente (2026-12-13)
En 20 partidas nuevas ([resultados](benchmark_results.md)), **las cotas inferiores se violan** (26 y 40 de 1 110): no deben presentarse como garantizadas. El edificio productor y el máximo tras cancelaciones se mantienen sin errores. El error de las unidades estimadas crece con la duración. Las cancelaciones de cola no se pueden medir a 60 s.

## Resultados de la fase 1 (baseline)
Mismas partidas y catálogo; criterios en [tasks/game_state_1.md](tasks/game_state_1.md). Las hipótesis con resolución de 1 s usan 2 partidas.

| Id | Hipótesis | Evaluación | Veredicto |
|---|---|---|---|
| H1 / H2 | Enlace por posición / por tipo y orden | 274/274 y 27/27 | **Pasan** |
| H3 | Uso funcional ⇒ terminado | 41/41 | **Pasa** |
| H4 | Cotas inferiores | 0/408; unidades 85 % y aldeanos 48 % de la verdad | **Pasa** |
| H5 | `ordered` como cota superior | aldeanos 0/408; militares 7/408 (Blackwood, resuelto en la fase 2) | **Falla en militares** |
| H6 | Cola mejor que los baselines | aldeanos MAE 1,38 frente a 4,73; militares 0,78 frente a 1,21 | **Pasa** |
| H7 | Fin de construcción | mediana 4,2 s, 84 % a ≤ 20 s (n 223) | **Pasa** |
| H8 / H8b | Fin de tecnología: con cola / orden + duración | mediana 3,4 s pero MAE 38 s / mediana 0,8 s, 91 % a ≤ 15 s | **Falla / Pasa** |
| H9 | Sucesor ordenado ⇒ requisito terminado | 12/12 | **Pasa** |
| H10 | `obj_count` y `total_res` como estado | último tercio: 30 % a ≤ 5; 68 % | **Falla** |

H10 y H25 no son comparables: H25 usa una tolerancia y una ventana distintas, fijadas tras entender el desfase de la muestra.

## Semántica del hueco de cancelación (2026-12-15, hipótesis; el algoritmo no se ha cambiado)

`game_state_v2._locate_slot` lee el hueco de `SPECIAL` orden 4 como **índice de grupo** (una tanda de unidades iguales consecutivas = un hueco; los aldeanos, entre 1 y *n* por la separación aldeano/aldeana). La alternativa, **índice individual**, cuenta cada unidad suelta desde 0 (la activa) y una tecnología ocupa un hueco. Una referencia técnica de terceros (`librematch/genie`, resumida por el Product Owner; el código no se leyó ni se incorpora, es AGPL/GPL y de un build anterior) apunta a la lectura individual y a que `Shift` cancele hasta 5 unidades del mismo tipo. Se trata como hipótesis, no como fuente.

Contraste independiente con datos públicos (script [compare_cancel_slot_sage.py](../scripts/compare_cancel_slot_sage.py); SAGE, build 175278):
- **Cola real a 1 s** (3 partidas, 66 cancelaciones): con índice de grupo, 45 quedan verificadas y 21 sin verificar; con índice individual, 57 y 9. Ninguna cancelación se verifica solo con el índice de grupo, y 12 solo con el individual. Ninguna lectura produce un caso contradicho. **Control:** con el hueco desplazado en +1 o en +2 el índice individual verifica 20 y 8; en −1, 37 y 8 contradichas. El acierto no es trivial. De las 65 cancelaciones con cola, 18 apuntan a un hueco mayor que el número de grupos de la cola real, y 14 de ellas caben dentro del número de unidades.
- **Cobertura en las 29 partidas** (612 cancelaciones): con grupo, 221 emparejadas, 288 ambiguas y 103 sin ítem pendiente (45 de 58 participantes con «≤»). Con índice individual, 606 emparejadas, 0 ambiguas y 6 sin ítem (6 de 58 con «≤»). Es cobertura, no precisión.
- **Partida de 68.9** (solo con lo ya medido, sin reabrir la grabación): los 7 comandos de cuartel (6 sin ítem) tienen hueco válido con índice individual. Una simulación a mano de las colas con las órdenes del diagnóstico los coloca todos: tres cuarteles con 6–7 entradas cada uno, un hueco 5 que cae en la última entrada de una cola con una tecnología y 5 unidades, y cinco pulsaciones consecutivas en el hueco 1 que retiran entradas sucesivas. Es compatibilidad, no verificación.

**No demostrado:** que 188329 use el mismo criterio, la acción de `Shift`, el efecto de cancelar la unidad activa y el hueco de las tecnologías en una cola mixta de 68.9. Lo decide la partida [P1-B](p1_protocolo.md) (pasos B7 a B11). El cambio quedó implementado como **Game State v4, experimental** (sección siguiente); no activa ninguna puerta.

## Game State v4: hueco de cancelación por unidad (2026-12-15, experimental)

`game_state_v4.build` es v3 (mismas colas, cotas y fiabilidad) con `cancel_slots="unit"`. `game_state_v2._build` admite `cancel_slots="group"` (por defecto, el de v2 y v3, intacto como baseline) y `"unit"`. Especificación: [tasks/game_state_4.md](tasks/game_state_4.md).
- **Modo unidad:** el hueco indexa `pending[edificio]` (una entrada por unidad). Retira exactamente esa entrada, sea unidad o tecnología; si era la activa (hueco 0) la siguiente arranca en ese instante. Hueco fuera de la cola: `no_pending_item`. Nunca `ambiguous_slot`. En modo grupo se retiraba la **última** entrada del grupo, así que cancelar la unidad activa de una tanda quitaba otra.
- **`Shift`:** `queue_commands` conserva el byte 25 (`extend`) como dato. Una cancelación con `extend` retira **una** entrada, queda marcada `multiple_unverified` y deja el neto del participante como cota («≤»). No se presume semántica de `Shift`: la sonda con SAGE a 60 s (22 cancelaciones con `extend`=1 en 5 de las 30 partidas, 4 ventanas aisladas) da solo un indicio débil de que retira varias unidades (2 ventanas con 5 y 7 unidades más de las explicadas), y no concluye.
- **API:** el motor de producción usa v4, identidad `queues/3+bounds/3+unit-orders/2`, carga útil 3. Las filas guardadas antes piden volver a subir la grabación. Cada cancelación y el resultado llevan `slot_semantics`/`cancel_slots`; `Cancellation.multiple_unverified` es aditivo. `production.ordered` y `production.estimates` siguen cerradas.
- **Diagnóstico P1:** `scripts/p1_diagnose.py` muestra la lectura por grupo y la individual lado a lado y cuenta los comandos con `extend=1`.

**Comparación con SAGE (build 175278)** — [compare_cancel_slot_sage.py](../scripts/compare_cancel_slot_sage.py) y [compare_game_state_v4_sage.py](../scripts/compare_game_state_v4_sage.py). Las 30 partidas ya estaban expuestas y la hipótesis se formó mirando la cola a 1 s de tres y la cobertura de 29: **es regresión y comparación exploratoria, no una evaluación independiente.**

| Medida | v3 (grupo) | v4 (unidad) |
|---|---|---|
| Identificación del ítem, cola real a 1 s (66 cancelaciones) | 45 verificadas, 21 sin verificar, 0 contradichas | **57** verificadas, 9 sin verificar, 0 contradichas (12 solo por unidad; ninguna solo por grupo) |
| Cobertura, motor de producción (29 partidas, 612) | 221 emparejadas, 288 ambiguas, 103 sin ítem | 606 emparejadas, 0 ambiguas, 6 sin ítem |
| Participantes con «≤» (de 58) | 45 | 11 (5 partidas tienen 22 comandos con `extend`) |
| Cobertura con el catálogo 188329 aplicado a las 30 (629) | 236 / 242 / 151 | 586 emparejadas, 0 ambiguas, 43 sin ítem |
| Unidades estimadas, MAE de aldeanos (1 658 puntos) | 1,664 | **1,629** (Δ −0,035; IC 95 % −0,060 a −0,014) |
| Unidades estimadas, MAE de militares (1 657 puntos) | 1,330 | **1,037** (Δ −0,29; IC 95 % −0,44 a −0,16) |
| Solo en puntos que cambian (aldeanos 50, militares 274) | 6,34 · 4,89 | 5,18 · 3,12 |
| Militares por tramo, 10–20 / 20+ min | 0,527 / 3,801 | 0,402 / 2,966 |
| Cotas inferiores, violaciones | 0 de 1 658 · 0 de 1 658 | igual |
| Máximo pedido, violaciones (militares) | 3 | 3 (las mismas) |
| Idle TC v2, 3 partidas a 1 s (24 filas) | MAE 18,68 s | idéntico: 0 filas cambian |
| Coach: `net_unit_orders` con las retiradas | 0 discrepancias | 0 discrepancias (584 retiradas, 602 entradas, 0 netos negativos) |

IC por bootstrap de las 30 partidas (2 000 remuestreos). **Mejora real, no solo cobertura:** el error solo cambia en los puntos donde v3 y v4 difieren, el intervalo excluye 0 y las cotas y Idle TC no empeoran. **Límites:** el efecto sobre el error es pequeño para aldeanos y moderado para militares; las muestras son de 67.2, ELO 2100–2300 y Arabia; que 188329 use el mismo hueco no está verificado. Con el catálogo aplicado, 43 cancelaciones quedan sin ítem porque la simulación ya completó la entrada (duración nominal): la cola reconstruida sigue siendo una estimación.

**Qué cambiaría en cada consumidor** (nada se sustituye automáticamente):
- **Military y Economy (PI-3a):** sin cambios de interfaz; los datos salen de v4 al volver a subir. Menos «≤» y sin cancelaciones ambiguas; `multiple_unverified` también produce «≤».
- **Coach:** ya descuenta las entradas retiradas solo con `production.ordered` en `enabled` (hoy nunca); no cambia hasta P1-B.
- **Investment, Strategy e Idle TC de producto:** siguen con órdenes brutas. Para usar netas habría que alimentarlas con `order_removals` como hace el Coach y, para Investment, devolver el coste de lo cancelado. Orden recomendado tras P1-B: Investment (efecto directo y medible), luego Strategy (con cuidado de no inventar aperturas), y Idle TC solo si una medición lo pide; la comparación de arriba no muestra efecto sobre el estimador de laboratorio.

**Qué decide P1-B:** B7 y B8 (huecos 9 y 6 frente a 2 y 1) confirman o descartan el hueco individual en 188329; B9, la tecnología; B10, `Shift`; B11, la unidad activa. Si gana el hueco por grupo, v3 sigue disponible como baseline: bastaría que `production_projection` use `game_state_v3` y cambiar la identidad. Si gana el individual, se pueden añadir `(188329, 68.9)` a las puertas tras las comprobaciones del Product Owner.

## Límites
- Validado solo en 175278 / 67.2 con ELO alto y un mapa. **En 68.9 / 188329 no está verificado** el formato de las cancelaciones ni la lectura de objetos iniciales. El informe avisa; el diagnóstico P1 cuenta las acciones que no encajan.
- **Contraste en una partida de 68.9 (2026-12-15, una sola grabación, no es validación de precisión):** el caso observado por el jugador, tres Centurions pedidos en 32:04 y cancelados en 32:14 en el mismo castillo (hueco 0), se reconstruye bien: 3 pedidos, 3 cancelaciones, 0 netos, 0 estimados producidos. La partida se lee sin errores de estructura (3729 acciones, 0 sin decodificar, 0 discrepancias de formato). De sus 15 cancelaciones, 6 salen emparejadas, 3 ambiguas (aldeanos) y 6 sin ítem pendiente, todas de un mismo grupo de cuarteles. **El modelo de huecos por grupo no explica esas 6**; la lectura individual de abajo sí. Detalle y estado de la hipótesis en «Semántica del hueco de cancelación».
- Alrededor de un tercio de las unidades pedidas (partida de desarrollo) no llegó a encolarse, sin registro alguno.
- Ambigüedad de huecos: afecta sobre todo a aldeanos; el informe cuenta las cancelaciones ambiguas y sin ítem pendiente.
- Blackwood ×2 se midió en una partida de desarrollo y una de evaluación; el aldeano gratis de Wei, **solo en la de desarrollo**.
- Sin civilización declarada no se aplica el bono de Wei. Las demás bonificaciones de civ, equipo y tecnología no se aplican. Un Blackwood Archer midió 13,7 s frente a 18 nominales, sin explicación.
- Las muestras SAGE no traen mensajes de llegada de edad: en ellas el Idle TC experimental no separa por edad.
- Cotas y enlaces usan los comandos de toda la partida: es reconstrucción posterior, no sirve en directo.
- La cota inferior cuenta unidades **creadas**, no vivas; no hay bajas.
- Una duración desconocida deja sin estimar esa cola y las siguientes órdenes del grupo.

## Cómo comprobarlo con una partida propia
Desde la raíz del repositorio. La grabación solo se lee y la salida debe ser un archivo nuevo dentro de `data/` o fuera del repositorio.

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts\game_state_report.py "<ruta de la grabación>" `
  --catalog data\knowledge\_staging\188329\aoe2techtree-e56728e76b7d-s4-6a4e18228e02 `
  --html data\reports\estado2.html
```
Opcional: `--civ 1=Wei` (repetible), `--until m:ss`, `--json ruta`.

Qué mirar, contrastando con el replay dentro del juego:
1. En «Resumen y cobertura», que no haya formatos no reconocidos y que las «Instancias enlazadas» no sean absurdas.
2. En el Gantt y su tabla: ¿las cancelaciones son las que hiciste, a esa hora y sobre ese ítem?
3. A los 10, 20 y 30 minutos: aldeanos y militares estimados frente a los creados.
4. La capacidad estimada frente a la que marca el juego.

## Siguientes pasos
1. P1 en 68.9 (cancelaciones, rechazos, housed): [p1_protocolo.md](p1_protocolo.md).
2. Órdenes rechazadas: necesitan una señal nueva; los duplicados rápidos no bastan.
3. Enlaces: órdenes de recolección sobre granjas y campamentos.
4. Modificadores candidatos: partidas que los ejerciten (Conscription, bonos de equipo, Elite Blackwood).

## Comprobaciones funcionales del Product Owner (68.9)
No son una validación cuantitativa del formato ni de las estimaciones.

| Fecha | Qué se ejecutó | Resultado |
|---|---|---|
| 2026-12-13 | Informe del algoritmo 1, partida propia de 35:18 | Funciona con el catálogo del build 188329 |
| 2026-12-13 | Informe del algoritmo 2, la misma partida | 253 órdenes (4 sin estimación); 28 de 122 `BUILD` enlazadas; 12 cancelaciones (7 reconstruidas, 1 ambigua, 4 sin ítem pendiente); 316 muestras `SYNC`; 1 `SPECIAL` no reconocido. Producción, Gantt, construcción, tecnologías y capacidad se visualizan |

Las 4 cancelaciones sin ítem pendiente (un tercio) son un aviso: la cola simulada puede no coincidir con la real, o el formato de 68.9 puede diferir. P1 (partida B) lo decide.

## Resumen de cancelaciones y órdenes netas por unidad (PI-3a)

La proyección usa las órdenes y los trabajos de Game State v3. Conserva el `unit_id` de la orden original aunque el motor agrupe variantes internamente. `ordered` suma `amount` en entradas pedidas, como Military. `cancelled` cuenta las entradas retiradas por `SPECIAL` orden 4 e incluye el subconjunto `cancelled_ambiguous`. `removed_with_building` cuenta las entradas de cola retiradas por `DELETE` de su productor. El saldo `net_ordered = ordered − cancelled − removed_with_building` incluye `unqueued`, las entradas para las que el motor no pudo formar una cola. Una retirada de cola se reconstruye a partir del comando y la cola simulada.

`cancel_commands` cuenta los `seq` distintos por participante. La lista conserva un registro por destino de cada comando, con el estado de enlace y el `seq` de la orden retirada cuando se conoce. `unmatched_cancellations` cuenta comandos con al menos un destino sin ítem identificable. Un enlace ambiguo o un destino sin ítem activa `net_is_upper_bound`. La tabla presenta una cota reconstruida: repone en el saldo las entradas descontadas por enlaces ambiguos para esa unidad, porque podrían pertenecer a otra. Los comandos sin enlace no reducen la cota.

Si falla la lectura complementaria de comandos, las magnitudes que dependen de esa lectura quedan desconocidas. Si hay comandos `SPECIAL` con formato sin resolver, el resumen conserva los comandos decodificados y marca el saldo como cota para todos los participantes, ya que se desconoce a quién corresponden los comandos restantes.

`estimated_produced` suma las unidades de trabajos que el motor da por completados hasta el final de la partida. Una entrada doble cuenta como una sola al pedirla o retirarla y como dos unidades si se completa en la simulación. La cifra queda desconocida si faltan trabajos, si algún trabajo tiene resolución desconocida o si la cobertura de comandos de cancelación es incompleta. Las bonificaciones que generan unidades gratis siguen fuera de esta proyección de entradas.

**Cobertura medida (2026-12-15), no precisión:** 30 muestras públicas SAGE (build 175278; 29 con resultado, 1 incompleta): 612 comandos de cancelación, todos de un solo destino; 221 emparejados, 288 ambiguos (286 retiran un aldeano) y 103 sin ítem (17 %). Las cancelaciones de unidades no aldeanas no tuvieron ambigüedad (128 de 128 emparejadas), pero el «≤» se marca por participante y aparece en 45 de 58. Las 496 retiradas coinciden una a una con las órdenes que recibe el Coach (0 desajustes).
