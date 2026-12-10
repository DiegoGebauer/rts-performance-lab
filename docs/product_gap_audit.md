# Auditoría de brecha: Streamlit → web W1 → visión de producto (2026-12-09)

> **Aprobada el 2026-12-09 con ajustes** (decisiones 50–56): Recharts en lugar de SVG propio para los gráficos convencionales; Idle TC **no** se presenta como cota inferior; rating exacto durante el desarrollo local; Profile ID local con selección manual como alternativa. Donde este texto diga lo contrario, prevalece `docs/product_decisions.md`.

**Propuesta para aprobación. No se ha implementado, delegado, instalado ni integrado nada. No se accedió a grabaciones privadas** (todo lo de aquí sale del código y de las investigaciones ya documentadas). `ROADMAP.md` no se ha tocado: este documento propone su reordenación.

Fuentes internas reutilizadas (no se repiten): `research/official_sources_matrix.md`, `research/licensing.md`, `research/competitor_analysis.md`, `docs/web_architecture.md`, `docs/ui_design_system.md`, `docs/design/ui_mockup.html`, `research/sage_s2c.md`.

## 1. Veredicto

La crítica es correcta y el diagnóstico es de **proceso, no de motor**. W1 se especificó como "subir y ver" y se auditó contra criterios de seguridad y contrato (aprobados). Nadie midió la web contra lo que ya hacía Streamlit. El resultado:

- **El motor y el resultado guardado de Streamlit ya contienen casi todo lo que el jugador necesita** (militar, tecnologías, timeline, actividad, mercado, resultado, frente a frente, historial).
- **La API de W1 expone una fracción** (participantes, edades, totales de aldeanos y casas, Idle TC y un build order truncado, de unos 15 bloques que muestra Streamlit) porque su contrato se diseñó para privacidad y seguridad, no para análisis.
- **El frontend de W1 no tiene gráficos**: son 5 tablas. Streamlit tenía 7 tipos de gráfico (carrera de edades, acumulados con dos lecturas, barras de Idle TC, barras de unidades, actividad, timeline enfrentado, puntos de historial).
- La **seguridad de W1 es reutilizable tal cual** (carga acotada, subproceso aislado, alias, SQLite). Lo que sobra es el contrato de salida y toda la capa visual.

Conclusión: no hace falta rehacer nada de la base. Hace falta un **incremento de producto en vertical** (contrato v2 + rediseño + historial) antes de cualquier otra infraestructura.

## 2. Auditoría de funcionalidades

Leyenda: ✔ existe · ◐ parcial · ✘ no existe. "Resultado guardado" = lo que el motor ya produce y `service.py` guarda en el JSON de Streamlit. "API" = `MatchAnalysis` v1 de W1.

### 2.1 Existían en Streamlit y no se trasladaron (A) o se trasladaron mal

| Funcionalidad | Streamlit | Web W1 | Resultado guardado | API v1 |
|---|---|---|---|---|
| Lista de partidas / selector | ✔ | ✘ (solo por URL con id) | ✔ | ✘ no hay endpoint de listado |
| Cabecera: resultado (victoria/derrota inferida), Tú/Rival, civs, mapa, duración | ✔ | ◐ tabla "Participantes" + 4 datos | ✔ (`my_result`, `me`) | ◐ sin resultado ni "mi jugador" |
| Carrera de edades (gráfico) | ✔ | ◐ tabla de llegadas | ✔ | ✔ llegada; **orden y inicio efectivo se envían y no se muestran** |
| Frente a frente (Δ de edades, primera orden militar, aldeanos al minuto 10, unidades, casas, comandos/min) | ✔ | ✘ | ✔ | ✘ |
| Militar: unidades por tipo, acumulado, mejoras ordenadas (matriz) | ✔ | ✘ | ✔ (`production_orders`, `research_orders`) | ✘ |
| Economía: aldeanos y casas **acumulados en el tiempo** | ✔ | ◐ totales por edad en tabla | ✔ | ◐ solo totales por edad |
| Mercado (compras/ventas) | ✔ | ✘ | ✔ (`timeline_extra`) | ✘ |
| Idle TC por edad (barras, N de TC, aviso de estimación) | ✔ | ◐ tabla; sin las limitaciones de la estimación | ✔ | ✔ (`comparable`, `issues`) |
| Build order: filtros, agrupar aldeanos/casas, una columna por jugador, completo | ✔ | ◐ lista plana, **truncada a 80 por jugador** | ✔ | ◐ truncada |
| Timeline enfrentado (hitos, edades, mercado, rendición, borrado) | ✔ | ✘ | ✔ | ✘ |
| Actividad (comandos/min, tipos de comando) | ✔ | ✘ | ✔ (`activity`, `action_counts`) | ✘ |
| Historial: tabla con filtros, civ propia/rival, resultado, Feudal en el tiempo | ✔ | ✘ | ✔ (`history_frame`) | ✘ |
| Procedencia / validación técnica | ✔ | ◐ build y versión | ✔ | ◐ |
| Emblemas de civilización e iconos de unidades/edificios | ✔ | ✘ | — | — (decisión: sin assets del juego en la web) |

