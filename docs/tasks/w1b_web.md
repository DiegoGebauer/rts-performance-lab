Delegado por Claude. **Plan aprobado por el usuario el 2026-12-09** (W1 completo). **Este encargo solo se lanza si W1-API (`docs/tasks/w1a_api.md`) supera la auditoría.** Contexto: `docs/tasks/w1_subir_y_ver.md`, `docs/web_architecture.md`, `docs/web_w0.md`, `docs/ui_design_system.md` (jerarquía, evidencia, "órdenes ≠ producido", comparabilidad de Idle TC; **solo diseño**) y `docs/design/ui_mockup.html` (boceto; datos ficticios). Lee también `AGENTS.md`.

Modelo: `gpt-6.2-sol`, esfuerzo `medium`. Misma rama y worktree que W1-API (`codex/w1-api`); la parte de la API ya aceptada está **en el índice de Git** (stage), así que tu trabajo es todo lo que aparece como cambio no preparado.

## Objetivo
La primera interfaz web, en localhost: **subir un `.aoe2record`, ver el estado del procesamiento y consultar el análisis**, con cada cifra acompañada de su clase de evidencia y los datos ausentes como "no disponible" (nunca 0). Sin cuentas, sin pagos, sin sincronización, sin gráficos (W2).

## Entorno ya preparado (no instales nada; no hay red)
- `web/` ya tiene `package.json` y `package-lock.json` con las dependencias aprobadas (Next 16.5.1, React 19.3.1, Tailwind 4.3.5 + `@tailwindcss/postcss`, TypeScript 5.9.3, ESLint 10 + `eslint-config-next`, `openapi-typescript`, `@playwright/test` 1.65.2, `clsx`, `tailwind-merge`) y `node_modules` instalados con `--ignore-scripts`. **No edites `package.json` ni el lock**; si necesitas otra dependencia, **detente e infórmalo**.
- Comandos (desde `web/`): `npm run typecheck`, `npm run lint`, `npm run build`, `npm run gen:api` (genera `web/lib/api-types.ts` desde `../api/openapi.json`; el archivo generado se versiona), `npm run test:unit` (`node --test`, con TypeScript sin transpilar: usa solo sintaxis eliminable —sin `enum` ni `namespace`—), `npm run test:e2e` (Playwright con `channel: 'msedge'`, el Edge instalado; sin descargas). Define `NEXT_TELEMETRY_DISABLED=1` en los comandos y scripts.
- Si el sandbox no te deja arrancar `next build`, un servidor local o el navegador, **no lo simules**: informa qué no pudiste ejecutar; Claude lo ejecuta en la auditoría.
- No tienes grabaciones ni acceso a `data/`. Los datos de prueba son **sintéticos**.

## Archivos que puedes crear o modificar
`web/**` salvo `package.json`/`package-lock.json`, y `run_web.bat` en la raíz. **Fuera de alcance:** `api/**` (solo lectura de `api/openapi.json`), `src/**`, `tests/`, `scripts/`, `docs/`, `.gitignore`, `requirements*.lock`. Si el contrato de la API es insuficiente, no lo cambies: infórmalo.

## Requisitos
**Tecnología:** Next.js App Router + React + TypeScript + Tailwind 4 (`@import "tailwindcss"`, tokens con `@theme`). Componentes tipo shadcn **copiados a mano** (Button, Card, Badge, Table…); sin la CLI de shadcn ni paquetes nuevos. Sin `next/font/google` ni recursos externos en tiempo de ejecución: tipografías del sistema (`Bahnschrift`, reserva `Segoe UI`; `Palatino Linotype` para marca y civilizaciones). `images.unoptimized: true` (no se usa `sharp`). Sin telemetría.

**Rutas:** `/` (subir + estado) y `/matches/[id]` (análisis). La URL del análisis se puede abrir de nuevo mientras la API conserve la partida.

**Subida:** el navegador sube **directo a la API** (`NEXT_PUBLIC_API_URL`, por defecto `http://localhost:8000`) con `multipart/form-data`, campo `file`; **nunca por rutas de Next.js ni por su Proxy** (truncaría cuerpos de más de 10 MB). Zona de arrastrar y botón accesible por teclado; un archivo a la vez. Validación previa en el cliente solo como ayuda (extensión `.aoe2record`, tamaño ≤ límite que informe la API o 25 MiB); **la autoridad es la API**. Estados visibles: `en cola → analizando → listo | falló`, consulta cada 1 s a `GET /api/jobs/{id}` con tope razonable y cancelación al salir de la página; **indicación visible de que procesa** (texto con `aria-live="polite"`, indicador animado que respete `prefers-reduced-motion`, tiempo transcurrido). Duplicado (`duplicate: true`) → ir directo al análisis.

