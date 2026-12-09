# SAGE: pasos S0 y S1 del PoC (2026-12-09)

Referencia experimental de validación, **no verdad absoluta** (decisión 20). Se leyó solo metadatos públicos sin autenticación: la ficha y el README del repositorio, los listados con tamaños, el índice de validación (`may2026/index_validation.jsonl`, 428 KB, en una carpeta temporal fuera del repositorio) y un `descriptor.json` de unos KB. **No se descargó ninguna partida, grabación ni export.** Complementa `research/data_sources_briefing.md` §2.1 sin repetirlo.

## S0. Procedencia, licencia y términos [verificado en el README]
| Punto | Qué dice | Consecuencia para nosotros |
|---|---|---|
| Autor y publicación | Dataset del proyecto SAGE (Hugging Face, DOI 10.57967/hf/10202), asociado al artículo INLG 2026 (solo conozco su resumen; el PDF no se pudo leer). Pide citar el artículo y el dataset | Citar en cualquier informe que lo use |
| Licencia | **CC0** para los Arrow, Parquet y `.caderec` no textuales. Las cadenas del juego (`strings.*`) y los **`.aoe2record` originales siguen las reglas de Microsoft** | Los exports se pueden usar libremente; las grabaciones, solo bajo las reglas de Microsoft (uso local y de investigación; no redistribuir) |
| Procedencia de las grabaciones | "retrieved via the official AoE2 match history API"; uso "subject to the applicable Microsoft Developer and Service Agreement"; procesado "with written permission from CaptureAge and verbal permission from a Microsoft representative" | Son **afirmaciones de los autores**: no verificadas por nosotros y **no se extienden a nuestro producto**. Por eso SAGE es insumo interno de validación, no fuente de datos del producto |
| Subconjuntos | `may2026`: 1v1 ranked de mapa aleatorio de mayo 2026, **versión 175278**, anonimizado (alias `Player<hash>`, `profileId` y UUID a cero). `kotd4`: torneo de 2021, versión 56005, **no anonimizado** (jugadores públicos) | Usar solo `may2026`. **No se usará `kotd4`**: nombres reales de personas, versión muy antigua y cobertura menor |
| Estructura por partida | Un `.aoe2record` y un `.caderec` individuales y descargables; exports Arrow y Parquet (en `.zip`) a ventanas de 60 s y de 1 s con `descriptor.json` | Se puede descargar partida a partida; no hace falta el dataset |
| Calidad declarada | Éxito `.aoe2record → .caderec → Arrow` ≈ 80–90 % (sesgo de selección); partida de ≥ 10 min y al menos un comando humano por minuto y jugador; el estado procede de la reconstrucción de **CaptureAge** (no del juego directamente); "Newer game mechanics may not be properly captured"; FoW "not validated beyond visual inspection" | El estado es una **segunda reconstrucción independiente**, no el estado interno real. Sirve para medir discrepancias, no para declarar "exacto" |

## S1. Estructura y qué métricas permite validar
Exports `may2026` (por partida): `players` (60 s: recursos, población, edad, civiles y militares, totales recolectados), `entities` (cada objeto: estado, cola de producción de los edificios con `unitCount`, acción actual), `research`, `masters`, `world`, `fow`, y series exactas `events` (daño, muerte, mercado, tributos, estado de tecnologías, conversiones, ciclo de vida de edificios) y `commands` (cada comando con milisegundo, emisor y campos de unidad/objetivo/cantidad). Ver el README para el detalle de columnas.

