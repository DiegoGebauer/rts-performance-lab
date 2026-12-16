# CI-1: experimentos controlados en el juego (Scenario Editor)

Objetivo: obtener **observaciones** que sirvan como fuente independiente del DAT para marcar `verified` un efecto o la fórmula de daño. Son experimentos manuales del Product Owner con el Scenario Editor del propio juego. No usan grabaciones ni herramientas sobre archivos del juego, y no modifican la instalación.

Las predicciones salen de `scripts/ci1_matchups.py` (catálogo 188329, base más efectos descritos) y se escriben **antes** de mirar el resultado. Las unidades se eligen por nombre del catálogo, nunca de memoria.

## Montaje común
1. Mapa vacío en el Scenario Editor, dos jugadores, edad inicial según el caso, recursos suficientes.
2. Una unidad atacante y una unidad defensora inmóvil (el defensor sin orden de atacar). Anota la civilización de cada jugador.
3. Para investigar mejoras, desactiva el resto: solo la mejora del caso.
4. Selecciona al defensor y lee su HP numérico tras cada golpe. **Daño por golpe = HP antes − HP después.** Si hay varios proyectiles o daño de área, descarta el caso (no está modelado).
5. Repite 3 golpes por caso y anota los tres valores y la hora de juego.

## Casos
| # | Pregunta | Montaje | Qué se compara |
|---|---|---|---|
| E1 | ¿La fórmula suma por clase? | Atacante con un ataque de una sola clase contra un defensor sin armadura en esa clase | Daño observado = ataque base |
| E2 | ¿Resta la armadura de la misma clase? | Mismo atacante contra un defensor con armadura en esa clase | Daño observado frente a `max(0, ataque − armadura)` |
| E3 | ¿Existe un mínimo de daño y cuánto vale? | Atacante débil contra defensor con armadura mayor que el ataque | Daño observado frente a 0 y frente a 1 |
| E4 | ¿Cómo suma un bonus (clase de ataque adicional)? | Atacante con ataque adicional contra un defensor **de esa clase** | Daño observado frente a la suma por clase |
| E8 | ¿Qué pasa con un ataque de una clase que el defensor **no tiene**? | El mismo atacante contra un defensor que no pertenece a la clase del bonus | Daño observado frente a `damage` (clase ignorada) y frente a `damage_if_absent_zero` (armadura 0); el motor las separa porque la diferencia es grande |
| E5 | Efecto de civilización descrito (armadura, HP) | La misma unidad en dos civilizaciones, una con la bonificación | HP o armadura observados frente a `described` |
| E6 | Efecto de una mejora (Blacksmith, Bloodlines u otra) | La unidad con y sin la mejora investigada | Cambio observado frente al efecto declarado |
| E7 | Conversión de «+p% más rápido» a recarga | Una unidad con el bonus y otra sin él, contra un objetivo inmóvil, con cronómetro | Intervalo entre golpes frente a `1/(1+p/100)` del intervalo base |

E5 y E6 se repiten por edad cuando el efecto varía con ella. En E7 mide al menos 10 golpes seguidos.

## Cómo se usan las observaciones
Cada observación se añade como una fuente `observation` del efecto correspondiente. Un efecto pasa a `verified` solo con una observación y otra fuente de familia distinta que coincidan dentro de la tolerancia declarada (CI-1a). Un valor que no coincide marca `conflict` y se investiga: no se ajusta la fórmula para que encaje.

## Hoja de observaciones
Para cada caso: número, civilizaciones, edad, nombre de las unidades, mejoras activas, tres daños observados, intervalo medio (E7), si hubo varios proyectiles o daño de área, y una captura con el HP visible. Sin nombres de jugadores ni rutas personales.
