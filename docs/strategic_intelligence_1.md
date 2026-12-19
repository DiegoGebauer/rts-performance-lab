# Strategic Intelligence 1: Discovery & Design (2026-12-19)

> **Solo diagnóstico y diseño.** No se implementó, cambió ni activó nada: ni código de producto, ni algoritmos, ni contratos, ni Capability Gates. No se accedió a grabaciones privadas; las cifras de esta página son umbrales y recuentos del código, no resultados de partidas. Los ejemplos de la sección 8 son **ilustrativos y sintéticos**.
> Inventario técnico: Codex (`gpt-6.3-astra` medium, solo lectura) con comprobación por muestreo de Claude. La parte competitiva está en `research/_private/` (no versionada, decisión del flujo del proyecto).

## 1. Resumen ejecutivo

1. **Ya tenemos la base de un entrenador estratégico.** Un clasificador determinista de apertura, transición y plan (Strategy Engine, algoritmo 5) con evidencia a favor y en contra y abstención; el Coach (Review, algoritmo 11, 20 tipos de hallazgo con veredictos `flagged / clear / insufficient / no_opportunity`); agregación longitudinal con denominadores e intervalos (Player Performance v2); hipótesis espaciales (torres adelantadas, castle drop) y un catálogo por build.
2. **Lo que falta no es más detectores sueltos, sino relacionarlos en el tiempo.** Hoy cada motor emite su señal por separado. Nadie contesta «¿lo que ordenó después es coherente con lo que parecía intentar antes?», que es lo que hace útil a un entrenador.
3. **Lo que no se puede hacer con honestidad** y debe seguir como `unknown`: ejecución, resultados de combates, recursos, población viva, housed, qué sabía el jugador del rival. Una estrategia detectada es una **intención ordenada**, no un resultado ni una causa.
4. **Anti-meta y off-meta no son detectables con nuestro historial.** Exigen una población de referencia externa (hoy no autorizada). Con el historial propio solo se puede decir «inusual **para ti**».
5. **La precisión de las etiquetas no está medida** (toda la validación es sintética). Antes de enseñarlas como fiables, y antes de una demostración pública, hace falta un banco de validación con etiquetas de expertos y métricas de abstención.
6. **Recomendación:** primer incremento = **Strategic Coherence Review** (comprobaciones deterministas de «seguimiento» sobre la hipótesis ya clasificada, aditivas al Coach, experimentales). Detalle en las secciones 10 y 11.

## 2. Inventario de inteligencia existente

| Componente | Qué aporta hoy | Reutilización |
|---|---|---|
| Strategy Engine (`strategy.py`, `strategy_rules.py`, `spatial_strategy.py`) | Apertura (Dark + hasta 600 s de Feudal), transición (420 s desde Castle) y plan (`early_aggression`, `boom`, `all_in`, `tech_switch`); reglas y umbrales versionados y por nombre; evidencia a favor y en contra con tiempo y umbral; estados `classified / mixed / ambiguous / insufficient_signals / unsupported`; `execution=not_evaluated` siempre | **Directa**: taxonomía, ventanas, abstención, trazabilidad, `features` |
| Progression y Game State (`progression.py`, `age_estimate.py`, `game_state_v2–v4.py`, `production_summary.py`) | Líneas disponibles por civ, mejoras **ordenadas** (no completadas), cantidades antes y después de cada investigación, intervalos de llegada de edad, colas y cancelaciones con cotas | Directa (progresión y clics); con adaptación (cotas y netos experimentales). **Inalcanzables con fiabilidad:** población viva, recursos, housed, bajas, producción real |
| Competitive Coach (`review.py`, `review_rules.py`, `counters.py`) | 20 tipos de hallazgo; prioridad por evidencia, magnitud acotada, relación personal, acción posible y tiempo; hasta 2 fortalezas, 3 mejoras, 4 contextos estratégicos, 2 prácticas; hipótesis con `confirmed_error=False`; mensajes por identificadores (`web/lib/messages/en.ts`) | **Directa**: contrato de hallazgos, cobertura, prioridad |
| Player Performance (`player_performance.py`, `api/performance.py`) | Agrega por modo, build, mapa, civ, apertura, civ rival; win rate con Wilson 95 %; observaciones exploratorias (≥5 por lado, ≥15 puntos) y consistentes (≥10 por lado); hábitos con ≥5 evaluables, ≥3 activaciones y ≥15 % | **Directa**; el contrato solo admite fortalezas y mejoras |
| Spatial y Tactical (`spatial*.py`, `territory.py`, `threat.py`, `exposure.py`, `military.py`, `tactical*.py`, `investment.py`) | Bases y zonas, torres y muros, ocho hipótesis espaciales con respuesta en 180 s, destinos y episodios, puntos de revisión, inversión nominal por categoría y edad | Con adaptación; sus capacidades dependen de gates cerrados (experimental) |
| Catálogo, efectos y gates (`knowledge/`, `civ_effects.py`, `declared_effects.py`, `effective_stats.py`, `combat_facts.py`) | Reglas por civ y build (esquemas 3 y 4), disponibilidad, requisitos, sustituciones, efectos declarados con procedencia | Directa para reglas del juego; combate solo nominal |
| Historial y contrato (`api/repo.py`, `api/history.py`, `api/schemas.py`) | Por partida: cabecera, edades, producción, estrategia, Review compuesto, build order, resultado inferido solo en duelo confirmado | Directa; límites de comparabilidad abajo |
| Capability Gates (`knowledge/gates.py`, `api/capabilities.py`) | Comprobaciones E1, E2, P1-B/C/D; `CHECKS` está **vacío**: ninguna capacidad habilitada | Respetar: ninguna función nueva depende de un gate cerrado |

