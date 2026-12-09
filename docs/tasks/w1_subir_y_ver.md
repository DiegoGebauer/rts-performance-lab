# Tarea W1: primer incremento web, subir una grabación y ver su análisis

Delegado por Claude. **Aprobación del usuario: CONCEDIDA el 2026-12-09** (especificación, dependencias de `docs/web_w0.md` §3 y su instalación). Se ejecuta en **dos encargos secuenciales**: `docs/tasks/w1a_api.md` (W1-API) y `docs/tasks/w1b_web.md` (W1-Web, solo si W1-API supera la auditoría). Estos dos son las especificaciones que recibe Codex; este documento es la visión del incremento. Las diferencias con el texto original están en ellos (p. ej. sin `pyproject.toml` por ahora; límites de seguridad detallados; sin listado global de partidas).

Modelo previsto: backend `gpt-6.2-sol` medium; frontend `gpt-6.2-sol` medium (o `gpt-6-luna` medium para componentes sencillos). Dos encargos secuenciales si el preflight lo exige: **W1-API** y **W1-Web**. Ramas `codex/w1-api` y `codex/w1-web`, desde la rama de la fase. Plan: `docs/web_architecture.md`. Lee también `AGENTS.md`, `docs/ui_design_system.md` y `docs/design/ui_mockup.html` (solo diseño).

## Objetivo
En localhost, **subir un `.aoe2record`, procesarlo con el motor existente y ver el análisis de la partida** con cada cifra acompañada de su evidencia. Sin cuentas, sin historial persistente entre sesiones, sin recomendaciones.

## Alcance del producto (W1)
Pantallas:
1. **Subir:** zona de arrastrar y botón; admite 1 archivo en W1 (la carga múltiple es W2); muestra progreso y estados `en cola`, `analizando`, `listo`, `falló` con motivo legible; indicación visible mientras procesa.
2. **Análisis de la partida (mínimo):** cabecera (modo, mapa si está validado, duración, build y compatibilidad, completitud de la grabación, aviso de "final no confirmado" cuando aplique) · participantes con alias `Jugador 1/2` y civilización · llegada a cada edad · órdenes de aldeanos y casas por edad con la distinción "órdenes ≠ producido" · **Idle TC por edad** con su comparabilidad y su evidencia · build order resumido. Cada cifra con su insignia de evidencia; un dato ausente se muestra como "no disponible", **nunca como 0**.
3. **Errores:** archivo no válido, demasiado grande, ilegible, build sin catálogo (se muestra lo observado y se oculta lo que exige catálogo, con aviso).

Fuera de alcance de W1: cuentas, perfiles, historial entre sesiones, carga múltiple, recomendaciones, comparación con otros jugadores, sincronización, PostgreSQL, despliegue, iconos del juego, análisis de equipos más allá de lo que el motor ya devuelve, cualquier cambio de `events/`, `metrics/`, `ingest/` o `knowledge/`.

## Requisitos técnicos

### W1-API (`api/`, y `pyproject.toml` en la raíz)
- FastAPI. Rutas: `POST /api/uploads`, `GET /api/jobs/{id}`, `GET /api/matches/{id}`, `GET /api/health`, `GET /api/version` (contrato en `docs/web_architecture.md` §5).
- Límite de tamaño configurable (25 MB por defecto) aplicado **al leer**, no solo por cabecera; validación estricta de la cabecera mediante el código existente; nombre de archivo ignorado.
- SHA-256 del contenido; si ya existe un análisis para ese hash y esas versiones, se devuelve sin recalcular.
- `assess()` de E1 decide si se analiza (`complete`) o se rechaza/avisa (resto) con motivo.
- Análisis en **subproceso** con tiempo máximo configurable; fallo o expiración → trabajo `failed` con motivo, sin caer la API.
- Cola: tabla `jobs` y worker en proceso aparte o hilo, con estados `queued/running/done/failed` y reintentos acotados. Sin Redis ni Celery.
- Persistencia en SQLite detrás de una interfaz de repositorio (`matches`, `jobs`), con esquema compatible con PostgreSQL. **No se escribe en `data/app/` (laboratorio)**; los datos de W1 viven en `data/web/`.
- **Privacidad:** el resultado servido y guardado **no contiene nombres ni IDs de perfil**; los jugadores salen como `Jugador N`. El archivo subido se elimina al terminar el análisis (éxito o fallo) y no se guarda el chat.
- Cada valor numérico del contrato lleva `evidence` y un `null` explícito cuando no existe. Un adaptador convierte el resultado del motor a ese contrato leyendo directamente sus tablas; **no importa `ui/data.py`** (arrastraría pandas y acopla al laboratorio). La capa de vistas sin pandas se extrae en W2.
- CORS solo a `http://localhost:3000`. Sin telemetría ni llamadas externas.
- OpenAPI exportado a `api/openapi.json` (generado, versionado).

