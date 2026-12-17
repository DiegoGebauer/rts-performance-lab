# Idle TC: validación con sesiones controladas (Core KPI 1)

**Qué es.** Un procedimiento para medir cuánto se equivoca Idle TC (v3 y v4: la v4 solo cambia la cota física, la comparabilidad y el denominador del Coach, no `idle_s`) en el build actual (188329, formato 68.9), con observaciones tuyas, independientes del algoritmo. **No recalibra nada**: produce el error por escenario para decidir después, con evidencia, si algo debe cambiar.

**Qué no es.** Las pruebas sintéticas del repositorio demuestran que la herramienta cuenta bien; no dicen nada de la precisión de Idle TC. La precisión solo sale de estas sesiones. Una sola ronda es **evidencia de diagnóstico** (`role: development`): sirve para localizar errores, no para declarar validado el estimador. Para confirmar hace falta una segunda ronda independiente (`role: confirmation`), después de cualquier cambio.

Reutiliza, sin duplicar: el protocolo P1 ([p1_protocolo.md](p1_protocolo.md)), `scripts/p1_diagnose.py`, `scripts/validate_idle_tc_sage.py` (SAGE, otro build y sin los escenarios de aquí) y la comparación manual existente ([validation_procedure.md](validation_procedure.md)). Herramienta nueva: `scripts/idle_tc_eval.py`.

## 1. Qué escenarios de P1 siguen pendientes y dónde se cubren
| Escenario (P1) | Estado | Sesión |
|---|---|---|
| A: varios TC (1, 2 y 3), `amount` y reparto | Pendiente | S2 |
| B: cancelaciones de aldeanos y de una edad | Pendiente (solo la parte de TC; los huecos de cuartel B7-B11 pertenecen a Game State v4 y quedan aparte) | S3 |
| C: órdenes rechazadas por recursos | Pendiente | S1 |
| D: housed | Pendiente | S1 |
| Avances de edad con cola, y edad cancelada | Sin medición independiente en 188329 | S3 |
| Bonificación de civilización de TC | Sin medición; el estimador la ignora | S4 (opcional) |
| Un solo TC, aldeano suelto y lote de 5, por edad | Sin medición independiente en 188329 | S3 (y S1, S2) |

## 2. Qué haces y en qué orden
| Orden | Sesión | Para qué | Partida | Duración aprox. |
|---|---|---|---|---|
| 1 | **S3** | Base por edad, cancelaciones y avances de edad | Franks, Dark Age, recursos High, 1 TC | 25 min |
| 2 | **S2** | Varios TC y reparto | Franks, Castle Age, recursos High, 3 TC | 25 min |
| 3 | **S1** | Housed y órdenes rechazadas | Franks, Dark Age, recursos Standard, 1 TC | 20 min |
| 4 | **S4** (opcional) | Bonificación de civ de TC | Una civ con bonificación de TC, Dark Age, High | 12 min |

Con una sola partida, haz **S3**: cubre lo que más pesa en el estimador. Cada sesión es una partida; entre sesiones no hace falta nada más.

Ajustes comunes (los de P1): modo Escaramuza, mapa Arena de tamaño mínimo, 1 IA en **Easiest**, velocidad **Normal**, población máxima 200, el resto predeterminado. Anota en la hoja la velocidad que muestra el lobby. Franks por defecto porque, según P1, sus bonificaciones no tocan al TC ni a los aldeanos; si una actualización las cambió, compruébalo en el juego.

## 3. Reglas para observar (valen para todas las sesiones)
1. **Reloj:** el de partida (arriba a la derecha). Todas las horas salen de ahí, nunca del reloj de Windows.
2. **Pedidos con el ratón:** clic = 1 aldeano; `Shift` + clic = lote de 5. Nada de teclas ni doble clic. Para varios TC: clic en el primero y `Shift` + clic en los demás; comprueba el panel inferior antes de pedir.
3. **«Cola vacía» (`empty`):** selecciona el TC y anota el reloj en el momento en que sale el último aldeano y la cola queda sin iconos. Si no llegaste a mirar, deja la fila en blanco: una fila en blanco se ignora y es mejor que un número inventado. Un error de lectura de ±2 s se cuenta como ruido.
4. **Espera 30 s** tras cada `empty` antes del siguiente pedido, para que cada paso deje un hueco medible.
5. **No mires el resultado del estimador** hasta tener la hoja completa. La lectura ciega es lo que hace independiente la observación.
6. **Ancla (`anchor`):** tras tu primer clic de producción, pausa (`F3`) enseguida y anota el reloj. Sirve para detectar si el reloj de la grabación y el de la pantalla difieren.
7. **Imprevistos:** un clic de más, la IA que aparece, una cancelación accidental: escríbelo en `note` de la fila más cercana. Un imprevisto anotado no invalida la sesión; uno sin anotar, sí.
8. Opcional: la barra de juego de Windows (`Win + Alt + R`) graba la partida y te deja releer un reloj dudoso. Los vídeos y capturas son tuyos y no se suben a ningún sitio.

