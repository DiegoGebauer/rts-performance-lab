# Benchmark: primera evaluación independiente (2026-12-13)

20 partidas nunca usadas, build 175278 / save 67.2, según [benchmark_protocol.md](benchmark_protocol.md). Código `d6512c0` (algoritmos sin cambios desde `ecb7fc1`). Los seis validadores procesaron las 20. No se ajustó nada después de ver los resultados.

**Tamaño efectivo: 20 partidas.** Dentro de ellas hay 455 combates, 100 primeros puntos y 1 110 puntos de control, correlacionados entre sí.

**Cobertura:** clase de entidad militar, recall 0,74; familia, 8 %; clase del objetivo, 82 % asignada; enlace `BUILD`, 17 %; recursos iniciales, 94 % emparejados; TC, 36 de 40.

Intervalos: 95 %, bootstrap por partida (2 000 remuestreos). **Un intervalo [1,00; 1,00] no significa certeza:** sin errores en la muestra, remuestrear no puede producir ninguno. Con 0 fallos en 20 partidas, la regla de tres solo acota el fallo por debajo del 15 % de las partidas.

## Tactical: anteriores (9, ya expuestas) frente a independientes (20)
| Medida | 9 anteriores | 20 nuevas | IC 95 % |
|---|---|---|---|
| 5 primeros puntos de revisión, con daño | 0,89 | **0,89** | 0,79–0,98 |
| Todos los puntos | 0,45 | 0,54 | 0,48–0,60 |
| Baseline: inicio de momentos amplios | 0,31 | 0,51 | 0,41–0,60 |
| Baseline: ventanas con más órdenes | 0,42 | 0,36 | 0,27–0,45 |
| Cobertura de combates (RV2) | 0,86 | 0,81 | 0,75–0,86 |
| `hostile_target/1`, precisión / recall | 0,89 / 0,88 | **0,92 / 0,88** | 0,88–0,96 / 0,82–0,93 |
| Señal principal (T6), precisión / recall | 0,55 / 0,99 | 0,62 / 0,97 | 0,57–0,67 / 0,93–0,99 |
| Presión económica / sobre edificios (T7, T8) | 0,22 / 0,41 | 0,29 / 0,48 | 0,22–0,34 / 0,40–0,56 |
| Momentos amplios: precisión / cobertura (T11) | 0,79 / 0,72 | 0,89 / 0,53 | 0,82–0,95 / 0,36–0,70 |
| Clase del objetivo (T5) | 0,94 | 0,89 | 0,87–0,92 |
| Familia: cobertura (T4; precisión 92/92) | 26 % | 8 % | 2–19 % |
| Órdenes con clase desconocida | 15 % | 21 % | 14–29 % |

- **F1 de la variante menos la principal:** +0,14 (0,11–0,18).
- **Puntos con objetivo rival identificado:** 0,90 (0,84–0,94). **Solo proximidad:** 0,19 (0,13–0,25).
- **Entidades:** dueño 0,997; militar 0,986 (recall 0,74); aldeano 0,964; edificio 0,987.
- **Error de contacto:** mediana 4,3 casillas y −13 s respecto al primer daño.
- **Decodificación:** exacta salvo `SPECIAL` (2 204 de 2 239) y objetivos de `UNGARRISON` (1 048 de 1 067).

### Por mapa y ELO (descriptivo, sin veredicto)
| Corte | n | 5 primeros | T6 P | Variante P / R | Desconocidas |
|---|---|---|---|---|---|
| Arabia | 6 | 0,80 | 0,60 | 0,92 / 0,84 | 12 % |
| Arena | 2 | 1,00 | 0,57 | 0,87 / 1,00 | 25 % |
| Cenotes | 2 | 1,00 | 0,54 | 0,96 / 0,95 | 30 % |
| Enclosed | 2 | 0,70 | 0,74 | 0,90 / 0,84 | 8 % |
| Land Madness | 2 | 0,90 | 0,67 | 0,86 / 0,94 | 10 % |
| Megarandom | 2 | 1,00 | 0,65 | 1,00 / 0,96 | 16 % |
| Nomad | 2 | 1,00 | 0,58 | 1,00 / 0,95 | **79 %** |
| Vulpine | 2 | 0,90 | 0,68 | 0,93 / 0,73 | 31 % |
| ELO < 2000 | 7 | 0,91 | 0,56 | 0,91 / 0,86 | 29 % |
| ELO 2000–2299 | 7 | 0,86 | 0,63 | 0,91 / 0,89 | 17 % |
| ELO ≥ 2300 | 6 | 0,90 | 0,65 | 0,95 / 0,88 | 18 % |