### 2.2 El motor calcula, la API no expone (B)

Resultado y "mi jugador" · órdenes militares por unidad · investigaciones (todas, con `is_age_up`) · mercado, rendición, borrado, campana · comandos por minuto y por tipo · sensibilidad de Idle TC (exponente 0,8) · espera en cola y velocidad implícita de edades · series acumuladas por minuto · `played_at` · rango de rating.
*Nota:* la **web analiza en un subproceso que llama a `parse_replay` + `compute` sin `my_profile_ids` ni los eventos**; añadir estos bloques exige ampliar `analysis_child.py`, no solo el esquema.

### 2.3 La API expone, el frontend no muestra (C)

`age_ups.order_s`, `age_ups.effective_start_s`, `header.save_version`, `header.game_version`, y la separación de la evidencia por celda (hoy se muestra en todas, ver §5).

### 2.4 Nunca se implementaron (D)

Buscador de jugadores · perfil competitivo · identificación del jugador propio en la web · evolución del ELO · estadísticas por civilización y mapa · detección de partidas nuevas · comparación contra tu propia media · perfil de competencias · hallazgos y coach · explorador de civilizaciones/árbol tecnológico · matchups. **No disponibles con replays (no es un fallo de presentación):** housed, recursos, población, ejército vivo, daño, bajas.

### 2.5 Reutilizable

| Pieza | Qué se reutiliza |
|---|---|
| `ui/data.py` (523 líneas, **importa pandas, no Streamlit**) | La lógica de negocio de las vistas (`face_to_face`, `unit_distribution`, `cum_orders`, `group_villagers`, `timeline_events`, `history_frame`, `idle_comparison_issues`). Es la especificación ejecutable de lo que hay que mostrar; se **porta a una capa `views/` sin pandas** (W0 ya decidió no arrastrar pandas a la API) |
| `ui/charts.py` | Especificación de cada gráfico (series, doble lectura "total/por edificio", opacidades) |
| `docs/ui_design_system.md` + `docs/design/ui_mockup.html` | Tokens, adaptación a 1/2/3/4 columnas por ancho, timeline enfrentado, reglas de veracidad |
| `api/` (sandbox, validación, repositorio, worker) | Íntegro |
| `web/` | Cascarón, tipos generados de OpenAPI, e2e con API simulada, `Metric`/`evidence` |
| Pruebas del motor y de las vistas | Sirven de oráculo de paridad: la web debe producir las mismas cifras |

## 3. Visión de producto: qué se puede construir ya

La experiencia objetivo mezcla dos tipos de dato. Lo que depende de datos online está bloqueado por autorización (§4); **casi todo lo demás se puede construir con las grabaciones que sube el jugador**.

