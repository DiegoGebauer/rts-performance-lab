# P1: partidas de control contra la IA (protocolo para el usuario)

**Objetivo:** comprobar en el build actual (188329) cómo registra la grabación las órdenes de producción. Sirve para confirmar o refutar Idle TC v2 y para preparar I1. La verdad del experimento es lo que **tú observas** en pantalla. La grabación solo contiene comandos, y la compararemos con tus notas.

Son **cuatro partidas separadas**, una por experimento, para no mezclar efectos. La A es la prioritaria; B, C y D son opcionales. Duración aproximada: A 12 min y B, C y D unos 4 min cada una.

> Lo que no está verificado del juego: la ubicación exacta de algunas opciones del lobby y de algunas teclas puede variar con la versión. Antes de A, haz el **ensayo de 30 s** (paso 0) para confirmar que la grabación se guarda.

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

## 2. Partida A: `amount` con 1, 2 y 3 TC (prioritaria)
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

## 3. Partida B: cancelaciones (opcional)
**Lobby:** edad **Oscura (*Dark Age*)**, recursos **High**.
1. Construye **3 casas** con los aldeanos iniciales y espera a que terminen (`B0-listo`). Pon a los aldeanos a talar.
2. **B1:** TC1, `Shift` + clic (lote de 5). Pausa y haz la captura: cola y alimento.
3. **B2:** unos 10 s después, **cancela los 2 últimos** aldeanos de la cola (clic en los dos iconos del final). Pausa y haz la captura; anota la hora y el alimento (debería volver).
4. Espera a que la cola se vacíe y 30 s más.
5. **B3:** 1 clic. Unos 10 s después, **cancela el aldeano que se está produciendo** (primer icono). Pausa y haz la captura; anota la hora.
6. Espera 30 s y ríndete.

## 4. Partida C: órdenes rechazadas por recursos (opcional)
**Lobby:** edad **Oscura**, recursos **Estándar** (deberías tener 200 de alimento; anótalo).
1. Construye **2 casas** y pon a todos los aldeanos a **talar**. No toques ovejas, bayas ni granjas, para que el alimento no suba.
2. **C1:** TC1, `Shift` + clic con 200 de alimento. Pausa y haz la captura: ¿cuántos se encolaron? ¿Cuánto alimento queda?
3. Espera a que la cola se vacíe.
4. **C2:** con el alimento por debajo de 50, 1 clic. Anota la hora y el mensaje que aparece (p. ej., «falta alimento») y haz la captura.
5. **C3:** con el alimento por debajo de 50, `Shift` + clic. Igual que en C2.
6. Espera 30 s y ríndete.

## 5. Partida D: housed (opcional)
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

## 7. Entrega
1. No envíes ni subas las grabaciones. Dime los **nombres de los archivos** (A, B, C, D) y **autoriza expresamente leer solo esos archivos**.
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
