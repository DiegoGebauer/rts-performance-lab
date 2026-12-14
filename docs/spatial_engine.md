# Motor espacial experimental

`rtslab.analysis.spatial.analyze(orders, *, players, duel, town_centers=None, resources=None)` es una función pura. Recibe los números de jugador, la confirmación de duelo y órdenes de inversión `building` o `tech` con `id`, `player`, `t_ms` y `seq` único. Las órdenes BUILD pueden tener `x` e `y`. El mapa opcional de TC iniciales relaciona cada jugador con sus coordenadas. Las componentes ausentes o inválidas salen como `null`. La versión 2 añade proximidad a recursos y campamentos con las reglas v1 de zonas, etiquetas y tower rush.

La salida serializable incluye `status`, `reason`, `algorithm_version`, `thresholds`, `bases`, `rows` y `summary`. `bases.players` contiene por jugador la posición de cabecera, la estimada, la usada y la distancia entre cabecera y estimación. `bases.source` usa la cabecera cuando ambos jugadores tienen coordenadas válidas. En los demás casos usa el estimador para los dos. Sin duelo o sin BUILD el análisis queda `unavailable`. Con BUILD y bases insuficientes queda `ok` con `reason=base_unknown`. Cada fila BUILD lleva `evidence=estimated`.

- La base estimada es la mediana por eje de al menos tres órdenes de casa o edificios de apoyo económico distintos. Solo entran órdenes anteriores al tiempo del último clic a Feudal, o de toda la partida si no hubo clic. `used_for_base` marca las órdenes que contribuyeron a una estimación, incluso cuando se usa la cabecera.
- La razón entre la distancia propia y la suma de ambas distancias determina `home` por debajo de 0,4, `forward` por encima de 0,6 e `intermediate` entre ambos límites, incluidos. Una torre o castillo `home` recibe la etiqueta `defensive` si tiene una orden económica propia previa a diez casillas o menos. El orden temporal usa `(t_ms, seq)`. El empate de proximidad se resuelve con la primera orden.
- Las repeticiones con igual jugador, edificio y posición conservan su fila y referencian la primera orden mediante `repeat_of_seq`. La cobertura incluye las repeticiones. Los recuentos y la señal usan órdenes distintas. `potential_pressure` cuenta torres y castillos próximos a una orden económica rival anterior.
- La señal `compatible` requiere una torre y otra construcción `forward` distintas antes del último clic a Castle en orden temporal, o durante toda la partida si no hubo clic. `seqs` contiene las dos órdenes que sostienen la señal. Sin ambas bases, o si falta la coordenada de alguna torre de esa ventana y no se alcanza `compatible`, la señal es `unknown`. En los demás casos es `not_observed`.

`rtslab.ingest.start_positions.read(path)` explora la cabecera descomprimida en modo de solo lectura. Devuelve `status`, `reason`, `save_version`, `validation` y `positions`. Requiere exactamente una posición distinta y plausible de TC por jugador. La evidencia de referencia para `sage_67_2` es la coincidencia de 20 de 20 jugadores en las muestras públicas de Claude. En 68.9 el lector sigue `unverified`.

La validación inicial emparejó las BUILD por tiempo, jugador e ID y comparó las posiciones iniciales y zonas contra SAGE. El corte primario excluyó las filas que contribuyeron a la base estimada. El acuerdo exigió una zona de referencia `home` o `forward` y una zona estimada conocida. El comando del validador ahora ejecuta la fase 3.

## Objetos iniciales y geometría de recursos

`rtslab.ingest.initial_objects.read(path)` descomprime la cabecera en solo lectura. Requiere una dimensión inequívoca entre 60 y 480, los tres bloques de cada propietario desde Gaia, posiciones finitas dentro del mapa, IDs de instancia únicos, una posición de TC por jugador y algún recurso reconocido en Gaia. Los diagnósticos registran los bloques leídos, marcadores, categorías e IDs sin categoría. Los objetos conservados de clases 10, 30, 70 y 80 llevan evidencia `reconstructed`. La etiqueta `sage_67_2` identifica la versión del guardado usada en la validación. En 68.9 el extractor sigue sin verificar.

