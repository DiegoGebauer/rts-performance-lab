# Glosario competitivo AoE2 (consulta: 2026-12-06)

Regla de lectura: **las herramientas no comparten definiciones** y casi ninguna publica su fórmula. Cada afirmación lleva su grado: **[V]** verificada en una fuente primaria que leí; **[S]** dicha por una búsqueda/fragmento sin leer la página completa; **[C]** uso comunitario general, sin fuente concreta leída; **[?]** no verificado.

## Fuentes leídas
- CaptureAge: [FAQ](https://captureage.com/cade/docs/cade-latest/faq), [Scoreboard](https://captureage.com/cade/docs/cade-latest/scoreboard), [Dashboard](https://captureage.com/cade/docs/cade-latest/dashboard), [Eficiencia](https://captureage.com/cade/docs/cade-latest/pie-chart), [Pro](https://captureage.com/cade/docs/cade-latest/pro), [Changelog](https://captureage.com/cade/updates) (1.2.3, 1.3.0, 1.4.13, 1.25.0, 1.26.0). Los hilos de sugerencias en captureage.nolt.io devolvieron 403: solo conozco su contenido por fragmentos de búsqueda [S].
- [AoE2 Insights Pro](https://www.aoe2insights.com/premium/): describe métricas sin fórmula.
- [Guild Order, replay review framework](https://guildorder.com/games/aoe2/wiki/replay-review-framework) y [foro oficial, "Idle TC timer in game"](https://forums.ageofempires.com/t/idle-tc-timer-in-game/209398) (2022): uso comunitario.
- No se consultó AoEZone/Reddit ni contenido de pros con la profundidad pedida; los conceptos marcados [C] son los afectados.

## Idle TC: matriz de inclusión (lo que más importa)
Definición **verificada** de CaptureAge: no publica una fórmula. Se sabe [V] que es un **contador agregado** (suma segundos-TC: con 2 TC ociosos sube al doble del tiempo real), que cuenta desde el inicio de la partida si CaptureAge estaba conectado (1.2.3) y que se muestra junto al *housed* en el Resumen (1.25.0/1.26.0).

| Situación | CaptureAge | AoE2 Insights | Nuestro estimador (parser) | Nota |
|---|---|---|---|---|
| TC sin cola ni investigación | Cuenta [?] (es el caso base) | [?] | Cuenta | |
| Bloqueado por población (pop cap) | [?] No hay doc; el cambio 1.26.0 solo trata *housed*, no idle | [?] | Cuenta como idle si la cola emitida se agotó; el bloqueo real **no se ve** | Puede ser lo que explica la diferencia con lo observado |
| Falta de recursos para encolar | [?] | [?] | No lo ve (solo órdenes) | |
| Cola detenida por pop/recursos | [?] | [?] | No lo ve | |
| Investigando tecnología (Telar, Carretilla) | [?] | [?] | Cuenta como ocupado | |
| Subiendo de edad | [?] | "TC idle until Feudal/Castle" [V] sugiere que se mide por edad | Ocupado (130/160/190 s) | |
| Cancelación de cola | [?] | [?] | No identificado el comando; sobreestima | |
| Varios TC | Suma agregada [V] | [?] | Suma por TC | Comparar con TC únicos |
| Ocio intencional (Feudal rápido, civ con restricción) | **No lo distingue** [S] (petición en nolt) | [?] | No lo distingue | Lectura errónea frecuente |

Qué hacer: mirar el tooltip detallado del dashboard (opción "Show detailed help tooltips", Casting) para obtener el texto oficial. Es el siguiente dato barato y es **manual**.

## Housed time
- **Casos distintos:** (a) población = capacidad (*pop capped*), (b) incapaz de producir por eso, (c) casa construida tarde.
- CaptureAge [V]: añadió un temporizador *housed* (1.25.0) y en 1.26.0 corrigió que "un edificio investigando una tecnología mientras la población está al límite **ya no cuenta como housed**". Esto implica que su *housed* se evalúa **a nivel de edificio** (producción detenida por el tope), no solo población ≥ capacidad. También, desde 1.2.3, el jugador se marca "housed / popped" en el marcador.
- Conclusión: **housed ≠ población en el tope.** Definición operativa recomendada: tiempo en que un edificio de producción tiene unidad en cola pendiente y no avanza porque `population + en entrenamiento ≥ max_pop`. Requiere estado real (colas, población): no observable en los comandos (confirmado en nuestro análisis de la Fase 1B). Con gRPC sería derivable (ver `future_state_reconstruction.md`).

## Glosario (16 conceptos)
Formato: EN / ES · definición comunitaria · definición operativa · cómo lo miden · datos · parser actual / gRPC · utilidad · límites.

1. **Idle TC / TC ocioso.** Tiempo en que el TC no produce [C]. Operativa: Σ por TC de intervalos con cola vacía, ver matriz. CaptureAge: contador agregado [V]; Insights: acumulado por edad [V, sin fórmula]. Datos: cola por TC. Parser: **estimado** (error medio observado 34 s/edad en una partida; no concluyente). gRPC: derivable. Útil: indicador nº 1 de macro temprano (Guild Order: bajo 30 s hasta Feudal es aceptable, sobre 90 s es "toda la partida" [V, opinión de guía]). Límites: ver matriz; ocio intencional.
2. **Idle Eco / Idle Villagers / aldeanos ociosos.** Aldeanos sin tarea [V en CaptureAge: contador de ociosos y acumulado agregado, FAQ; Insights lo grafica]. Operativa: Σ de tiempo-aldeano sin acción útil. CaptureAge distingue además Idle/Moving/Building/Gathering/Working en *Worker efficiency* (1.3.0, Pro) [V]. Parser: **no viable**. gRPC: derivable (semántica de `state` sin documentar). Límites: caminar no es idle pero tampoco es productivo.
3. **Housed Time / Population Block / bloqueo de población.** Ver sección arriba. Parser: no viable de forma fiable. gRPC: derivable.
4. **Floating Resources / recursos flotantes.** Recursos sin gastar. Insights: "stockpile sin gastar en cada punto; float = ejército sin construir" [V]. Operativa común: food+wood+gold+stone en un instante o por encima de un umbral (el umbral lo fija la herramienta [?]). Datos: stock por tiempo. Parser: no (solo gasto emitido). gRPC: directo. Límites: ahorro intencional (para Castillo, mercado).
5. **Idle Production / producción ociosa.** Edificios militares/económicos sin cola. CaptureAge: "eficiencia" por edificio (rayado = inactivo) [V]; Insights: edificios de producción activos [V]. Parser: estimable solo con órdenes; gRPC: derivable.
6. **Effective APM / APM efectivo.** CaptureAge **geAPM** [V]: frecuencia de comandos que cambian el estado del juego, en minutos de juego (ordenar, encolar, auto-granja, alianza), excluye selección y cámara; separado en economía/militar. Parser: **directo** (comandos del cuerpo), aunque la lista exacta de comandos "efectivos" debe fijarse y puede no coincidir. Límites: spam de comandos inflan; no mide calidad.
7. **Age-up Timing / tiempo de subida de edad.** Momento de clic y de llegada. Operativa: orden (observada), inicio efectivo (reconstruido) y llegada (mensaje de chat observado), ya validadas en 68.9. CaptureAge muestra la edad y su progreso [V]. Límite: el clic ≠ inicio efectivo si había cola.
8. **Build Order Execution / ejecución del build order.** Desviación entre lo previsto y lo ejecutado (orden, tiempos, reparto de aldeanos) [C]. Parser: **directo** para órdenes; el reparto de aldeanos por recurso no. Útil: coaching. Límite: un build distinto no es un error.
9. **Villager Lead / ventaja de aldeanos.** Diferencia de aldeanos (o población económica) entre jugadores en un instante [C]. CaptureAge: recuento de unidades económicas [V]. Parser: **aproximada** con órdenes de aldeano (sin muertes ni cola real). gRPC: directo.
10. **Economic Damage / daño económico.** Valor de aldeanos/edificios económicos destruidos en incursiones [C, sin fuente concreta leída]. Operativa: Σ coste de bajas económicas del rival. gRPC: derivable con `EntityKilled` + `master_id`. Parser: no.
11. **Army Value / valor del ejército.** Coste de las unidades militares vivas. CaptureAge muestra "military value aggregate" [V]; en el modelo existe `build_value_current_units` [V en `model.rs`, semántica sin confirmar]. Parser: no (solo órdenes emitidas). gRPC: directo/derivable.
12. **Cost Efficiency / eficiencia de coste.** Recursos destruidos del rival ÷ recursos perdidos [C]. Datos: `kills`, `kill_value`, pérdidas propias. Atribución del daño no disponible como evento. Límites: ignora economía de reposición y posiciones.
13. **Map Control / control del mapa.** Presencia/visibilidad sobre recursos y zonas [C; CaptureAge cuenta recursos restantes en el mapa (1.25.0) [V]]. Operativa: no estandarizada [?]. Parser: no. gRPC: posiciones disponibles (`world_x/y`), niebla y `unified_visible_map`; la métrica se diseñaría.
14. **Power Spikes / picos de poder.** Momentos en que una composición/tecnología da ventaja (tecnología de edad, unidad única, mejora clave) [C]. Operativa: eventos de tecnología + composición. Parser: tecnologías pedidas; gRPC: completadas.
15. **Tech Switches / cambio de composición.** Cambiar la composición para contrarrestar la del rival [C]. Operativa: variación de proporciones de la composición entre ventanas. Parser: composición emitida; gRPC: efectiva.
16. **Overcommitment / sobrecompromiso.** Gastar demasiado en una opción (ataque, edificios, ejército) en detrimento de macro o defensa [C]. No hay definición operativa estándar [?]; se podría aproximar con ratio ejército/economía y recursos gastados antes de una pérdida.

## Conceptos adicionales útiles (sin ampliar el alcance)
- **Productive Worker Time / Worker efficiency (WE):** CaptureAge 1.3.0 y 1.4.13 [V]; reparte el tiempo de aldeano en Idle/Moving/Building/Gathering/Working y da WE de último minuto (Pro).
- **Resources collected:** `food_total…gold_total` [V en `model.rs`]; CaptureAge gráfica totales y tecnologías [V].
- **TC "up-time" / Feudal-Castle click:** Insights usa "TC idle until Feudal/Castle" [V]; es distinto a idle total.
- **Banked resources y time housed como indicadores de coaching:** Insights los califica con otros cuatro (TC idle, idle villagers, eficiencia de aldeanos) y los compara con jugadores de similar elo [V].
- **Pop-capped en investigación:** distinción de CaptureAge 1.26.0 [V].

## Cautelas
- Nada de esto es oficial de Microsoft. Las definiciones de CaptureAge pueden cambiar entre versiones del cliente (ver changelog); anotar la versión usada al comparar.
- Los umbrales de la guía de Guild Order son opinión, no estándar.
- Pendiente (manual, sin coste): leer los tooltips del dashboard de CaptureAge para Idle TC y Housed; es la fuente más cercana a una definición oficial.

---

# English-first: terminología del producto (2026-12-10)

Decisión del usuario: el producto comercial usa **inglés como idioma principal**; el español queda como opción futura. Las reglas analíticas emiten **identificadores** (`opening.drush`, `finding.idle_tc_high`…), no frases. Cada idioma es un catálogo de mensajes aparte, de modo que cambiar de idioma no toca ninguna regla.

**Fuentes y grado.** Liquipedia (`liquipedia.net/ageofempires/Glossary`) rechazó la lectura (403, 2026-12-10) y no se reintentó. Los términos se apoyan en el uso público y habitual de casters y jugadores (T90, TheViper, Hera, The Survivalist, Spirit of the Law) y en las fuentes ya leídas arriba. Llevan grado **[C]** hasta contrastarlos con una página concreta. No se descargaron vídeos ni transcripciones. Las definiciones son **originales**.

| Término (UI, EN) | ES (futuro) | Definición original | Cuándo lo usa el motor (regla) |
|---|---|---|---|
| **Drush** | Drush | Militia rush in the Dark Age, clicked up to Feudal right after | ≥3 Militia orders before the Feudal click |
| **MAA** | Hombres de armas | Men-at-Arms: upgraded Militia, usually a Feudal opening | Militia-line orders **and** a Man-at-Arms research order; otherwise "Militia line" |
| **Militia line** | Línea de milicia | Militia and its upgrades, when the upgrade is not confirmed | Default label for Militia button orders |
| **Scouts** | Scouts | Scout Cavalry opening or raid in Feudal | Dominant class in the first 4 min of Feudal |
| **Archers** | Arqueros | Archer opening (Feudal) | Idem |
| **Skirms** | Escaramuzadores | Skirmishers; cheap anti-archer trash unit | Idem |
| **Spears** | Lanceros | Spearmen; anti-cavalry trash unit | Idem |
| **Trush** | Torres | Tower rush | ≥2 tower build orders early in Feudal |
| **Fast Castle (FC)** | Fast Castle | Skipping Feudal army to reach Castle Age early | Castle click < 3:00 after Feudal arrival with no military orders in between |
| **Boom** | Boom | Prioritising villagers and extra TCs over army | ≥2 extra TC orders soon after Castle arrival (threshold to calibrate) |
| **All-in** | All-in | Committing economy to army, villager production stops | Military orders keep going while villager orders stop for ≥ N min (to calibrate) |
| **Age-up timing** | Momento de subida | When you clicked and when you arrived in an age | Observed click and arrival |
| **Idle TC** | TC ocioso | Time a Town Center produced nothing | Estimated queue gap (always labelled *estimated*) |
| **Housed** | Bloqueado por población | Production stopped because population hit the cap | Our current engine cannot obtain it reliably |
| **Floating resources** | Recursos flotantes | Unspent stockpile above what the plan needs | Our current engine cannot obtain it reliably |
| **Power spike** | Pico de poder | Moment a tech or unit makes an army clearly stronger | Key tech orders (e.g. Crossbowman, Bloodlines) |
| **Tech switch** | Cambio de composición | Changing the main unit line to answer the opponent | Change of dominant class between segments |
| **Eco upgrades** | Mejoras económicas | Wheelbarrow, Double-Bit Axe, Horse Collar and similar | Research orders by tech ID |
| **Nominal investment** | Inversión nominal | Catalog cost of what you ordered, not what you spent | Economy engine (proposal) |

Reglas de estilo para la UI en inglés: frases cortas en segunda persona («You clicked Feudal 40 s later than your opponent»), abreviaturas competitivas en vez de nombres largos (MAA, FC, Skirms), tiempos redondeados a 5 s salvo en Data & Methodology, y ninguna precisión que el dato no tenga.
