# Visual 1: diagnóstico tras la validación con una partida real (2026-12-16)

Basado en el código y en investigaciones ya versionadas. No se leyeron datos privados. Lo marcado como propuesta **no está implementado**.

## 1. El mapa no aparecía
**Causa: Capability Gate**, no una regresión visual ni el contrato HTTP.

- El registro de comprobaciones (`api/capabilities.py`, `CHECKS`) está vacío: todas las capas de mapa y táctica salen `gated`.
- `MatchMap` no dibuja nada si ninguna capa es visible, y no avisa. Ese comportamiento es anterior a Visual 1 (`87c9b39`).
- Con `RTSLAB_WEB_EXPERIMENTAL=1` las capas salen `experimental` y el mapa se dibuja en el diseño nuevo (comprobado con datos sintéticos). `run_web.bat` no define esa variable y reutiliza una API ya abierta.

### Propuesta: pestaña «Tactical Map»
1. Ruta `/matches/[id]/map`, justo después de Match Review. Cambia la decisión 66 y el criterio N1 (cinco pestañas): requiere tu aprobación.
2. El instante y la ventana elegida pasan a un estado común a las pestañas, también en la dirección (`?t=`). «Show» sigue marcando la timeline y se añade «View on map»; desde el mapa se vuelve al mismo instante.
3. Sobre el mapa, una franja compacta con edades y ventanas del Coach, porque timeline y mapa dejan de verse a la vez.
4. La pestaña existe siempre. Si está `gated`, explica por qué y cómo activar el modo experimental.
5. Reutiliza `MatchMap`; no cambia motores, API ni puertas.

## 4. Contexto, momentos que merecen revisión y recomendaciones
| Nivel | Qué afirma | Qué exige | Dónde se ve |
|---|---|---|---|
| Contexto estratégico | Cómo estaba la partida; sin juicio | Regla `strategic` con veredicto `context` | Strategic review |
| Momento que merece revisión | «Mira este intervalo» | Ventana con inicio y fin conocidos o estimados (`recommendation.review_window`) | Strategic review, con «Show» |
| Recomendación verificable | Algo concreto que cambiar y comprobar en las siguientes partidas | Veredicto `improvement`: hubo oportunidad, no se aprovechó según las órdenes y existe alternativa | What to improve y Practice next |

**Por qué pueden salir vacíos aunque haya una ventana de edad detectada** (`analysis/review.py`, `_age_windows`):
- Solo es mejora si llegaste **tú** primero, con 90 s o más de ventaja, y no ordenaste ninguna unidad ni mejora militar de esa edad.
- Si llegó primero el rival, es contexto. Desde las órdenes no se puede verificar una respuesta defensiva: no hay ataques, combates ni posiciones.
- Si usaste la ventaja en militar es una fortaleza; en Town Centers, contexto.
- «Practice next» sale únicamente de las mejoras elegidas: sin mejoras queda vacío por construcción.
- Las ventajas de civilización (`civ_edge`) son siempre contexto.

No puedo saber cuál de estos casos es el de tu partida sin leerla. El contrato ya trae `review.checks` (por regla: marcada, sin problema, sin datos o sin oportunidad) y la web no lo muestra.

### Propuesta priorizada
1. **Explicar el vacío** (solo web): «N reglas sin problema · N sin datos suficientes · N sin oportunidad», con su lista.
2. **Separar los tres niveles** (solo web): un bloque «Moments to review» en el raíl, que ocupe el primer lugar cuando no haya mejoras.
3. **No** convertir la ventaja del rival en una recomendación: sería inventar una respuesta que no se puede verificar.
4. Cambiar condiciones o umbrales del Coach solo después de que juzgues los casos pendientes (C8-1 a C8-5).

## 5. KPI centrales: disponibilidad
| KPI | Hoy | Limitaciones | De qué depende |
|---|---|---|---|
| **Idle TC** | **Disponible, estimado** (v3) | Sin cancelaciones, rechazos, housed ni bonificaciones; subestima en las 6 comparaciones con SAGE (175278); no comparable entre jugadores con llegada estimada; se oculta con versiones no soportadas | Validación en el build vigente; P1 B, C y D |
| **Idle Villager Time** | No disponible | Los comandos no dicen si un aldeano trabaja. Sin estimador ni estudio propio | Estado completo de la partida |
| **Housed Time** | No disponible | Solo hay capacidad de población **estimada**, tras puerta; sin población viva no hay bloqueo. `maxPop` de SAGE no es utilizable | P1-D **y** población viva (requiere bajas) |
| **Eco K/D** | No disponible | Las bajas son desconocidas. La vía `SYNC` se midió y se descartó | Estado completo con víctima y autor |
| **Aldeanos vivos** | No disponible | Hay aldeanos ordenados (observado), netos de cancelaciones y cota inferior (reconstruidos, experimentales) y producidos estimados (experimental). Ninguno resta muertes: ninguno son aldeanos vivos | Estado completo |
| **Military K/D** | No disponible | Como Eco K/D; la tabla de daño de SAGE está incompleta | Estado completo |

**Puertas relacionadas:** producción y edificio productor, E1 y P1-B; unidades estimadas, P1-B y P1-C; capacidad de población, P1-D.

**Estado completo** ([full_game_state_discovery.md](../../research/full_game_state_discovery.md)): CaptureAge automatizado y gRPC del juego son NO-GO; `librematch/genie` no lee nuestros builds; SAGE sirve para validar fuera de línea, no para tus partidas; la vía sostenible es un permiso.

### Propuesta priorizada
1. Un bloque «Core KPIs» con Idle TC marcado como estimado y los otros cinco como «no disponible» con su motivo, sin cifras.
2. Hacer las sesiones P1 (B, C y D): mejoran el único KPI disponible y abren las puertas de producción y capacidad.
3. Ampliar la validación de Idle TC con SAGE (descargar muestras requiere tu autorización).
4. Para los cinco restantes, gestionar el permiso de una fuente de estado completo. Sin ella no hay fecha posible.