**Errores comprensibles:** mapea cada `error.code` de la API a un mensaje claro en español con qué hacer (`too_large`, `bad_extension`, `invalid_header`, `header_too_large`, `unreadable_recording`, `analysis_timeout`, `analysis_memory`, `analysis_failed`, red caída/API no disponible). Nunca mostrar trazas ni mensajes crudos de servidor.

**Análisis (`/matches/[id]`)**, con los tipos generados desde `api/openapi.json` (no inventes campos):
1. Cabecera: modo, mapa, duración, build y **compatibilidad** (`compatibility`: si es `unvalidated`, banner con lo suprimido y por qué), **completitud** (`completeness`: una grabación incompleta o con final no verificable se anuncia **antes** de cualquier cifra, y no se presenta como partida completa).
2. Participantes con alias `Jugador N`, civilización y rating (como `Metric`).
3. Llegada a cada edad (`age_ups`); si `age_ups_status` es `none_detected`, la nota de la API y **ninguna fila inventada**.
4. Órdenes de aldeanos y casas (`production`), con la leyenda fija **"órdenes emitidas, no unidades producidas"**; por edad si existe `by_age`.
5. **Idle TC por edad** con su `comparable`/`issues` (si no es comparable, un participante cada vez con selector y sus límites, como en `docs/ui_design_system.md` §Veracidad 3) y la unidad "TC-segundos".
6. Build order resumido (con aviso si `build_order_truncated`).
7. Pie con aviso de **no afiliación** y marcador visible de atribución pendiente ("texto legal por validar").

**Evidencia (invariante):** un único componente `<Metric>` pinta cifras y textos derivados de la partida. Exige un `Metric` del contrato (`value`, `evidence`, `note`, `unit`): sin `evidence` **no hay cifra** (error de tipos y, en ejecución, "no disponible"); `value: null` → "no disponible" con el motivo (`note`) y **nunca 0 ni cadena vacía**. La lógica (clase de evidencia → texto, borde, etiqueta accesible) vive en una **función pura** (`web/lib/evidence.ts`). Estilo por trazo del borde, como en el sistema de diseño: `observado` continuo, `reconstruido` punteado, `estimado` discontinuo, `no disponible` tenue, **siempre acompañado de la palabra** (no solo color ni solo trazo).

**Diseño:** identidad de `docs/ui_design_system.md` (fondo `#101317`, superficie `#1c222b`, línea `#2c343f`, texto `#e6edf2`/`#9fb0bd`, ámbar `#f0a35e` para edades y estructura temporal, "tú" `#16afc0` y rival `#d9505f` **solo cuando el contrato los distinga**; en W1 los participantes se distinguen por alias y número, sin bando). El color nunca significa mejor/peor. **Assets:** arte propio o neutral; **ningún icono, imagen ni texto copiado del juego** (licencia comercial sin aclarar). Iconos propios en SVG mínimo o ninguno.

**Responsive** (por píxeles CSS, sin ancho máximo; margen `clamp(14px, 1.1vw, 36px)`; líneas de texto ≤ 90 caracteres): columnas de bloques 1 (< 1750 px), 2 (≥ 1750), 3 (≥ 2400), 4 (≥ 3200). Los bloques se **apilan, nunca se ocultan**; texto e iconos no cambian de tamaño con el ancho. Debe verse bien en 1920×1080, 2560×1440, ultrawide 3440×1440 y 3840×2160, y degradar a 1280×720 y 960×540. Sin desplazamiento horizontal. Accesible por teclado, foco visible, contraste AA, un solo `h1` por página, etiquetas en la zona de subida.

**`run_web.bat`:** arranca la API (`D:\…\.venv-web\Scripts\python.exe -m uvicorn api.main:app --host 127.0.0.1 --port 8000` desde la raíz del repositorio, con `PYTHONPATH=src;.`; **usa rutas relativas al `.bat`**, no rutas personales) y la web (`npm run dev` en `web/`), cada una en su ventana, y muestra la URL `http://localhost:3000`. Sin instalar nada.