| Funcionalidad de la visión | Con grabaciones subidas (local, sin autorización adicional) | Requiere fuente online |
|---|---|---|
| Identificación del jugador propio | ✔ el usuario indica "soy el jugador N" en cada partida o guarda su Profile ID **en su perfil local**; la coincidencia se hace dentro del analizador y **no se consulta a ningún servicio** | no |
| Historial de partidas | ✔ las subidas, con deduplicación por hash | partidas que no hayas subido |
| Victorias/derrotas | ◐ solo 1v1 clasificatoria, **inferido** (rendición), etiquetado como tal | resultado oficial |
| Evolución del ELO | ✔ el rating del postgame de cada partida subida (observado, solo si el mapeo cuadra); curva con huecos si faltan partidas | ELO continuo, rating actual |
| Estadísticas por civilización y mapa | ✔ sobre tus partidas, con muestra mínima declarada | estadísticas globales / del rival |
| Análisis de partida (economía, militar, techs, build order, timeline) | ✔ | no |
| Comparación entre ambos jugadores | ✔ (`face_to_face`) | no |
| Comparación contra tu propia media | ✔ a partir de ~10 partidas | no |
| Buscador de jugadores por nombre/Profile ID | ✘ (no retenemos nombres ajenos por diseño) | **sí** |
| Perfil competitivo de *otros* jugadores | ✘ | **sí** |
| Detección de partidas finalizadas | ◐ **subida de carpeta iniciada por el usuario** (§4.2) | sí, para detección automática |
| Partidas en curso | ✘ **fuera de principio** | — |
| Coach, perfil de competencias | ✔ con reglas sobre métricas observadas/reconstruidas (§6) | no |
| Explorador de civilizaciones y árbol tecnológico | ◐ técnicamente sí (catálogo por build); **bloqueo comercial de contenido** (`licensing.md`) | no |

## 4. Fuentes online: viabilidad frente a autorización

No se ha hecho investigación nueva extensa. Se reutiliza `official_sources_matrix.md` y se contrastó con una búsqueda ligera sobre las cuatro referencias funcionales. Grados: [V] verificado en la sesión de esa matriz · [C] comunidad/buscador · [H] hipótesis · [A] no encontrado.

### 4.1 Referencias funcionales (qué ofrecen, no de dónde sacan los datos)
| Referencia | Qué ofrece | Qué sabemos de su fuente |
|---|---|---|
| AoE2 Insights | Perfiles, historial, estadísticas por mapa y posición, análisis de partida, nivel Pro de pago [C] | Nació sobre los datos públicos de aoe2.net; sus condiciones no se han leído. Ya registrado como "no integrar sin acuerdo" |
| AoE2 Companion | Seguimiento de partidas, victorias/derrotas, historial, seguir a jugadores con notificaciones [C] | Un hilo de foro dice que usaba aoe2.net; **no hallé su API ni licencia** |
| AoE2 Viewer | Abre una partida con un clic pegando el enlace de Insights/Companion/ageofempires.com [C] | Herramienta de escritorio de terceros |
| AoE Buddy | **No encontré información verificable** [A] | — |

Lectura: todas dependen de **datos comunitarios o de terceros**, no de una API oficial. Eso confirma la conclusión previa: la funcionalidad "tipo Insights" existe, pero su fundamento legal no es trasladable a un producto comercial nuestro sin autorización.

### 4.2 Tres niveles por funcionalidad
| Funcionalidad | Público | Técnicamente posible | Autorizado comercialmente | Decisión |
|---|---|---|---|---|
| Subir un replay propio | sí | sí | no aclarado por escrito (revisión legal antes de cobrar) | **Base del producto** |
| Descargar el replay desde Stats a mano y subirlo | con sesión del jugador | sí | flujo oficial del jugador | Se **documenta** en la web ("Cómo conseguir tu grabación") |
| Perfil/ELO/historial por API comunitaria de World's Edge | parcial [C] | sí [C] | **no hay autorización escrita** | **No usar** |
| Buscador de jugadores, partidas en curso | igual que arriba | sí [C] | no | No usar; en curso, además, fuera de principio |
| Scraping de Stats o sesión del usuario | no | sí | **no** (cláusula 3.a.vi) | Descartada |
| Sincronización automática de la carpeta | — | requiere un proceso instalado | choca con "sin instalación" | Descartada |
| **Subida de carpeta iniciada por el usuario** (selector de carpeta del navegador; calculamos el hash en el navegador, preguntamos al servidor cuáles son nuevas y subimos solo esas) | los archivos son suyos | sí, sin instalar nada; el navegador no revela rutas | **[H] encaja con los principios**: es una acción manual y puntual, sin monitorización ni proceso residente. Hay que confirmarlo con revisión legal y con tu criterio | **Propuesta**: es nuestra mejor aproximación honesta a "mis partidas aparecen solas" |

**Qué hacer con World's Edge:** mantener el borrador sin enviar, como pediste. La brecha de producto que cambia es que **el buscador y el perfil de otros jugadores dependen por completo de esa respuesta**. Recomiendo que la demostración de §7 (hito R3) sea el momento del contacto y que el producto no dependa de la respuesta hasta la beta.

## 5. Diseño web: dirección propuesta

