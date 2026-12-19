# SINTÉTICO — CASOS CONSTRUIDOS, NO EVIDENCIA DE PRECISIÓN COMPETITIVA

## Uso y alcance

Desde la raíz con el intérprete del núcleo y `PYTHONPATH=src`, ejecutar `python -X utf8 scripts/si3_harness.py`. La salida estándar contiene una línea JSON seguida por el Markdown. Con `--out DIR` se escriben `si3_synthetic_report.json` y `si3_synthetic_report.md` en UTF-8 con LF. El [ejemplo](si3_synthetic_report.md) se compara byte a byte en las pruebas.

El comando usa biblioteca estándar y los constructores de pruebas del repositorio. No hay muestreo ni semilla en el informe. La prueba temporal preexistente usa 20261219. El informe identifica banco, taxonomía, algoritmos y reglas. Cada huella SHA-256 se calcula sobre el JSON compacto UTF-8 de DEFAULT_THRESHOLDS con claves ordenadas. La copia de taxonomía debe coincidir con S1. Cambiar datos o constructores exige versionar el banco. Las métricas son derivaciones deterministas (`reconstructed`), las lecturas son hipótesis (`estimated`) y las órdenes son entradas construidas.

Solo se abre `validation/si3/development` por defecto. Con `--final-evaluation` se registra el uso en ambos formatos y se añade una evaluación separada si existe `reserved/cases.json`. Se rechazan jugadores o partidas compartidos entre particiones y casos repetidos. La comprobación cruzada ocurre al abrir ambas particiones. El conjunto reservado nunca se usa para ajustar umbrales. No hay datos reservados versionados.

## Banco y procedencia

Los [formatos](../validation/si3/schema/README.md) distinguen intención declarada, secuencia observable de órdenes e hipótesis de referencia. Solo la secuencia y el contexto fijo entran en los motores. Cada caso se construye con `scenario` de SI-2, civ ficticia Aland, mapa Arabia, catálogo sintético, llegadas a Feudal y Castle a 600 y 1200 s y duración 2400 s. ARCHERS, BOOM y LAST son los grupos documentados en [coherencia](strategy_coherence.md). Los alias de jugador representan entidades sintéticas distintas.

| Caso | Criterio construido |
|---|---|
| c01 | Continuidad de Archers con Crossbowman. |
| c02 | Pivote a Knights y nuevas órdenes de Archer. El cambio es legítimo. |
| c03 | Apertura híbrida. Para la transición se priorizó Knights por cantidad. S1 también identifica Crossbows. |
| c04 | Dos TC y un Villager seguidos de un intervalo sin nuevas órdenes militares ni económicas. La interrupción se refiere a pedidos. |
| c05 | Mejora de Crossbowman y cambio de línea entre segmentos. |
| c06 | Cadena de Castles sin unidad única. La pauta queda fuera de la taxonomía de transición y plan. Abstenerse es correcto. |
| c07 | La referencia da prioridad al clic temprano de Castle pese a una orden de Scout. S1 conserva la candidata como ambigua. |
| c08 | Órdenes aisladas de Villager, insuficientes para decidir. |
| c09 | Dos Archers con Range bastan para la apertura construida. El plan queda abierto. |

El banco evita inferir all-in solo de intervalos sin órdenes de Villager. Esa elección explica varias diferencias con S1. Las referencias fueron construidas para probar el procedimiento. Ninguna es un dictamen experto. El ajuste a estos ejemplos introduciría sesgo.

## Denominadores

Cada unidad (caso, jugador, nivel) tiene referencia R y predicción P. Los niveles son opening, transition y plan. `ANSWERED` en `si3_metrics.py` contiene los dos estados con respuesta, classified y mixed. Todo otro estado, incluidos ambiguous, insufficient_signals y unsupported, se abstiene aunque conserve candidatas. Se cuenta el estado como motivo y se tabulan los limits concurrentes del informe S1 sin atribuirles causalidad. La matriz cruza conjuntos exactos ordenados, unidos con +. Incluye ABSTAIN, no_decision y out_of_taxonomy en ambos ejes.

- Cobertura = respuestas / todas las unidades. Precisión selectiva = aciertos exactos con respuesta / respuestas. Exactitud penalizada = esos mismos aciertos / referencias decidibles. Las respuestas ante referencias especiales son falsas positivas. Abstenerse ante ellas se reconoce por separado y queda fuera del numerador común. Se avisa si la cobertura baja de 0,5. Se comparan abstención constante y etiqueta de mayor soporte de desarrollo por nivel, con empate lexicográfico y abstención sin soporte.
- Simples y mixtas tienen denominadores propios de referencias decidibles. En mixtas se promedia también Jaccard, |R ∩ P| / |R ∪ P|, con conjunto predicho vacío al abstenerse.
- Por etiqueta, soporte S = referencias que la contienen, D = respuestas que la incluyen y TP = coincidencias. Precisión = TP/D, recall = TP/S y F1 = 2TP/(S+D). Las abstenciones sobre positivos cuentan como fallos con motivo. Micro suma los recuentos antes de dividir. Macro promedia cada métrica definida con igual peso por etiqueta e indica cuántas contribuyen. Sin soporte ni predicciones F1 queda indefinido.
- Coach compara conjuntos de identificadores de coherence por caso antes de sumar intersecciones, emitidos y esperados. Usa todos los hallazgos de ese tema, incluidos los de contexto, antes de limitar tarjetas. Este cálculo no verifica el texto ni el outcome. Las valoraciones humanas de exactitud se dividen por votos sobre hallazgos. Cada dimensión ordinal usa solo votos evaluables con recomendación y muestra aparte las exclusiones. Sin nota global.