## Criterios de aceptación (pruebas)
Sin grabaciones privadas, sin red externa.
1. **`web/lib/evidence.ts` + `web/lib/evidence.test.ts` (`npm run test:unit`):** sin `evidence` no se pinta cifra; `null` → "no disponible" con motivo, nunca "0"; cada clase de evidencia → texto/borde/etiqueta esperados; la unidad se muestra con el valor.
2. **Servidor de API simulado** (`web/e2e/fake-api.mjs`, Node puro, sin dependencias, CORS a `http://localhost:3000`), que reproduce el contrato de `api/openapi.json` con casos: partida completa, `awaiting_end`, versión no validada (campos suprimidos), `age_ups_status: none_detected`, errores `too_large`/`invalid_header`/`analysis_timeout`, trabajo lento.
3. **Playwright (`web/e2e/*.spec.ts`, `channel: 'msedge'`, arrancando el servidor simulado y Next):** subir → estados visibles con indicador → análisis con insignias de evidencia; archivo inválido y archivo demasiado grande → mensaje de error comprensible; cada caso del servidor simulado muestra su aviso; ninguna cifra "0" donde el contrato trae `null`.
4. **Sin desplazamiento horizontal** (`scrollWidth == clientWidth`) a 960, 1280, 1920, 2560, 3440 y 3840 px; columnas de bloques según la tabla; indicador de procesamiento visible mientras el trabajo está en curso; sin errores de consola; foco visible.
5. `npm run typecheck`, `npm run lint` y `npm run build` sin errores. `npm run gen:api` reproduce `web/lib/api-types.ts` sin diferencias.
6. Las pruebas de la API y del núcleo no cambian (no las toques).

## Autorizaciones y prohibido
Escritura solo en `web/**` (menos `package*.json`) y `run_web.bat`. Prohibido: commits, instalar o actualizar dependencias, subagentes, leer `data/`, `config.local.toml`, `research/_local/`, `.env`, usar grabaciones reales, servicios externos, tocar `api/`, `src/`, `tests/`, `docs/`, copiar assets o textos del juego, `dangerouslySetInnerHTML` con contenido de la API.

## Informa
Cambios por archivo según los criterios, pruebas ejecutadas con resultados, **lo que no pudiste ejecutar y por qué**, desviaciones y ambigüedades resueltas. Si algo exige salir de alcance, detente.

## Auditoría de Claude (después)
Diff contra esta especificación; `typecheck`, `lint`, `build`, pruebas unitarias; Playwright real contra la API verdadera (replays públicos de SAGE) y contra el servidor simulado, capturas a 1920×1080, 2560×1440, 3440×1440 y 3840×2160 (y 1280×720); revisión de accesibilidad y de que ninguna cifra sale sin evidencia.

## Reversión
Todo vive en `web/` y `run_web.bat`. Borrar la carpeta (menos `package*.json`, que ya están preparados) o revertir los commits devuelve el estado anterior; la API y el núcleo no cambian.

---

## Resultado y auditoría de Claude (2026-12-09)
**Ejecución:** Codex `gpt-6.2-sol` medium, una entrega y **una ronda de correcciones** (`docs/tasks/w1_correccion.md`, que incluyó dos arreglos puntuales de la API). Cambios solo en `web/**` (sin tocar `package*.json`), `run_web.bat` y, en la corrección, `api/adapter.py` y `api/tests/`. Veredicto: **supera los criterios de aceptación; listo para tu aprobación de integración.**

**Verificado por Claude con la API real, el servidor de producción de Next y Edge (no solo con el servidor simulado):**
| Comprobación | Resultado |
|---|---|
| `typecheck`, `lint`, `build` | sin errores |
| Pruebas unitarias web | 6/6; `gen:api` reproduce `api-types.ts` byte a byte |
| Playwright con la API simulada | 13/13 |
| Flujo real: subir una grabación pública → estados → análisis | en ~2,9 s; indicador de procesamiento visible; el mismo archivo otra vez va directo al análisis |
| Errores | archivo inválido → "La cabecera de la grabación no es válida…"; `.txt` → "Selecciona un archivo con extensión .aoe2record."; análisis inexistente → "El resultado solicitado ya no está disponible…"; grabación sin postgame → aviso "Grabación incompleta" antes de las cifras |
| Anchos 960, 1280, 1920, 2560, 3440, 3840 | sin desplazamiento horizontal; 1, 1, 2, 3, 4, 4 columnas de bloques; tamaño de letra constante (16 px); un `h1` |
| Teclado y consola | el foco llega a "Elegir archivo" con Tab; solo el error de red esperado (422 de la subida inválida) |
| Evidencia | "no disponible" donde la API trae `null`; ninguna cifra `0` para datos ausentes; duración `17:49`; modo "1v1 clasificatoria"; compatibilidad explicada una vez |