Revisión con la skill Frontend Design. Parte del sistema ya aprobado (v2) y lo **reorienta de "tablas con evidencia" a "gráficos con hallazgos"**.

### 5.1 Plan de diseño
- **Sujeto y trabajo principal:** jugador de AoE2 (800–1600 de ELO sobre todo) que revisa una partida terminada y quiere saber **qué hacer distinto**; segundo trabajo: ver su evolución.
- **Color (tokens vigentes, sin cambios):** lienzo `#101317`, superficie `#1c222b`, línea `#2c343f`, texto `#e6edf2`, atenuado `#9fb0bd`, ámbar `#f0a35e` (tiempo y estructura), **Tú `#16afc0`**, **Rival `#d9505f`** (solo duelo confirmado). El color identifica jugador, nunca "bueno/malo".
- **Tipografía:** del sistema (`Palatino Linotype` para civilizaciones y títulos de página; `Bahnschrift` para datos, cifras tabulares). Sin fuentes incrustadas: evita licencias y carga externa. Escala 12/14/16/20/28/40.
- **Lo memorable (se gasta la audacia en un solo sitio):** el **timeline enfrentado**, a todo el ancho, con las edades como hitos y los eventos de cada jugador a un lado y otro de un eje común. Es lo que ya distinguía a la maqueta v2 y lo que ninguna referencia tiene. El resto, silencioso.
- **Escudos de edad:** el sistema usaba los del juego. **En la web se sustituyen por marcas propias** (glifos geométricos I–IV) por la restricción de assets. Idem emblemas de civilización: monograma + color neutro.
- **Evidencia sin dominar la pantalla:** hoy cada celda lleva una etiqueta. Propuesta: **la evidencia se codifica en el trazo** (continuo/punteado/discontinuo, como ya define el sistema), con una leyenda única y fija; **solo `estimated` y `unknown` llevan texto visible**. El detalle completo se ve al pasar el cursor o en "Cómo se calculó". Se mantiene el invariante (nunca estimación como observación ni ausencia como 0).

### 5.2 Pantallas y su contenido

```
Dashboard      ┌ [Subir grabaciones]  [Subir carpeta]                       Mi ELO ┐
(con historial)│ Forma reciente (V/D) · curva de ELO · por civilización · por mapa │
               │ Última partida (tarjeta con mini-timeline) · Hallazgos recurrentes │
Partida        ┌ Hero: resultado (inferido) · civs · mapa · duración · ELO propio/rango rival ┐
(resumen)      │ TIMELINE ENFRENTADO (ancho completo, hitos de edad)                         │
               │ Hallazgos (3–5)  │ Frente a frente  │ Idle TC (estimado)               │
               └ Economía · Militar · Build order · Timeline · Actividad · Coach · Técnica ┘
Coach          Perfil de competencias + hallazgos clasificados + objetivos de entrenamiento
Civilizaciones Explorador (solo cuando se resuelva el contenido; mientras tanto, interno)
```

| Pantalla | Qué muestra | Gráficos principales |
|---|---|---|
| Dashboard | Historial, victorias/derrotas, ELO propio, civs y mapas, última partida | Curva de ELO, tira de resultados, barras por civ/mapa |
| Partida | Lectura de un vistazo: quién fue más rápido, qué difirió, qué no se sabe | Timeline enfrentado, carrera de edades, frente a frente |
| Economía | Aldeanos y casas ordenados en el tiempo, mercado, Idle TC | Escalones acumulados (dos lecturas), barras por edad |
| Militar | Unidades pedidas, mejoras ordenadas, primera orden militar | Barras por unidad, matriz de mejoras, acumulado |
| Build order | Una columna por jugador, filtros, agrupación | Lista con iconos propios; completo, sin truncar |
| Actividad | Comandos por minuto | Líneas; no es eAPM |
| Coach | Hallazgos, hipótesis, alternativas, objetivos | Perfil de competencias (radar o barras) |

Responsive: se mantiene la tabla de columnas por ancho (1 / 2 / 3 / 4 columnas en <1750 / ≥1750 / ≥2400 / ≥3200 px CSS).

