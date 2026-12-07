# Fase 2B: revisión UX, incidencias y análisis militar (diseño; 2026-12-06)

Solo diseño y diagnóstico: no se tocó el parser, ni el motor, ni se instaló nada. Los datos de diagnóstico salen de las 11 partidas ya analizadas (`data/app/results`).
Grados: **[V]** verificado en nuestros datos · **[H]** hipótesis · **[R]** regla del juego recordada, no verificada contra un replay.

## 1. Skill de frontend
`frontend-design@claude-plugins-official` **ya está instalado** (`installed_plugins.json`, marketplace oficial `anthropics/claude-plugins-official`). No hay nada que instalar ni que tocar en configuración global.
Alcance: orienta decisiones de estética (tipografía, paleta, composición) al construir interfaces; está pensado para HTML/CSS/React. Con Streamlit solo aplica a: CSS inyectado, paleta del tema, jerarquía y espaciado. No cambia el stack. Se invocará al implementar la Alpha 0.2, no antes.

## 2. Reorganización del dashboard (Streamlit)
Selector de partida arriba, siempre visible; el resto en 8 pestañas. Principio: **comparar Tú vs Rival** en cada vista (color fijo: Tú dorado, Rival azul-gris) y mostrar la etiqueta de evidencia en cada tarjeta.

| Pestaña | Contenido | Gráficos / comparaciones |
|---|---|---|
| 1. Resumen | Duración, mapa, resultado inferido, civs; 4-5 tarjetas: llegada a Feudal/Castillos/Imperial (Tú vs Rival, diferencia en s), idle TC estimado, aldeanos pedidos a los 10 min, inversión militar nominal; panel "calidad de datos" (usable, final confirmado, estimado vs observado) | Barras agrupadas de llegada a edades; indicador de ventaja |
| 2. Economía | Aldeanos pedidos acumulados en el tiempo, tecnologías eco (Loom, Carretilla, Arado…) con su minuto, idle TC por edad, mercado (compras/ventas), gasto nominal eco | Líneas acumuladas Tú/Rival; barras idle por edad en orden cronológico |
| 3. Militar | Composición pedida por edad (apilado), inversión nominal acumulada, primeras unidades por edificio, mejoras de herrería y de línea, órdenes de ataque (attack-move) | Líneas de inversión; apilado; **tarjetas bloqueadas** "Bajas, K/D, recursos destruidos: no disponibles en el replay" con su motivo |
| 4. Build order | Dos columnas (Tú / Rival), aldeanos colapsados en rangos ("aldeanos 1-14"), casas en una marca compacta | Tabla; filtros por tipo |
| 5. Timeline estratégico | Carriles por jugador (edades, edificios clave, mejoras, mercado, rendición); casas como marcas pequeñas, no como filas | Gráfico de carriles con tiempo en el eje |
| 6. Actividad y comandos | Comandos/min por minuto (curva), por tipo, huecos sin órdenes >30 s | Línea Tú/Rival; barras por tipo |
| 7. Historial y evolución | Tabla de partidas con filtros (civ, rival, mapa); tendencias: llegada a Feudal, idle TC por edad, aldeanos a los 10 min | Líneas por partida; avisa de que con n<20 no hay tendencia fiable |
| 8. Validación técnica | Comparación con tus observaciones, procedencia (versiones de parser/refdata/KB), parámetros del estimador, valores en crudo (incluidas esperas negativas) | Tablas |

Reglas: estimaciones siempre 🟠 y con rango (n^1.0 y n^0.8); métrica inexistente = "—"; el panel militar de combate se muestra bloqueado, no vacío ni en 0.

