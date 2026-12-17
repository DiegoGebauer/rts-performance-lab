# P1: partidas de control contra la IA (protocolo para el usuario)

**Objetivo:** comprobar en el build actual (188329, formato 68.9) cómo registra la grabación las órdenes de producción, las cancelaciones y lo que el juego no acepta. La verdad del experimento es lo que **tú observas** en pantalla. La grabación solo contiene comandos, y la compararemos con tus notas.

**Qué se sabe ya** (actualizado el 2026-12-13, medido en el build 175278 / formato 67.2 contra la referencia SAGE; [game_state_engine.md](game_state_engine.md)):
- Cancelar un ítem de la cola **sí queda grabado**, con el edificio y un número de posición («hueco»). En 67.2, contra la cola de SAGE, el hueco cuenta **unidades sueltas** y no grupos de unidades iguales (hipótesis H-I, abajo). En 68.9 no está comprobado: en una partida, 6 de 15 cancelaciones apuntaron a huecos que el modelo de grupos no tiene, y el modelo individual las explica.
- Borrar una cimentación queda grabado como `DELETE` sobre ella.
- En una partida de referencia, alrededor de un tercio de las unidades pedidas no llegó a encolarse, y la grabación no lo dice. No se sabe si es por recursos, población u otra causa.

**Orden de prioridad**, una partida por experimento para no mezclar efectos: **B** (cancelaciones, ~6 min), **C** (rechazos, ~4 min), **D** (housed, ~4 min) y **A** (varios TC, ~12 min). B y C son las que más cambian el motor. Cada letra conserva su nombre anterior.

> Lo que no está verificado del juego: la ubicación exacta de algunas opciones del lobby y de algunas teclas puede variar con la versión. Antes de A, haz el **ensayo de 30 s** (paso 0) para confirmar que la grabación se guarda.

> **Idle TC:** las partidas A, C y D y la parte de TC de B se miden ahora con las sesiones de [idle_tc_validation.md](idle_tc_validation.md) (Core KPI 1), que añaden una hoja de observaciones por paso y la herramienta de comparación. Este protocolo sigue vigente para las preguntas de Game State (huecos de cola B7-B11).

## 0. Preparación (una sola vez)
1. **Ensayo:**
   - Inicia una partida rápida contra la IA, espera 30 s y ríndete (`F10` → Rendirse / *Resign*).
   - Comprueba que apareció un archivo `.aoe2record` nuevo en la carpeta `savegame` de tu perfil del juego.
   - Si no aparece, busca la opción **Grabar partida / *Record game*** en el lobby o en las opciones del juego y actívala.
2. **Captura de pantalla:** usa `Win + Alt + Impr Pant` (barra de juego de Windows); guarda en la carpeta de capturas. Pon a cada captura el nombre del paso (p. ej., `A3.png`).
3. **Reloj de juego:** debe verse arriba a la derecha (`F11` lo muestra u oculta en la configuración por defecto). Todas las horas se anotan con ese reloj, no con el del sistema.
4. **Pausa:** `F3`. Úsala justo después de cada acción para tomar capturas; el tiempo en pausa no cuenta en el reloj de juego.
5. **Hoja de observaciones** (sección 6): tenla abierta en papel o en un documento aparte.

## 1. Configuración común (todas las partidas)
| Ajuste | Valor |
|---|---|
| Modo | Un jugador → Escaramuza (*Skirmish*), mapa aleatorio |
| Mapa / tamaño | **Arena**, tamaño mínimo para 2 jugadores (las murallas mantienen lejos a la IA) |
| Rival | 1 IA en **Más fácil (*Easiest*)** |
| Tu civilización | **Franks** |
| Velocidad | **Normal** (la predeterminada); anota el valor que muestra el lobby |
| Población máxima | 200 |
| Revelar mapa / Tratado | Predeterminados |
| Resto | Predeterminados |

**¿Por qué Franks?** Sus bonificaciones (castillos más baratos, mejoras de granja gratis, forrajeo más rápido, caballería con más vida) no afectan al coste ni a la velocidad de producción de aldeanos, ni a los centros urbanos. Evita civs con bonificaciones de TC o de aldeanos, como Persians, Chinese, Mayans, Hindustanis, Cumans o Bengalis: mezclarían efectos. Si una actualización cambió las bonificaciones de Franks, compruébalo en el árbol tecnológico del juego antes de empezar.

**Reglas durante las pruebas:**
- Haz los pedidos **con el ratón** sobre el botón Aldeano del panel, no con teclas, para que el tipo de clic sea inequívoco:
  - **clic** = 1 aldeano (`amount = 1`);
  - **`Shift` + clic** = lote de 5 (`amount = 5`).
