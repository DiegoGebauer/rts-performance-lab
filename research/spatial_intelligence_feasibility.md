# Spatial Intelligence: viabilidad técnica (2026-12-12)

Estudio de solo lectura sobre el código propio, `mgz` 1.8.51 instalado y estudios previos. No se abrió ninguna grabación, base local, `data/` ni dataset, y no se modificó código. **Todo lo que depende de una grabación 188329 sigue sin verificar.**

**Actualización (2026-12-13):** el PoC (§12–§14) y la reconstrucción de recursos (§15–§16) están implementados y probados en 175278. Lo que sigue de §0 a §11 es el estudio previo.

**Conclusión:** se puede clasificar **dónde se ordena construir** con lo que ya se guarda. Los recursos del mapa y las posiciones iniciales dependen de leer la cabecera 68.9, que hoy no sabemos hacer. El daño y las bajas no se pueden obtener de los comandos.

## 0. Caso de referencia (datos comunicados por el Product Owner)

Partida 1v1 de un jugador de 1755 ELO. Los agentes **no** la han abierto y no están autorizados; se mantiene fuera de Git (`*.aoe2record` está ignorado).

- Teutons contra Spanish en Arabian Desert; victoria por rendición a 11:39.
- Plan declarado: Man-at-Arms Rush con Tower Rush. Rival: Fast Castle hacia Conquistadors.
- Feedback: las torres amenazaron la piedra rival e interrumpieron su plan.
- Mostrado por la aplicación: clic a Feudal 07:00 frente a 08:28; llegada 09:15 frente a 10:38; 3 Militia a 08:16–08:17; Man-at-Arms 09:56; Watch Tower 10:09 y 10:16; Watch Tower rival 10:42; Market rival 11:13; 5 unidades militares pedidas frente a ninguna; Idle TC estimado 0 frente a 63 s (alternativa propia: 19,6 s en Dark Age).
- Strategy: «Mixed · Militia ordered in Dark Age + Militia line». Coach: sin hallazgos ni recomendaciones.
- GS-T nivel 2 mostró bien la línea Militia y «Man-at-Arms ordered» a 09:56: **validación funcional inicial con una partida real, no validación de precisión**.

**Uso:** caso de diagnóstico para Spatial, Tactical, Strategy, Game State y Coach. Como ya conocemos el plan y orienta el desarrollo, **no es una muestra independiente**. Los umbrales se fijan antes de analizarla.

## 1. Matriz de disponibilidad

Claves: **1** disponible y usado · **2** en el parser, descartado o sin uso · **3** presente en el archivo, sin decodificar · **4** reconstruible con hipótesis · **5** no disponible con el motor actual · **6** desconocido.