### 5.3 Revisión del plan frente a lo genérico
Reconozco dos riesgos de caer en el plantilla de "dashboard oscuro con acento": el fondo casi negro con un único acento ámbar y las tarjetas iguales. Lo que se cambia: (1) **jerarquía asimétrica**, con el timeline ocupando todo el ancho y no como una tarjeta más; (2) **menos tarjetas**: secciones separadas por espacio y ejes compartidos, no por cajas; (3) **dos acentos con función** (Tú/Rival) en lugar de uno decorativo; (4) cero etiquetas en mayúsculas ni etiquetas de adorno. Se conserva el fondo oscuro porque es la identidad aprobada y no se justifica otro cambio de dirección ahora.

## 6. Inteligencia del producto

El análisis deja de ser una lista de métricas y pasa a **una capa de hallazgos** que sale del motor y se muestra arriba de cada partida. Mantiene las cinco dimensiones ya documentadas (Player, Skill, Civilization, Matchup Intelligence y Recommendation Engine) y **cuatro clases de salida, nunca mezcladas**:

| Clase | Qué es | Condición para publicarla | Ejemplo hoy posible |
|---|---|---|---|
| **Hallazgo descriptivo** | Diferencia medible entre los dos jugadores o frente a tu propio historial | Evidencia observada o reconstruida; cifra y fuente visibles | "Llegaste a Feudal 41 s después que el rival" |
| **Error verificado** | Una regla del catálogo incumplida, con definición escrita y prueba | Regla validada para ese build y civilización; la ausencia solo cuenta en partidas completas | "No se ordenó *Loom* en los primeros N minutos" (ausencia de una orden observable) |
| **Hipótesis estratégica** | Una lectura posible, marcada como tal | Debe declarar qué dato la sostiene y cuál le falta | "Idle TC alto en Feudal: posible cola vacía (estimación; no se puede medir housed)" |
| **Alternativa / objetivo** | Opciones de juego y práctica propuesta | Unidades y tecnologías comprobadas contra civilización y parche; sin causalidad | "Con esta civ, la alternativa X es válida a partir de Castle" |

**Qué no hace:** no afirma causas de derrota, no compara con un "estándar universal", no usa umbrales de SAGE como benchmark para 800–1600 (SAGE es ELO 2100–2300: solo es una referencia de otro nivel). La **primera comparación fiable es contigo mismo y con el rival de esa partida**; las referencias por nivel llegan cuando haya datos propios en ese rango.

**Cuando no hay conclusión:** la vista lo dice explícitamente ("No se puede evaluar housed ni recursos con una grabación") con motivo, no con silencio.

## 7. Propuesta de desarrollo y revisión del roadmap

### 7.1 Reevaluación de prioridades
| Pieza | Antes | Ahora | Por qué |
|---|---|---|---|
| **Contrato v2 + partida completa** (paridad con Streamlit) | disperso en W2 | **R1, primero** | Es la brecha que más daña al producto y no depende de nada externo |
| Historial y perfil local (`mi jugador`, ELO propio, civ/mapa) | W3 | **R2** | Convierte la web en plataforma y no en extractor |
| Hallazgos + Coach v0 | W4 | **R3** | Es el objetivo central; se puede hacer con lo ya observado |
| W2 "privacidad" | bloque propio | **se reparte**: rating propio/rango rival y "mi jugador" en R1–R2; sin retención ya cumplido | Evita una fase sin mejoras visibles |
| E6a (corrección de `idle_tc`) | siguiente tarea técnica | **R1 solo la parte visible** (limitaciones de la estimación; **no se presenta como cota inferior**, decisión del 2026-12-09); la corrección algorítmica va **después y en paralelo**, sin bloquear | No justifica semanas antes de que haya producto |
| E2 (versionado) | prioritario | **R2/R4**: lo mínimo en el repositorio de R2 (versión de parser/esquema/catálogo en cada resultado); no más | Se adelanta lo necesario para guardar historial sin perderlo |
| E5 (compatibilidad por build) | alto | **R4**, y ya hay avisos por build | La web ya suprime campos sin catálogo validado |
| Acceso online / buscador | W5 | **bloqueado**; desbloqueo por la respuesta de Microsoft | Sin autorización no se implementa |
| Base de conocimiento de civs / explorador | posterior | **R4, interno** hasta resolver contenido | Bloqueo comercial |
| UI.3, Streamlit, E0, E4, E8 | pospuestos | sin cambios | — |

