# Motor de inversión nominal: diseño (Fase 3C.1, 2026-12-08)

> **Actualizado por la decisión 72 (2026-12-10).** I1.1 e I1.2 siguen `docs/tasks/i1_inversion_nominal.md`, que prevalece sobre este documento. Cambios: `V_min`/`V_max` pasan a ser dos **escenarios** (principal `amount` = total; sensibilidad `amount` × edificios), no un intervalo; los edificios repetidos ya no van a `V_max`, sino a una vista de órdenes **brutas** frente a **deduplicadas**; la clasificación por categoría (unidades económicas, militares y de apoyo, edificios, tecnologías, age-ups) entra en I1.2 con una lista provisional por nombre del catálogo. Los incrementos 3C.1–3C.4 pasan a llamarse I1.1–I1.4.

## Qué mide
**Valor nominal base ordenado:** coste base de catálogo de lo que cada jugador *pidió*. No es gasto efectivo (no ve rechazos, cancelaciones, reembolsos ni descuentos), ni producción completada, ni ejército vivo. Su `evidence` es siempre `estimated`.

## Capas
```
knowledge/ (existe)  ->  analysis/investment.py (nuevo, puro)  ->  ui/
catálogo por build       valora órdenes y agrega                  presenta
```
- `analysis/` recibe filas ya guardadas, un `Catalog | None` y su estado. No importa `events`, `metrics` ni `ui`, y no lee archivos.
- Se **calcula al leer**; no se persiste. Un catálogo nuevo o una verificación nueva no obligan a reanalizar.
- `ui/` obtiene el build de `meta.game_build` y carga el catálogo de ese build, sin sustitutos.

