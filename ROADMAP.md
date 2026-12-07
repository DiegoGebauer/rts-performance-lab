# Roadmap (por prioridad, sin fechas ni compromisos)

Estado: Alpha 0.1 publicada (`v0.1.0-alpha`). Alpha 0.2 (rediseño visual, iconos locales opcionales e importador) en revisión mediante Pull Request.
Leyenda de fuentes: **[actual]** posible con lo que contiene el replay hoy · **[+KB]** posible con la base de conocimiento (costes, unidades, tecnologías) · **[nueva fuente]** requiere datos que el replay no tiene (estado del juego).

## P0: antes de ampliar
1. Revisión colaborativa de arquitectura (`docs/architecture_review.md`) y del Pull Request de Alpha 0.2.
2. Integración continua mínima (pruebas sintéticas) y `pyproject.toml`.
3. Hardening pendiente de la revisión Codex: límite de tamaño al descomprimir la cabecera, análisis sobre instantánea estable del archivo, final confirmado antes de guardar métricas.

## Base de conocimiento (versionada por build)
- Civilizaciones y bonificaciones (incluye bonos de velocidad de TC, que explican esperas de cola negativas).
- Unidades (con líneas de mejora: Militia → Man-at-Arms…), edificios y tecnologías.
- Costos y tiempos de producción.
- Árboles tecnológicos y counters.
- Compatibilidad por versión del juego (`save_version`/build) con degradación explícita.
- Fuente candidata: `aoe2techtree` (MIT para el código; condicionada a licencia, procedencia y build). Id desconocido → `None`, nunca 0.

## Análisis avanzado
| Línea | Fuente |
|---|---|
| Clasificación de aperturas (Drush, MAA, Scouts, Archers, Fast Castle, otras) | [actual] + [+KB]: reglas sobre órdenes y tiempos; resultado como heurística |
| Transiciones estratégicas | [actual] + [+KB]: cambios de composición pedida y de edificios |
| Composición militar por edad | [actual] (pedida) / [+KB] (línea efectiva); la composición real viva requiere [nueva fuente] |
| Inversión económica y militar nominal | [+KB]: valor de órdenes emitidas, no gasto real |
| Uso de asedio | [actual] órdenes de asedio y de ataque; su uso real requiere [nueva fuente] |
| Housed time y frecuencia de bloqueos | [nueva fuente]; solo cotas débiles con órdenes |
| Recursos recolectados y acumulados | [nueva fuente] |
| Kills, deaths y bajas económicas | [nueva fuente] (el replay no los contiene) |
| Edificios destruidos y perdidos | [nueva fuente]; solo los borrados voluntarios son observables |
| Eficiencia de intercambios militares | [nueva fuente] (depende de kills/deaths y costes) |
Opciones de nueva fuente sin decidir: pruebas acotadas de visión computacional sobre capturas manuales o canales autorizados por los titulares; gRPC sigue descartado.

## Producto y precisión
- Corrección de timings por civilización; mejora del idle TC (cancelaciones, rechazos, modelo por edificio); persistencia unificada y esquema versionado.
- Pruebas automatizadas de interfaz y revisión visual con navegador.
- Iconos: sustituirlos por arte propio o licenciado antes de cualquier uso no personal.

## Inteligencia artificial
- Reglas estratégicas interpretables.
- Base de conocimiento y RAG.
- Dataset de partidas anotadas por jugadores experimentados.
- Agentes especializados en economía, ejército, timings y estrategia.
- Evaluación humana de las recomendaciones.
- Personalización según errores recurrentes.
Condición común: solo citar métricas con su etiqueta observado/reconstruido/estimado; ningún agente usa métricas que el replay no contiene.

## Validación del producto
- Uso personal.
- Feedback de amigos y colaboradores técnicos.
- Pruebas con jugadores de confianza de distintos niveles de ELO.
- Mejoras basadas en feedback.
- Investigación posterior con la comunidad.
- Encuestas y contacto con jugadores profesionales en una etapa más madura.

## Descartado por ahora
gRPC como dependencia; CaptureAge como fuente automatizada; estadísticas de combate sin fuente autorizada; uso comercial de los iconos del juego.
