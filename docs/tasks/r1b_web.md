Delegado por Claude. **Plan aprobado por el usuario el 2026-12-09** (R1, segundo encargo, tras auditar R1a). Lee `AGENTS.md`, `web/` (W1: `docs/tasks/w1b_web.md` para seguridad y convenciones, que se conservan), `docs/ui_design_system.md` y `docs/design/ui_mockup.html` (referencia visual y de estructura). Modelo `gpt-6.2-sol`, esfuerzo `medium`. Rama `codex/r1b-web` (desde la rama auditada de R1a). Lanzador: `scripts/codex_preflight.py`.

## Por qué existe este encargo
El usuario probó W1 y lo juzgó "una herramienta de extracción de datos, no una plataforma de análisis competitivo": cinco tablas y ningún gráfico, mientras que el laboratorio Streamlit ya mostraba mucho más. **Que las pruebas pasen no basta: el resultado debe ser una experiencia de Gaming Analytics que un jugador quiera usar.** R1b convierte el contrato v2 (R1a) en esa experiencia. Los criterios de producto están en §Producto; los técnicos, en §Aceptación.

## Entorno (no instales nada, no hay red)
- Las dependencias ya están instaladas por Claude en `web/node_modules` del worktree, incluida **Recharts 3.11.3** (MIT; fijada y auditada). **No hay otras**: ni iconos de terceros, ni librerías de componentes, ni animación. Si necesitas otra, detente e infórmalo.
- Contrato: `api/openapi.json` (fuente de verdad). Regenera los tipos con `npm run gen:api`. Contrato v2 descrito en `docs/tasks/r1a_api.md`: `identity`, `result`, `comparison`, `economy.*`, `military.*`, `timeline`, `activity`, `findings`, `limitations`, `technical`, y `GET /api/matches/{id}/build-order` paginado.
- Pruebas: `npm run lint`, `npm run typecheck`, `npm run test:unit`, `npm run test:e2e` (Playwright con Edge, `RTSLAB_E2E_REUSE_SERVERS=1` como en W1). Las pruebas e2e usan la **API simulada** (`web/e2e/fake-api.mjs`) con una **partida ficticia** completa.
- Sin grabaciones reales ni datos privados. Todo texto de ejemplo es ficticio; no uses nombres reales de jugadores.

## Archivos que puedes crear o modificar
Solo `web/**` (excepto `package.json`/`package-lock.json`: no los toques). **Fuera de alcance:** `api/`, `src/rtslab/`, `tests/`, `docs/`, `scripts/`, locks de Python. No hay cuentas, pagos, nube ni integraciones online.
**Assets del juego: ninguno.** Ni iconos, ni emblemas, ni imágenes, ni sus nombres de archivo. Las marcas de edad (I–IV), los monogramas de civilización y los glifos de tipo de evento son **originales y geométricos**, hechos en SVG por ti. Los nombres de civilizaciones, unidades y tecnologías salen como texto de los datos.

## Producto: qué debe poder hacer un jugador
**Diseño (Frontend Design + sistema v2):** conserva los tokens (`#101317` lienzo, `#1c222b` superficie, `#2c343f` línea, `#e6edf2` texto, `#9fb0bd` atenuado, ámbar `#f0a35e` para tiempo y estructura, **Tú `#16afc0`**, **Rival `#d9505f`**, otros `#c98a0a #9887ef #2fa32f #e24d8b #8f8f16 #338ced #e76624`). Tipografías del sistema (`Palatino Linotype` para civilizaciones y títulos de página; `Bahnschrift` para datos, cifras tabulares). **Lo memorable es un solo elemento: el timeline enfrentado**, a todo el ancho. Todo lo demás, silencioso: **pocas tarjetas**, secciones separadas por espacio y ejes compartidos, sin mayúsculas de adorno, sin degradados decorativos, sin animación salvo la que responde a una acción. El color identifica jugadores, nunca "bueno/malo". Sin pantallas hechas solo de tablas: cada sección abre con un gráfico o una comparación visual; las tablas son detalle plegable.

**Evidencia sin saturar:** se conserva, pero (1) se codifica en el **trazo/estilo** (observado continuo, reconstruido punteado, estimado discontinuo, desconocido tenue), (2) hay **una leyenda fija y plegable** ("Cómo leer la evidencia") accesible desde la cabecera, (3) solo `estimated` y `unknown` muestran texto visible junto al dato; el detalle de cada dato (evidencia, nota, unidad) está en `title`/tooltip y en un `<details>` "Cómo se calculó". Invariantes: nunca una estimación como observación, nunca un dato ausente como 0 (se ve `—` con motivo), y **Idle TC es una estimación** con las limitaciones del contrato (no la llames cota inferior ni afirmes sesgo).

