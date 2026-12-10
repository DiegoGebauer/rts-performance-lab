# SAGE S2c: exports de 1 s de tres partidas (2026-12-09)

Referencia **experimental**, no verdad absoluta (decisión 20). Continúa `research/sage_s2b.md`. Solo lectura y análisis: **no se modificó el parser ni el motor**; los scripts viven fuera del repositorio. Todas las cifras son de **build 175278 / guardado 67.2**, no equivalentes sin más a nuestro build 188329.

## 1. Qué se descargó y bajo qué condiciones
| Punto | Detalle |
|---|---|
| Fuente | Dataset `Siewart/sage`, revisión fijada `4a5f43317d1afec1e49a0c6950cf10b09abc0f58`, carpeta `may2026/export/1000/<partida>/` |
| Partidas | 3 de las 10 candidatas (`01328`, `02280`, `01864`; 25–28 min, Arabia 1v1). Elegidas por tener muchas órdenes con varios edificios (68–98 de 216–247), una con `amount > 1` repetido y la que tenía un comando que nuestro parser no veía |
| Archivos | Por partida `…parquet.zip` y `descriptor.json`; solo Parquet. **53,5 MB** en total (el límite era 170 MB) |
| Licencia | Exports **CC0** según la ficha del dataset (revisada en S0). Sin restricción de acceso |
| Integridad | SHA-256 de los 3 `.parquet.zip` coincide con el hash LFS de Hugging Face (3/3); los descriptores se registran con su SHA-256 |
| Ubicación | `data/external/sage/export1s/<prefijo>/` con `manifest.json` (revisión, ruta de origen, tamaño, hash, fecha). Ignorado por Git y separado de `data/app`, `data/raw` y `data/web` |
| No descargado | Otras partidas, `.arrow`, `.caderec`, ni el dataset completo |

Cada zip trae las mismas 12 tablas que el de 60 s, pero a una ventana por segundo (`world.time` ≈ 1 000 ms): `entities` ~4,8 M filas con `productionQueue` (lista de `unitId`, `techId`, `unitCount`) por edificio y ventana; `players` con población, edad y recursos.

## 2. Definiciones de lo que se comparó
| Medida | Definición usada |
|---|---|
| **Cola vacía de un TC** (verdad) | Ventana en la que `productionQueue` de ese edificio no tiene elementos. Incluye unidades **y** tecnologías (como el estimador: edades y mejoras de TC). Se ignoran huecos < 2 s, igual que `MIN_IDLE_S` |
| **Idle TC estimado** | Salida de `metrics.idle_tc` (sin modificar) sobre el replay original, con las llegadas de edad tomadas de `players.currentAge` (el chat está anonimizado) |
| **TC considerados** | Los edificios que recibieron órdenes de aldeano (misma regla que el estimador); ventana desde su primera orden hasta el final |
| **Producido** | Entidades únicas con maestro "Aldeano" (83/293), propietario y sin contar las 3 iniciales |
| **Orden aislada** | Orden de varios edificios sin otro `multiqueue` sobre ellos en ±3 s ni duplicada en el mismo milisegundo |

## 3. `amount` con varios edificios
Variación de la cola (suma de `unitCount` de esa unidad en los edificios de la orden) entre la ventana anterior y 1–2 s después de la orden, solo órdenes aisladas:

| (edificios, amount) | Órdenes | Variación total de cola |
|---|---|---|
| (2, 1) | 7+21+20 = 48 | 0: 14 · +1: 33 · −1: 1 · **+2: 0** |
| (3, 1) | 4+14+3 = 21 | 0: 11 · +1: 8 · −1: 2 · **+2 o +3: 0** |

- **Con `amount = 1` y 2–3 edificios la cola nunca subió más de una unidad (0 de 69 casos)**: la unidad no se encola en cada edificio. La lectura "`amount` se aplica a cada TC" (la que usa `idle_tc`) **no se sostiene**; la lectura "total de la orden, repartido por el juego" sí.
- Con `amount > 1` y varios edificios hay solo 3 órdenes distintas (todas duplicadas en el mismo milisegundo, no aisladas): reparto 3+2 = 5, 1+2 = 3, 1+1+0 = 2 → **compatible con "total repartido"**, pero evidencia **débil**. Un caso (`amount` 5 → 3+3) queda sin explicar (probable solapamiento).
- Los casos con variación 0 o −1 (28 de 69, 41 %) son colas llenas, rechazos, unidades terminadas en la ventana o un cambio de unidad; no se desagregaron.
- Cuál es el edificio elegido por el juego no se puede deducir de la orden (el motor no lo sabe).

**Conclusión:** `amount` es el **total de la orden**. Para `idle_tc` falta además saber en qué TC cae (el juego reparte; típicamente al de cola más corta: **hipótesis**, no medida).

## 4. Idle TC: estimador frente a medición (3 partidas, 6 jugadores)
`err = estimado − verdad`, en segundos de TC; el estimador **subestimó en los seis casos**.