Con 2 partidas por mapa estas diferencias no se distinguen del azar, salvo `nomad`, que tiene causa conocida.

### Variabilidad entre partidas
| Medida | Mínimo | Mediana | Máximo |
|---|---|---|---|
| 5 primeros puntos | 0,20 | 1,00 | 1,00 |
| Variante, precisión | 0,50 | 0,94 | 1,00 |
| Variante, recall | 0,44 | 0,93 | 1,00 |
| Señal principal, precisión | 0,39 | 0,62 | 0,89 |
| Clase desconocida | 5 % | 14 % | 83 % |

El promedio es bueno, pero **en una partida concreta los 5 primeros puntos acertaron solo 1**.

## Game State
| Capacidad | 9 anteriores | 20 nuevas |
|---|---|---|
| Edificio productor (H12) | 1630/1630 | 8988/8988 |
| Máximo tras cancelaciones (H19), violaciones | 0/408 | 0/1110 |
| **Cotas inferiores (H14), violaciones: unidades / aldeanos** | 0/408 · 0/408 | **26/1110 · 40/1110** |
| Unidades estimadas, MAE aldeanos (v1 → v2) | 1,38 → 1,18 | 2,86 → 2,17 |
| Unidades estimadas, MAE militares (v1 → v2) | 0,78 → 0,38 | 2,01 → 1,67 |
| Capacidad de población (H24), a ≤ 10 | 90 % | 86 % (80–92 %) |
| Enlace `BUILD` ↔ ID: precisión / cobertura | 301/301 · 22 % | 785/788 · 17 % |
| Construcción cancelada (H22) | 5/5 | 9/9 |

- **El MAE sube sobre todo porque las partidas son más largas** (29 min frente a 22). Con el estimador de la fase 1, por tramos de 10 minutos: aldeanos 0,35 / 1,82 / 4,26 / 8,54 (antes 0,33 / 1,87 / 3,11 en 20+); militares 0,03 / 0,74 / 3,31 / 7,01 (antes 0,02 / 0,75 / 3,08). Los primeros 20 minutos replican; después el error se acumula.
- **Las cotas inferiores no generalizan.** Hay violaciones en 6 partidas, y dos reúnen 51 de las 66; la causa está sin diagnosticar.
- **No evaluables a 60 s:** cancelaciones de cola (H11, sin un solo caso medible), investigación cancelada, fechado fino, SYNC e Idle TC. H11 no figuraba en la lista previa del protocolo; la razón es la misma.

## Spatial, recursos y terreno
| Capacidad | Resultado en 20 | En las 18 sin `nomad` |
|---|---|---|
| `BUILD` decodificados | 2673/2673 | — |
| Zonas de órdenes: error mediano / acuerdo | 7,9 casillas / 0,98 (pasa, robusto 61 %) | — |
| TC de cabecera | 36/40 | 36/36 |
| Terreno y elevación | veredicto `fail` | 100 % en las 18 |
| Fortificaciones | 91/91 | — |
| Oro, piedra, bayas sin catálogo (recall) | no pasan | 0,95 · 1,00 · 0,96 |
| Madera, pastoreo, caza sin catálogo | no pasan | 0,80 · 0,66 · 0,26 |
| Madera, pastoreo, caza con catálogo (no independiente) | solo madera pasa | 1,00 · 1,00 · 0,99 |
| Reliquias y aldeanos iniciales | pasan (robusto 57 % y 68 %) | 1,00 · 1,00 |

La columna «sin `nomad`» es un **análisis posterior**: no cambia ningún veredicto.

