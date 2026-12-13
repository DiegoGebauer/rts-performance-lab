# Game State Engine, fase 1: reconstrucción temporal (experimental, algoritmo 1)

Integrado el 2026-12-13 (`ee7522f`). **No está conectado** a la API, la web, Strategy, Investment, Idle TC ni el Coach. Especificación y criterios, fijados antes de medir: [tasks/game_state_1.md](tasks/game_state_1.md). Antecedentes: [../research/game_state_engine.md](../research/game_state_engine.md).

Un replay contiene comandos, no estado. El motor no simula el juego: representa en el tiempo qué se **observa**, qué se **corrobora**, qué se **reconstruye**, qué se **estima** y qué es **desconocido**.

## Arquitectura
| Pieza | Función |
|---|---|
| `analysis/game_state.py` | Motor puro: `build(replay, catalog, initial, sync)` calcula transiciones una vez (registro de eventos, *event sourcing*); `state_at(state, t)` consulta el estado en un instante |
| `ingest/sync_samples.py` | Muestras periódicas de `SYNC` (`obj_count`, `total_res`), crudas |
| `scripts/game_state_report.py` | Inspección: consola, HTML autónomo y JSON; `--reference` compara con un export de SAGE |
| `scripts/validate_game_state_sage.py` | Hipótesis H1–H10 con desarrollo y evaluación separados |

Se eligieron reglas deterministas (enlaces, colas FIFO con tiempos nominales, cotas). No se usó un modelo estadístico: con 10 partidas de un solo build no habría forma de evaluarlo de forma independiente, y las reglas superan a los baselines.

## Capacidades y evidencia
| Dato | Evidencia | Cómo |
|---|---|---|
| Órdenes de construcción, investigación y producción | observado | Comandos |
| ID de instancia de un edificio | reconstruido | **L1:** un comando sobre el ID trae la posición exacta del `BUILD`. **L2:** el pedido de producción solo admite un `BUILD` posible por tipo y orden de IDs |
| Edificio terminado | corroborado | Se le encargó producir, investigar, comprar o vender |
| Finalización de construcción | estimado | orden + `tiempo·3/(constructores+2)` |
| Finalización de tecnología | estimado | orden + tiempo nominal (la cola se guarda aparte como escenario **rechazado**) |
| Edad alcanzada | corroborado | Mensaje del juego |
| Requisito terminado | reconstruido | Se ordenó su sucesor |
| Unidades creadas | observado (ordenado), estimado (cola), corroborado (cota inferior) | La cota inferior son IDs nuevos distintos seleccionados como unidad; para aldeanos, los que construyeron |
| Población viva, capacidad, bloqueo, existencias, bajas | desconocido | Sin fuente verificada |

**Ciclo de vida de entidades.** Los IDs iniciales salen de la cabecera y todo ID mayor se creó en la partida. El juego asigna el ID de un edificio al ejecutarse la orden `BUILD`, así que los IDs crecen con las órdenes (una cimentación rechazada también consume ID). Un Town Center es la excepción: al terminar, la cimentación se sustituye por entidades nuevas. Que un ID deje de referenciarse **no** se interpreta como baja.

## Resultados de validación
Referencia SAGE (CC0), build **175278**, Arabia 1v1, ELO 2100–2300; catálogo del build **188329** (no hay de 175278). Desarrollo: `01328`. Evaluación: otras 9 partidas (conocidas por incrementos anteriores, no usadas para ajustar estas reglas). Las hipótesis que exigen resolución de 1 s usan solo 2 partidas.

| Id | Hipótesis | Evaluación | Veredicto |
|---|---|---|---|
| H1 | Enlace por posición | 274/274 correctos (9 partidas) | **Pasa** |
| H2 | Enlace por tipo y orden | 27/27 | **Pasa**; L2 activa |
| H3 | Uso funcional ⇒ terminado | 41/41 (2 partidas) | **Pasa** |
| H4 | Cotas inferiores | 0 violaciones de 408; unidades 85 % y aldeanos 48 % de la verdad (medianas) | **Pasa** |
| H5 | `ordered` como cota superior | Aldeanos 0/408; militares 7/408 | **Falla en militares** |
| H6 | Cola mejor que los baselines | Aldeanos MAE 1,38 frente a 4,73; militares 0,78 frente a 1,21; mejor en 9/9 | **Pasa** |
| H7 | Fin de construcción | Mediana 4,2 s, 84 % a ≤ 20 s (n 223, 2 partidas) | **Pasa** |
| H8 | Fin de tecnología con cola | Mediana 3,4 s pero MAE 38 s, 71 % a ≤ 15 s | **Falla** |
| H8b | Fin de tecnología: orden + duración | Mediana 0,8 s, 91 % a ≤ 15 s, sesgo −2,7 s (n 45) | **Pasa** (añadida tras desarrollo, antes de evaluar) |
| H9 | Sucesor ordenado ⇒ requisito terminado | 12/12 (2 partidas) | **Pasa** |
| H10 | `obj_count` y `total_res` como estado | Último tercio: `obj_count` 30 % a ≤ 5 (mediana 10); `total_res` 68 %; en el primero 99 % y 93 % | **Falla** |

