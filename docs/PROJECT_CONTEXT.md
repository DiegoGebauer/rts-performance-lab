# RTS Performance Lab: contexto de producto

Actualizado: 2026-12-12. Documento de traspaso entre ChatGPT, Claude Code y Codex. Estado técnico: [TECHNICAL_STATE.md](TECHNICAL_STATE.md). Prioridades: [ROADMAP.md](../ROADMAP.md). Flujo de trabajo: [agent_workflow.md](agent_workflow.md). Decisiones numeradas: [product_decisions.md](product_decisions.md).

## Visión y propósito
Entrenador personal **post-partida** para Age of Empires II: Definitive Edition: identificar errores, oportunidades y decisiones relevantes, y proponer acciones concretas para la siguiente partida. Es el destino. El alcance actual es un análisis de órdenes con un primer Coach por reglas. Hoy es un proyecto privado en fase Alpha, sin afiliación con Microsoft, World's Edge ni CaptureAge.

## Problema
- Una grabación (`.aoe2record`) guarda **comandos**, no el estado del juego: no trae recursos, bajas, población ni producción real.
- El jugador ve cifras, pero no sabe qué habría hecho mejor, en qué momento ni por qué.
- Varias métricas deseadas solo se pueden estimar o el motor actual no puede obtenerlas de forma fiable.

## Propuesta de valor y público
- Conclusiones útiles en **30–60 segundos**, con el detalle bajo demanda (Coach-first, decisión 57).
- Cada afirmación declara su evidencia: observado, reconstruido, estimado o hipótesis.
- Sin instalar nada ni conectar cuentas del juego: se sube la grabación de una partida terminada.
- Público de validación inicial: aproximadamente **800–1600 de ELO**, sin excluir otros niveles.
- Nivel de habilidad y estilo de juego son cosas distintas. No existe una única forma correcta de jugar.

## Enfoque web-first
- El producto es un **micro-SaaS web** (decisión 26): Next.js en el navegador y el motor Python detrás de una API.
- Streamlit queda como laboratorio interno, sin funciones visuales nuevas (decisión 27).
- Hoy funciona solo en **localhost**, sin cuentas, nube ni pagos.
- La **carga manual** es la vía inicial. La obtención automática de partidas exige fuentes autorizadas y no está aprobada para implementarse.

## Experiencia esperada
1. Termino una partida y subo la grabación (a futuro, llega sola desde una fuente autorizada).
2. Confirmo una vez qué participante soy.
3. En 30–60 s entiendo resultado, estrategia propia y rival, hasta tres diferencias relevantes, qué funcionó, qué revisar y uno o dos objetivos (Match Review, decisión 65).
4. Si quiero, profundizo en cada área y veo de dónde sale cada cifra.
5. A futuro: historial, errores recurrentes y entrenamiento personalizado.

## Competitive Coach
Objetivo: explicar **qué podría haber hecho mejor el jugador, cuándo y por qué**, con alternativas según civilización, mapa, matchup, nivel y estilo.

| Capacidad objetivo | Disponible hoy |
|---|---|
| Housed y producción bloqueada | No. Las órdenes no bastan para reconstruirlo |
| Producción económica y militar | Parcial: **órdenes** emitidas, inversión nominal e Idle TC estimado. No producción real |
| Evolución tecnológica | Parcial: clics y llegadas de edad, órdenes de mejoras, progresión de órdenes por línea militar y aviso de mejora no ordenada. Sin estado completado |
| Posicionamiento de torres y castillos | No. Las órdenes de construcción traen coordenadas, pero no se analizan |
| Protección y exposición de recursos | No |
| Counters y cambios de composición | Parcial y como hipótesis: composición **ordenada**, una comprobación de counter y Tech Switch experimental |
| Ataques, contraataques y oportunidades tácticas | No |
| Fortalezas, debilidades y estilo individual | No. Sin historial en la web |

El primer Coach usa **reglas verificadas e interpretables**, antes de cualquier Machine Learning (decisión 41). Visión a largo plazo en cinco dimensiones: Player, Skill, Civilization y Matchup Intelligence, y Recommendation Engine.

## Descripción frente a recomendación
No se mezclan:
- **Hecho observado:** «hiciste clic a Castle en tal minuto».
- **Diferencia descriptiva:** «hiciste clic antes que tu rival». No es por sí sola un error ni una virtud.
- **Estimación:** Idle TC, inversión nominal. Se rotulan siempre.
- **Hipótesis estratégica:** lectura de apertura, posible counter.
- **Error verificado:** exige evidencia suficiente; hoy las reglas no lo confirman.
- **Recomendación / objetivo de práctica:** acción concreta ligada a un hallazgo, sin inventar tiempos objetivo.

Nunca se atribuye la victoria o la derrota a una causa a partir de correlaciones.

