# RTS Performance Lab Benchmark Dataset: protocolo (congelado el 2026-12-13)

Fijado **antes** de abrir ningún evento de referencia de las partidas nuevas. Lo único leído de ellas hasta este momento son metadatos del índice, cabeceras, formato de los comandos y la lista de ficheros de cada export.

## Conjuntos
| Conjunto | Partidas | Uso |
|---|---|---|
| Desarrollo | `01328` | Diseñar reglas y calibrar |
| Regresión | `00804` `01509` `01864` `01892` `02117` `02280` `02298` `02314` `02684` | Comprobar que no cambia lo anterior. **Ya expuestas** |
| Evaluación independiente | 20 de la tabla | Una sola evaluación con el código congelado |
| Experimentos P1 | ninguna todavía | [p1_protocolo.md](p1_protocolo.md) |
| Casos del Product Owner | Romans contra Ethiopians, 35:18 (propia) | Desarrollo; no se almacena aquí ni la leen los agentes |

El manifiesto local (`data/external/sage/benchmark_manifest.json`, fuera de Git) guarda hashes y disponibilidad. Todo se reproduce con `scripts/benchmark_sage.py` (`select`, `download`, `inventory`, `run`).

## Procedencia y licencia (revisadas el 2026-12-13)
[Siewart/sage](https://huggingface.co/datasets/Siewart/sage), subconjunto `may2026`, revisión `4a5f43317d1afec1e49a0c6950cf10b09abc0f58`. Partidas 1v1 ranked de mayo de 2026, build 175278, nombres seudonimizados e IDs de perfil a cero.
- Exports: CC0-1.0, salvo las cadenas del juego (Xbox Game Content Usage Rules).
- Grabaciones `.aoe2record`: sujetas a los términos de Microsoft. Uso local de investigación; **no se redistribuyen ni se versionan**.
- Cita pedida por los autores: DOI 10.57967/hf/10202.
- Descarga: 40 ficheros, 97,7 MB (grabaciones 75,3 MB; exports a 60 s 22,4 MB), con tamaño y SHA-256 iguales a los de la fuente.

## Selección
Solo metadatos: 1v1 ranked, ELO de ambos, 15–45 min. Cuota por mapa y tramo de ELO medio (bajo < 2000 ≤ medio < 2300 ≤ alto): Arabia 6 y 2 de cada uno de otros 7 mapas. En cada celda se prefieren civilizaciones no vistas y desempata un hash con semilla `rtslab-benchmark-1`; en el tramo bajo manda el menor ELO. Ningún seudónimo se repite entre las 20 ni con las 10 anteriores (salvo las etiquetas genéricas, que no identifican). Ninguna grabación coincide por hash con las 10 anteriores.

**El público objetivo (800–1600) no está representado:** el índice de 3 100 partidas no tiene ninguna con ELO medio inferior a 1600.

| Partida | Mapa | ELO | Min | Civilizaciones |
|---|---|---|---|---|
| 00572 | arabia | 1350 / 2150 | 15 | Malay, Mongols |
| 01402 | arabia | 1550 / 2200 | 22 | Lithuanians, Romans |
| 02048 | arabia | 2050 / 2400 | 30 | Byzantines, Hindustanis |
| 01904 | arabia | 2100 / 2200 | 16 | Chinese, Gurjaras |
| 02760 | arabia | 2500 / 2500 | 36 | Burgundians, Burmese |
| 01762 | arabia | 2500 / 2500 | 41 | Armenians, Bulgarians |
| 00821 | arena | 1800 / 2150 | 32 | Bohemians, Spanish |
| 01623 | arena | 2200 / 2300 | 39 | Dravidians, Vikings |
| 02390 | nomad | 1700 / 2150 | 24 | Burgundians, Tatars |
| 01568 | nomad | 2300 / 2400 | 19 | Huns, Japanese |
| 01476 | enclosed | 2200 / 2300 | 34 | Saracens, Sicilians |
| 02082 | enclosed | 2400 / 2500 | 16 | Cumans, Koreans |
| 00878 | megarandom | 1750 / 2200 | 36 | Britons, Spanish |
| 00295 | megarandom | 2100 / 2150 | 41 | Franks, Shu |
| 01980 | vulpine | 1700 / 2150 | 36 | Georgians, Mongols |
| 02284 | vulpine | 2200 / 2500 | 24 | Armenians, Turks |
| 01019 | land-madness | 1850 / 2150 | 26 | Khitans, Khmer |
| 00615 | land-madness | 2300 / 2400 | 34 | Jurchens, Mayans |
| 02854 | cenotes | 1750 / 2150 | 32 | Muisca, Shu |
| 01549 | cenotes | 2100 / 2400 | 36 | Ethiopians, Malians |

### Conocido antes de evaluar
- 20 de 20 utilizables, con final confirmado, save 67.2 y comandos legibles. El parser no informa el build; se usa el que declara la fuente.
- Objetos iniciales: 18 de 20. Las dos `nomad` fallan (`invalid_object_position`).

## Resolución temporal
- `events` y `commands` son series al milisegundo: idénticas en los exports de 60 s y de 1 s de tres partidas de desarrollo (salvo la columna de puntos de ruta). El daño y los comandos sirven como referencia exacta.
- `players` y `entities` son instantáneas cada 60 s. Población, unidades y colas solo se comparan en esos puntos.
- **No evaluable sin exports de 1 s:** T12, T13, H2, H7–H9, el SYNC de H10, las hipótesis de fechado fino de la fase 2 y el Idle TC.
- No se evalúa 68.9 / 188329: nada de esta muestra lo representa.

## Congelado
- **Código:** algoritmos sin cambios desde `ecb7fc1`. El commit exacto de la ejecución queda en `run.json`, y el script se niega a ejecutar con `src` o `scripts` modificados.
- **Versiones:** Tactical 2, `review/1`, `hostile_target/1`; Game State 1 y 2; Spatial 2; amenaza fase 3; catálogo `188329/aoe2techtree@e56728e76b7d/s4:6a4e1822+v48f030cf` (**de otro build**: se usa solo para duraciones y categorías, sin activarlo).
- **Parámetros tácticos:** radio 10, hueco 30 s, distancia 20; `hostile_target/1` igual sin señales de proximidad. `review/1`: −10/+30 s, pausa 20 s, cambio 20 casillas, contexto 30 s y 25 casillas, supresión 45 s y 25 casillas, 8 principales; pesos 3, 2, 2, 1, 1, 0,5 y extras 1, 1, 0,5.
- **Referencia de contacto:** episodios de daño entre jugadores; significativos con ≥ 3 eventos; emparejamiento −10/+60 s y ≤ 20 casillas.

## Criterios (los ya establecidos, sin cambios)
| Motor | Criterio | Dónde se definió |
|---|---|---|
| Tactical T1–T11, T14 | T2 ≥ 0,99; T3 0,95 / 0,95 / 0,99 y recall 0,50; T4, T5 ≥ 0,95; T6 P y R ≥ 0,60 y F1 ≥ «avance» + 0,05; T7 0,50 / 0,50; T8 0,50 / 0,60; T11 0,80 y cobertura 0,40 | `tasks/tactical_1.md` |
| Puntos de revisión | RV1: P de los 5 primeros ≥ 0,80 y mayor que momentos y volumen. RV2: cobertura ≥ 0,50 y P de todos ≥ inicio de episodio + 0,10. Acierto: daño de −10 a +30 s y ≤ 20 casillas; anticipación −45 a +15 s y ≤ 25 casillas | `tasks/tactical_2.md` |
| Variante | P ≥ 0,75, R ≥ 0,70 y F1 ≥ principal + 0,05 | `tasks/tactical_2.md` |
| Game State | H1–H26 con sus umbrales en `GATES` y `THRESHOLDS` | `game_state_engine.md`, validadores |
| Spatial | Cobertura ≥ 0,90, error mediano ≤ 8, acuerdo ≥ 0,95 | `validate_spatial_sage.py` |
| Recursos | Por categoría: P ≥ 0,95, R ≥ 0,90, cobertura ≥ 0,90, error ≤ 1 casilla, dueño ≥ 0,95 | `validate_resources_sage.py` |
| Terreno y alcance | Terreno y elevación ≥ 0,99; fortificaciones y Jaccard ≥ 0,95; ≤ 5 s | `validate_threat_sage.py` |

Dos particularidades del código, declaradas antes de ejecutar:
- El veredicto de terreno exige exactamente 9 partidas. Se aplicará su criterio por partida (todas ≥ 0,99) a las disponibles.
- El informe de Game State v2 rotula la muestra como «Arabia 1v1, ELO 2100–2300», que aquí no es cierto. La calibración sigue entrenada en `01328`.

Si un validador no puede procesar una partida, es un **fallo de cobertura**: se informa con su causa y no se sustituye.

## Incertidumbre y decisión
**Bootstrap por partida:** 2 000 remuestreos, semilla 20261213, intervalo percentil del 95 %. Cada remuestreo recalcula el resumen con el código del validador, así que las medianas y las comparaciones con baselines se respetan.

| Veredicto | Regla |
|---|---|
| **GO** | Pasa su criterio en las 20 y lo sigue pasando en ≥ 95 % de los remuestreos |
| **GO experimental** | Pasa en las 20, pero en menos del 95 % de los remuestreos |
| **NO-GO** | No pasa en las 20 |
| **Evidencia insuficiente** | n por debajo del mínimo, requiere 1 s o etiquetas, o no se pudo ejecutar |

Los veredictos valen para **175278 / 67.2**. Ninguno autoriza a mostrar nada en 68.9 sin comprobarlo antes. Coincidir con daño **no** es relevancia estratégica: eso solo lo mide el [etiquetado humano](tactical_labeling.md). Los cortes por mapa y ELO son descriptivos, sin veredicto.

Tras ver resultados no se ajusta nada. Cualquier cambio de algoritmo hace que una evaluación posterior sobre estas 20 **deje de ser independiente**.