**Señales que hoy se desaprovechan** (existen en el parser y ningún motor las relaciona):
- `BUY`/`SELL` se cuentan por recurso (`api/views.py:market_orders`), sin vincularlas a avances de edad ni a cambios de composición.
- `GUARD`, `FOLLOW`, `REPAIR`, rutas de patrulla, `STANCE`, `FORMATION`, `queued`, `GATHER_POINT.target_type`: contextualizan órdenes encadenadas y no se usan.
- Muros, investigaciones económicas, concentración de productores y cambios de composición viven dispersos en motores distintos; el contrato persistido de inversión conserva solo unidades, tecnologías y edificios.
- La **secuencia temporal combinada** (edad → producción → investigación → mercado → torres) no existe como objeto único.

## 3. Strategic Intent: qué se puede reconocer

### 3.1 Cuatro capas que no deben mezclarse

1. **Intención declarada:** lo que el jugador dice haber querido (hoy no se recoge; ver sección 6.3).
2. **Hipótesis estratégica:** la etiqueta que el motor deduce de las órdenes, con evidencia a favor y en contra y estado (`classified`, `mixed`…).
3. **Acciones registradas:** órdenes con tiempo, la única base `observed`.
4. **Resultado:** efecto real de las acciones (¿funcionó el ataque? ¿murió el ejército?). **Desconocido**: un replay no guarda estado.

Regla de oro: el Coach habla de la capa 2 apoyada en la 3 y **nunca** de la 4. Una decisión aparentemente subóptima puede ser deliberada; por eso el Coach evalúa **coherencia con la hipótesis**, no optimalidad, y presenta las alternativas plausibles.

### 3.2 Viabilidad por categoría

Máxima evidencia alcanzable para la **intención**: `estimated`. Las órdenes son `observed`; un patrón determinista sobre ellas es `reconstructed`. La abstención es posible en todas.

| Categoría | Señal disponible | Falta | Falso positivo |
|---|---|---|---|
| Opening | Líneas y edificios ordenados | Ejecución | Medio |
| Strategic transition | Cambio de clase dominante tras Castle | Motivo | Medio |
| Game plan | Secuencia global | Propósito | Alto |
| Early aggression | Inversión nominal y destinos | Contacto y daño | Alto |
| Extended Feudal | Duración en Feudal y pedidos | Si fue un retraso forzado | Alto |
| Fast Castle | Clic de edad y ausencia de militar | Cancelaciones y llegada real | Medio |
| Fast Imperial | Intervalos de edad | Referencia comparable | Alto |
| Economic boom | TC adicionales y aldeanos ordenados | Actividad económica real | Medio |
| One-TC aggression | Productores y presión | Cuántos TC existen realmente | Alto |
| All-in | Cese de aldeanos con pedidos militares sostenidos | Restricciones económicas | Alto |
| Defensive play | Muros y torres próximas a la economía | Amenaza conocida | Alto |
| Tower rush | Torres adelantadas | Construcción efectiva | Medio |
| Unique-unit strategies | Pedidos por identificador | Continuidad y cobertura | Medio |
| Tech switches | Dominancia por segmentos e investigaciones | Reemplazo efectivo | Medio |
| Counter strategies | Matchup y respuesta ordenada | Información disponible | Alto |
| Unconventional | Secuencias residuales | Distribución del meta | Muy alto |