## 3. Diagnóstico de incidencias
| # | Incidencia | Causa | Dónde está el fallo | Corrección propuesta |
|---|---|---|---|---|
| 1 | Esperas de cola negativas en avances del rival | **[V]** 3 casos de 11 partidas, todos del rival: −5.2 s (velocidad implícita 1.042), −2.3 s (1.014) y −0.8 s (1.005). El cálculo `inicio efectivo = llegada − duración nominal` supone 130/160/190 s. Una espera negativa significa que la edad llegó **antes** que el nominal. Causas: **[H]** bono de civ que acelera el TC (compatible con una civilización con bono de velocidad de TC; no verificado), y **[H]** granularidad del reloj del mensaje de chat (±1-2 s explicaría −0.8 y quizá −2.3) | Hecho de modelo (`age_ups` en `metrics.py`), no de la UI | No ocultar. UI: mostrar "sin espera" y marcar "más rápido que el nominal (¿bono de civ?)", conservando el valor crudo en Validación. Motor (Alpha 0.2, documentado): tabla de velocidad por civ en la KB y tolerancia explícita de reloj. Efecto colateral **[V por lectura del código]**: con `eff < t − 1 s` la resincronización no se aplica y el modelo sobrestima ~5 s de TC ocupado en ese avance |
| 2 | Edades en orden incorrecto | **[V]** `age_ups` devuelve filas ordenadas por `(jugador, nombre)`, es decir alfabético: Castle, Feudal, Imperial. La tabla de la UI las muestra tal cual. El gráfico de barras de idle TC probablemente reordena alfabéticamente al ser categorías de texto **[H, no comprobado en navegador]** | UI (ordenar por `AGES`); el orden del motor es solo presentación | Ordenar por índice de edad en tablas y fijar `sort` explícito en el gráfico (Altair/vega) |
| 3 | Mejoras de unidades bajo identificadores base (Militia) | **[V]** El comando de cola lleva el id del **botón base** (74 Militia, 4 Archer, 38 Knight, 93 Spearman, 7 Skirmisher, 1370 Steppe Lancer…). Nunca aparece Man-at-Arms ni Long Swordsman como unidad entrenada, pero sí como **tecnología** (`Man-at-Arms` 11 veces, `Long Swordsman` 4, `Pikeman` 3, `Crossbowman` 3, `Light Cavalry` 1…). 186 "Militia" pedidos son en realidad la línea de infantería en su nivel vigente en ese momento | Hecho del formato (el juego guarda el botón, no la unidad resultante) **[H]** que el reemplazo es automático al completar la tecnología **[R]** | KB con `linea → [nivel, tecnología que lo habilita]` y resolución temporal: unidad efectiva en t = nivel más alto cuya tecnología se **pidió** antes de t (+ duración nominal). Mostrar "Infantería (Militia→…)" con marca de estimado. Cuidado: los bonos y mejoras únicos de civ cambian la línea |
| 4 | Casas fuera del timeline | **[V]** Decisión mía en `ui/app.py`: lista `skip = ("House","Farm","Palisade","Wall","Gate")` para reducir ruido (16-33 casas y 15-85 granjas por jugador y partida). No es un fallo del motor: las casas están en `build_order` | UI | Casas relevantes para población: mostrarlas como marcas compactas (y contador "casas hasta minuto X"); granjas y muros opcionales. Esto se conecta con *housed* (no observable), solo como contexto |
| 5 | Nombres mezclados español/inglés | **[V]** Interfaz en español; nombres de juego (Dark Age, Castle Age, unidades, mapas, civs) en inglés porque vienen de `aocref` (inglés); columnas con guiones bajos (`Espera_cola_s`) | UI + KB | Capa de nombres `knowledge/names`: `id → nombre_en, nombre_es`, idioma configurable, respaldo en inglés. Etiquetas de columnas desde un diccionario, no desde nombres de variable. Los nombres en español se tomarán de una fuente verificable (cliente en español), no de memoria |

## 4. Análisis militar y económico: matriz de viabilidad
Clases: **O** observable · **R** reconstruible (determinista, con KB) · **E** estimable (con supuestos) · **N** no disponible en el replay · **X** solo con otra fuente (motor/pantalla).
Hecho clave **[V]**: el cuerpo del replay solo contiene comandos (en las 11 partidas: MOVE, ORDER, DE_QUEUE, GATHER_POINT, BUILD, SPECIAL, DE_TRANSFORM, RESEARCH, DELETE, SELL/BUY, DE_ATTACK_MOVE, STANCE…) y el postgame no trae estadísticas (Fase 1E). Los `object_ids` de `ORDER`/`DELETE` son instancias sin tipo asociado en el archivo, así que no se sabe qué unidad se mandó o se borró.

| Indicador | Clase | Qué se puede decir | Qué no |
|---|---|---|---|
| Kills / deaths / K-D | **N** (X) | Nada medible: el combate lo resuelve el motor | No inventar; ni estimar por presencia de órdenes de ataque |
| Villager kills / losses | **N** (X) | Solo aldeanos *pedidos* (O) | No bajas |
| Army investment (ordenado) | **R** | Σ (cantidad × coste base de la KB) de unidades militares pedidas, por edad y acumulado. Es **valor nominal de órdenes emitidas** | No es gasto real: sin descuentos de civ, rechazos ni cancelaciones |
| Army value (vivo) | **N** | Solo cota superior (acumulado pedido) | Sin bajas no hay valor vivo |
| Resources killed / lost | **N** (X) | — | — |
| Trade efficiency | **N** | Solo con kills/deaths | — |
| Rendimiento por tipo de unidad | **N** (rendimiento) / **R** (composición) | Composición ordenada y cuándo; mejoras investigadas | Daño, supervivencia, eficiencia: no |
| Coste económico (aldeanos, tecnologías eco, edificios) | **R/E** | Σ coste de órdenes de aldeano, investigación y construcción | Edificio colocado ≠ construido; muros y reparaciones |
| Costes militares (unidades, tecnologías militares, edificios militares) | **R/E** | Ídem, separado de eco | — |
| Recursos efectivamente gastados | **E** | El juego descuenta al encolar **[R]**, así que gasto ≈ coste de órdenes *aceptadas*. Las rechazadas no gastan y no se ven; las canceladas se reembolsan (0 cancelaciones vistas) | Cifra exacta |
| Unidades producidas | **E** | Modelo de cola por edificio (como idle TC): tiempos de entrenamiento + orden. Con error acumulado | Producción real: no se ve |
| Atribución de bajas | **N** | — | Quién mató a quién: no existe |
| Mercado (BUY/SELL) | **O** (cantidad de operaciones) / **E** (recursos) | Nº de operaciones y tipo de recurso (`resource_id`) | El precio varía con la oferta: sin saldo exacto |
| Primer ataque / agresividad | **E** | Primer `DE_ATTACK_MOVE`, nº de órdenes de ataque (proxy, no ataque real) | Resultado del ataque |