Error de la producción estimada (MAE de unidades creadas, por tramo de 10 min; aldeanos / militares): 0,3 / 0,0 · 1,9 / 0,8 · 3,1 / 3,1. **El error se acumula** y el sesgo es siempre positivo (+1,4 aldeanos, +0,6 militares).

### Lo que enseñan los negativos
- **Órdenes que no se producen.** La cola acumula pedidos rechazados o cancelados: retrasa investigaciones (H8, hasta 196 s en desarrollo) y es la misma causa de que Idle TC subestime. El TC ocioso implícito en estas colas también subestima en 6/6 (MAE 92 s frente a 114 s de Idle TC v2, ambos **sin** llegadas de edad; no comparable con las 76,6 s publicadas). Comparación informativa; Idle TC no se cambia.
- **Unidades que salen de más.** Las 7 violaciones de H5 son de una partida: 24 Blackwood Archer con 13 órdenes, compatible con una unidad que se entrena en parejas. No está en el catálogo y no se verificó.
- **`SYNC`.** Coincide con el estado al principio y diverge al final, sin causa conocida. Los otros campos que `mgz` descarta crecen con la población (correlación hasta 0,99 en desarrollo) pero son sumas sin unidad interpretable. No se usa para corregir nada y una bajada no se interpreta como baja.

## Límites
- Validado solo en 175278 / 67.2 con ELO alto y un mapa. **En 68.9 / 188329 no está verificado**, incluida la lectura de objetos iniciales; el informe lo avisa.
- Cobertura de enlaces baja: 301 de 1349 entidades de edificio creadas (el denominador incluye murallas y piezas auxiliares). Sin un comando sobre el edificio no hay enlace. Una partida tuvo 18 conflictos de orden y enlazó 14.
- Tiempos nominales: sin bonificaciones de civilización ni tecnologías que los cambien (una unidad única midió 13,7 s frente a 18). El catálogo de esquema 4 **no** se activa para el producto.
- Las cotas y los enlaces usan los comandos de toda la partida: es reconstrucción posterior, no sirve en directo.
- La cota inferior cuenta unidades **creadas**, no vivas; no hay bajas.
- Una duración desconocida deja sin estimar esa cola y las siguientes órdenes del grupo.

## Cómo comprobarlo con una partida propia
Desde la raíz del repositorio. La grabación solo se lee y la salida debe ser un archivo nuevo dentro de `data/` o fuera del repositorio.

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts\game_state_report.py "<ruta de la grabación>" `
  --catalog data\knowledge\_staging\188329\aoe2techtree-e56728e76b7d-s4-6a4e18228e02 `
  --html data\reports\estado.html
```

Qué mirar, contrastando con el replay dentro del juego:
1. Si aparece el aviso de guardado sin verificar, revisar primero que las «Instancias enlazadas» no sean absurdas.
2. A los 10, 20 y 30 minutos: aldeanos y militares estimados frente a los creados (la pantalla del replay da los vivos, que pueden ser menos).
3. Dos o tres casas o cuarteles: hora de «Fin estimado» frente a la real.
4. Una investigación: su finalización estimada frente a la real.

`--until m:ss` corta en un instante y `--json` guarda el estado completo.

## Siguientes pasos
1. Comprobación del Product Owner en 68.9 (lo anterior).
2. Unidades en parejas y bonificaciones de tiempo: verificar una a una en el catálogo antes de aplicarlas.
3. Cancelaciones y rechazos: sigue pendiente P1; es lo que limita la cola y el Idle TC.
4. Más enlaces (órdenes de recolección sobre granjas y campamentos, `DELETE`) y capacidad de población desde casas terminadas (P8), si se verifica la capacidad.