**Evaluación (2026-12-13, nueve partidas no usadas al diseñarlo):** extrae el 99,96 % de los objetos iniciales con su ID y posición exactos. Oro, piedra, reliquias, aldeanos y Town Center: precisión y recall 1,0. **Listas incompletas** (`incomplete_categories`): bayas (recall 0,76), madera (0,84), pastoreo (0,38) y caza (0,22), por IDs de variantes de mapa que la tabla no tiene. Que no aparezcan no significa que no existan. Detalle en el estudio, §15.

`rtslab.analysis.resources.build(objects, bases, orders, players=...)` agrupa oro, piedra, bayas y madera por enlace simple. Un depósito puede contener una cadena de objetos separados de sus vecinos por hasta 3 casillas en oro, piedra y bayas, y 2 en madera. Una rejilla limita la búsqueda a las celdas vecinas. El centroide ubica el depósito y toda distancia se mide hasta su miembro más cercano. El lado `a` corresponde al menor número de jugador y `b` al mayor. Se aplican los umbrales espaciales 0,4 y 0,6 a las distancias a las bases. El intervalo cerrado es `neutral` y sin dos bases válidas el lado es `unknown`. Se asigna un lado al depósito y también a cada objeto individual de oro y piedra. El lado expresa una asociación geométrica. Las órdenes de campamento muestran depósitos compatibles a un máximo de 6 casillas con evidencia `estimated`.

Cada orden de torre, castillo, edificio militar o TC puede mostrar el depósito más cercano por tipo, todos los depósitos a un máximo de 10 casillas y el campamento anterior más cercano de cada jugador, a cualquier distancia. El orden temporal usa `(t_ms, seq)`. Sin una estadística base del catálogo, `range_status` es `unknown` y `range_tiles` es `null`. El resumen identifica las órdenes distintas de torre y castillo cerca de oro y piedra del lado rival. `forward_cluster` es el mayor número de órdenes distintas `forward` a un máximo de 10 casillas de una de ellas, incluida la orden central.

`territorial_pressure` es una hipótesis. Se marca `compatible` con al menos dos órdenes distintas `forward` de torre, castillo o edificio militar, cada una cerca de un depósito del lado rival o de una orden económica rival anterior. Con menos de dos, se marca `unknown` cuando faltan las bases o el mapa de recursos y `not_observed` cuando ambos están disponibles. Las relaciones y los lados llevan evidencia `estimated`. Los objetos describen el inicio de la partida. Durante la partida pueden agotarse o talarse. La interpretación se limita a órdenes emitidas y proximidad geométrica.

## Validación de recursos

`scripts/validate_resources_sage.py --out <json> [--sage-dir d]` usa las mismas muestras que la validación espacial y prefiere el export de 1 s al de 60 s. Lee los objetos creados a tiempo cero de la primera ventana por lotes y deriva la referencia con las clases y atributos de SAGE. Empareja por ID de instancia. Informa precisión, recall, F1, error de posición, exactitud del ID de objeto y propietario, duplicados, cobertura y matriz de confusión. La coherencia geométrica se calcula con las mismas dos bases de SAGE, órdenes y constantes. Compara cada lado para oro y piedra y la proximidad a ambos tipos para órdenes de torre, castillo y edificios militares.

El prefijo `01328` se informa como desarrollo. Las demás muestras integran la evaluación. Por cada categoría del extractor con al menos 10 objetos de referencia se exige precisión ≥ 0,95, recall ≥ 0,90, cobertura por ID ≥ 0,90 y mediana de error ≤ 1 casilla. La cobertura agregada de las categorías del extractor también debe ser ≥ 0,90. La categoría residual `other` se incluye en la matriz y en la cobertura total descriptiva. El error de posición de animales y aldeanos solo decide el criterio con export de 1 s. Aldeanos y TC exigen exactitud de propietario ≥ 0,95. El propietario de los animales de pastoreo se informa, ya que SAGE puede registrar conversiones.