### Cabecera de partida (en todas las secciones)
- Identificación clara de **jugador propio y rival**: con `identity.me` conocido y duelo confirmado → "Tú" y "Rival" con sus colores; si no → "Jugador N" con los dos colores del duelo. Civilización, **rating exacto** (decisión temporal de desarrollo local; `—` si desconocido), mapa, duración, modo ("1v1 clasificatoria"), resultado ("Victoria/Derrota (inferida)" solo con `result.winner` e identidad; si no, "Resultado no determinado" con motivo).
- Si `identity.state = "unknown"`: banner discreto "No sé cuál eres" con botones "Soy Jugador N" (llama a `PUT /api/matches/{id}/identity`) y un enlace a Ajustes. Si es `manual`, un enlace "Cambiar". Nunca la palabra "verificado" ni "autenticado".
- Avisos de completitud y de versión sin validar (como en W1), una sola vez.
- **Indicación visible de procesamiento** al subir y mientras se espera (ya existe en W1; consérvala y que no desaparezca la cabecera).

### Navegación
Rutas: `/` (subir) · `/ajustes` (Profile ID local) · `/matches/[id]` Resumen · `…/economia` · `…/militar` · `…/build-order` · `…/timeline` · `…/actividad` · `…/tecnica`. Navegación persistente de secciones en la cabecera de la partida, sección activa marcada, accesible por teclado. Datos de la partida cargados una vez (layout) y compartidos.

### Secciones (qué se ve en cada una)
1. **Resumen:** (a) **timeline enfrentado** (SVG propio, ver abajo); (b) **Hallazgos** (`findings`, máx. 6 visibles, resto plegado) con su evidencia y, si la hay, su limitación; los de tipo `limitation` en un bloque aparte "Qué no se puede saber con una grabación"; (c) **Frente a frente** como barras comparativas por fila (`comparison`), con diferencia en segundos en las filas de tiempo ("N s antes"), no como tabla plana; (d) tres gráficos pequeños: aldeanos pedidos, unidades militares pedidas y casas (acumulados); (e) Idle TC por edad (barras) con sus limitaciones.
2. **Economía:** aldeanos y casas acumulados (líneas escalonadas, **dos lecturas** de `amount`: continua = "total", discontinua = "por edificio" cuando difiere); Idle TC por edad (barras agrupadas por jugador, "no alcanzada" ≠ 0, un participante cada vez si `comparable` es falso, con `issues`); mercado (compras/ventas por jugador); aviso de que son órdenes, no unidades producidas.
3. **Militar:** barras horizontales de unidades pedidas por jugador (total y extensión "por edificio" tenue); acumulado militar; mejoras ordenadas como **línea de hitos por jugador** (no tabla), con "otras tecnologías" plegado; bloque "No se puede saber desde el replay" (kills, bajas, valor del ejército, daño, housed, recursos). Aclara: unidades **pedidas**, el botón base incluye sus mejoras ("Militia" incluye Man-at-Arms…).
4. **Build order:** una columna por participante; filtros edad/tipo; casillas "Agrupar aldeanos" y "Compactar casas" (portar `group_villagers`/`group_houses` de `src/rtslab/ui/data.py`: agrupación por ventana de 60 s); **completo y paginado**: carga de la API de 200 en 200 con "Cargar más" y contador "N de total"; sin scroll interno oculto.
5. **Timeline:** el mismo timeline enfrentado a pantalla completa, con filtros (edad, tipo, "mostrar granjas y muros") y leyenda de tipos; tabla de eventos como detalle plegable.
6. **Actividad:** líneas de comandos por minuto (minutos completos), tarjetas de comandos/min por jugador (`observed`, "no es eAPM"), recuento por tipo plegado.
7. **Técnica:** procedencia (`technical`), detalle de avances de edad (espera en cola, velocidad implícita, incoherencias), sensibilidad de Idle TC; sin archivo, ruta ni SHA.