**Cuatro conceptos que la UI no debe mezclar:**
1. *Recursos de órdenes emitidas*: Σ KB sobre todas las órdenes (R).
2. *Recursos efectivamente gastados*: subconjunto aceptado (E, no observable).
3. *Valor nominal de unidades*: coste de lista sin descuentos de civ ni mejoras de coste (R, aproximación).
4. *Unidades producidas / bajas reales / atribución*: no observables; solo estimación de producción (E) y nada de bajas.

Dependencias abiertas: descuentos y bonos de civ sobre coste y velocidad (en la KB, no hechos hoy); costes cambian con parches (por eso la KB se versiona por build).

## 5. Base de conocimiento versionada de unidades y costos
**Hallazgo [V]:** el dataset actual (`aocref`, id 33315) trae solo **nombres** de civs, objetos, tecnologías y mapas; **no trae costes ni tiempos**. Hay que añadir la KB.

**Estructura propuesta** (`src/rtslab/knowledge/data/<build>/`, JSON legible, un archivo por tipo):
- `units.json`: `id, name_en, name_es?, line, level, class (infantería/arquero/caballería/asedio/naval/monje/eco), cost{food,wood,gold,stone}, train_s, pop, trained_in[buildings], upgraded_by tech_id`.
- `techs.json`: `id, name, cost, research_s, researched_in, age_required, effect (resumen)`.
- `buildings.json`: `id, cost, build_s`.
- `civs.json`: bonos que afectan coste/velocidad de TC y producción (solo los modelados, con `tested: false` por defecto).
- `meta.json`: `game_build` (p. ej. 101.103.57257.0), `save_version`, `source`, `source_license`, `extracted_at`, `sha256` del contenido, `coverage`.

**Reglas:** cada entrada con `source` y `verified` (comprobada contra el juego o no); un id sin entrada → coste `None` (nunca 0) y la métrica queda "incompleta"; si el replay es de otro build, se avisa y se degrada la métrica; la KB nunca se reescribe en silencio (cambio = nueva versión).
**Fuente candidata:** `aoe2techtree` (MIT, verificado en la Fase 1A vía GitHub API) y/o los datos del propio juego; hay que verificar que su build coincide. El texto íntegro de las reglas de contenido de Microsoft sigue sin leerse (`licensing.md`): uso personal OK, comercial pendiente.
**Cobertura mínima inicial [V]:** los 25 ids de unidades y 42 tecnologías que aparecen en las 11 partidas, más los edificios de `build_order` (≈25 nombres). Prueba de cobertura: ningún id usado en las partidas sin entrada.
**Validación:** 10 costes y 5 tiempos contrastados a mano con el juego antes de marcar `verified`.

## 6. Futuro multiagente (sin implementar)
La KB y las métricas tipadas (con `evidence` y `class`) son el contrato: un agente de coaching solo debería citar métricas con su etiqueta O/R/E y nunca crear cifras N. Un agente económico, uno militar y uno de timings consumirían las mismas tablas JSON y la KB. Se evaluará después de tener la Alpha 0.2 estable.

## 7. Plan acotado Alpha 0.2
Orden de entrega (cada paso con prueba):
1. **UI sin tocar el motor** (corrige incidencias 2, 4, 5): ordenar edades, casas como marcas, capa de nombres/etiquetas, esperas negativas mostradas como "sin espera (más rápido que el nominal)" con el crudo en Validación. Reorganización a 8 pestañas con comparación Tú/Rival y gráficos.
2. **KB v0** (units/techs/buildings para los ids vistos), con prueba de cobertura y validación manual de 10 costes.
3. **Métricas R nuevas** en un módulo aparte (no se modifican `idle_tc` ni `age_ups`): inversión nominal por categoría y edad, composición ordenada, mejoras de línea por tecnología (incidencia 3), `kb_version` en cada resultado.
4. **Corrección documentada del motor** (incidencia 1): tolerancia de reloj y velocidad de civ del TC; regresión contra las 3 partidas con esperas negativas y la partida de validación (MAE 34.2 s no debe empeorar).
5. Pruebas, README y registro de limitaciones.
Fuera de alcance: kills/K-D/trade (N), producción real, visión por computador, agentes, LLM/RAG.

## 8. No verificado
- El bono de civ que explicaría las esperas negativas; el orden alfabético del gráfico en el navegador; que los nombres en español de la KB coincidan con el cliente en español.
- Que el juego descuente recursos al encolar y reembolse al cancelar (regla recordada).
- Que el reemplazo Militia→Man-at-Arms sea automático en el botón de cola.
- Costes y tiempos de la KB: no se ha cargado ninguno todavía.