## Acuerdo y límites estadísticos

Ver el [protocolo](si3_annotation_protocol.md). Con votos, el arnés exige resolución independiente de todas las unidades antes de puntuar. No rellena huecos con referencias construidas. Sin votos ni decisiones usa el banco construido. El acuerdo usa conjuntos como categorías nominales, incluida no_decision. Para dos revisores y pares completos, κ = (Po − Pe)/(1 − Pe), con Po observado y Pe suma de productos de frecuencias marginales relativas. Para alfa nominal, cada unidad con m ≥ 2 votos válidos aporta Σc n_c(m − n_c)/(m − 1) desacuerdos. Dividir la suma por N votos emparejables para Do. Con recuentos globales N_c, De = Σc N_c(N − N_c)/(N(N − 1)). α = 1 − Do/De. Se excluyen datos faltantes. Sin pares o con acuerdo esperado uno, devolver null y motivo. El acuerdo previo orienta el techo realista de precisión.

Para proporciones binomiales p = k/n, Wilson al 95 % usa z = 1,96 y extremos (k + z²/2 ± z√(np(1−p) + z²/4))/(n + z²). Siempre se informan k y n. Con n = 0 el valor y el intervalo son null con motivo no_units. Se marca small_sample si n < 30. F1, medias macro, Jaccard y coeficientes de acuerdo no son proporciones binomiales.

La aproximación de planificación n ≈ z²p(1−p)/h² con p = 0,5 y semiamplitud h = 0,10 da 96,04, del orden de 96 unidades independientes **por etiqueta** (97 al redondear hacia arriba). Hay 27 etiquetas, 12 + 11 + 4. Recall necesita positivos de referencia y precisión necesita predicciones positivas. No se deduce de ello un número fijo de partidas. Wilson supone independencia. Los niveles, hallazgos y etiquetas de un mismo jugador o partida pueden estar correlacionados. El informe marca independence como not_guaranteed. Los intervalos sintéticos solo ilustran el cálculo.

**Límite de las propiedades metamórficas.** Añadir órdenes irrelevantes, permutar órdenes simultáneas o cambiar las del rival no altera las interpretaciones. La degradación por evidencia contraria se verifica por etiqueta: un Scout aislado deja `fast_castle` en ambiguous, pero acumular más contradicciones puede sustituir esa lectura por otra (cuatro Scouts la dejan en insufficient_signals), de modo que la propiedad global «más contradicción mantiene la misma etiqueta degradada» es falsa y no se afirma. El punto de corte T de cada nivel se congela en el banco (`cutoffs_ms`) al construir el caso; el arnés comprueba que S1, calculado solo con el prefijo hasta T, da la misma hipótesis (`cutoff drift` si no).

**Procedencia de las referencias.** El código no puede demostrar que quien construyó las referencias del banco no había visto las salidas de S1 ni del Coach (en `c01` y `c02` los hallazgos esperados coinciden con la salida). En un estudio real, el artefacto de referencia debe congelarse y fecharse antes de ejecutar el motor, con el criterio por hallazgo registrado.

## Pruebas y validación pendiente

El inventario previo cubría positivos y negativos de las 27 etiquetas, mezclas, ventanas, contradicciones, mejoras, separación por participante y determinismo. SI-2 ya contrastaba prefijos y sufijos a T, perspectiva, rival, órdenes simultáneas y seguimiento. Se añadió comparación directa de los tres niveles ante Loom, permutación simultánea y rival, y degradación ante evidencia en contra para Fast Castle y seguimiento empatado. No hay una escala numérica de confianza. Se comprueba la pérdida de una conclusión concreta. Ninguna de las transformaciones ensayadas requirió expectedFailure. Esto no garantiza invariancia universal.

Antes de validar con partidas reales faltan consentimiento y permisos, almacenamiento privado separado, catálogo por build, selección independiente de población y partidas terminadas, partición por jugador y partida, tamaño suficiente por etiqueta y ajuste por agrupamiento, taxonomía y reglas congeladas, al menos dos anotadores ajenos al diseño, adjudicación independiente y evaluación final reservada. También falta validar el corte temporal con datos reales. Los identificadores, la independencia de los revisores y la procedencia material requieren supervisión humana. El esquema solo controla la estructura declarada. Este comando admite escenarios sintéticos y no ingiere grabaciones.