**Extended Feudal, Fast Imperial, One-TC aggression y unconventional no tienen etiqueta dedicada.** «Unconventional» no debe ser una etiqueta: es **el residuo sin etiqueta** (`insufficient_signals`/`ambiguous`), nunca una afirmación de originalidad.

## 4. Inteligencia contextual

### 4.1 Registro de contexto de decisión (Decision Context)

Objeto derivado, solo de lectura sobre salidas existentes (patrón de `api/review.py:compose_review`), por jugador y momento de decisión:
- **Propio y rival:** civ, líneas disponibles (catálogo por build), mapa y su clase (soportada o no), modo.
- **Momento:** edad vigente (observada o estimada, con su evidencia), tiempo desde el clic de edad.
- **Composición ordenada** en la ventana y su inversión nominal (nunca gasto efectivo).
- **Estrategia previa y transición** (capa 2 de la sección 3.1).
- **Estrategia probable del rival**, solo como hipótesis propia del motor sobre sus órdenes, marcada como retrospectiva.
- **Evidencia a favor y en contra** (ya existe).

### 4.2 Horizonte de conocimiento

Qué podía saber el jugador no se puede demostrar casi nunca. Se clasifica cada dato rival usado por el Coach:

| Clase | Qué es | Cómo se redacta |
|---|---|---|
| K0 | Órdenes propias | «Ordenaste…» |
| K1 | Órdenes dirigidas a una entidad rival identificada (evidencia de interacción) | «Dirigiste una orden a un edificio rival a las…» |
| K2 | Órdenes de exploración (scout, autoscout, destinos) | «Enviaste exploración…»; no se sabe qué vio |
| K3 | Órdenes del rival y `threat_s` (retrospectiva) | «Después de que el rival ordenara…» (secuencia temporal, **no** causa ni reacción consciente) |

Regla: solo K0–K2 pueden sustentar un reproche; K3 solo puede aparecer como contexto temporal. El motor ya sigue esta línea en counters («no acredita conocimiento de la amenaza»); se formaliza y se aplica a todo hallazgo nuevo.

### 4.3 Uso de la evidencia

Cada hallazgo estratégico nuevo conserva `for`/`against` y el veredicto del Coach; una contradicción rebaja a `mixed` y el texto debe nombrarla. Sin oportunidad evaluable el veredicto es `no_opportunity` (no `clear`).

## 5. Player Pattern Intelligence

### 5.1 Qué falta hoy

Player Performance conserva solo aperturas `classified` y `mixed` y **descarta transición, plan e intervalos**. Excluye los veredictos `context` (`player_performance.py:331`; el único hoy es `counter_upgrade_late`), y por consiguiente no agrega: mejora ausente con `scope=counter_progression`, respuestas preexistentes, diferencias de edad, inversión o primera orden militar, ventajas y restricciones de civ. El motivo es sano (un contexto no es un hábito ni una fortaleza y el contrato no lo admite), pero deja fuera justo lo más estratégico.

### 5.2 Diseño: «tendencia contextual» (context tendency)

Un tipo nuevo, **distinto de hábito**, que describe *frecuencia de una elección en un contexto comparable*, sin juzgarla:
- **Unidad de análisis:** oportunidad evaluable (misma lógica `flagged + clear`), no partida. Cada partida cuenta una vez por elección; las aperturas solapadas (`mixed`) se reparten explícitamente.
- **Clave de comparabilidad:** build/catálogo, modo, clase de mapa, `RULES_VERSION` de la regla, civ propia y, si procede, línea rival. Nunca se mezclan versiones de reglas incompatibles.
- **Denominador:** partidas con oportunidad evaluable en ese contexto (no el total de partidas).
- **Umbrales:** se reutilizan los de hábitos como mínimo (≥5 evaluables, ≥3 activaciones, ≥15 %) y se añade intervalo de Wilson visible; por debajo, se informa «muestra insuficiente», no un porcentaje.
- **Lenguaje:** «Tiendes a…» (preferencia, adaptación, hábito) en lugar de «fallas en…». Se separan tres tipos: **preferencia** (frecuencia de elección), **adaptación** (la elección cambia según la línea rival ordenada) y **hábito** (el existente, con valoración).
- **Hipótesis frente a error:** una tendencia nunca se convierte en error confirmado; el único camino a «mejora» sigue siendo una regla del Coach con `flagged` y evidencia, como hoy.
- **Tendencia en el tiempo:** solo con bloques de ≥10 evaluables y fechas conocidas (reutiliza `_rule_history`).