| Información | Clave | Detalle |
|---|---|---|
| BUILD: instante, jugador, tipo | 1 | Build order, inversión y S1 |
| BUILD: `x`, `y` | 2 | **Ya guardados** en las órdenes de inversión; ningún análisis ni vista los usa |
| BUILD: constructores (`object_ids`) | 2 | Se descartan al derivar las órdenes |
| Murallas (`x`, `y`, `x_end`, `y_end`, tipo) | 2 | **Se descartan**: no entran en build order ni en inversión |
| MOVE: destino y unidades | 2 | Solo cuenta para actividad. Es destino, no posición |
| ORDER: `target_id`, `x`, `y`, unidades | 2 | El significado (recolectar, atacar, reparar) depende del objetivo |
| Attack-move, patrulla, attack ground: `x`, `y` | 2 | Intención de ataque, no contacto |
| Gather point: objetivo, `target_type`, `x`, `y` | 2 | Significado de `target_type` sin estudiar |
| DELETE | 2 | Se lista como «Borrado», sin qué objeto |
| Town Bell, Back to Work, Repair, Ungarrison, Flare, Special | 2 | Solo recuento (campana también en la línea de tiempo) |
| Cámara del grabador (`VIEWLOCK`) | 2 | Solo del jugador que graba; no son posiciones de unidades |
| Valores por jugador en `SYNC` (recursos totales, número de objetos) | 2 / 6 | `mgz` los extrae y nosotros usamos solo el reloj. El propio `mgz` los llama **conjeturas** |
| Dimensión del mapa | 2 / 6 | Nuestro parser la lee como control y la descarta; valor sin contrastar |
| Sistema de coordenadas | 6 | Casillas, por hipótesis; orientación frente al minimapa sin verificar (no afecta a distancias) |
| Terreno y elevación | 3 / 6 | `mgz` tiene lector; no sirve sin más en 68.9 |
| Posiciones iniciales y objetos (aldeanos, TC) | 3 / 6 | Ídem |
| Recursos (oro, piedra, madera, bayas) | 3 / 6 | Objetos de Gaia en el mismo bloque; cantidades, solo en el lector completo |
| Propietario de un objeto | 4 | Quien lo selecciona en un comando lo controla (salvo conversiones) |
| Tipo de un objeto creado en partida | 4 | Parcial: quien construye es aldeano; quien recibe una cola es el edificio productor |
| Posición de la base sin cabecera | 4 | A partir de las primeras casas y campamentos ordenados |
| Zonas de recursos sin cabecera | 4 | Mill, Lumber Camp, Mining Camp, Farm y TC ordenados. **Mining Camp no distingue oro de piedra** |
| Radio de ataque y visión | 5 | El catálogo solo tiene coste y tiempo |
| Posiciones reales, edificios terminados o destruidos, HP, daño, bajas | 5 | Requieren estado |

## 2. Evidencia

| Qué | Dónde |
|---|---|
| Cada acción se conserva entera en memoria; de `SYNC` solo el incremento; `VIEWLOCK` no se trata | `src/rtslab/events/parse.py:83-91` |
| Solo `BUILD` se convierte en orden de construcción, sin constructores | `src/rtslab/metrics/metrics.py:24-42` |
| `x`, `y` de edificios se persisten | `api/investment.py:23`, `BuildingInvestmentOrder` en `api/schemas.py` |
| Dimensión leída y descartada | `parse_map` en `src/rtslab/ingest/header.py` |
| Formatos `BUILD`, `MOVE`, `ORDER`, `WALL`, `GATHER_POINT` (DE ≥ 71094) | `mgz/fast/actions.py:28-138` |
| Valores de sincronización, marcados como conjeturas | `mgz/fast/__init__.py:14-69` |
| Lectores de mapa, objetos y posición inicial | `mgz/fast/header.py`: `parse_map`, `parse_object`, `parse_player` |
| `mgz` no lee nuestra cabecera (68.9 > 66.6) | `research/poc_results.md`; no consta **en qué sección** falla |
| Muestra real: 17 106 MOVE, 5 695 ORDER, 2 241 GATHER_POINT, 1 399 BUILD, 142 DELETE en 11 partidas | `research/future_state_reconstruction.md` |

## 3. Limitaciones del parser

- Cabecera: ni mapa, ni objetos, ni recursos. El parser propio es por patrones y solo vale en 68.9.
- `BUILD` contrastado 900/900 con SAGE **en 175278**, no en 188329. Un proyecto externo afirma que `mgz` lo lee mal desde la versión 57257, que incluye la nuestra (`research/data_sources_briefing.md`). En partidas reales del usuario el tipo y la hora han sido coherentes; **las coordenadas nunca se han comprobado**.
- Una orden no confirma la obra: en SAGE, 890 de 900 `BUILD` tuvieron obra cerca (≤ 2 casillas).
- Los identificadores de objeto no dicen el tipo, y `BUILD` no informa el identificador del edificio creado.
- No hay comando de cancelación identificado.

## 4. Torres ofensivas y defensivas

**Viable como geometría de órdenes; no como intención ni efecto.** La hora por sí sola no clasifica una torre.