## Estado y uso

**Experimental.** No está conectado a la API, la web, Strategy ni el Coach, y no se conectará hasta que el Product Owner compruebe la coherencia espacial en el build 188329. Resultados de validación: `research/spatial_intelligence_feasibility.md` §12 (órdenes y bases) y §15 (objetos y recursos). Una coordenada fuera de `[0, 100000]` se trata como ausente.

El informe requiere un replay utilizable con cierre confirmado. Usa los TC del extractor de objetos cuando están disponibles. Si ambos lectores entregan TC distintos, informa la discrepancia, conserva los TC de `start_positions` y omite el mapa de recursos. Si faltan ambos, usa el estimador de bases. `--diagnose` imprime diagnósticos, controles y razón de ambos lectores y termina antes de analizar órdenes, también fuera de un duelo.

Desde la raíz del repositorio, con la grabación propia y una salida nueva fuera del repositorio o bajo `data/`.

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts\spatial_report.py <grabación.aoe2record> --until 18:30 --html <carpeta-fuera-del-repo>\mapa.html
```

`--all` incluye todas las órdenes BUILD en el texto. `--until mm:ss` limita las órdenes al instante indicado, inclusive. Los objetos iniciales siguen visibles. `--svg` exporta el mapa con símbolos diferenciados. `--html` crea el mapa interactivo de la fase 3. La orientación frente al minimapa sigue sin verificar. `--json` exporta también los recursos y representa la madera como depósitos, sin enumerar sus miembros. Las salidas se crean con rutas nuevas.

### Catálogo opcional

El informe usa el esquema 4 activo para el build declarado en la cabecera. `--catalog <carpeta>` selecciona una generación concreta, incluso en staging. Si el build de la grabación es desconocido o distinto del de la carpeta seleccionada, el informe avisa y usa la tabla interna.

Las categorías de recursos y aldeanos proceden del registro de objetos, con respaldo de la tabla interna para TC e IDs fuera del mapa. Una categoría `predator` conserva la clasificación anterior cuando el ID ya figura como `huntable`. El informe registra `category_source` con el ID de catálogo y `category_validation="not_independent"`. La lista `incomplete_categories` queda vacía en ese modo. En su lugar, `unreliable_categories` marca `huntable`, porque la clase de presa incluye fauna sin comida (monos y animales salvajes); el informe añade `?` a esa categoría. En la regresión descriptiva sobre nueve partidas SAGE, el catálogo sube la cobertura de bayas, madera y rebaños a 1,0 y la de caza de 0,22 a 0,96, con precisión de 0,88 en caza. Los recursos ausentes pueden estar fuera de la cobertura de extracción o clasificación.

Para las órdenes de torre, castillo y TC del informe de texto, `range_status="base_source"` indica el alcance base mostrado por aoe2techtree y `range_source` identifica el catálogo. El alcance se publica como referencia junto a la orden emitida.

`validate_resources_sage.py --catalog <carpeta>` mide una regresión descriptiva. Usa la categoría del catálogo solo cuando todas las clases observadas por ID en SAGE coinciden con la clase de HALFON. Informa los IDs aplicados, las discrepancias y las ausencias. `validate_knowledge_sage.py --catalog <carpeta> --out <json> [--sage-dir d]` reúne los masters y compara clase, tipo y estadísticas base disponibles por ID compartido. Prefiere los valores de Gaia para las estadísticas y, si Gaia falta, informa los más frecuentes. Para alcance prefiere `origWeaponRange` cuando está presente. Las discrepancias quedan registradas como corroboración entre builds.

## Fase 3. Escenarios espaciales

El mapa HTML usa un modelo JSON de `analysis.spatial_view` con alias J1/J2 y civilización. Incluye capas de recursos iniciales, órdenes, terreno, elevación, alcances, huellas y territorio. El deslizador filtra órdenes, efectos tecnológicos y cronología. Las hipótesis se calculan al corte elegido con `--until` y muestran su instante en el panel. Las dos torres comparables representan la misma torre de referencia (ID 79), con las tecnologías ordenadas por el autor seleccionado hasta el instante del deslizador. El recuento compara objetos iniciales reconocidos por categoría y lado.

### Terreno y alcance

`ingest.terrain.read` obtiene la dimensión con el mismo anclaje de DLC que el lector de objetos. Busca la firma de dos dimensiones iguales y entrega a `mgz.fast.header.parse_map(data, version, save)` una lectura iniciada ocho bytes antes. Exige una única cuadrícula íntegra de `dimension²` casillas y elevaciones de 0 a 31 como control de plausibilidad. Las listas se indexan con `y * dimension + x`. `development_67_2` identifica el guardado del caso de desarrollo, pendiente de contraste en las otras nueve partidas. Cada ID de terreno que aparece bajo un pez inicial de la partida se marca como agua probable con evidencia `estimated`. La elevación solo afecta la visualización.

`analysis.threat` agrupa por jugador, familia y posición. La primera orden fija el ID del emplazamiento y las demás se cuentan como repeticiones. El alcance nominal exige estadísticas de alcance máximo y mínimo del catálogo del mismo build. El potencial aplica una vez cada efecto listado de una tecnología ordenada hasta `(t_ms, seq)`. `range_effects.json` registra la procedencia por build y las discrepancias de nombre generan avisos. Si falta la tabla de un build, el potencial usa el alcance nominal como base y los efectos quedan desconocidos. El alcance efectivo es `unavailable`. En un Town Center depende de la guarnición, que no se observa.

Por supuesto geométrico, el área incluye los puntos cuya distancia a la posición de la orden está entre el alcance mínimo y el máximo, con ambos límites incluidos. Con huella estimada, las distancias se miden al punto más cercano de un cuadrado centrado en la orden, de semilado `h`. Las huellas proceden de masters del build 175278. Si falta la huella se usa el punto. Las áreas, incluso las derivadas de estadísticas nominales, son escenarios `estimated`.

### Exposición, territorio e hipótesis

`analysis.exposure` consulta depósitos y objetos sueltos sobre la misma geometría. Cuenta total reconocido, miembros cubiertos y superposición. La distancia al depósito se mide a su miembro más cercano. Los recuentos heredan la calidad de clasificación (`incomplete_categories` y `unreliable_categories`). Los depósitos alternativos son del mismo tipo y lado, sin cobertura en el escenario consultado. Se informa la distancia del depósito a la base y a órdenes militares. La ausencia del mapa de recursos devuelve `unknown`.

`analysis.territory` mantiene A, la razón entre las distancias a las bases, con la franja neutral de 0,4 a 0,6. Con dos bases, el Voronoi equivale a partir la razón en 0,5. B compara el edificio propio y rival más cercano entre las órdenes hasta el corte, excluyendo la misma orden y las repeticiones. C agrupa por enlace simple a diez casillas las órdenes militares y fortificaciones de cada jugador. Los miembros de una concentración pueden quedar a más de diez casillas entre sí si existe una cadena intermedia. A, B y C ya permiten inspeccionar la cercanía a las bases, el desacuerdo entre referencias y la continuidad de agrupaciones de órdenes. Una superficie continua añadiría parámetros de decaimiento y daría una apariencia de precisión sin respaldo en el replay.

`analysis.spatial_strategy` evalúa ambas perspectivas. Un Castle click termina la ventana previa en la primera orden de avance del jugador. Si no aparece, se usa la ventana observada hasta el corte. La señal militar exige una orden de edificio adelantado y una de unidad militar en esa ventana. Se reconocen los edificios militares de la heurística espacial y grupos del catálogo o nombres inequívocos de unidades. Una identificación insuficiente queda como dato faltante. La presión sobre oro o piedra usa el lado del objeto individual. La cronología registra la primera orden adelantada, el comienzo de cada escenario y las entradas de depósitos, incluso con efectos de tecnologías ordenadas. Una orden rival posterior entra en la ventana de 180 segundos si queda a diez casillas de algún punto afectado cuando se conoce su posición. Para una muralla con ambos extremos, la distancia se mide al segmento. Las órdenes de unidades pueden aportar sucesión temporal con distancia desconocida.

### Validación de la fase 3

`scripts/validate_threat_sage.py --sage-dir <carpeta> --catalog <esquema-4> --out <json>` prefiere exportaciones de 1 s y conserva por partida la resolución usada. Contrasta cada casilla con SAGE. Empareja por propietario, familia y hasta 1,5 casillas, con una pareja por entidad y emplazamiento y prioridad a las entidades registradas como terminadas en alguna ventana. El cálculo cubre las cinco familias de alcance. El TC inicial se informa aparte. Jaccard es intersección dividida por unión de los objetos cubiertos desde ambas posiciones, con un conjunto fijo de recursos iniciales SAGE. Los pares sin estadísticas o sin objetos en la unión quedan sin Jaccard. El agregado usa la suma de intersecciones y uniones por par. El catálogo que difiere del build SAGE queda etiquetado en la salida y solo se usa en el validador.

El caso `01328` se informa como desarrollo. En las nueve restantes se exige dimensión exacta y coincidencia ≥ 0,99 de terreno y elevación por partida, cobertura agregada de fortificaciones terminadas ≥ 0,95, Jaccard agregado ≥ 0,95 y análisis ≤ 5 s por partida sin lectura de las entradas. También se registran desacuerdos A/B e hipótesis con semilado 0, `h` y `h+1` cuando la huella está disponible. Las fracciones descriptivas de realización y finalización usan como denominadores los emplazamientos y las órdenes emitidas, incluidas las repeticiones. El numerador cuenta parejas y no atribuye la construcción a un intento concreto. La resolución de las ventanas condiciona la observación de entidades y finalizaciones. Estas comparaciones miden geometría y cobertura, con las hipótesis registradas de forma descriptiva.

#### Resultados (2026-12-13, sobre `d908cfd`)

Nueve partidas SAGE de evaluación, build 175278, con el catálogo 188329 (corroboración entre builds).

| Criterio | Resultado |
|---|---|
| Terreno y elevación | 100 % en las nueve partidas y en la de desarrollo; dimensión 120 |
| Fortificaciones terminadas representadas | 13 de 13 |
| Objetos cubiertos: desde la orden frente a la posición real | Jaccard 1,0 (la posición del edificio coincide con la de la orden) |
| Tiempo de análisis | máximo 0,04 s |
| Órdenes de fortificación o TC | 17 emplazamientos, 17 aparecen en SAGE, 13 terminados |
| Zonas A frente a B | 36 desacuerdos de 1007 órdenes comparables |
| Sensibilidad a la huella (0, h, h+1) | ninguno de 144 estados cambia |

La muestra es pequeña y casi todas las hipótesis quedan `not_observed`: no mide precisión estratégica. Un Town Center en obra es en SAGE una entidad que al terminar se sustituye por otra en la misma posición; el validador las cuenta una vez. Terreno, objetos iniciales y mapa siguen sin verificar en 68.9.

## Inicio Nomad (2026-12-13)
La extracción admite partidas sin centro urbano inicial si ningún jugador lo tiene y todos tienen aldeanos (`start="nomad"`). La fauna Gaia a menos de 4 casillas fuera del borde conserva su ID y se excluye de recursos, mapas y territorio. Sin TC, las bases iniciales, la capacidad de población y los campos que dependen de ellas quedan desconocidos. Medido en 2 partidas ya expuestas: **sin evidencia independiente**.

## Evaluación independiente (2026-12-13)
En 20 partidas nuevas ([resultados](benchmark_results.md)): terreno y elevación 100 % y fortificaciones 91/91 en los mapas con base inicial. En aquella ejecución Nomad no estaba soportado (ver arriba).
