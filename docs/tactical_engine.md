# Tactical Intelligence (experimental, algoritmo 2)

Analiza **dónde, cuándo y contra qué objetivos aparentes** dio órdenes militares cada jugador. Una grabación contiene órdenes, no estado: nada aquí es una posición real, un combate, una baja ni una intención. No está conectado al producto (ni API, ni web, ni Coach).

## Cómo ejecutarlo

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts\tactical_report.py "<grabación>" `
  --catalog data\knowledge\_staging\188329\aoe2techtree-e56728e76b7d-s4-6a4e18228e02 `
  --html data\reports\tactico.html --json data\reports\tactico.json
```

Solo 1v1 con final confirmado. `--catalog` es opcional (líneas de mejora, alcances y contexto de producción; debe ser del mismo build). `--until m:ss` recorta la partida. Las salidas deben ser archivos nuevos. El HTML es autónomo, sin recursos externos y sin nombres ni datos de cuenta.

## Componentes

| Módulo | Qué hace |
|---|---|
| `ingest/unit_commands.py` | Decodifica las selecciones de 19 tipos de comando, con el mismo `seq` que `events.parse`. No toca el parser productivo |
| `analysis/military.py` | Dueño, clase, familia y grupos de las entidades |
| `analysis/tactical.py` | Señales, episodios, eventos, momentos amplios y contrato `tactical.experimental/1` |
| `analysis/tactical_review.py` | Puntos de revisión (`review/1`) |
| `analysis/tactical_map.html`, `scripts/tactical_report.py` | Laboratorio |
| `scripts/validate_tactical_sage.py` | Validación T1–T14, RV1, RV2 y variante; `--manifest` para partidas nuevas |

## Datos recuperados (build 175278 / save 67.2)

- **Selecciones de unidades** por comando, con destino, objetivo, puntos de ruta, formación, postura y orden especial.
- **Selecciones reutilizadas:** `MOVE` y `ORDER` con contador −1 repiten la última selección de ese par de comandos del mismo jugador. `mgz` las devuelve vacías: son dos tercios de los movimientos (9 058 de 13 662 en evaluación). Recuperadas, coinciden 9 058/9 058 en `MOVE` y 1 330/1 331 en `ORDER` (en el caso restante la referencia tiene una unidad menos). Un `MOVE` de la grabación no aparece en la referencia.
- `SPECIAL` y `UNGARRISON`: `mgz` lee sus IDs un byte antes.
- `SPECIAL` byte 25: es «extend» (orden encadenada). Coincide con la referencia SAGE en 935 de 935 (4 con 1, 931 con 0). Desde `e9ac128` lo aceptan los dos decodificadores; los demás campos se siguen validando igual.

**Sin recuperar:** posiciones reales de las unidades, tipo de la mayoría de las unidades, combates, bajas, daño, recursos.

## Entidades y grupos

| Dato | Regla | Evidencia |
|---|---|---|
| Dueño | El jugador que selecciona el ID; cabecera para objetos iniciales | `reconstructed` / `observed` |
| Clase | Aldeano (construye, repara o recolecta), edificio (produce, investiga), militar (formación, postura, patrulla, mover con ataque, autoexplorar…), animal (cabecera); si no, `unknown` | `reconstructed` |
| Familia | Solo si hasta su primera selección el jugador había pedido una única línea militar | `reconstructed` |
| Grupo | Selecciones sucesivas con Jaccard ≥ 0,5 en 120 s | `reconstructed` |

Una unidad que deja de aparecer en los comandos **no** es una baja.

El laboratorio separa los **IDs distintos asociados al grupo durante toda su existencia** de los **IDs de una orden concreta**, con sus clases, familias y sin clasificar. Ninguna de las dos cifras es el tamaño del ejército: las unidades vivas son desconocidas.

**Clases desconocidas.** `DE_ATTACK_MOVE` (69/69) y `DE_AUTOSCOUT` (9/9) eran militares en la referencia y ahora cuentan como señal; en SAGE solo ganan **una** entidad. La orden 8 de `SPECIAL` como indicio de aldeano se descartó: acertaba 29 de 46. La mayoría de las desconocidas solo aparecen en `MOVE`, `ORDER` y `SPECIAL`, y ampliar más la cobertura pide datos que la grabación no trae.

## Señales y eventos

Una orden militar es *candidata a contacto* si apunta a un objeto rival identificado, o su destino está a ≤ 10 casillas de un edificio ordenado, TC inicial o economía rival. Las candidatas se agrupan en episodios (≤ 30 s, ≤ 20 casillas).

| Tipo de evento | Clase | Estado |
|---|---|---|
| `contact_candidate`, `economic_pressure_candidate`, `building_pressure_candidate` | patrón de órdenes | **validación fallida** (precisión insuficiente) |
| `forward_fortification`, `fortification_exposure` (alcance nominal) | geométrico | sin validar |
| `early_aggression`, `defensive_response`, `counter_activity`, `reinforcement`, `target_shift`, `withdrawal`, `multi_front` | hipótesis | sin validar (sin referencia posible; ver [tactical_labeling.md](tactical_labeling.md)) |

Cada evento lleva `id, type, claim, evidence, validation, player, start_ms, end_ms, zone, entities, target, supporting, contradicting, limitations, algorithm_version`. Los identificadores están en inglés y el texto visible sale de la plantilla.

## Episodios, deduplicación y puntos de revisión

Un episodio puede durar minutos sin ser un error: en la partida de desarrollo hay episodios de 199 s con órdenes cada pocos segundos en la misma zona, y los combates de referencia duran 74–129 s. Por eso **no se parten**: se marcan momentos dentro de ellos.

| Nivel | Qué es | Estado |
|---|---|---|
| Episodio | Órdenes candidatas encadenadas (≤ 30 s, ≤ 20 casillas) | Sin cambios |
| Momento amplio | Agrupación de eventos del algoritmo 1 | **Baseline**, idéntico al anterior |
| Punto de revisión | Instante con un cambio concreto; ventana de −10 s a +30 s | `review_suggestion`, sin validar |

**Candidatos** (por episodio): primer objetivo rival (3), nueva categoría de objetivo (2), reanudación tras ≥ 20 s (2), cambio de zona ≥ 20 casillas (1), grupo que se incorpora con ≥ 3 IDs (1), acercamiento sin objetivo rival (0,5). Suman: órdenes rivales a ±30 s y ≤ 25 casillas (1), fortificación (1), cambio de cola o línea (0,5). Se conserva el más fuerte en 45 s y 25 casillas, y anota cuántos absorbió y por qué. Los 8 primeros son los principales. Reglas y pesos quedaron fijados en `docs/tasks/tactical_2.md` antes de evaluar.

**Deduplicación.** `counter_activity`, `target_shift` y `multi_front` se emitían una vez por cada pareja de episodios: ahora hay uno por episodio y tipo, con `related_episodes`. No se pierde la relación ni cambian los momentos amplios.

## Validación

Referencia: exports SAGE. 1 partida de desarrollo (`01328`) y 9 de evaluación; criterios fijados antes de evaluar (`docs/tasks/tactical_1.md`). Contacto real: episodios de eventos de daño entre los dos jugadores. SAGE no es independiente del equipo que fijó las reglas de decodificación en desarrollo, pero los eventos de daño de evaluación no se habían inspeccionado.

### Resultados (9 partidas de evaluación)

| Id | Qué mide | Resultado | Criterio | Veredicto |
|---|---|---|---|---|
| T1 | Decodificación, por acción | 16 de 18 acciones exactas; `SPECIAL` IDs 815/816; `UNGARRISON` objetivos 375/383 | ≥ 0,999 | **no pasa** |
| T2 | Dueño | 1 243/1 243 | ≥ 0,99 | pasa |
| T3 | Clase: militar, aldeano, edificio; recall militar | 290/290, 630/630, 305/307; 0,72 | ≥ 0,95, 0,95, 0,99; 0,50 | pasa |
| T4 | Familia | 71/71; cubre 26 % | ≥ 0,95 | pasa |
| T5 | Clase del objetivo de `ORDER` | 0,942; cubre 82 % | ≥ 0,95 | **no pasa** |
| T6 | Contacto: precisión / recall / F1 | 0,55 / 0,99 / 0,71 (baseline «avance»: F1 0,59) | ≥ 0,60 / 0,60 / +0,05 | **no pasa** (precisión) |
| T7 | Presión económica | 0,22 / 1,00 / 0,35 | ≥ 0,50 / 0,50 | **no pasa** |
| T8 | Presión sobre edificios | 0,41 / 1,00 / 0,59 | ≥ 0,50 / 0,60 | **no pasa** |
| T9 | Error espacial de los aciertos | mediana 5,0 casillas | ≤ 10 | pasa |
| T10 | Señal − primer daño | mediana −19 s | −45 a +15 s | pasa |
| T11 | 5 momentos: con daño / cobertura | 0,79 / 0,72 (baseline por volumen de órdenes: 0,71 / 0,72) | ≥ 0,80 / 0,40 y mejor en ambos | **no pasa** |
| T12 | Cohesión de grupos | 0,86 casillas (azar 10,4) | ≤ 8 y ≤ 0,5 × azar | pasa |
| T13 | Destinos `MOVE` a los que llega la mitad del grupo en 60 s | 75 % de 2 577 | descriptivo | — |
| T14 | Cálculo por partida | ≤ 0,15 s | ≤ 10 s | pasa |

Lectura:
- **El recall alto no es mérito suficiente.** Con 336 episodios predichos para 128 reales, casi todo contacto queda cubierto. Los controles temporales (±300 s) aciertan 0,24–0,28 de precisión: la señal informa, pero casi la mitad de las candidatas no coincide con ningún daño.
- **T5:** ningún objetivo predicho como rival resultó no serlo. De los 157 fallos, 96 son objetos que se dan por Gaia y en la referencia ya son del jugador (probablemente ganado convertido), 14 el caso inverso y 47 objetivos rivales con la subclase equivocada o desconocida.
- **Órdenes con clase desconocida:** 15 % (1 % en desarrollo).

### Ablaciones y sensibilidad (T6)

| Variante | Precisión | Recall | F1 |
|---|---|---|---|
| Principal | 0,55 | 0,99 | 0,71 |
| Sin recuperar selecciones reutilizadas | 0,66 | 0,93 | 0,77 |
| Solo clase `military` | 0,54 | 0,98 | 0,70 |
| Sin señal de objetivo rival | 0,48 | 0,98 | 0,65 |
| **Sin señales de proximidad (solo objetivo rival)** | **0,89** | **0,88** | **0,89** |

Radio 5–15, hueco 15–60 s y distancia 15–30 mueven la precisión solo entre 0,53 y 0,61: el problema es la **señal de proximidad**, no los umbrales.

La variante de solo objetivo rival es un **resultado exploratorio**: estaba entre las ablaciones previstas, pero elegirla después de ver la evaluación invalida estos datos como prueba. Es la hipótesis principal del siguiente incremento y necesita partidas nuevas. No se ha adoptado.

### Cambios posteriores a la primera ejecución
La primera ejecución dio T1 con 7 acciones fallidas. Correcciones, todas de medición o decodificación, sin tocar señales ni umbrales:
1. El validador emparejaba por orden y un sobrante desplazaba el resto: ahora empareja por instante.
2. La referencia agrupa `DELETE` y `BACK_TO_WORK` (llamado `gobacktowork`) y guarda los puntos de ruta como ternas.
3. `SPECIAL` con byte 25 = 1 (4 comandos) se rechazaba.
4. `UNGARRISON` incluía huecos `0xFFFFFFFF` como IDs (3 comandos).

T2–T14 no cambiaron de veredicto.

## Algoritmo 2: comparación y criterios RV1 y RV2 (2026-12-13)

Mismas 10 partidas. **T1, T2 y T5–T14 son idénticos** a los del algoritmo 1; T3 pasa de 290 a 291 militares y T4 de 71 a 72 familias. La columna «con daño» cuenta un ancla si hay daño entre los jugadores de −10 s a +30 s y a ≤ 20 casillas.

| Ancla (9 de evaluación) | Con daño | Precisión |
|---|---|---|
| 5 primeros puntos de revisión | 40/45 | **0,89** |
| Todos los puntos (28,8 por partida) | 117/259 | 0,45 |
| Inicio de 5 momentos amplios | 13/42 | 0,31 |
| Inicio de 5 ventanas con más órdenes | 19/45 | 0,42 |
| Inicio de cada episodio candidato | 145/336 | 0,43 |

| Criterio | Exige | Resultado | Veredicto |
|---|---|---|---|
| RV1 | Precisión de los 5 primeros ≥ 0,80 y mayor que momentos y volumen | 0,89 frente a 0,31 y 0,42 | **pasa** |
| RV2 | Cubrir ≥ 0,50 de los combates y precisión de todos ≥ inicio de episodio + 0,10 | cubre 0,86; 0,45 frente a 0,43 | **no pasa** |

- **RV1 no es una validación independiente.** Estas partidas ya se habían usado, y el orden da más peso al primer objetivo rival, que ya se sabía preciso en ellas.
- **La lista completa no filtra.** Los puntos con objetivo rival aciertan 90/105 (0,86) y los de solo proximidad 27/154 (0,18). El laboratorio lo advierte.
- La anticipación de RV2 se mide contra el lugar del primer evento de daño del combate.
- Momentos amplios: mediana 87 s y máximo 677 s. Cada punto de revisión ofrece 40 s.

**Variante `hostile_target/1`** (congelada, comparable en el laboratorio, no activa): precisión 0,89 y recall 0,88 en evaluación, 0,86 y 0,87 en desarrollo. El validador devuelve `pass: null` por `exposed_data`. En el laboratorio se ve lo que descarta: en `01864`, 595 de las 705 órdenes en candidatas.

**Cambios posteriores a la evaluación**, solo de presentación y sin tocar reglas ni umbrales: la celda de densidad solo se divide si ambos jugadores tienen destinos en ella, opacidad mínima, listas de IDs plegadas y el aviso sobre «Solo proximidad».

## Evaluación independiente (2026-12-13)
20 partidas nuevas, con el código congelado: [protocolo](benchmark_protocol.md) y [resultados](benchmark_results.md). Los 5 primeros puntos de revisión aciertan 0,89 y `hostile_target/1` 0,92 / 0,88; la lista completa, la presión económica y sobre edificios, los momentos amplios y la clase del objetivo no pasan. Estas cifras son de la configuración congelada antes de los [cambios posteriores](#cambios-tras-el-benchmark-2026-12-13).

En aquella ejecución, `SPECIAL` con **byte 26 = 1** (35 de 2 239, en 5 partidas) se rechazaba.

## Cambios tras el benchmark (2026-12-13)
[Especificación y criterios](tasks/benchmark_fixes_1.md) · [resultados](benchmark_results.md#correcciones-posteriores-regresión).

- **Contacto:** `hostile_target/1` es la señal principal del laboratorio (bloque `contact`); «Proximidad y objetivo» sigue seleccionable como baseline. Sus parámetros no cambian.
- **Revisión:** `review/1` sigue construyéndose sobre los episodios del algoritmo 2 (bloque `review`); se presentan 5 «Sugerencias de revisión», nunca como errores. Construirla sobre los episodios de `hostile_target/1` cambiaría el top-5 en 18 de 20 partidas: en datos ya expuestos puntúa mejor (0,94 frente a 0,89 con daño), y queda como hipótesis para una muestra nueva.
- **Estado de validación:** `independent_sample` solo en el build 175278, con las opciones por defecto, sin corte temporal y con contexto; en cualquier otro caso, `not_validated_for_this_configuration`.
- **Reglas de entidad 2** (`--algorithm 3`, opcionales): pesqueros que construyen trampas, puestos y donjones no cuentan como aldeanos, `DELETE` de algo que se mueve no indica edificio y la orden sobre un recurso cede ante otra evidencia.
- **`SPECIAL` con byte 26 = 1:** admitido solo en las tres combinaciones medidas; el significado del byte sigue sin conocerse (`flag26`).

## Limitaciones
- **Los momentos amplios pueden durar varios minutos** (hasta 11): encadenan episodios sin duración máxima. Son el baseline; la lista principal son los puntos de revisión.
- El empate de puntuación entre momentos favorece a los más tempranos.
- El ganado propio puede aparecer como Gaia.
- Sin catálogo, la familia usa el ID de unidad pedido; el catálogo del build 175278 no existe.
- 68.9 sin verificar: estructuras, extracción de objetos iniciales y reutilización de selección.

## Comprobaciones funcionales del Product Owner (68.9)
No son una validación cuantitativa del formato ni de las señales.

| Fecha | Partida | Resultado |
|---|---|---|
| 2026-12-13 | Romans contra Ethiopians, propia, 35:18 | 1 853 órdenes; 1 658 selecciones reutilizadas y 0 sin recuperar; 558 órdenes (30 %) y 70 entidades con clase desconocida; 1 `SPECIAL` no reconocido. Mapa, deslizador, ventanas y destinos funcionan |

El decodificador táctico de esa ejecución ya aceptaba el byte 25 = 1, así que **la causa de ese `SPECIAL` es otra y sigue sin identificar**; `scripts/p1_diagnose.py` muestra su acción, reloj y bytes.

La proporción de clase desconocida dobla la de SAGE (15 %). Esta partida ya se inspeccionó: es **caso de desarrollo** y no sirve como evaluación independiente.

## Vista de densidad
Cuenta **destinos ordenados** por celda (4, 8 o 16 casillas), por jugador, con los filtros de tiempo, tipo de orden y clase. La intensidad usa raíz cuadrada. No representa presencia de tropas, control del territorio, daño ni intensidad de combate.

## Contrato para una integración futura
`tactical.build` devuelve JSON determinista (`schema`, `algorithm_version`, `players`, `orders`, `episodes`, `events`, `moments`, `review_moments`, `variants`, `groups`, `entities`, `coverage`). Para no presentar una hipótesis como hecho, el consumidor debe mostrar `claim` y `validation`, y **no promover** a Match Review eventos `failed` o `hypothesis` como afirmaciones. Destino previsto: puntos de revisión y mapa en Match Review; grupos en Military; cobertura y limitaciones en Data & Methodology.

## PI-2 (2026-12-15): lo que ya llega a la interfaz
El mapa muestra, solo en modo experimental, los episodios de `hostile_target/1`, los 5 primeros puntos de `review/1` y los eventos de hipótesis (ventanas) del motor, sin cambiar ningún algoritmo. Las ventanas se publican como `hypothesis` / `not_validated` y salen de episodios de proximidad y objetivo, no de los de `hostile_target/1`. Los enlaces a edificios son por id (solo TC iniciales) o por proximidad ≤ 10 casillas (estimado). Evaluación descriptiva con SAGE y qué puede aportar al Coach: [pi2_coach_signals.md](pi2_coach_signals.md). Diseño: [product_integration.md](product_integration.md).