| Etiqueta propuesta | Evidencia necesaria |
|---|---|
| Home | Más cerca de la base estimada propia que de la rival |
| Defensive Tower | Home y junto a una construcción económica propia anterior |
| Forward Tower | Más cerca de la base rival que de la propia, con margen |
| Potential resource denial | Junto a un campamento, mill o farm rival **ordenado antes** (con cabecera: junto al recurso) |
| Tower Rush (señal) | Forward Tower en Feudal o antes, con otras órdenes forward o de ataque |
| Forward / Defensive Castle | La misma geometría |
| Indeterminate | Sin base estimada, zona intermedia o partida por equipos |

La regla actual de S1 (`trush`) cuenta **3 torres o más** sin mirar dónde están: no puede reconocer el caso de referencia, con dos.

## 5. Recursos amenazados

- **Sin cabecera (hoy):** «torre ordenada cerca del Mining Camp rival». No dice si es oro o piedra, ni ve recursos sin campamento. Confianza media como proximidad.
- **Con cabecera (si se logra):** distancia a cada mina y árbol, incluidos los que aún no se explotan. Faltaría además el radio de ataque en el catálogo, con fuente y build.
- **Nunca, solo con comandos:** que la recolección se detuviera o se perdiera el acceso.

Distinciones obligatorias en el texto: orden ≠ edificio terminado ≠ amenaza potencial ≠ control efectivo ≠ daño económico.

## 6. Daño y bajas

**No viable hoy.**

| Pregunta | Qué se podría observar | Qué falta |
|---|---|---|
| Ataques a aldeanos | `ORDER` de un jugador sobre un objeto rival que antes construyó (cobertura parcial) | Que el golpe ocurriera |
| Daño y bajas | Caídas del número de objetos en `SYNC` (sin validar; no diría tipo ni lugar) | Estado |
| Interrupción de la recolección, desplazamiento | Town Bell, Back to Work, aldeanos movidos, campamento nuevo en otro sitio | Que fuera por la ofensiva |
| Ataques bajo TC, daño económico | Proximidad de órdenes | Estado |
| Plan rival interrumpido | Órdenes del rival frente a las señales de su plan | Causalidad |

El Coach podría decir «ordenaste una torre a N casillas de su Mining Camp»; no «le cortaste la piedra». Para explicar por qué funcionó una ofensiva haría falta un Game State Engine.

## 7. Validación con SAGE

Material ya descargado según S2b y S2c (no abierto ahora): 10 grabaciones, 10 exports a 60 s y 3 a 1 s.

| Referencia | Estado |
|---|---|
| Posición, hora, jugador y tipo de `BUILD`; `underConstruction` con posición y propietario | **Verificado** (900/900; 890/900) |
| Colas, investigaciones, llegadas de edad | **Verificado** |
| Posiciones de entidades iniciales y recursos de Gaia | Documentado, sin comprobar |
| Obra terminada, HP, acción actual, movimiento | Documentado, sin comprobar |
| Daño y muertes (12 386 y 24 554 en los exports a 60 s) | Vistos, **sin evaluar** |
| Actividad económica | Documentado; `maxPop` anómalo |
| `SYNC` frente a recursos y entidades | Posible sin descargas nuevas; nunca intentado |

Límites: build 175278 / guardado 67.2 frente a 188329 / 68.9 (la civilización ya cambia de sitio en la cabecera, y `mgz` tampoco admite 67.2); 1v1 en Arabia, ELO 2100–2300, sin Arabian Desert. SAGE deriva de CaptureAge y es una referencia experimental.

## 8. Propuesta incremental

**Primer PoC: clasificar órdenes de construcción como Home, Defensive, Forward o junto a economía rival.** Es el de mayor utilidad para el Coach con menor incertidumbre: usa datos ya guardados y no necesita cabecera, parser ni contrato nuevos (sería un script fuera del producto).

