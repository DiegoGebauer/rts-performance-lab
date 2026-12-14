# SYNC Intelligence

**Estado (2026-12-14): descartado como fuente de altas y bajas; cierre aceptado por el Product Owner, sin más muestras ni rondas sobre este detector.** La cobertura fijada no se alcanza y la precisión tampoco. Se conserva como experimento reproducible, con sus resultados negativos; ningún motor lo importa. Resultados al final.

Experimento local para reconstruir qué ID de instancia aparece, desaparece o cambia de jugador entre dos muestras SYNC. Los eventos llevan `evidence: reconstructed`, un intervalo `(a, b]` en milisegundos y el número de jugador. `object_transferred` usa `player` para el origen y `to_player` para el destino. `object_type` queda vacío en el detector. Una aparición puede ser una unidad, un edificio o un efecto y una desaparición puede ocurrir al terminar un efecto o al retirarse un resto.

## Lectura

`sync_samples.read_words()` inspecciona los 352 bytes situados antes de la marca de tiempo de una operación SYNC con carga de jugadores. El bloque consta de ocho grupos de once enteros sin signo de 32 bits en orden little-endian. Un grupo con recursos en cero se omite. Cada jugador presente debe estar entre 1 y 8, aparecer una sola vez y coincidir con los recursos y el recuento que devuelve `mgz.fast`. El lector devuelve el cursor a su posición original después de inspeccionar el bloque. Si un grupo no pasa las comprobaciones, se descartan las muestras y se devuelve `sync_layout_unrecognized`. El formato fue identificado en el build 175278, save 67.2. El lector aplica las comprobaciones estructurales en cualquier versión.

| Índice desde cero | Interpretación de trabajo |
| --- | --- |
| 1 | Suma de recursos (`total_res`) |
| 2 | Suma de `masterId` |
| 3 | Suma de estado |
| 4 | Carga transportada |
| 6 | Recuento de objetos |
| 7 | Suma de `(x + y) × 100` |
| 8 | Número de jugador |
| 10 | Suma de IDs de instancia |
| 0, 5, 9 | Sin identificar |

## Reconstrucción

- `single_change` toma la diferencia de la suma de IDs módulo 2³² cuando el recuento cambia en una unidad. El signo del cambio de recuento indica qué signo aplicar a la diferencia. Se consideran IDs de instancia positivos con signo de 32 bits. Los IDs explícitos ya referenciados al inicio del intervalo fijan un límite inferior global para las altas nuevas, porque los jugadores comparten el contador de IDs. Para una desaparición individual, una selección explícita posterior al intervalo invalida la hipótesis.
- `multiple_changes` busca conjuntos únicos de hasta cuatro IDs distintos que expliquen el recuento y la suma. Las altas candidatas provienen de IDs que aparecen en selecciones explícitas de ese jugador y pasan la comprobación causal. Para explorar una hipótesis de varias altas se exige una cantidad de órdenes `DE_QUEUE` observadas hasta `b` suficiente para ese número de candidatos. La cantidad se acumula por jugador como apoyo a la búsqueda. Carecemos de una asignación de las órdenes a IDs y de evidencia sobre aceptación, cancelación o finalización. Las desapariciones múltiples se buscan entre IDs referenciados explícitamente hasta `b`. También se explora una desaparición con `DELETE` explícito y una o más apariciones si hay indicios de cola. Si hay más de una solución, se supera el límite de búsqueda o los ID del conjunto se contradicen con otro jugador, el detector se abstiene.
- Una transferencia directa puede reconstruirse si el mismo ID explica una salida y una entrada en el mismo intervalo y las selecciones explícitas son compatibles con ambos dueños. Una transferencia mezclada con otros cambios puede quedar sin resolver. Faltan conversiones en las partidas de desarrollo para comprobar el método en juego. La transformación de un `masterId` con el mismo ID de instancia conserva el objeto y no genera un evento. La suma de maestros también cambia con tareas de aldeano, por lo que se deja fuera de la inferencia de tipos.
- El recuento incluye unidades y edificios y también puede incluir efectos, restos y proyectiles. Un proyectil con ID negativo queda fuera de las propuestas individuales. Un efecto o resto con ID positivo puede pasar las comprobaciones. Cuando se retiran restos, el cambio corresponde al intervalo de retiro y puede llegar mucho después de la muerte. Las altas y bajas simultáneas pueden ocultarse o producir la misma diferencia que otra combinación. En particular, los agregados no permiten enumerar combinaciones con IDs nunca seleccionados o compensaciones arbitrarias entre cambios. La unicidad de una solución depende de las hipótesis anteriores.
- Se comparan jugadores presentes en ambas muestras; una muestra sin un jugador no establece su recuento. Los comandos usan el reloj acumulado del cuerpo y las muestras usan la marca de tiempo del bloque. El método compara ambos sin corrección por build y trata una referencia con tiempo igual a `a` como evidencia de existencia previa. Los dos validadores requieren un reloj de muestras creciente; la autoevaluación exige además un postgame cuyo `world_time` coincide con el reloj acumulado. Si el export o la grabación tiene un desfase sistemático, aparecerá en la validación temporal.