- Para seleccionar varios TC, haz **clic en el primero y `Shift` + clic en los demás**. Antes de pedir, mira el panel inferior: debe mostrar exactamente los TC que quieres. No uses doble clic, que puede seleccionar TC de más.
- **No canceles nada** salvo en la partida B. No pulses los iconos de la cola: un clic sobre un aldeano en cola lo cancela.
- Entre un paso y el siguiente, espera a que **todas las colas estén vacías** y deja pasar **30 s más**. Así cada paso deja un hueco medible.

## 2. Partida A: `amount` con 1, 2 y 3 TC
**Lobby:** edad inicial **Castillos (*Castle Age*)** y recursos iniciales **High** o el nivel más alto que no sea infinito. Necesitas al menos 1500 de alimento, 800 de madera y 200 de piedra. Anota en la hoja los recursos y la población que muestras a las 0:00 y haz la captura `A0-inicio`.

**Preparación (no forma parte de la medición):**
1. Con tus aldeanos iniciales, construye **5 casas** y luego **2 Town Centers** (TC2 y TC3), cerca de tu TC original (TC1).
2. **No pidas aldeanos** mientras se construyen. Si el TC1 tiene algo en cola al empezar, deja que termine.
3. Cuando los tres TC estén terminados, anota la hora (`A0-listo`).
4. Pon los aldeanos a talar o a minar oro, **nunca alimento**, para que el alimento solo baje por los pedidos.

**Pasos.** Después de cada pedido:
- pausa con `F3`;
- haz una captura con la barra de recursos visible;
- selecciona cada TC por separado haciendo clic sobre el edificio, no sobre el panel, y anota su cola. Si el juego no deja seleccionar en pausa, reanuda y anótala enseguida;
- reanuda.

| Paso | TC seleccionados | Acción | Qué anotar |
|---|---|---|---|
| A1 | TC1 | 1 clic | Hora; alimento antes/después; cola de TC1 |
| A2 | TC1 | `Shift` + clic | Ídem |
| A3 | TC1 + TC2 | 1 clic | Hora; alimento antes/después; **cola de cada TC** |
| A4 | TC1 + TC2 | `Shift` + clic | Ídem |
| A5 | TC1 + TC2 + TC3 | 1 clic | Ídem |
| A6 | TC1 + TC2 + TC3 | `Shift` + clic | Ídem |
| A7 (si queda alimento) | TC1 + TC2 + TC3 | 3 clics seguidos, en menos de 2 s | Ídem |

**Dato clave:** la caída de alimento dividida entre 50 es el número de aldeanos realmente encolados. La cola de cada TC dice cómo se repartieron.

**Final:** espera a que todas las colas se vacíen. Ríndete con `F10` → Rendirse; la partida tiene que terminar, no basta con salir. Si puedes, en la pantalla de estadísticas finales haz capturas de las pestañas (`A-final-1`, `A-final-2`…). Es opcional y sirve para P3.

## 3. Partida B: cancelaciones (prioritaria)
**Lobby:** edad inicial **Feudal (*Feudal Age*)** (cambiada el 2026-12-15 para poder mezclar unidades y tecnologías en un cuartel), recursos **High**. Mismo mapa, rival y civilización que en el apartado 1. Hace falta oro: si se acaba, reduce las tandas y anótalo.

**Hipótesis que esta partida decide** (el motor usa hoy H-G; cada paso dice qué predice cada una):
- **H-G, hueco = grupo:** una tanda de unidades iguales consecutivas ocupa **un** hueco (los aldeanos, entre 1 y *n*).
- **H-I, hueco = unidad:** cada unidad ocupa un hueco, contando desde 0 la que se está produciendo; una tecnología ocupa uno. Es la lectura que ajusta SAGE en 67.2, y una referencia técnica de terceros de un build anterior (sin verificar en 188329) apunta en el mismo sentido.
- **H-S, Shift al cancelar:** con `Shift` se cancelan hasta 5 unidades del mismo tipo con un comando (o con varios).
- **H-A, unidad activa:** cancelar el hueco 0 reinicia el progreso y la siguiente unidad empieza de cero.
- **H-T, colas mixtas:** la tecnología está en la misma lista y ocupa un hueco como una unidad.

**Preparación:** construye 1 casa más si hace falta y un **Barracks**. Pon a los aldeanos a talar. Antes de cada cancelación, **pausa (`F3`), cuenta los iconos de la cola y haz la captura**; anota para cada clic el número de icono contando desde 1 = el primero (el que se produce).