| Elemento | Definición |
|---|---|
| Entradas | Órdenes BUILD (`t`, jugador, edificio, `x`, `y`), nombres del catálogo, llegadas de edad, 1v1 |
| Base estimada | Mediana de casas y campamentos ordenados antes de Feudal (mínimo 3); si no, desconocida |
| Salidas | Por torre, castillo y edificio militar: distancia a cada base, construcción económica rival más cercana, etiqueta y evidencia (`estimated`) |
| Umbrales iniciales | Zona intermedia: `d_propia / (d_propia + d_rival)` entre 0,4 y 0,6. «Junto a»: 10 casillas. **Son hipótesis sin fuente**, fijadas antes de mirar partidas |
| Hipótesis | H1: `x`, `y` correctas en 188329. H2: las primeras órdenes económicas rodean la base. H3: los campamentos marcan zonas económicas. H4: la orden suele convertirse en obra |
| Dependencias | Órdenes persistidas y catálogo del build. Para validar: autorización de SAGE y de cada grabación |
| Método | (a) casos sintéticos; (b) SAGE: base estimada contra TC real y etiqueta contra la misma regla con posiciones reales; (c) comprobación manual en 188329 |

Fuera del PoC: intención, daño, murallas, equipos, producto. Después, y por separado: sondeo acotado de la cabecera 68.9 (recursos y TC) y validación de `SYNC`.

## 9. Criterios de aceptación y go/no-go

Aprobados el 2026-12-13 y aplicados sin cambios (resultados en §12):

| Criterio | Go | No-go |
|---|---|---|
| Casos sintéticos (home, forward, intermedia, sin base, equipos) | Todos correctos | Cualquier fallo |
| Base estimada disponible en 1v1 de 8 min o más | ≥ 90 % | < 90 % |
| Error de la base frente al TC real (SAGE) | Mediana ≤ 8 casillas | Mayor |
| Acuerdo de etiqueta con posiciones reales (SAGE), con el número de casos | ≥ 95 % en Home/Forward | Menor |
| 188329: el Product Owner confirma la ubicación de torres en la partida de referencia y en otra | Coincide | Coordenadas incoherentes: parar y revisar el parser |

Con pocas torres adelantadas en SAGE, el acuerdo puede no ser concluyente; en ese caso se declara así.

## 10. Preguntas para investigación externa