| Partida / jugador | TC | Órdenes multi-TC | Verdad | Estimado | Error | Con `amount` repartido* |
|---|---|---|---|---|---|---|
| 01328 / 1 | 1 | 0 | 148,0 | 7,3 | −140,7 | 7,3 (−140,7) |
| 01328 / 2 | 3 | 92 | 88,4 | 9,9 | −78,5 | 15,8 (−72,6) |
| 02280 / 1 | 3 | 33 | 297,7 | 5,0 | −292,7 | 143,0 (−154,7) |
| 02280 / 2 | 2 | 9 | 28,1 | 19,3 | −8,8 | 19,3 (−8,8) |
| 01864 / 1 | 2 | 12 | 387,2 | 58,3 | −328,9 | 337,6 (−49,6) |
| 01864 / 2 | 3 | 39 | 52,4 | 0,0 | −52,4 | 4,8 (−47,6) |

\*Experimento de laboratorio, no una propuesta: `amount / nº de edificios` por TC. Repartir el `amount` reduce el error en los jugadores con muchas órdenes multi-TC (01864/1: de −329 a −50 s) y no cambia el de los de un solo TC.

**Dos causas, la segunda no atribuible aún a un mecanismo concreto:**
1. **`amount` aplicado a cada TC** (la hipótesis del backlog #14): con varios TC infla la demanda y deja a los TC "siempre ocupados". Respaldado por §3 y por la variante anterior.
2. **Órdenes que no se convierten en producción.** Aldeanos creados / ordenados: 0,62 · 0,63 · 0,87 · 0,79 · 0,94 · 0,56 (media 0,73; sumando `amount` una vez por orden). Esto ocurre incluso con un solo TC (01328/1: 66 ordenados, 41 creados). Candidatos: rechazo por recursos o población, cancelaciones de cola. **No hay un comando de cancelación de cola identificado** en los 12 tipos de comando de SAGE ni en nuestras acciones, así que el motor no puede modelarlo hoy.

Con 1 s se puede además **medir** el Idle TC real (cola vacía), pero solo en SAGE; en un replay propio sigue siendo una estimación.

## 5. Órdenes frente a producción efectiva
- Ratios en §4: entre 56 % y 94 % de lo ordenado aparece como unidad. **Sumar órdenes como si fueran producción sobreestima** entre 6 % y 78 % (media del ratio 0,73); la regla "órdenes emitidas ≠ unidades producidas" queda cuantificada.
- Para el coach: cualquier recomendación sobre "producción de aldeanos" debe hablar de **órdenes** y su evidencia (`observed`), no de aldeanos obtenidos.

## 6. Housed y población
`players.maxPop` a 1 s **sigue sin ser un tope de población** (valores 0–30 que oscilan mientras `population` sube hasta 60; `population ≥ maxPop` en 1 480 de 1 553 ventanas). No se usa para housed. Alternativa a evaluar: reconstruir el tope desde las casas y edificios terminados (`entities`) y compararlo con la población.

## 7. Qué se puede y qué no se puede validar con SAGE (resumen S2b + S2c)
| Métrica | Validable con SAGE 175278 | Resultado |
|---|---|---|
| BUILD (tiempo, jugador, edificio, posición) | Sí | 900/900 |
| Órdenes de cola (`DE_QUEUE`) y `RESEARCH` | Sí | 1 601/1 601 y 251/251 |
| Llegadas a edad | Sí (con `currentAge`; el chat está anonimizado) | 36/36 |
| `amount` con varios edificios | Parcial | total (69 casos con `amount = 1`; `amount > 1` débil) |
| Idle TC (error del estimador) | Sí, con 1 s | subestima en 6/6; causas en §4 |
| Producción efectiva de aldeanos | Sí | 56–94 % de lo ordenado |
| Housed / tope de población | No todavía | `maxPop` no interpretable |
| Daño, bajas, ejército vivo | Existe el dato (24 554 muertes, 12 386 daños en 60 s), **no se evaluó** | pendiente |
| Equivalencia con build 188329 | **No** | 175278 vs 188329: otro guardado (67.2 vs 68.9) y otra civilización de anclaje; no se probó nuestro parser completo sobre 188329 con una referencia de verdad |

## 8. Limitaciones
- 3 partidas, 6 jugadores, un solo build, 1v1 clasificatoria en Arabia, ELO 2100–2300 (alto): no representa 800–1600.
- La verdad es el estado interno del dataset (derivado de CaptureAge); es una referencia experimental, con su propia lógica de ventanas de ~1 s.
- Las comparaciones usan `currentAge` para las edades; no validan la detección por chat.
- Sin modificar ningún algoritmo. Los resultados **no** autorizan cambiar `idle_tc` ni `amount`: hace falta una especificación aprobada.

## 9. Distinguir incompatibilidad de ausencia real (regla propuesta, ya en S2b)
Un valor ausente debe declararse "no disponible" con motivo, no como 0 ni como "no ocurrió". Se decide así: (1) ¿existe la fuente?; (2) ¿hay evidencia cruzada de que el evento sí ocurrió (órdenes de edad sin llegada → incompatibilidad de la fuente)?; (3) ¿pasa la compuerta de versión (build/guardado validado)?; (4) invariantes por partida. Este S2c añade un cuarto tipo de comprobación: la **verdad de estado** (cola de TC) permite saber si una orden se materializó.

## 10. Siguiente paso recomendado (necesita aprobación; ver ROADMAP, E6a)
Especificar una corrección acotada de `idle_tc`: tratar `amount` como total de la orden (con reglas de reparto declaradas como estimación) y comunicar las limitaciones de la estimación (**no** se publica como cota inferior: tres partidas de otro build no lo demuestran, decisión 54); validar con estas tres partidas y fijar el error objetivo antes de cambiar nada.