### Timeline enfrentado (SVG propio, no Recharts)
Eje de tiempo horizontal compartido; **carril del jugador propio arriba y del rival abajo** en espejo (o "Jugador 1/2" si no hay identidad); hitos de edad como marcas grandes originales (I Oscura, II Feudal, III Castillos, IV Imperial; con el segundo de llegada y la diferencia entre jugadores cuando ambos llegan); eventos como puntos por tipo (construcción, tecnología, producción, mercado, otros) y las casas como marcas finas, con colores de tipo de la paleta de `charts.py` (`#8fa3b8 #b58cd9 #59b88c #e0a526 #777f8a`); pie de tiempo en minutos; tooltip al pasar y con foco de teclado; `ResizeObserver` para adaptarse al ancho; sin librerías. Alternativa accesible: el mismo contenido como lista/tabla en un `<details>`. Debe leerse bien de 1280 a 3840 px.

### Ajustes
Formulario de Profile ID (solo dígitos) con `PUT/DELETE /api/profile`; muestra `configured` y el ID enmascarado; texto claro: "Se guarda solo en este equipo y sirve para reconocer tu participante. No verifica tu identidad."

### Adaptación al ancho
Tabla del sistema v2: columnas de bloques 1 / 2 / 3 / 4 en <1750 / ≥1750 / ≥2400 / ≥3200 px CSS; texto e iconos no crecen; ningún bloque se oculta; los timelines ocupan todo el ancho; sin scroll horizontal de página en ningún ancho (1280, 1920, 2560, 3440, 3840). Rejillas con CSS (`grid`, `@container`), no con JS.

### Estados y errores
Carga (esqueleto sin saltos), vacío con explicación, error con causa y acción ("vuelve a subir la grabación"), `409 outdated_analysis`, `404`, API caída (mensaje que dice que la API local no responde y cómo arrancarla). Gráficos con datos ausentes muestran "Sin datos: <motivo>", no ejes vacíos.

## Reutilización
`web/lib/evidence.ts`, `match-labels.ts`, el cliente `lib/api.ts`, el flujo de subida y sus pruebas, `ui/data.py` y `ui/charts.py` como especificación de series y gráficos, `docs/design/ui_mockup.html` para disposición. Elimina lo que quede muerto (tablas de W1 sustituidas).

## Aceptación
1. `lint`, `typecheck`, `test:unit` y `test:e2e` en verde; tipos generados desde `api/openapi.json`.
2. **Paridad funcional con Streamlit** (tabla en `web/PARITY.md`, ≤ 40 líneas): para cada función del laboratorio, dónde está en la web o por qué queda pendiente. Debe cubrir: cabecera/resultado/identidad, carrera de edades (en el timeline), frente a frente, militar, economía, mercado, build order con filtros y agrupación, timeline con filtros, actividad, técnica. **Pendientes aceptados:** historial y selector de partidas (R2), emblemas e iconos del juego (restricción de assets), observaciones manuales y "reanalizar" (solo laboratorio), detección de la última partida (fuera de principio).
3. **Cada gráfico tiene una línea "Qué muestra" y un estado vacío con motivo**; ninguno es solo decorativo.
4. Pruebas e2e (API simulada con partida ficticia v2 de ~40 min, dos jugadores, y variantes: sin identidad, sin edades, sin militar, no validada, final no confirmado, `409`): navegación entre las 7 secciones, selección manual de jugador, build order paginado y filtros, carga y error, leyenda de evidencia, Ajustes.
5. **Capturas** de cada sección en 1920×1080, 2560×1440, 3440×1440 y 3840×2160 (`web/e2e/screenshots.spec.ts` genera `web/test-results/screens/<ancho>/<seccion>.png`; no se versionan). Pruebas de **no desbordamiento horizontal** en esos cuatro anchos y en 1280.
6. Accesibilidad básica: foco visible, nombres accesibles, contraste AA en texto, `prefers-reduced-motion` respetado, gráficos con alternativa textual.
7. Sin assets del juego (prueba que busque `assets/` o `.png/.jpg` importados: ninguno), sin fuentes ni scripts externos, sin red desde el navegador salvo a la API local.
8. **Privacidad en pantalla y en pruebas:** ningún nombre ni ID de perfil; los textos de ejemplo son ficticios.

## Prohibido
Commits, instalar o actualizar dependencias, editar `package.json`/locks, subagentes, leer datos privados, tocar `api/` o `src/rtslab/`, assets del juego.

## Informa
Cambios por archivo, resultados de cada comando de prueba, qué hace cada sección y cómo se probó en cada ancho, `web/PARITY.md`, lo no verificado (di qué pantalla no pudiste ver), desviaciones y cualquier cosa del contrato v2 que echaste en falta.
