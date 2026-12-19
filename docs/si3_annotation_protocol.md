# SINTÉTICO — CASOS CONSTRUIDOS, NO EVIDENCIA DE PRECISIÓN COMPETITIVA

## Protocolo de anotación independiente

Este procedimiento prepara una validación futura. El banco actual carece de votos humanos. Los [formatos tipados](../validation/si3/schema/README.md) describen cada registro.

### Antes de repartir el material

1. Obtener consentimiento y verificar la licencia y las reglas de privacidad. Trabajar solo con partidas terminadas en un entorno autorizado. Asignar seudónimos estables y opacos. Separar por jugador y partida antes de seleccionar las unidades. Si dos jugadores comparten partida, mantener el grupo conectado en una misma partición.
2. Congelar taxonomía con definiciones, ventanas, versiones de banco, algoritmos y umbrales. Predefinir población, tamaño, exclusiones, temas y criterio ante desacuerdos. Reclutar al menos dos revisores independientes ajenos al diseño. Separar al adjudicador.
3. La coordinación prepara un paquete por caso, jugador y nivel. Entregar solo el paquete verificado con `assert_blind`, la taxonomía y el catálogo estático común. Usar un orden de revisión que impida ver el futuro de una unidad antes de cerrarla. Bloquear cada voto antes de abrir otro nivel o mostrar el Coach. No entregar el archivo de casos ni informes.

### Primera ronda · estrategia

Leer las órdenes propias hasta T inclusive, el cierre de la ventana del nivel. Para apertura, describir la preparación inicial. Para transición, identificar el cambio al llegar a Castle. Para plan, examinar el patrón de toda la partida. Usar solo lo conocido en T. Si una llegada o un clic posterior altera la ventana, retirar el paquete hasta resolver el corte. El código de este banco usa ventanas sintéticas estables. En una validación real se debe verificar el prefijo de cada ventana según SI-2.

- Etiquetar la hipótesis respaldada por las órdenes. Elegir el conjunto completo si coexisten varias líneas. La intención declarada queda fuera del paquete.
- Usar `no_decision` si faltan señales o las lecturas son incompatibles. Usar `out_of_taxonomy` si se distingue una pauta que el vocabulario no expresa. Alejarse del meta no implica un error.
- Registrar una Annotation por unidad, con seudónimo, versiones, hora con zona y `blind: true`. La confianza opcional pertenece al revisor. No consultar predicciones, otros votos, rival, resultado ni rendición. No inferir producción, recursos, combate o éxito.

### Cierre y adjudicación

Conservar los votos originales en `annotations.json`. Calcular y archivar el acuerdo previo con `resolve` antes de utilizar las referencias. Comparar conjuntos exactos. Inspeccionar los desacuerdos y los recuentos de indecisión por revisor. Un voto aislado exige otro revisor. Si hay unanimidad de al menos dos votos, registrar consenso. Un tercero que no votó esa unidad resuelve cada discrepancia con la misma evidencia y sin predicciones. Registrar decisión, motivo y fecha posterior en `adjudications.json`. Preservar el acuerdo previo. No corregir una referencia al ver el resultado del motor.

### Segunda ronda · Coach

Una vez bloqueada la estrategia, mostrar cada hallazgo, su evidencia, límites y recomendación si existe. Ocultar referencias de terceros y desenlace. K0 son órdenes propias. K1 indica interacción dirigida a una entidad rival. K2 indica órdenes de exploración y deja desconocido qué se vio. K3 aporta información retrospectiva del rival. Solo K0–K2 permiten plantear un reproche justificado. K3 aporta secuencia temporal y no acredita que el jugador conociera la amenaza.

Elegir exactamente una categoría por hallazgo y revisor en `coach.json`.

| Categoría | Criterio |
|---|---|
| correct_useful | La evidencia respalda el hallazgo y ayuda a revisar una decisión concreta. |
| correct_trivial | Es fiel a las órdenes y aporta poco a la revisión. |
| debatable | Hay interpretaciones razonables en conflicto. |
| incorrect | La afirmación contradice la evidencia o atribuye algo que la fuente no permite afirmar. |
| insufficient_evidence | Falta contexto para juzgarla. |

Valorar la recomendación por separado. Con recomendación ausente usar `utility: null`. Con recomendación presente, puntuar cada dimensión de 1 (no), 2 (más bien no), 3 (más bien sí) a 4 (sí). Usar `not_assessable` cuando falte base para una dimensión.

| Dimensión | Pregunta |
|---|---|
| specificity | ¿Indica qué acción concreta revisar? |
| timeliness | ¿Llega en una ventana en que se podía actuar? |
| applicability | ¿La opción era viable para la edad y la civ según el catálogo? |
| practice | ¿Se puede practicar y comprobar en otra partida? |
| strategy | ¿Encaja con la estrategia identificada, incluyendo pivotes legítimos? |
| evidence | ¿Respeta la evidencia y sus límites? |

Informar distribuciones de votos. Mantener separados el juicio del hallazgo y la utilidad de cada dimensión. No sumar puntos ni atribuir cambios en resultados de partidas al consejo.