### 5.3 Límites de comparabilidad

Versiones de reglas y catálogo distintas; identidades ausentes; parches; mapas fuera de soporte; modo; nivel del rival (el rating rival tiene política de privacidad pendiente). Cada agregado declara qué mezcla y qué excluye.

## 6. Meta, off-meta y anti-meta

### 6.1 Definiciones operativas

| Concepto | Definición | ¿Detectable con nuestro historial? |
|---|---|---|
| Meta | Elección dominante de una población en un contexto (civ, mapa, nivel, parche) | **No**: exige población externa |
| Off-meta | Elección plausible pero poco frecuente en esa población | **No** (misma razón) |
| Anti-meta | Elección deliberada para explotar el meta (p. ej. contra una civ o línea dominante) | **No**: exige población y evidencia de explotación; la intención solo se confirma por declaración |
| Adaptación | Cambio propio condicionado a la línea que el rival ordenó en la misma partida | **Sí**, como secuencia temporal (K3, sin atribuir conocimiento) |
| Experimental | Elección nueva respecto al propio historial | **Sí**, como «nuevo para ti» |
| Desconocida | El clasificador se abstiene | Sí: es una salida correcta |

**Baja frecuencia no es intención anti-meta.** Una secuencia rara puede ser un error, una improvisación o una rareza del mapa. Lo que se puede decir hoy es «inusual para ti» (frecuencia en el historial propio con denominador) y «sin etiqueta».

### 6.2 Qué exigiría una población de referencia

Recuentos por celda (civ × mapa × nivel × parche) con un mínimo de partidas por celda declarado y con intervalo de Wilson, versión de reglas aplicada a la población con la **misma** clasificación, y licencia de uso verificada. Las fuentes candidatas hoy no están autorizadas (licencia de uso sin verificar; la API comunitaria no tiene permiso escrito, `research/official_sources_matrix.md`) y el conjunto público de SAGE ya se usó para diseñar los motores, de modo que no es independiente. **Decisión pendiente del usuario** para cualquier fuente externa.

### 6.3 Plan declarado, voluntario

Opcional, tras la partida, local: «¿Qué intentabas?» con una taxonomía cerrada (las mismas etiquetas del motor + «otro» + «sin plan») y campo libre privado. Usos:
1. **Contexto del Coach:** «Indicaste X; el registro muestra Y» (coherente / diferente / no concluyente).
2. **Etiqueta de validación** (sección 7): intención declarada frente a hipótesis del motor.
3. **Anti-meta:** solo una declaración + población + relación de counter del catálogo permitiría etiquetar «anti-meta».

Cautelas: sesgo de racionalización posterior, no altera la salida del clasificador (se muestra al lado), se guarda solo local y requiere un cambio de contrato y UI (bloque aparte).

## 7. Validación científica

Principio: métodos deterministas e interpretables, pre-registrados (reglas y umbrales congelados antes de etiquetar).