## Protocolos de validación

```text
python scripts/validate_sync_sage.py <carpeta-sage> [prefijo ...]
python scripts/validate_sync_selfcheck.py <grabación>
```

SAGE usa la grabación `aoe2rec/sage_may2026_<prefijo>.aoe2record` y `export1s/<prefijo>/export1s_parquet.zip`. Lee en memoria solo las columnas especificadas de `world.parquet` y `entities.parquet`, con el lector Parquet del entorno de UI. Los prefijos predeterminados `01328`, `01864` y `02280` son una muestra de desarrollo. Para medir generalización se requieren otras partidas de 1 s. El JSON identifica las entradas mediante hashes de la grabación y de los dos miembros usados, y registra versiones del entorno y del algoritmo. No se exige el postgame de la grabación, porque el export ya cubre la partida; la autoevaluación sí lo exige.

La ventana de referencia es `(primera muestra, última muestra]`. Para tipos 70 y 80, una alta usa `creationTime` y el dueño de la primera foto del ID, elegido por `world.time`. Una baja de referencia es el fin de la posesión de un objeto 70 u 80: su `deletionTime` si se borra siendo del jugador (edificios) o, si no, la primera foto posterior a la última en que le pertenecía. Al morir, una unidad pasa a Gaia (dueño 0, estado 4) y sale del recuento del jugador; el estado 8 llega al retirarse el cuerpo, ya sin dueño. Los tipos efímeros aparecen solo en su ventana de borrado. Un efímero aún vivo al final puede quedar sin registrar, con lo que su ID puede figurar como inexistente en la evaluación. Una predicción acierta si coincide el ID, el dueño y la clase de evento, y el instante de referencia cae en `(a − 2000 ms, b + 2000 ms]`. No se usa tolerancia para ampliar la ventana global de eventos de referencia.

La precisión divide los aciertos entre las predicciones. La cobertura divide los eventos de referencia distintos acertados entre todos los del mismo ámbito; ambas etapas comparten ese denominador. La clase para la precisión se toma del evento de referencia acertado o, para los errores con ID conocido, de la clase del ID en la referencia. Los IDs sin clase 70 u 80 se informan aparte y cuentan en la precisión global. El agregado suma numeradores y denominadores de las partidas. Una división sin denominador se publica como `null`. Los umbrales agregados para las altas son precisión ≥ 0,95, cobertura ≥ 0,50 y coherencia ≥ 0,95. Para las bajas son precisión ≥ 0,90 y coherencia ≥ 0,95. Una entrada faltante deja la decisión agregada sin evaluar. Las transferencias se cuentan aparte porque este protocolo define verdad de campo para altas y bajas.

La autoevaluación calcula la coherencia de las altas con referencias explícitas. Exige que ninguna sea anterior a `a − 2 s` y que todas provengan del mismo jugador de la predicción. Para las bajas, verifica que no haya referencias en ningún comando después de `b + 10 s`. También informa cuántos IDs no se referencian nunca. Parte de la evidencia de comandos se usa en la detección, por lo que la coherencia mide compatibilidad interna y debe leerse junto a la validación contra SAGE. El Product Owner puede ejecutar esta comprobación local sobre una partida propia. El JSON entrega cifras agregadas y la versión de guardado, con estados fijos si falla la lectura.

El informe SAGE cuantifica el complemento a Game State entre las altas correctas y distintas. Para las que acaban referenciadas por un comando, la anticipación es el tiempo de la primera referencia menos `b`, extremo del intervalo reconstruido. Un valor negativo indica que el comando hizo visible el ID antes de `b`. La etapa múltiple puede usar selecciones posteriores, así que la anticipación describe la cronología reconstruida en el análisis retrospectivo. El informe también cuenta los IDs correctos que nunca llegan a referenciarse.