### 7.2 Hitos (calendario tentativo: hoy 9-dic-2026 → beta privada gratuita en febrero de 2027)
| Hito | Contenido | Duración orientativa | Qué ve el jugador |
|---|---|---|---|
| **R1 · Partida completa** | Contrato v2 (resultado, mi jugador, militar, techs, timeline, mercado, actividad, series) + rediseño del análisis con gráficos | 2 semanas | "Esto ya es más que Streamlit" |
| **R2 · Mi historial** | Persistencia por partida con versión; subida múltiple y de carpeta; dashboard con ELO, V/D, civ y mapa | 2 semanas | Sube 20 partidas y ve su evolución |
| **R3 · Hallazgos y Coach v0** | Capa de hallazgos, reglas verificadas, perfil de competencias, objetivos | 2 semanas | Recomendaciones interpretables con sus límites |
| **Demostración y contacto** | Con R1–R3 funcionando, **ahí** se revisa y envía el borrador a World's Edge | — | — |
| **R4 · Beta** | Privacidad y borrado, E2/E5 mínimos, explorador interno, pulido | 2 semanas | Beta privada gratuita (final de enero a febrero) |

Es ajustado pero alcanzable **si no se abren fases de infraestructura**. Riesgo principal: R3 depende de qué reglas se puedan validar; por eso empieza por el conjunto pequeño de §6.

### 7.3 Próximos encargos concretos para Codex (sin lanzar; requieren tu aprobación)
Todos con `gpt-6.2-sol` `medium`, preflight y worktree aislado, datos sintéticos, auditoría de Claude, una ronda.

| # | Encargo | Alcance | Aceptación |
|---|---|---|---|
| **R1a** | **Contrato v2 de la API** | `api/` (esquema, adaptador, `analysis_child` pasando "mi jugador" y eventos), OpenAPI. Expone: resultado inferido, jugador propio, rating propio y **rival por rango**, unidades y tecnologías militares, timeline (incluye mercado/rendición/borrado), actividad, series acumuladas con doble lectura, detalle de edades, Idle TC `estimated` con sus limitaciones, build order **completo** | Paridad numérica con `ui/data.py` sobre fixtures sintéticos; sin nombres ni IDs ajenos; límites de W1 intactos |
| **R1b** | **Análisis web con gráficos** | `web/`: layout de partida, hero, timeline enfrentado, carrera de edades, frente a frente, economía, militar, build order, actividad; evidencia en trazo + leyenda; responsive 1080p–4K | Capturas por ancho, e2e con API simulada, sin assets del juego |
| **R2a** | **Repositorio de historial** | SQLite: lista de partidas, ELO propio, V/D, agregados civ/mapa, versiones de parser/esquema/catálogo por resultado; endpoint de listado; dedupe por hash | Pruebas de migración y de no duplicado; sin cambiar resultados guardados |
| **R2b** | **Dashboard y subida múltiple/de carpeta** | `web/`: dashboard, historial, subida de varios archivos y de carpeta con hash en el navegador | e2e; no se suben archivos ya conocidos |
| **R3a** | **Motor de hallazgos v0** | `src/rtslab/recommend/` (hoy vacío): reglas declarativas, clases de §6, validación contra catálogo/build; sin ML | Cada regla con definición, prueba y test de "no aplica" |

**Decisión de dependencias (solo R1b):** gráficos. Opción A: **SVG propio sin dependencias**, control total del diseño (timeline y trazos de evidencia no son estándar en librerías) y cero licencias nuevas. Opción B: `recharts` (aplazada en W0; requiere aprobación, árbol de dependencias y licencia verificados). **Recomiendo A.**

## 8. Decisiones que necesito de ti
1. ¿Apruebas el orden **R1 → R2 → R3 → R4** y que el contacto con World's Edge se revise tras R3?
2. ¿Apruebas lanzar **R1a** (contrato v2) como primer encargo, y R1b después de su auditoría?
3. **Identificación del jugador propio:** ¿te sirve que cada partida se marque con "soy el jugador N" y que además guardes tu Profile ID en tu perfil local, con la coincidencia hecha dentro del analizador y sin ninguna consulta externa?
4. **Rating:** propongo mostrar el tuyo exacto y el del rival en un **rango de 100 puntos**. ¿De acuerdo?
5. ¿Apruebas la **subida de carpeta iniciada por el usuario** como sustituto de "se detectan solas" (revisión legal antes de cobrar)?
6. Gráficos: ¿SVG propio (recomendado) o `recharts`?
7. ¿Quieres que aplique ya la reordenación de este documento a `ROADMAP.md`, o esperas a revisarlo?