Cada sesión usa una **hoja** (CSV) con una fila por observación, ya preparada por la herramienta: solo rellenas `clock` (y `value` cuando se pide). Ábrela con el Bloc de notas o con Excel; si usas Excel, guarda como «CSV UTF-8».

## 4. Antes de cada partida
Desde la raíz del repositorio, en PowerShell (sustituye `S3` por la sesión):

```powershell
$env:PYTHONUTF8 = "1"
New-Item -ItemType Directory -Force data\validation\idle_tc | Out-Null
.\.venv\Scripts\python.exe scripts\idle_tc_eval.py template S3 --civ Franks --build 188329 --round r1 --out data\validation\idle_tc\S3_r1.obs.csv
notepad data\validation\idle_tc\S3_r1.obs.csv
```
`--round r1` identifica la ronda (`r2`, `r3`… si repites una sesión) y queda en `# session: S3-r1`; cada ronda cuenta como una sesión distinta en el resumen. Para S4 cambia `--civ` por la civilización que elijas. El archivo queda en `data\`, que Git no versiona.

## 5. Las sesiones
Los identificadores `S3-01`, `S3-02`… son los de la hoja. Cada paso lista qué anotar.

### S3: base por edad, cancelaciones y avances de edad
**Lobby:** Franks, edad inicial **Dark**, recursos **High**. Construye lo necesario para el avance a Feudal (2 edificios de la Dark Age) durante la partida. Aldeanos a talar y a minar oro; **no** al alimento.
- **S3-00:** primer clic de producción (S3-01), pausa y anota el reloj (`anchor`).
- **S3-01:** 1 clic. Anota `empty` al salir.
- **S3-02:** `Shift` + clic (5). `empty` al salir el quinto.
- **S3-03 (cancelar la cola):** `Shift` + clic (5); unos 10 s después, cancela los **2 últimos** iconos. Anota `cancel` (reloj al cancelar, `value` 2) y `empty` cuando salen los 3 restantes.
- **S3-04 (cancelar el que se produce):** 1 clic; a los ~10 s cancélalo. `cancel` (value 1) y `empty` (el reloj de la cancelación).
- **S3-05 (cancelar la edad):** haz clic en **Feudal Age** y cancélala a los ~10 s. `cancel` (value 1, nota `age`) y `empty` (el reloj de la cancelación). Con recursos High deberías poder pagarla de nuevo; si no, anótalo.
- **S3-06 (edad con cola):** `Shift` + clic (5) y a los ~10 s pulsa **Feudal Age** (queda detrás de los aldeanos). Anota `age_start` (reloj en que la barra de la edad empieza a avanzar) y `age_arrival` (reloj del mensaje de llegada); la nota de ambos es `Feudal Age`.
- **S3-07, S3-08:** ya en Feudal: 1 clic (`empty`), `Shift` + clic (`empty`).
- **S3-09:** con la cola vacía, pulsa **Castle Age** (necesitas sus edificios previos). `age_start` y `age_arrival` con nota `Castle Age`.
- **S3-10, S3-11:** ya en Castle: 1 clic y `Shift` + clic, cada uno con su `empty`.
- Si no puedes pagar Castle, termina en S3-08 y deja en blanco lo que falte.
- Cuando acabes, rinde con `F10` → Rendirse: la partida tiene que terminar, no basta con salir.

### S2: varios TC
**Lobby:** Franks, edad inicial **Castle**, recursos **High**. **Preparación (no se mide):** construye 5 casas y 2 Town Centers (TC2 y TC3) cerca del TC1; no pidas aldeanos mientras tanto. Aldeanos a talar o a minar oro, nunca alimento. TC1 es el original; llama TC2 al que termine antes y TC3 al otro.
- **S2-00:** primer clic de producción (S2-01), pausa y anota el reloj.
- **S2-01:** TC1, 1 clic. `empty` TC1. **S2-02:** TC1, `Shift` + clic. `empty` TC1.
- **S2-03:** selecciona TC1 + TC2 y haz **1 clic**. Pausa (`F3`) y, para cada TC, anota los iconos que ve su cola (`queue`, en `value`). Reanuda y anota `empty` de cada TC con cola.
- **S2-04:** TC1 + TC2, `Shift` + clic. Igual: `queue` y `empty` de cada TC.
- **S2-05:** los 3 TC, 1 clic. **S2-06:** los 3 TC, `Shift` + clic. **S2-07:** los 3 TC, 3 clics seguidos en menos de 2 s. Igual en cada uno.
- Espera a que todas las colas se vacíen y **30 s más** entre un paso y el siguiente. Al terminar, rinde con `F10`.
- Si un TC no recibe nada en un paso, deja en blanco su `empty`.

### S1: housed y órdenes rechazadas
**Lobby:** Franks, edad **Dark**, recursos **Standard** (200 de alimento). **No construyas casas** hasta que se indique. Aldeanos a talar al principio; tras S1-04 pon algunos a recoger comida para los pasos siguientes.
- **S1-00:** primer clic de producción (S1-01), pausa y anota el reloj.
- **S1-01 (housed):** al empezar, 3 clics seguidos al TC1. Cuando salga el primer aldeano la población llega al tope: anota `stall_start` en el reloj en que aparece el aviso de falta de casas. Espera ~60 s sin hacer nada y manda construir 1 casa; anota `stall_end` cuando el siguiente aldeano vuelve a avanzar y `empty` cuando sale el tercero.
- **S1-02:** con ≥ 50 de alimento (te quedan ~50), 1 clic. `empty` al salir.
- **S1-03 (sin recursos):** con **menos de 50** de alimento, 1 clic. Si no se encola, `ignored` (value 1) en ese reloj. `value` en `ignored` = número de clics que no encolaron nada.
- **S1-04 (ráfaga sin recursos):** con menos de 50, **5 clics** en menos de 2 s. `ignored` con value = cuántos clics no encolaron nada.
- *(Recoge comida.)* **S1-05 (lote parcial):** con alimento para 2 o 3 aldeanos (100-199), `Shift` + clic. Pausa, cuenta los iconos y anótalos en `queue` (value). `empty` cuando salgan.
- *(Recoge más comida.)* **S1-06:** con ≥ 250 de alimento, `Shift` + clic. `empty`.
- **S1-07 (ráfaga con recursos):** con alimento de sobra, 5 clics seguidos en menos de 2 s. Si alguno no encola, `ignored` (value = cuántos); `empty` al vaciarse la cola.
- Rinde con `F10`.

### S4 (opcional): bonificación de civilización de TC
**Lobby:** una civilización con una bonificación de TC o de aldeanos (la lista del protocolo P1 ayuda: Persians, Chinese, Mayans, Hindustanis, Cumans, Bengalis). **Anota en la hoja el texto exacto de la bonificación que muestra el juego**: no la presupongo. Edad **Dark**, recursos **High**.
- **S4-00:** primer clic de producción (S4-01), pausa y anota el reloj.
- **S4-01:** 1 clic, `empty`. **S4-02:** `Shift` + clic, `empty`.
- **S4-03:** con la cola vacía, pulsa **Feudal Age**: `age_start` y `age_arrival` (nota `Feudal Age`).
- **S4-04, S4-05:** ya en Feudal: 1 clic y `Shift` + clic, con su `empty`.
- Opcionales con Castle: **S4-06** (`age_start` y `age_arrival`, nota `Castle Age`), **S4-07** (1 clic) y **S4-08** (`Shift` + clic).
- Rinde con `F10`.

## 6. Después de cada partida
1. **Hoja completa antes de seguir.** Guárdala. No ejecutes nada hasta tenerla.
2. **Localiza la grabación** (la más reciente de tu carpeta de partidas guardadas). Este comando solo lista nombres y fechas; no abre ninguna:
```powershell
Get-ChildItem "$env:USERPROFILE\Games\Age of Empires 2 DE\*\savegame" -Filter *.aoe2record | Sort-Object LastWriteTime -Descending | Select-Object -First 3 FullName, LastWriteTime, Length
$rec = "<ruta completa de la grabación de ESTA sesión>"
```
   Comprueba que la fecha y el tamaño corresponden a la partida que acabas de jugar. La herramienta solo la **lee**; nunca se modifica ni se sube.
3. **Tu número de jugador** (solo lectura de esa grabación):
```powershell
.\.venv\Scripts\python.exe scripts\idle_tc_eval.py players $rec
```
   Elige la fila de tu civilización (en S2, S3 y S1 es Franks; la IA tendrá otra). Si ambos fueran la misma, usa el que tenga las primeras órdenes de aldeano más tempranas.
4. **Evalúa:**
```powershell
.\.venv\Scripts\python.exe scripts\idle_tc_eval.py run $rec --obs data\validation\idle_tc\S3_r1.obs.csv --player 1 --out data\validation\idle_tc\S3_r1.json --md data\validation\idle_tc\S3_r1.md
notepad data\validation\idle_tc\S3_r1.md
```
   (cambia `--player` por el tuyo). Si los TC no se numeran como esperas (TC1 es el que hizo el primer pedido), añade `--tc-map TC1=<id>,TC2=<id>`; el informe lista los id que conoce.
5. Repite 1-4 para cada sesión.

## 7. Resumen de todas las sesiones
```powershell
.\.venv\Scripts\python.exe scripts\idle_tc_eval.py aggregate data\validation\idle_tc\S3_r1.json data\validation\idle_tc\S2_r1.json data\validation\idle_tc\S1_r1.json --out data\validation\idle_tc\resumen_r1.md
notepad data\validation\idle_tc\resumen_r1.md
```
Cómo se lee:
- **Sesgo** (estimador menos observado): positivo = el estimador cree que la cola se vacía más tarde y **infravalora** la inactividad; negativo, al revés.
- **Cobertura:** qué fracción de tus vacíos de cola encuentra el estimador.
- **Explicadas:** una cancelación suma `+25 s` por aldeano cancelado; un housed de 40 s da `-40 s`; una orden rechazada deja un hueco `-25 s`. Si el error restante tras la causa es pequeño, la causa está identificada.
- **Con una sola ronda**, las etiquetas que solo aparecen en una sesión (`cancel`, `housed`, `rejected`, `multi_tc`; `age_up` si no haces S4) saldrán `insufficient` por diseño: léelas directamente en el informe de cada sesión.
- **Veredicto provisional por escenario:** `consistent` (mediana del error de inicio ≤ 3 s y cobertura ≥ 90 %, con ≥ 5 segmentos de ≥ 2 sesiones), `discrepant` o `insufficient`. La cota de 3 s es el ruido de lectura del reloj; no es una exigencia de precisión del producto.

## 8. Qué pasa con los resultados
- Los informes y hojas son **datos derivados de tus partidas**: se quedan en `data\`, no se publican ni se suben. Para que yo los lea, autorízalos **por nombre** (los `.md` o `.json` de la ronda) y dime que puedo abrirlos.
- Con ellos, Claude propone —sin recalibrar nada todavía— qué discrepancias son sistemáticas y cuál sería el cambio mínimo, con una **segunda ronda** (`role: confirmation`) como prueba independiente antes de tocar el algoritmo.
- La cancelación de aldeanos de S3 sirve también para el hueco de cola de Game State v4: si quieres, `scripts/p1_diagnose.py` sobre la grabación de S3 (como en P1-B) muestra qué hueco registra cada cancelación. Es opcional y no sustituye a las demás comprobaciones de P1-B.

## 9. Límites declarados
- Una partida por escenario y un solo build: pocos segmentos por escenario; la dispersión se verá en `ci95_bias` solo con n ≥ 8.
- Idle TC no es una cota inferior ni una medida de calidad de gestión; sigue `estimated`.
- La lectura del reloj tiene ±1-2 s de ruido y el `anchor` solo detecta desfases mayores.
- `cancel_expected_error_s` ignora el descuento por lote y cancelaciones de edad: orienta, no es un modelo.
- Housed, rechazos y cancelaciones se miden aquí por separado; su combinación en una partida real no se valida.