## Lo que el código actual impide
| Hallazgo | Consecuencia | Resolución |
|---|---|---|
| `service` no guarda las órdenes de construcción con ID: `build_order` solo tiene el nombre | No se puede valorar infraestructura desde un resultado guardado | Tabla `building_orders` (cambia `metrics/` y `service`; requiere aprobación, esquema 4 y reanálisis) |
| `metrics.orders` ignora `WALL` | Los muros no se valoran | Contarlos como "no valorados" desde `action_counts`. Estimar longitud, después |
| `idle_tc` aplica `amount` a **cada** TC; la vista militar lo suma como **total** | Una de las dos lecturas es incorrecta | Partida de control (backlog #14) |
| Resultados antiguos sin `game_build` | Sin catálogo aplicable | Estado `no_build`: reanalizar desde la copia local. Nunca deducir el build por fecha o versión |

## Definiciones y fórmulas
Para una orden `o` de un jugador `p`, con coste base `c(o)` = (comida, madera, oro, piedra):

- **Cantidad.** Unidades: `a` = `amount`, `n` = edificios distintos de la orden (mínimo 1); `q_min = a`, `q_max = a·n`. Tecnologías y edificios: 1.
- **Valor:** `V_min(o) = q_min·c(o)`, `V_max(o) = q_max·c(o)`, por recurso. El rango expresa **cómo leer la orden**, no un intervalo de confianza del gasto.
- **Tecnologías:** un cargo por `(p, tech_id)`, fechado en la **última** orden (la que prevalece, como ya hace `age_ups`). Las anteriores se cuentan como repetidas.
- **Edificios:** repetidos con mismo `(p, id, x, y)`: entran en `V_max` y no en `V_min`.
- **Acumulado:** `I_p(t) = Σ V(o)` con `t_o ≤ t`.
- **Por edad:** la edad de `o` es la última llegada observada del jugador con `t ≤ t_o`; sin ninguna, Dark Age. Si la primera llegada registrada no es Feudal, la edad queda "sin determinar" (inicio no estándar).
- **Suma de los cuatro recursos:** cifra secundaria, rotulada "sin ponderar".
- **Cobertura:** `órdenes valoradas / órdenes totales` por jugador y tipo, más la lista de IDs sin coste y el número de muros. Es cobertura de órdenes, no de valor: lo desconocido no se puede ponderar. Con cobertura < 100 %, el total se rotula **parcial**.
- **Comparación:** `Δ(t) = I_a(t) − I_b(t)` solo en duelo confirmado, mostrando la cobertura de ambos.

**Dimensiones:** `kind` (unidad · tecnología · edificio) y, en un incremento posterior, `domain` (militar · economía · avance de edad · sin clasificar), asignado por ID en una tabla propia versionada. Hoy solo existe una lista provisional por nombre en `ui/data.py`. Lo no clasificado nunca se presume.

**Procedencia de cada resultado:** build, `catalog.id`, versión de las verificaciones, recuento por estado del coste (`source` / `verified_*`), `modifiers_applied=False`.

## Casos límite
| Caso | Regla |
|---|---|
| `amount` en un edificio | `q_min = q_max = amount` |
| `amount` en varios edificios | Rango `amount` … `amount·n` hasta resolver #14; no se elige una lectura |
| `amount` ≤ 0 o no entero | `invalid_amount`, excluido y contado |
| Órdenes repetidas | Tecnologías: un cargo. Unidades: todas cuentan (repetir es normal) |
| Canceladas o rechazadas | No observables hoy: cuentan como ordenadas; se declara en la vista |
| Tecnología que afecta a varias líneas | Se cuenta una vez como tecnología; **nunca** se reparte entre líneas |
| Mejoras gratuitas | Sin orden, no hay cargo. No se infiere ninguna |
| Descuentos y bonos de civ o equipo | No se aplican. La vista avisa de que una civ con descuentos aparenta invertir más de lo que gastó |
| Unidad ya mejorada | La orden usa el ID base de la línea y se valora con ese ID |
| Edificio sustituido (`not_listed`) | Se valora el ID emitido y se marca; sin sustituciones |
| Variantes de puerta sin entrada (490, 796, 800, 804) | `unknown_id`. Un alias solo tras contraste en el juego |
| Coste desconocido o en conflicto | Excluido y contado. Nunca 0 |
| Recursos fuera de órdenes (resiembra de granjas, reparaciones, mercado, tributos) | Fuera del cálculo y declarado. No se ha verificado cómo se registran las resiembras |
| Catálogo ausente, dañado o build sin catálogo | `no_catalog` con motivo; la vista muestra cómo importarlo, sin cifras |
| Team Games | Solo por participante; sin sumas de equipo, aliados ni rivales |
| Activos iniciales | No se ordenan, no cuentan |

## Incrementos
| # | Contenido | Quién | Requiere antes |
|---|---|---|---|
| 3C.1 | Valorar **una** orden (`docs/tasks/3c1_order_valuation.md`) | Codex, Sol Medium | aprobación |
| 3C.2 | Agregación: repetidas, edad, acumulado, cobertura, procedencia | Codex, Sol Medium | 3C.1 |
| 3C.3 | Tabla `building_orders` y clasificación por dominio | Codex, Sol High (toca `metrics/`) | aprobación del cambio |
| 3C.4 | Vistas | Claude dirige y valida; Codex implementa | 3C.2, 3C.3, #14 |

## Partida de control (#14, cancelaciones y rechazos)
Unos cinco minutos contra la IA, con la grabación activada, anotando lo que se ve en pantalla:
1. Con 2 cuarteles seleccionados, un clic en Militia. ¿Cuántas salen y de dónde?
2. Con los mismos 2, un Shift+clic. ¿Cuántas?
3. En 1 cuartel, encolar 3 y cancelar 1.
4. Intentar encolar sin recursos suficientes.

Después se comparan los comandos registrados con lo anotado. Si la partida no resulta `usable` por la IA, los comandos se pueden leer igualmente.

## Visualización propuesta (no implementada)
Dentro de la sección **Militar** actual, en lugar del aviso "Próximamente"; la inversión económica, en **Economía**. Misma estética, tarjetas, gráficos escalonados e iconos locales (texto si faltan).

```
[ Valor nominal base ordenado · build 188329 · 97 % de órdenes valoradas   (i) qué incluye ]
[ Jugador A: total + comida/madera/oro/piedra ]  [ Jugador B: ... ]
[ Acumulado en el tiempo ]  selector: Total | Comida | Madera | Oro | Piedra
[ Reparto por recurso ]     [ Tropas · Mejoras · Edificios ]
[ Por edad: Dark | Feudal | Castle | Imperial ]
[ Timeline militar: un carril por jugador; icono por orden, ráfagas agrupadas con contador ]
```
- Rangos (órdenes colectivas) como "X–Y" y banda en el gráfico.
- Team Games: todos los participantes, con selector; sin Δ ni sumas.
- Sin catálogo o sin build: explicación y acción, ningún cero.

**Defecto actual a corregir en 3C.4:** la tabla bajo el gráfico militar suma las unidades pedidas por **todos** los participantes sin rotularlo (`ui/pages.py`, `render_militar`).