1. **Precisión de clasificación estratégica:** banco de partidas etiquetadas a ciegas por ≥2 expertos con la misma taxonomía (incluida «no puedo decidir»); acuerdo (Cohen/Krippendorff) como techo realista de la precisión; por etiqueta, precisión, recall e intervalo de Wilson, y matriz de confusión; las etiquetas se parten por **jugador** (no por partida) para evitar fugas.
2. **Abstención:** cobertura (fracción etiquetada) y precisión selectiva sobre lo etiquetado; curva riesgo-cobertura variando umbrales; objetivo explícito de que la precisión de lo no abstenido sea mayor que la global.
3. **Falsos positivos del Coach:** revisión ciega por expertos de cada hallazgo (`real y útil` / `real pero trivial` / `discutible` / `incorrecto`); control nulo temporal (ventanas desplazadas, como en PI-2) y tasa de activación en partidas sintéticas «normales».
4. **Coherencia contextual:** pruebas metamórficas deterministas: invariancia ante órdenes irrelevantes, ante reordenar órdenes simultáneas independientes y ante cambiar de perspectiva; monotonicidad (añadir evidencia contraria no puede subir la confianza); la salida cambia de forma explicable al cambiar civ, edad o mapa.
5. **Cobertura:** por etiqueta, mapa, civ y modo; fracción `unsupported`/`insufficient_signals` y por qué.
6. **Utilidad de las recomendaciones:** valoración de expertos («¿se puede practicar? ¿es específica?») y, con consentimiento, seguimiento en las siguientes partidas comparables (descenso de la tendencia señalada, con la cautela de que es ruidoso y no causal).
7. **Validación independiente:** expertos ajenos al diseño de las reglas, conjunto reservado nunca usado para ajustar umbrales. Las partidas propias del usuario no se publican ni se comparten (reglas de privacidad): la revisión de expertos se hace con su autorización expresa y sobre datos que él decida ceder, o con partidas públicas con licencia.

**Machine Learning, más adelante y solo tras lo anterior:** (a) ordenar hallazgos por utilidad aprendida; (b) agrupar build orders para descubrir estrategias no catalogadas (no supervisado, para proponer reglas nuevas, no para mostrar al jugador); (c) modelos de secuencia para intención. Exigen: cientos de partidas etiquetadas por etiqueta, un conjunto reservado por jugador, línea base determinista a batir con significación, registro de utilidad con consentimiento y una población con licencia. Hasta entonces, ML solo añadiría opacidad.

## 8. Ejemplos de recomendaciones (ilustrativos, sintéticos, mensajes por identificador)

1. **Coherencia (nuevo, determinista).** *Hipótesis:* Fast Castle (clic de edad antes del umbral, sin militar en Feudal). *Seguimiento:* en los 300 s tras la llegada no hay producción militar de Castle ni segundo TC. → «Tus órdenes muestran un Fast Castle, pero el registro no contiene producción de Castle posterior; si ibas a boom, faltan TC adicionales. **Práctica:** al entrar en Castle, encola el primer edificio de producción.» Si no hay oportunidad evaluable (partida terminó): `no_opportunity`.
2. **Decisión posiblemente deliberada (contexto, no error).** Sin progresión de Skirmisher mientras el rival ordenó Archers: «Esto puede ser deliberado (p. ej. compromiso con Knights). Contexto, no un error confirmado. ¿Fue tu plan?».
3. **Tendencia contextual.** «En 7 partidas comparables (misma clase de mapa, apertura de Feudal), elegiste Fast Castle 5 veces (intervalo de Wilson visible). Es una **preferencia**, no un juicio.» Con 3 partidas: «Muestra insuficiente».
4. **Abstención.** Cese de órdenes de aldeanos con pedidos militares: «No podemos distinguir un all-in de una economía saturada; el registro no contiene recursos. Declarar tu plan mejora la revisión.»
5. **Plan declarado.** «Indicaste *tower rush*; el registro muestra 3 torres ordenadas en zona adelantada → **coherente con tu plan**. Si tuvo éxito: **desconocido** (el registro no guarda combates).»
6. **Adaptación sin atribuir conocimiento.** «Tras ordenar el rival su primera línea de lanceros, ordenaste una respuesta dentro de 180 s. No sabemos si lo viste; lo describimos como secuencia, no como reacción.»

## 9. Arquitectura evolutiva (sin romper lo existente)

```
Órdenes (parser) ──► Strategy Engine (S1, reglas v5) ─┐
Catálogo por build ─► Progression / Game State ────────┼─► Decision Context (compose, solo lectura)
Spatial / Tactical (experimental) ────────────────────┘          │
                                                                ├─► Coach: comprobaciones de coherencia (review_rules)
Historial (api/history) ─► Player Performance ─► Context Tendencies   │
Plan declarado (opcional, local) ───────────────────────────────────►┘
Población externa (futuro, con licencia y autorización) ──► Meta Reference (aparte)
```

Principios: (1) **aditivo**: nuevos tipos de hallazgo y de tendencia sin tocar algoritmos existentes ni sus versiones; (2) **identificadores**, no texto (decisión 64); (3) toda salida con `evidence` y versión; (4) lo no sustentado, `unknown`; (5) nada depende de un gate cerrado.