| Métrica nuestra | Referencia en SAGE | Resolución | ¿Se puede validar? |
|---|---|---|---|
| **Integridad del parser** (conteo y orden de comandos por jugador y tipo) | serie `commands` | milisegundo | **Sí, la mejor.** Detecta comandos perdidos o mal atribuidos |
| **BUILD** (edificio, posición, edificios seleccionados) | `commands` + `entities` (edificios creados, `built`) + `events` de ciclo de vida | ms / 60 s | **Sí**: un BUILD debe corresponderse con un edificio creado cerca de esa posición. Es la comprobación del aviso sobre ≥57257, **pero en build 175278**, no en el nuestro (ver límites) |
| **`amount` con varios edificios** (backlog #14) | `entities.productionQueue.unitCount` | 1 s | **Sí**, con exports de 1 s: se emite una orden con varios edificios y se mira cuántas unidades se encolan en cada uno |
| **Idle TC** | `entities` de los TC: cola vacía y sin acción de producción | **1 s** (con 60 s es demasiado grueso) | **Sí, con exports de 1 s.** Mide el error de nuestro estimador por edad |
| **Housed** | `players.population` frente a `maxPop` | 60 s o 1 s | **Parcial**: población en el tope es necesaria pero no suficiente (hay que querer producir). Valida el *límite*, no el tiempo bloqueado |
| **Llegada a cada edad** | `players.currentAge`, eventos `techStatus` | ms / 60 s | **Sí**, referencia exacta |
| **Órdenes ≠ producido** | cola real y unidades creadas (`lifeCycle`) | 1 s | **Sí**: cuantifica cuánto exagera "órdenes" frente a "unidades" |
| Población, recursos flotantes, totales recolectados, civiles/militares | `players` | 60 s | **No son métricas nuestras**: son **fuente de características** para el entrenador (la UI nunca podría mostrarlas como observadas desde un replay) |
| Bajas, daño, ejército vivo | `events` y `players.militaryPop` | ms / 60 s | Idem: características futuras, no validación |
| Ganador | `gameStatus`, `resigned` | — | Sí |
| ELO | `index` (`elo` redondeado a múltiplos de 50) | — | Solo contexto: no sirve para validar con exactitud |
| Estrategias | Sin etiquetas | — | **No.** Hay material para derivarlas (órdenes de construcción, composición), no una referencia |

## Candidatas (S1: hasta diez, sin descargar)
Criterio: del índice de validación (301 partidas, todas ranked 1v1), mapa Arabia (217 de 301), duración 15–30 min, ambos Elo conocidos y civilizaciones identificadas (57 candidatas); diez elegidas a intervalos regulares ordenadas por Elo medio, para cubrir el rango (1700–2500) y varias civilizaciones. El `gameId` del índice vale siempre `anonymized`: **se identifican por el prefijo numérico del archivo** (común a `aoe2rec`, `caderec` y `export`). Elo mostrado de cada jugador (redondeado por el dataset).

| # | Prefijo | Duración | Civilizaciones | Elo | `.aoe2record` | export 60 s (zip) | export 1 s (zip) |
|---|---|---|---|---|---|---|---|
| 1 | 02314 | 15,1 min | Celtas / Chinos | 2200 / 1700 | 2,3 MB | 1,4 MB | 54,0 MB |
| 2 | 00804 | 17,8 | Vikingos / Etíopes | 1950 / 2200 | 2,6 | 1,5 | 61,0 |
| 3 | 02117 | 20,4 | Bohemios / Celtas | 2000 / 2200 | 2,9 | 1,9 | 76,3 |
| 4 | 02684 | 22,5 | Tupí / Portugueses | 2400 / 1950 | 3,2 | 1,7 | 62,1 |
| 5 | 01864 | 26,0 | Bereberes / Francos | 2150 / 2300 | 3,3 | 2,6 | 104,4 |
| 6 | 02280 | 28,1 | Italianos / Portugueses | 2400 / 2100 | 4,4 | 2,7 | 110,3 |
| 7 | 01892 | 18,3 | Jemeres / Mongoles | 2200 / 2400 | 2,6 | 1,4 | 54,0 |
| 8 | 01328 | 25,1 | Tupí / Wei | 2300 / 2400 | 3,4 | 2,4 | 95,2 |
| 9 | 01509 | 23,7 | Gurjaras / Vikingos | 2500 / 2300 | 3,2 | 2,1 | 86,2 |
| 10 | 02298 | 27,9 | Tupí / Vietnamitas | 2400 / 2500 | 3,8 | 2,2 | 79,4 |

(Los exports de 60 s y de 1 s incluyen Arrow y Parquet en el mismo `.zip`, es decir, la misma información dos veces: **bastaría uno de los dos formatos**; el reparto de tamaño entre ellos no está listado.)

## Tamaño total
| Qué | Tamaño |
|---|---|
| 10 `.aoe2record` | **31,7 MB** |
| 10 exports de 60 s (zip con los dos formatos) | **20,0 MB** (≈ 10 MB si solo un formato, **no verificado**) |
| **Mínimo útil (S2 base)** | **≈ 52 MB** |
| Exports de 1 s de **todas** las diez | 783 MB (para idle TC y `amount` bastan 2–3 partidas) |
| Exports de 1 s de las tres más cortas (#1, #2, #7) | 169 MB |
| **Techo recomendado de S2** (base + 1 s de tres partidas) | **≈ 220 MB** |
| `.caderec` | **No se necesitan** (34–325 MB cada uno; 1,1 GB las diez) |

## Límites y riesgos (verificados salvo indicación)
1. **Versión 175278 frente a nuestra 188329.** El comportamiento del juego, los costes y quizá las estructuras del replay cambian entre versiones. **Nuestra cabecera solo está validada para el formato de guardado 68.9** (el de 188329): con otro formato, civilización y mapa quedan `version_no_validada` y el catálogo no tiene datos de 175278 (sin fallback entre builds). [H] El cuerpo con `mgz.fast` puede leerse igualmente, pero **no está comprobado**. Es la principal incertidumbre y se resuelve en S3 (primera comprobación barata: leer solo la cabecera de las diez).
2. **Solo 1v1 ranked, Arabia en su mayoría, ≥ 10 min, actividad continua.** No cubre equipos, otros mapas ni partidas cortas.
3. **El estado es una reconstrucción** (CaptureAge) con 80–90 % de éxito: sesgo de selección y error propio desconocido.
4. **ELO redondeado a múltiplos de 50.**
5. **Las grabaciones están bajo las reglas de Microsoft:** descargar para validación local es lo previsto; **no se redistribuyen ni se versionan**. Los exports CC0 pueden citarse.
6. **Privacidad:** `may2026` está anonimizado y las candidatas solo se identifican por prefijo numérico y civilizaciones. **No se descarga `kotd4`.** Si se detectara un nombre real, se detiene y se informa.

## Propuesta de pasos siguientes (esperan tu autorización; no se ha descargado nada)
| Paso | Qué | Tamaño | Condición |
|---|---|---|---|
| **S2a** | Leer **solo la cabecera** de los 10 `.aoe2record` (descarga parcial o completa, 32 MB) para conocer el formato de guardado y la versión de cada uno | 32 MB | tu autorización |
| S2b | Descargar los exports de 60 s de las 10 | 20 MB | tras S2a si el cuerpo es legible |
| S2c | Descargar los de 1 s de 3 partidas (idle TC y `amount`) | 169 MB | tras S3 |
| S3 | Comprobar que nuestro parser lee las grabaciones (cabecera, cuerpo, `end_confirmed`) | — | S2a |
| S4–S5 | Comparar y redactar informe con **go/no-go** | — | S3 |

**Criterio de parada (sin cambios):** si el parser no lee el cuerpo de la mayoría de las diez, el PoC se detiene y se informa; no se modifica el parser para acomodarlas sin tu aprobación. **Alternativa si 175278 no se puede leer:** el subconjunto `may2026` no tiene otras versiones; entonces la validación se haría contra partidas **propias** con conteos conocidos (E0.3, partida de control) y SAGE quedaría solo como fuente de características para el entrenador.

## Conclusión
SAGE puede servir para tres cosas, **por este orden de valor**: (1) validar la integridad del parser y la interpretación de BUILD y `amount` con una referencia independiente; (2) medir el error de idle TC y de "órdenes frente a producido" por edad; (3) suministrar características de estado (recursos, población, ejército) y un volumen de partidas para el entrenador por reglas. **No** sirve como verdad absoluta, ni para construir el producto, ni para etiquetar estrategias. El coste de comprobarlo es pequeño (≈ 52–220 MB); el riesgo real es la diferencia de versión.