**Defectos encontrados y corregidos en la ronda:** lanzador con un objetivo de Uvicorn inexistente (`api.main:app`); nombres internos de campos en el aviso de compatibilidad; el mismo motivo repetido 10 veces; modo y duración en crudo; **rating `0` mostrado como observado** (la API lo devolvía como valor; ahora `unknown`); **Idle TC "no comparable" por tener una edad sin alcanzar** (la comparabilidad dependía del valor ausente en lugar de las incidencias).

**No verificado / límites:**
- La rama **validada** (build 188329: edades, producción, Idle TC, build order) solo se ha visto con datos simulados y el fixture sintético; **no con una grabación real de tus partidas** (necesita tu permiso).
- `run_web.bat` completo no se ejecutó: busca `.venv-web` junto a él y en el worktree no existe. Uvicorn con `--factory` sí se probó. Se verifica tras integrar.
- Los resultados ya guardados con el adaptador anterior **no se recalculan** (la firma de versión no incluye el adaptador): si se cambia el adaptador, hay que subir `CONTRACT_VERSION` o la firma. En `data/web` todavía no hay datos reales.
- Playwright se cuelga al cerrar los servidores que arranca él mismo en Windows (se usan servidores aparte con `RTSLAB_E2E_REUSE_SERVERS=1`, o se termina el árbol de procesos).
- Sin comprobación de contraste automatizada; revisión visual solamente. Dispositivos táctiles y móviles no se probaron.
- Capturas de la auditoría (grabaciones públicas de SAGE): `…\scratchpad\w1run\shots2\` (carpeta temporal fuera del repositorio).

---

## Validación con una grabación real y integración (2026-12-09)
**Autorización:** el usuario permitió validar una grabación real de build 188329 solo con Claude, sin datos para Codex y sin modificar los originales.

**Prueba:** una partida 1v1 clasificatoria de 43 min (guardado 68.9) procesada por la API local (`TestClient` con directorio temporal) y, después, subida por HTTP al API lanzada con `run_web.bat` desde el repositorio principal. Comparada con el resultado guardado y validado de esa partida (`data/app/results`, sin cambios).

| Comprobación | Resultado |
|---|---|
| Completitud y compatibilidad | "Partida completa"; catálogo `validated`; ningún campo suprimido; sin avisos |
| Duración, build, mapa, modo | iguales (duración `observed`, build `observed`, modo `reconstructed`) |
| Civilizaciones y rating | iguales; alias `Jugador N` únicamente (el rating exacto se muestra, ver decisión 46) |
| Llegadas a edad | 5 filas iguales (orden y llegada `observed`, inicio efectivo `reconstructed`) |
| Producción (órdenes de aldeano y casas) | iguales, también por edad; nota "órdenes emitidas, no unidades producidas" |
| Idle TC | 8 filas, 7 con valor (`estimated`), la restante `unknown`; comparabilidad `False` por "órdenes dirigidas a varios TC", como en el resultado previo |
| Build order | 160 filas, truncado (límite de 80 por jugador) |
| Datos sensibles y restos | ningún nombre ni ID; el original conserva su SHA-256; solo quedan `web.sqlite3` y `worker.lock` |

**Integración local:** código en el commit `36f5468` (`api/`, `web/`, `run_web.bat`, `.gitignore`, `requirements-web.lock`, `web/package-lock.json`; sin cambios en `src/rtslab`) y `0d105b3` (preflight). `web/node_modules` instalado en el repositorio principal con `npm ci --ignore-scripts` (389 paquetes, 0 vulnerabilidades). `run_web.bat` arranca la API (8000) y la web (3000), ambas respondieron; la subida de la grabación real vía HTTP con `Origin` `http://localhost:3000` terminó en `done`.

**Pruebas preexistentes que fallan** (no relacionadas con W1, decisión 43): `test_history_chart_filters_duels_and_uses_ascending_dates` y `test_global_team_selection_limits_build_columns_and_survives_navigation`.

**Pendiente en la web:** Idle TC se publica como `estimated` sin comunicar las limitaciones de la estimación. SAGE S2c (3 partidas, otro build) mostró subestimación en 6/6 casos, pero **no demuestra que siempre lo sea**: no se presenta como cota inferior (decisión 54).