## 10. Matriz de viabilidad por funcionalidad

| Funcionalidad | Datos hoy | Evidencia máxima | Riesgo FP | Viabilidad | Bloque |
|---|---|---|---|---|---|
| Comprobaciones de coherencia sobre la hipótesis | Sí | `reconstructed` | Medio | **Alta** | SI-2 |
| Etiquetas Extended Feudal, Fast Imperial, One-TC | Parcial (clics, TC, productores) | `estimated` | Alto | Media, tras validar | SI-2 (solo candidatas) |
| Banco de validación y métricas de abstención | Sí (código) + etiquetas de expertos | n/a | n/a | Alta (código); etiquetas requieren decisión | SI-3 |
| Tendencias contextuales | Sí | `reconstructed` | Medio | Media-alta | SI-4 |
| Plan declarado voluntario | Requiere contrato y UI | `observed` (declaración) | Bajo | Media | SI-4 |
| Adaptación dentro de la partida | Sí (K3) | `estimated` | Alto | Media; solo como secuencia | SI-4 |
| Hipótesis ofensivas/defensivas espaciales | Sí (experimental) | `estimated` | Alto | Baja hasta abrir gates | futuro |
| Off-meta / anti-meta | Falta población | `estimated` | Muy alto | **Baja**: requiere decisión externa | futuro |
| Aprendizaje automático | Faltan etiquetas y población | n/a | n/a | Prematuro | futuro |

## 11. Próximos tres bloques y primer incremento

**Primer incremento recomendado (alto valor, bajo riesgo): SI-2 Strategic Coherence Review.** 4–6 comprobaciones de seguimiento sobre la hipótesis ya clasificada (por ejemplo: Fast Castle sin producción de Castle posterior; boom sin TC adicionales; transición declarada sin unidades de ese tipo; all-in sin estar sostenido), con los veredictos y denominadores de `Checks`, evidencia a favor/en contra y mensajes por identificador. Reutiliza S1, progresión, inversión nominal y el contrato de hallazgos; **aditivo**, experimental, sin tocar gates ni datos nuevos. Entrega al jugador lo que ningún otro motor nuestro hace hoy: relacionar la intención con la ejecución ordenada sin afirmar resultados.

1. **SI-2 Strategic Coherence Review** (descrito arriba) + etiquetas candidatas (Extended Feudal, Fast Imperial, One-TC) solo como hipótesis marcadas como tales.
2. **SI-3 Validation Harness** (banco de etiquetado a ciegas, métricas de precisión, abstención y falsos positivos, pruebas metamórficas; protocolo para expertos). Requiere decisión del usuario sobre las etiquetas y las partidas; sin él, solo el código con fixtures sintéticos. Es la condición para retirar «experimental» de la demostración.
3. **SI-4 Pattern Intelligence + plan declarado:** tendencias contextuales con denominadores y el plan declarado local (contrato y UI mínimos).

**Demostración pública:** mostrar la honestidad como diferenciador (evidencia a favor y en contra, abstención visible, «qué no puede saber el registro»), con las etiquetas marcadas experimentales hasta SI-3. No mostrar cifras derivadas de partidas propias.

## 12. Mejoras propuestas a las skills (no aplicadas)

- `aoe2-strategy-analyst`: añadir las cuatro capas de la sección 3.1, la regla «decisión aparentemente subóptima ≠ error», el residuo en lugar de «unconventional», y el horizonte de conocimiento K0–K3; enlazar la lista de señales desaprovechadas.
- `aoe2-competitive-coach`: tendencia contextual frente a hábito (tres tipos, denominador de oportunidad evaluable, lenguaje «tiendes a»), y la regla de no reproche con K3.
- `aoe2-data-validation`: protocolo de etiquetado a ciegas, acuerdo entre expertos como techo, métricas de abstención y partición por jugador.
- `aoe2-replay-analytics`: catálogo de comandos poco usados y su valor estratégico potencial.
- `aoe2-domain-expert`: relaciones de counter y de «nuevo para ti» como consulta del catálogo, nunca como memoria.

## 13. Limitaciones y lo no comprobado

Inventario por lectura estática de código y documentación; sin ejecutar pruebas, sin grabaciones, sin medir la precisión real, sin comprobar cobertura de catálogos locales. Referencias competitivas: ver el informe privado. Todo diseño de esta página es una **propuesta pendiente de tu aprobación**.