**Aldeanos (TC1):**
1. **B1:** TC1, `Shift` + clic (lote de 5). Pausa y captura: cola y alimento. ¿Hay 5 iconos, o menos con un número?
2. **B2:** unos 10 s después, **cancela los 2 últimos** (clic en el último icono, dos veces). Captura; anota hora y alimento (debería volver). *H-I predice los huecos 4 y luego 3.* H-G predice huecos distintos y variables.
3. Espera a que la cola se vacíe y 30 s más.
4. **B3:** 1 clic. Unos 10 s después, **cancela el que se está produciendo** (primer icono). Captura y hora. *Hueco 0 en ambas hipótesis.*
5. **B4 (cola mixta):** pide 2 aldeanos, investiga **Loom** y pide 2 aldeanos más. Captura de la cola. **Cancela solo Loom** y haz otra captura. *H-I predice el hueco 2 (H-T); H-G, un hueco menor (1 si los 2 aldeanos van en un grupo).*
6. **B5:** vuelve a investigar Loom y cancélala a los 10 s. Anota las dos horas.
7. **B6 (construcción):** ordena una casa y, antes de que termine, **bórrala** (`Supr`). Anota la hora de la orden y la del borrado.

**Unidades que no son aldeanos (Barracks), una cola de 10 y cuatro cancelaciones.** Pide, con el ratón y en este orden: 5 **Militia** (`Shift` + clic), 3 **Spearman** (3 clics sueltos) y 2 **Militia** (2 clics). Esperas ya 10 unidades en cola. Captura la cola y cuenta los iconos. Si el juego rechaza alguna por recursos, anótalo y ajusta las cifras de abajo.

8. **B7 (cancelación simple, última unidad):** con un clic, cancela el **último icono** (una Militia). Captura. *H-I: hueco 9. H-G: hueco 2.* Esta prueba sola decide entre las dos.
9. **B8 (simple, medio de una tanda):** con un clic, cancela **la segunda Spearman**. Si los tres Spearman son un solo icono, anótalo. *H-I: hueco 6 (5 Militia, luego Spearman en 5, 6, 7). H-G: hueco 1.*
10. **B9 (tecnología en la cola):** investiga **Man-at-Arms** (mejora de Militia) en el mismo cuartel: queda detrás de las unidades. Cancélala. *H-I: hueco igual al número de unidades pendientes (por ejemplo 8 si quedan 8). H-G: hueco igual al número de grupos (por ejemplo 3).* Anota cuántas unidades quedaban.
11. **B10 (Shift):** con `Shift` + clic, cancela el icono de las Militia del principio (la tanda de 5). Anota **cuántas unidades desaparecieron**, cuántos clics diste y la hora. En el diagnóstico, cuenta las filas `SPECIAL`: ¿una o cinco? *H-S: desaparecen 5 con un comando o con cinco.* Después, `Shift` + clic en el icono de los Spearman, con solo 3 en cola: ¿desaparecen 3?
12. **B11 (unidad activa):** vuelve a pedir 3 Militia. Con el reloj de la unidad activa a la mitad, cancela el **primer icono** (la que se produce) y observa la barra de la siguiente: ¿arranca de cero o conserva progreso? Anota la hora. *H-A: de cero; hueco 0.*
13. Espera 30 s y ríndete.

Anota en qué icono hiciste clic contando desde el primero (1 = el que se está produciendo); el hueco de la grabación cuenta desde 0.

**Cómo se leen los resultados** (con tu autorización de lectura para el archivo, nunca antes): el diagnóstico (apartado 7) lista cada `SPECIAL` con su hueco y el edificio. Para cada paso se compara el hueco grabado con la predicción de H-I y la de H-G; B10 se decide por el número de comandos; B11 y B9, con tus anotaciones de pantalla.

## 4. Partida C: órdenes rechazadas por recursos
**Lobby:** edad **Oscura**, recursos **Estándar** (deberías tener 200 de alimento; anótalo).
1. Construye **2 casas** y pon a todos los aldeanos a **talar**. No toques ovejas, bayas ni granjas, para que el alimento no suba.
2. **C1:** TC1, `Shift` + clic con 200 de alimento. Pausa y haz la captura: ¿cuántos se encolaron? ¿Cuánto alimento queda?
3. Espera a que la cola se vacíe.
4. **C2:** con el alimento por debajo de 50, 1 clic. Anota la hora y el mensaje que aparece (p. ej., «falta alimento») y haz la captura.
5. **C3:** con el alimento por debajo de 50, `Shift` + clic. Igual que en C2.
6. **C4 (ráfaga):** con el alimento por debajo de 50, haz **5 clics muy seguidos** (menos de 2 s). Anota la hora y cuántos se encolaron.
7. **C5 (ráfaga con recursos):** cuando tengas al menos 250 de alimento, haz **5 clics muy seguidos**. Anota la hora y cuántos se encolaron. Aquí se comprueba si repetir rápido descarta pedidos que sí se pueden pagar.
8. Espera 30 s y ríndete.