## Decisiones de diseño vigentes
- **Obsidian** (decisión 76): fondo oscuro neutral gris azulado, colores de jugador y de recurso, dorado reservado, escudos de civ e iconos locales.
- **English-first** (64): terminología competitiva natural (MAA, Skirms, Drush, Fast Castle, Idle TC, Housed). El idioma vive en catálogos de mensajes. La documentación interna sigue en español.
- **Cinco pestañas** (66): Match Review · Economy · Military · Strategy · Performance. Data & Methodology queda fuera de la navegación principal sin perder información.
- Economy empieza por una tabla comparativa; los gráficos temporales muestran una métrica a la vez; Military prioriza composición, mejoras y timings ([criterios](product_acceptance_criteria.md)).
- Un dato ausente nunca se muestra como 0, y una estimación nunca como observación.
- Mensaje sobre datos ausentes: «el motor actual no puede obtenerlo de forma fiable», nunca «la grabación no permite conocerlo» (63).

## Beta privada y comercialización
- Meta tentativa: **beta web privada gratuita en febrero de 2027**.
- **Marzo de 2027** es una decisión go/no-go de lanzamiento comercial, condicionada a validación técnica, legal y de usuarios. No es un compromiso.
- Antes de la beta: privacidad y retención (incluido el rating del rival), borrado, versionado y compatibilidad.
- Validación: uso personal, luego amigos y colaboradores, después jugadores de confianza de distintos ELO. Sin encuestas públicas ni contacto con profesionales por ahora.
- El contacto con World's Edge está **pospuesto** hasta tener demo web y Coach demostrable; hay un borrador sin enviar.

## Restricciones legales, de privacidad y propiedad intelectual
Análisis completo en [licensing.md](../research/licensing.md) (no es asesoría legal).
- Las Game Content Usage Rules permiten uso personal no comercial; cobrar con contenido del juego exige un permiso que hoy no consta. **Bloquea la comercialización.**
- Catálogo (aoe2techtree y HALFON) e iconos: solo uso local y personal, nunca en Git ni distribuidos. `aocref` no declara licencia y debe sustituirse antes de comercializar.
- Sin acceso a memoria, inyección, capturas obligatorias, monitorización, credenciales de Steam/Microsoft, scraping no autorizado ni asistencia en vivo.
- gRPC descartado; CaptureAge no es fuente automatizada; sin código AGPL ni GPL incorporado.
- Las grabaciones originales solo se leen. Las subidas son entradas no confiables y el archivo subido se borra al terminar el análisis.
- Los nombres de jugadores se ven solo en localhost y se guardan solo en la base local (decisión 59); fuera de Git, logs, fixtures y servicios externos.
- Los agentes no abren grabaciones privadas sin autorización expresa para cada caso.
- El repositorio es público desde el 2026-12-14 y sigue sin licencia declarada.

## Validación de producto más reciente
**Evaluación cualitativa aportada por el usuario; no verificada automáticamente.** No se accedió a la grabación.
- Partida reciente Romans contra Lithuanians, ganada con un **MAA Rush** (no un Drush ni un Drush into MAA). Secuencia descrita por el jugador: Militia producidas en Dark Age, avance a Feudal Age y Man-at-Arms, llegada a la base enemiga con Man-at-Arms en Feudal, presión continuada con refuerzos de Man-at-Arms y, después, Skirmishers.
- Es feedback cualitativo del jugador: **no valida el Strategy Engine**. Coincide con la regla de C2b.5b de no leer las órdenes de Militia en Dark como un Drush.
- Acierto identificado: aprovechar la madera expuesta del rival. Error: perder unidades bajo el Town Center enemigo.
- Hubo algunos períodos housed, considerados poco determinantes.
- El Coach reconoció **parcialmente** la estrategia y no pudo interpretar la vulnerabilidad espacial de los recursos, el daño económico ni las pérdidas militares.
- Implicación: refuerza investigar **Spatial Intelligence, Game State Engine y Tactical Intelligence**. No aprueba su implementación.

## Decisiones pendientes
- Cómo validar S1 y el Coach con partidas reales etiquetadas.
- Spatial Intelligence: fases 0–3 experimentales, sin conectar al producto; decidir qué validar antes de llevarlo al Coach. Tactical Intelligence: fase 1 experimental ([tactical_engine.md](tactical_engine.md)); identifica entidades y grupos, pero sus señales de contacto aún no alcanzan la precisión fijada.
- Licencia de los datos del juego para uso comercial. Las bonificaciones ya se describen en el esquema 4, sin aplicarse.
- Activar el catálogo de esquema 4 como vigente.
- Viabilidad y permisos de la adquisición automática de partidas (V-R2).
- Presentación y retención del rating del rival; política de privacidad para la beta.
- Cuentas, persistencia en servidor y despliegue: sin definir para la beta.
- Modelo comercial y precio: no constan en el repositorio.
- Reconciliar el borrador para World's Edge con la decisión 59 antes de enviarlo (el borrador dice que no se guardan nombres de rivales).