1. ¿`aoe2ct/aoe2rec` o el fork `liouh/aoe2rec` (MIT) leen en 68.9 el mapa, los objetos iniciales y los recursos? ¿Con qué estructura?
2. ¿Alguna versión posterior de `aoc-mgz` admite la cabecera 68.9? (P2 pendiente.)
3. ¿Qué campos de `SYNC` son fiables, con qué cadencia y en qué builds? (`aoc-mgz` PR #123.)
4. ¿Es cierto que `mgz` lee mal `BUILD` desde la versión 57257?
5. ¿Qué fuente con licencia compatible da radio de ataque y visión de torres, castillos y TC por build? ¿`aoe2techtree` los incluye?
6. ¿Cómo se asignan los identificadores de objeto? ¿Se puede enlazar un `BUILD` con el objeto creado?
7. ¿Existe un criterio publicado de distancia para «forward» y «defensive»?

## 11. Feedback de producto

Registrado en `docs/tasks/c2b_5_estabilizacion_backlog.md` (#26–#36 y nota en #7). El **#27** se confirmó después (2026-12-13) con el catálogo real: las mejoras de unidad no tienen nombre en **ningún** paso de línea (107 de 109) y S1 las buscaba por nombre; el Coach no comparaba esas tecnologías, solo heredaba la etiqueta de S1. El estado de la corrección está en el backlog.

## 12. Resultados del PoC (2026-12-13, algoritmo 1)

Componente en `85272fa`: `analysis/spatial.py`, `ingest/start_positions.py`, `scripts/spatial_report.py` ([contrato](../docs/spatial_engine.md)). Umbrales del §8 sin cambios, fijados antes de medir. «Antes de Feudal» se fijó como antes del **clic** a Feudal (observado, no depende del chat).

**Datos:** las 10 partidas públicas de SAGE ya descargadas (1v1 Arabia, ELO 2100–2300, build 175278, guardado 67.2). Reproducir: `scripts/validate_spatial_sage.py --out <json fuera del repo>`; Python 3.13, `pyarrow` 26.0.1, `mgz` 1.8.51.

| Medida | Resultado | Criterio |
|---|---|---|
| Casos sintéticos (11 pruebas) | Todos correctos | Todos |
| BUILD: instante, jugador, tipo y coordenadas frente a SAGE | 900/900 | — |
| TC inicial leído de la cabecera | 20/20 jugadores | — |
| Cobertura de la base estimada (partidas de 8 min o más) | 20/20 (100 %) | ≥ 90 % |
| Error de la base estimada frente al TC real | Mediana 5,8 casillas; máximo 13,0; 5 de 20 por encima de 8 | Mediana ≤ 8 |
| Acuerdo de etiqueta, órdenes no usadas para estimar la base | 771/771 (100 %) | ≥ 95 % |
| Ídem, órdenes realmente `forward` | 23/23 | — |
| Ídem, torres y castillos | 11/11 (8 defensivos, 3 adelantados) | — |

**Lectura honesta del 100 %.** 748 de las 771 órdenes del corte primario son `home`: responder siempre `home` ya daría **97,0 %** y superaría el umbral del 95 %, así que ese criterio por sí solo no discrimina. La evidencia útil es **23/23 `forward` reconocidas y 0 falsos `forward` entre 748 `home`**. Esas 23 salen de 4 de las 10 partidas, con solo 2 torres y 1 castillo adelantados. Es acuerdo **geométrico** (la misma regla con el TC real), no precisión en clasificar estrategias. La señal de tower rush salió `compatible` en 1 de 20 jugadores y no hay etiqueta con la que contrastarla.

**Posiciones iniciales.** Los tres lectores de cabecera de `mgz` fallan ya en 67.2. El registro de objeto de `mgz` (`parse_object`), buscado con clase 80, ID de Town Center y propietario jugador, da exactamente un TC por jugador. Es un lector aparte del parser, falla cerrado y en **68.9 no está probado**.

## 13. SYNC frente a SAGE (investigación acotada)

`scripts/probe_sync_sage.py`, con los tres exports de 1 s. `mgz` extrae valores DE en 67.2: una muestra por jugador cada 6,5 s (219–255 por partida). La definición de referencia de `obj_count` se eligió en `01328` y se confirmó en las otras dos.

| Campo | Referencia SAGE | Primer tercio | Partida completa |
|---|---|---|---|
| `obj_count` | Entidades propias de tipo unidad (70) y edificio (80) | Mediana del error 0; 99–100 % a ≤ 5 | Mediana 0–1; 69–82 % a ≤ 5; en el último tercio solo 18–41 % |
| `total_res` | Suma de comida, madera, piedra y oro | Mediana 0,5–0,8; 91–96 % a ≤ 5 | Mediana 1,3–1,5; 79–82 % a ≤ 5 |

- **Útil:** hay señal real de estado por jugador. `obj_count` casi exacto al principio; `total_res` cercano al total de las reservas.
- **Sin explicar:** la divergencia tardía. No se puede separar la deriva de la reconstrucción de CaptureAge del significado real del campo.
- **No demostrado:** nada en 68.9; no hay desglose por tipo de recurso, posiciones, ni causa de las bajadas. No sirve aún para afirmar bajas o daño, y no se implementa ningún Game State Engine.

## 14. Conclusión go/no-go

- **Go** para integrar el componente experimental: cumple los cuatro criterios del §9 en 175278.
- **No-go todavía** para mostrarlo en el producto o usarlo en Strategy o Coach: falta que el Product Owner confirme la coherencia espacial en 188329 (partida de referencia y otra), con el informe.
- **Límites:** un mapa (Arabia; no Arabian Desert), ELO alto, muy pocos casos ofensivos, orientación del mapa sin verificar, partidas por equipos y arranques no estándar fuera.
- **Siguiente hipótesis, sin probar:** con la misma disposición de registro podrían leerse las minas de oro y piedra de la cabecera, lo que respondería si una torre amenaza piedra u oro. Requiere un encargo propio. **Hecho en la fase 2, §15.**

## 15. Fase 2: recursos y mapa (2026-12-13, algoritmo 2)

Componente en `eab46f5`: `ingest/initial_objects.py`, `analysis/resources.py`, geometría de amenaza en `analysis/spatial.py` e informe ampliado ([contrato](../docs/spatial_engine.md), especificación `docs/tasks/spatial_resources.md`).

**Extracción.** Los bloques de objetos de `mgz.fast.header` se leen entrando en su marcador, sin la parte de la cabecera que falla. Es lectura estructurada (clase, propietario, ID, `instance_id`, posición), con bucle acotado y fallo cerrado. No usa las coordenadas de SAGE.

**Método.** `01328` fue la única partida de desarrollo; criterios fijados en la especificación antes de evaluar las otras nueve. La categoría de referencia sale de los atributos de SAGE, no de la tabla de IDs del extractor. Dos correcciones previas a ver resultados: avanzar como `mgz` en los objetos omitidos, y no exigir postgame al validador (`02280` no lo trae).

**Resultado de la evaluación (9 partidas, 9/9 extraídas):**

| Categoría | Referencia | Extraídos con su ID | Precisión | Recall | Error mediano | Criterio |
|---|---|---|---|---|---|---|
| Oro | 324 | 100 % | 1,0 | 1,0 | 0 | cumple |
| Piedra | 216 | 100 % | 1,0 | 1,0 | 0 | cumple |
| Reliquias | 45 | 100 % | 1,0 | 1,0 | 0 | cumple |
| Aldeanos | 57 | 100 % | 1,0 | 1,0 | 0 (partidas de 1 s) | cumple |
| Town Center | 18 | 100 % | 1,0 | 1,0 | 0 | cumple |
| Bayas | 110 | 100 % | 1,0 | **0,76** | 0 | **no cumple** |
| Madera | 15 744 | 100 % | 1,0 | **0,84** | 0 | **no cumple** |
| Pastoreo | 142 | 100 % | 1,0 | **0,38** | 0 (partidas de 1 s) | **no cumple** |
| Caza | 200 | 100 % | 1,0 | **0,22** | 0 (partidas de 1 s) | **no cumple** |
| Peces | 0 | — | — | — | — | inconcluso |

- **Veredicto prefijado: no-go para el conjunto**, por el recall de cuatro categorías. El fallo es de clasificación, no de extracción: esos objetos salen como `unknown`.
- **IDs que faltan** (vistos en la evaluación, **no añadidos** para no ajustar sobre la muestra de prueba): madera 1054, 1348, 1349, 1717, 2567, 2570; bayas 1549, 2599, 2650; pastoreo 1243, 1596, 1598, 1600, 2590; caza 1139, 1301, 2084, 2086, 2088, 2098, 2099, 2591, 2597.
- Los 12 peces contados como falsos positivos son peces de orilla que la regla de referencia no reconoce.
- Propietario de pastoreo 0,59: la referencia ya refleja conversiones; en la cabecera están en Gaia.
- Sin duplicados. Dimensión del mapa obtenida en todas.

**Resource Mapping y Threat Geometry.** Lado (J1, J2 o neutral) de cada objeto de oro y piedra: precisión, recall y F1 de 1,0 (324 y 216 objetos). «Torre, castillo o militar a 10 casillas de oro o de piedra»: 16 y 12 casos positivos de 60 órdenes, todos correctos. Es coherencia geométrica con las mismas bases, esperable con posiciones exactas; **no** mide amenaza real. La presión territorial y los depósitos no tienen referencia: quedan como hipótesis. El catálogo solo tiene coste y tiempo, sin alcances.

## 16. Conclusión go/no-go de la fase 2

- **Go** para integrar el componente experimental y usar **oro, piedra, TC y reliquias** en el informe, con bayas, madera y animales marcados como listas incompletas.
- **No-go** para Strategy, Coach o producto: 68.9 sin probar y cuatro categorías incompletas.
- **Siguiente paso:** comprobar con grabaciones propias en 188329 (`--diagnose` si el extractor no está disponible; también lista los IDs sin clasificar) y completar la tabla con esos IDs. Validar la tabla ampliada exige una muestra no usada.
- **Dependencia de Knowledge Engine:** alcance de torres, castillos y Town Center por build, con fuente verificable.