## 5. Partida D: housed
**Lobby:** edad **Oscura**, recursos **Estándar**. **No construyas casas** hasta el paso D3.
1. Anota la población inicial (debería ser 4/5). Pon a los aldeanos a talar.
2. **D1:** en los primeros segundos, haz **3 clics** en TC1 (3 aldeanos). Anota la hora.
3. **D2:** cuando salga el primer aldeano, la población llega a 5/5. Anota la hora en que aparece el aviso de falta de casas (*housed*) y haz la captura: la cola se detiene.
4. Espera unos **60 s** sin hacer nada.
5. **D3:** ordena a un aldeano construir **1 casa**. Anota la hora de la orden y la hora en que se **termina** la casa.
6. **D4:** anota cuándo salen el segundo y el tercer aldeano.
7. Espera 30 s y ríndete.

## 6. Hoja de observaciones (copia una por partida)
```
Partida: A / B / C / D        Fecha: ______        Archivo .aoe2record: ______________
Velocidad mostrada: ______    Recursos a las 0:00: F____ W____ G____ S____    Población: __/__
Paso | Hora juego | TC seleccionados | Acción | Alimento antes | Alimento después | Cola TC1 | Cola TC2 | Cola TC3 | Mensaje / notas | Captura
A1   |            |                  |        |                |                  |          |          |          |                 |
...
```
Anota también cualquier imprevisto: un clic de más, la IA que aparece, una cancelación accidental. Un imprevisto anotado no invalida la partida; uno sin anotar, sí.

## 7. Diagnóstico local (puedes hacerlo tú)
Desde la raíz del repositorio. Solo lee la grabación y escribe un archivo nuevo dentro de `data/` o fuera del repositorio, sin nombres de jugador ni datos de tu cuenta:

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts\p1_diagnose.py "<ruta de la grabación>" --out data\reports\p1_B.md
```

El informe lista, con el reloj de juego, cada pedido, cancelación, investigación, construcción y borrado, y si el formato se leyó sin discrepancias de estructura. Compara sus horas con tu hoja. Desde Game State v4 muestra para cada cancelación **las dos lecturas del hueco** (por grupo y por unidad) y marca `extend=1`: úsalo para ver, paso a paso, cuál coincide con lo que cancelaste. La lectura por grupo es la de la cola nominal de la columna anterior.

## 8. Entrega
1. No envíes ni subas las grabaciones. Basta con la hoja de observaciones y los informes del diagnóstico (apartado 7). Si hace falta abrir una grabación, dime los **nombres de los archivos** y **autoriza expresamente leer solo esos archivos**.
2. Pásame la hoja de observaciones. Guarda las capturas: te pediré solo las que aclaren una duda y me las adjuntarás en el chat. Antes, comprueba que no muestran nombres de jugador ni datos de tu cuenta, o recórtalos.
3. Con eso compararé, sin abrir otras grabaciones:
   - `amount` y los edificios de cada orden frente a la caída de alimento y las colas, por paso;
   - si las cancelaciones y los pedidos rechazados quedan registrados;
   - el retraso de housed frente a la orden y la terminación de la casa.

   El resultado decidirá si la regla «`amount` es el total» vale también en 188329 y para `amount > 1`.

## Por qué está diseñado así
- **Variables aisladas:** cada partida prueba un solo efecto. Si A tuviera cancelaciones o rechazos, no sabríamos a qué atribuir una diferencia.
- **El alimento como medidor:** el replay registra lo que pediste, no lo que se encoló. La caída de alimento sí refleja lo encolado, y puedes verla sin herramientas.
- **Huecos de 30 s:** separan los pasos en el tiempo, de modo que cada orden de la grabación se empareja sin ambigüedad con un paso de la hoja.

## 9. Casos pendientes observados en 68.9
**Actualizado tras el benchmark:** desde 2026-12-13 se admite la variante con byte 26 = 1. Si el `SPECIAL` de esta partida era ese, ya no aparecerá ([comprobación E1.2](product_owner_checks.md)); si aparece, sigue valiendo lo siguiente.
- **`SPECIAL` no reconocido** (2026-12-13): en la partida propia de 35:18 aparece un `SPECIAL` que ningún lector reconoce. **No es la variante de byte 25** (orden encadenada): el lector táctico ya la aceptaba cuando se vio, y desde entonces también el del Game State. La causa sigue desconocida. Ejecuta `scripts/p1_diagnose.py` sobre esa partida y envía la sección «Comandos de juego con formato no reconocido» (solo contiene la acción, su reloj y sus bytes).