## Problemas de generalización
1. **Nomad no está soportado.** La extracción de objetos iniciales falla (`invalid_object_position`) en las 2: sin terreno, recursos, TC ni clases iniciales, y 79 % de órdenes con clase desconocida.
2. **Variante de `SPECIAL` sin reconocer:** byte 26 = 1, 35 comandos (1,6 %) en 5 partidas; la rechazan los dos decodificadores. La referencia no la distingue en `instant`, `humanOrder` ni `extend`: significado desconocido. Podría ser el `SPECIAL` de la comprobación en 68.9, sin confirmar.
3. **Cotas inferiores violadas** (arriba).
4. **Clase del objetivo y familia** empeoran en esta muestra, más diversa (35 civilizaciones y 8 mapas); la causa no está aislada.
5. **El error de unidades estimadas crece con la duración.**

## Hipótesis
| Estado | Hipótesis |
|---|---|
| **Confirmadas** | Exigir objetivo rival mejora el contacto. Los primeros puntos de revisión aciertan más que los baselines. La señal de proximidad es la que falla. Los momentos amplios cubren menos combates que las ventanas con más órdenes |
| **Rechazadas** | Las cotas inferiores no se violan. La lista completa de puntos es útil (RV2) |
| **Inconclusas** | Cancelaciones de cola (requieren 1 s). Efecto del mapa y del ELO (muestra pequeña). Relevancia estratégica (requiere etiquetas) |

## Veredictos de producto
Valen para **175278 / 67.2**, con la regla fijada antes de ejecutar. Ninguno autoriza a mostrar nada en 68.9 sin comprobarlo. Coincidir con daño no es relevancia para el jugador.

| Veredicto | Capacidad |
|---|---|
| **GO** | Contacto con `hostile_target/1`; 5 primeros puntos de revisión; dueño y clase militar de entidades; familia (cobertura del 8 %, poco útil); edificio productor; máximo tras cancelaciones; construcción cancelada (n = 9); capacidad de población estimada; TC inicial; fortificaciones y alcance nominal |
| **GO experimental** | Señal de contacto principal (robusto 78 %; mejor la variante); clase aldeano; unidades estimadas¹; zonas de órdenes; reliquias, aldeanos iniciales y madera con catálogo |
| **NO-GO** | Presión económica y sobre edificios; lista completa de puntos; momentos amplios; clase del objetivo; clase edificio (0,987 < 0,99); cotas inferiores; enlace `BUILD`; oro, piedra, bayas, pastoreo, caza y terreno (por `nomad` y categorías) |
| **Evidencia insuficiente** | Cancelaciones de cola e investigación, fechado fino, Idle TC, cohesión y llegada (1 s); relevancia estratégica; 68.9; ELO 800–1600 |

¹ Los dos grupos pasan su criterio (aldeanos en el 88 % de remuestreos), pero el veredicto compuesto queda sin definir porque el código exige que las 20 partidas sean comparables y lo son 18. **Desviación declarada** de la regla.

### Orden de integración recomendado (sin hacerlo todavía)
1. **Momentos para revisar:** los 5 primeros puntos con objetivo rival, como sugerencia, sobre el mapa.
2. **Contacto** en mapa y cronología con la variante, sustituyendo la señal de proximidad.
3. **Producción:** edificio productor y máximo ordenado; las cifras estimadas, marcadas y con aviso de que se degradan pasados 20 minutos.
4. **Mapa:** terreno, TC, recursos principales y fortificaciones, excluyendo `nomad`.

Antes de cualquiera: una comprobación funcional en 68.9 con partidas propias. Antes del 1, etiquetado humano.

## Límites
Una sola fuente y un solo mes; 20 partidas; ELO 1350–2500, nada de 800–1600; estados a 60 s; sin verdad de campo para intenciones ni relevancia. Estas 20 **dejan de ser independientes** para cualquier cambio de algoritmo motivado por estos resultados.

## Correcciones posteriores (regresión)
2026-12-13, código `5aae8a6`, criterios fijados antes en [tasks/benchmark_fixes_1.md](tasks/benchmark_fixes_1.md). **Todo lo anterior de este documento se conserva tal como se midió.** Esta sección usa 30 partidas ya expuestas (las 20 y las 10 previas): es **regresión, no evaluación independiente**, y no cambia ningún veredicto. Se reproduce con `scripts/compare_fixes_sage.py` y `scripts/benchmark_sage.py run`.