### W1-Web (`web/`)
- Next.js (App Router) + React + TypeScript + Tailwind + componentes shadcn/ui. Los tipos del contrato se generan desde `api/openapi.json`.
- La subida va **directa a la API** (no a través del Proxy/middleware de Next.js: truncaría cuerpos de más de 10 MB).
- Diseño según `docs/ui_design_system.md`: jerarquía, colores de evidencia, "órdenes ≠ producido", comparabilidad de Idle TC. Los iconos son arte propio o ninguno; **no se usan iconos ni textos copiados del juego**.
- Un componente `<Metric>` es la única forma de pintar una cifra: exige `evidence` por tipo y muestra "no disponible" para `null`.
- Español en la interfaz; terminología competitiva en inglés.
- Accesible por teclado; contraste revisado; sin dependencias de recursos externos en tiempo de ejecución (tipografías locales).
- Pie con aviso de no afiliación y atribución de las reglas de contenido de Microsoft (texto a validar con la consulta legal; hasta entonces marcador visible).

## Dependencias nuevas (requieren tu aprobación **antes** de instalar; no se instala nada hoy)
Lista exacta, versiones fijadas, licencias y descartes: `docs/web_w0.md` §3. Resumen: Python `fastapi 0.166.0`, `uvicorn 0.56.0`, `python-multipart 0.0.34` (+ `httpx 0.29.0` en pruebas) en un `.venv-web` nuevo; Node `next 16.5.1`, `react`/`react-dom 19.3.1`, `clsx`, `tailwind-merge`, y como desarrollo `typescript 5.9.3`, Tailwind 4.3.5, ESLint, `openapi-typescript` y `@playwright/test`. Sin shadcn CLI (componentes copiados a mano).

## Criterios de aceptación (pruebas)
Sintéticas, sin grabaciones privadas, sin red.

API:
1. Subida válida → `202` con `job_id`; el trabajo termina `done` y `GET /api/matches/{id}` devuelve el contrato con `evidence` en cada valor.
2. Archivo de 0 bytes, no `.aoe2record`, cabecera truncada o más grande que el límite → error `4xx` con motivo, sin trabajo colgado y sin archivo temporal.
3. El mismo archivo subido dos veces → un solo análisis, mismo `match_id`.
4. Grabación `awaiting_end` / `end_unverified`: se informa el estado; no se presenta como partida completa.
5. Análisis que excede el tiempo máximo o falla: trabajo `failed` con motivo; la API sigue respondiendo.
6. Contrato: ningún valor sin `evidence`; ningún dato ausente como `0`; sin nombres ni IDs de perfil en la respuesta ni en la base de datos (prueba que inspecciona ambos).
7. Build sin catálogo: los campos que lo requieren llegan `null` con `unknown` y el aviso de compatibilidad.
8. El archivo subido no queda en disco al terminar.
9. Las pruebas existentes (`unittest`) siguen pasando; Pyright sin diagnósticos nuevos.

Web:
10. `<Metric>`: la función pura de evidencia se prueba con el ejecutor de Node (sin `evidence` no hay cifra; `null` → "no disponible") y se cubre en la prueba de extremo a extremo.
11. Flujo de extremo a extremo con navegador automatizado contra una API de pruebas: subir → estados → análisis visible; subida de un archivo inválido → mensaje de error.
12. Sin scroll horizontal a 1280, 1920 y 2560 px; indicador de procesamiento visible.
13. `npm run build` y comprobación de tipos sin errores; auditoría de dependencias sin vulnerabilidades críticas.

## Autorizaciones ya concedidas
Ninguna para W1 todavía. Esta especificación **no autoriza** instalar dependencias, crear infraestructura de nube, migrar código ni tocar el laboratorio Streamlit.

## Prohibido
Commits, instalar dependencias fuera de lo aprobado, subagentes, leer datos privados (`data/`, `config.local.toml`, `research/_local/`), usar grabaciones reales en pruebas, llamadas a servicios externos, modificar `events/`, `metrics/`, `ingest/` o `knowledge/`, copiar assets o textos del juego.

## Informa
Cambios por archivo según estos criterios, pruebas y resultados, lo no verificado, versiones fijadas y desviaciones.

## Auditoría de Claude (después)
Diff contra esta especificación; suite completa; revisión de privacidad (inspección de respuesta y base de datos con un replay sintético); prueba con una grabación real **por parte de Claude en tu equipo**, con permiso en ese momento y sin dar datos privados a Codex.

## Reversión
Todo vive en carpetas nuevas (`api/`, `web/`, `data/web/`, `pyproject.toml`); el núcleo no cambia. Revertir los commits o borrar las carpetas devuelve el proyecto al estado anterior. El laboratorio Streamlit no se toca.