## Resultados (2026-12-14, desarrollo)

Tres partidas públicas ya expuestas (`01328`, `01864`, `02280`; build 175278, save 67.2). No son validación independiente. Umbrales fijados antes de medir.

| Agregado | Predicciones | Aciertos | Referencia | Precisión | Umbral | Cobertura | Umbral | Decisión |
|---|---|---|---|---|---|---|---|---|
| Altas | 332 | 309 | 1.094 | 0,931 | ≥ 0,95 | 0,282 | ≥ 0,50 | rechazadas |
| Bajas | 53 | 40 | 298 | 0,755 | ≥ 0,90 | 0,134 | — | rechazadas |

| Por partida | Altas P / C | Bajas P / C |
|---|---|---|
| `01328` | 0,953 / 0,330 | 0,789 / 0,181 |
| `01864` | 0,928 / 0,241 | 0,824 / 0,165 |
| `02280` | 0,915 / 0,284 | 0,647 / 0,085 |

| Clase y etapa | Altas P / C | Bajas P / C |
|---|---|---|
| Unidades | 0,971 / 0,389 | 0,897 / 0,227 |
| Edificios | 1,000 / 0,185 | 0,625 / 0,035 |
| Sin clase (efímero o ID inexistente) | 0 de 17 | 0 de 6 |
| Un cambio por intervalo | 0,939 / 0,239 | 0,792 / 0,128 |
| Varios cambios | 0,889 / 0,044 | 0,400 / 0,007 |

Las filas por clase usan la clase de la referencia: el detector no la conoce al predecir, así que no se puede filtrar por ella.

**Errores.** Altas (23): 9 IDs inexistentes, 8 efímeros, 4 de otro jugador, 2 fuera de la ventana. Bajas (13): 5 efímeros, 4 sin evento de referencia, 3 fuera de la ventana, 1 ID inexistente.

**Coherencia interna: 1,000 en altas y en bajas, con precisión real de 0,93 y 0,76.** El detector aplica las mismas restricciones que comprueba la autoevaluación, así que esta no puede detectar sus errores. No sirve como validación en 68.9 ni en ningún otro build, y no se pide al Product Owner que la ejecute.

**Por qué no alcanza.** El recuento incluye proyectiles y efectos: solo el 54 % de las altas cae en intervalos sin efímeros del jugador. Una estimación de lo resoluble (alta única en su intervalo, o todos los IDs del intervalo seleccionados alguna vez) da 27 %; el detector ya recupera 28 %. No es una cota estricta, pero indica que falta información en los agregados, no una regla mejor.

**Complemento a Game State.** De las 309 altas correctas, 253 acaban referenciadas por un comando (Game State las conocería igual, con una mediana de 34 s más tarde) y 56 nunca: un 5 % de todas las altas sería información que solo aporta SYNC. No justifica un segundo motor.

**Corrección de la referencia tras la primera medición.** El encargo definía la baja como borrado con estado 8. Es falso para las unidades: al morir pasan a Gaia y el borrado llega después, sin dueño. Esa primera medición daba precisión de bajas 0,11 (25 de 32 errores como «dueño equivocado») y descartaba `02280` por no tener postgame. Se corrigieron la definición de la referencia y esa exigencia, solo en el validador SAGE; el detector y los umbrales no cambiaron. La definición corregida coincide con la de la sonda del estudio previo. Las altas casi no variaron (0,941 / 0,281 en dos partidas).

**Lo aprendido del formato** (vale fuera de este experimento):
- `obj_count` **no es un recuento de unidades**: incluye proyectiles, efectos y restos.
- Las unidades cambian de `masterId` con las tareas de aldeano, así que la suma de maestros no identifica lo aparecido.
- Los IDs de unidades y edificios nuevos crecen con el tiempo, con un contador común a los jugadores.

**Sin verificar:** conversiones (no hay en las muestras), cualquier build distinto de 175278 y una muestra independiente.

**Muestras disponibles sin usar** (consulta de metadatos, sin descargar partidas): misma revisión `4a5f433` (2026-10-12), CC0, 3.070 partidas sin usar, 2.929 de ellas 1v1 ranked y todas de ELO medio 1800 o más. Grabación más export de 1 s: unos 36 MB de mediana. No se propone descargarlas: con la cobertura actual no cambiarían la decisión.