| Id | Criterio fijado | Resultado | Cumple |
|---|---|---|---|
| G1 | Cotas v3 con menos violaciones que v2; ≤ 0,5 % contando los trebuchet | 20 nuevas: unidades 26 → 0 y aldeanos 40 → 0 de 1 198; 10 previas: 0 → 0 | Sí |
| G2 | Precisión por entidad ≥ 0,999 | 7 154 de 7 164 (0,9986). Los carros de mulas se restan del recuento, pero no se sabe cuál de los ID es el carro (9 de los 10 errores) | **No** |
| G3 | Cota mediana / verdad ≥ 0,95 × v2 | Sube: unidades 0,94 → 0,96 y aldeanos 0,82 → 0,86 (20 nuevas) | Sí |
| G4 | 0 violaciones del máximo ordenado; MAE estimado ≤ v2 + 0,05 | **3 violaciones**, en una partida Nomad antes excluida: una unidad que la grabación nunca pide. MAE de aldeanos 2,03 → 1,83 y 1,24 → 1,24; militares igual | **No** (máximo) / Sí (MAE) |
| E1 | Reglas 2: aldeano ≥ 0,98 y no peor; recall, militar, edificio y desconocidas no peores | Aldeano 0,962 → 0,993, recall 0,894 → 0,903, militar 0,986 → 0,983, edificio 0,989 → 0,990, desconocidas 598 → 574 (20 nuevas); previas iguales o mejores | Sí |
| E2 | Pesqueros ≥ 0,99 | 37/37 | Sí |
| S1 | 0 `SPECIAL` sin reconocer; IDs exactos ≥ 0,999 | 35 → 0; 3 172 de 3 174 | Sí |
| N1 | Objetos iniciales en las 30; las 28 sin Nomad, idénticas | 30/30; salidas espaciales, de estado y tácticas idénticas salvo lo que toca `SPECIAL` | Sí |
| C1 | Contacto ± 0,01 y top-5 ± 0,02 en las 20 | 0,92 / 0,88 y 89/100, sin cambios | Sí |

**Al repetir el benchmark**, las 2 partidas Nomad entran ahora en las medidas (1 110 → 1 198 puntos de control). Algunos veredictos compuestos que quedaban sin definir por exigir 20 partidas comparables ahora se calculan; no se presentan como `GO` nuevos.

**Hipótesis rechazadas** (medidas antes de delegar):
- «Ordenar contra un objetivo rival implica militar»: precisión 0,92 / 0,89; con 3 órdenes o más 0,95 / 0,84.
- Ampliar la familia por orden de IDs: 8 entidades más de 1 420.
- `SPECIAL` de orden 5 u 8, u `ORDER` sobre un animal, como prueba de aldeano: 0,68–0,86.
- Quitar sin más la evidencia de `DELETE` o de recursos: el recall de edificios cae de 0,997 a 0,48.
- Regla «fue objetivo antes de ser seleccionado» para conversiones: no añade nada a la del primer selector.

**Degradación en partidas largas** (descriptivo, 30 partidas, error medio de las unidades estimadas):

| Horizonte | Aldeanos: sin / con cancelaciones sin ítem | Militares: sin / con |
|---|---|---|
| 0–10 min | 0,28 / 0,60 (n = 5) | 0,03 / 0,40 (n = 5) |
| 10–20 min | 1,24 / 1,99 | 0,29 / 1,18 |
| 20+ min | 2,29 / 4,09 | 2,06 / 4,51 |

Una cancelación sin ítem pendiente es un indicio interpretable de que la simulación ya se desvió. Puede estar mezclado con la actividad de la partida, y **no se aplica ninguna corrección numérica**. «Órdenes sin estimar» casi nunca aparece y no sirve de indicio.

**Necesitan una muestra nueva:** cotas v3, reglas de entidad 2, Nomad, el `SPECIAL` admitido, el indicio anterior y la revisión sobre los episodios de `hostile_target/1`.
