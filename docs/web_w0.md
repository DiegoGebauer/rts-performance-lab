# W0: comprobación acotada de versiones, compatibilidad, dependencias y estructura (2026-12-09)

**Aprobada el 2026-12-09; instalada ese día (ver §8).** Todo lo de abajo viene de consultas de solo lectura a los registros públicos (npm, PyPI) y a OSV, sin datos tuyos, y de la documentación vigente de FastAPI, Next.js y Tailwind. Contexto: `docs/web_architecture.md`, `docs/tasks/w1_subir_y_ver.md`.

Entorno de partida: Node 26.13.1, npm 11.20.0, Python 3.13.15 (`.venv` del laboratorio con Streamlit, pandas 3.1.2, pyarrow, starlette 1.10.0, anyio, click, h11 ya presentes).

## 1. Qué se verificó y con qué grado
| Comprobación | Resultado | Grado |
|---|---|---|
| Versión estable actual, licencia, `engines`, *peer dependencies* y avisos de obsolescencia de cada candidata | tabla §3 | verificado (registro) |
| Avisos de vulnerabilidades (OSV) para las **versiones exactas** propuestas | **sin avisos** en las 29 consultadas (20 npm, 9 PyPI), a 2026-12-09 | verificado; no cubre vulnerabilidades aún no publicadas |
| Compatibilidad Node 26 con `next`, `eslint`, `@playwright/test` | `engines` lo admiten (`next >=20.9`, `eslint ^20.19 \|\| ^22.13 \|\| >=24`, `playwright >=20`) | verificado por metadatos; **no ejecutado** |
| Compatibilidad Python 3.13 con `fastapi`, `uvicorn`, `python-multipart`, `pydantic`, `httpx` | todas `requires_python >=3.10/3.11` | verificado por metadatos; no ejecutado |
| Instalación de Tailwind 4 con Next | `tailwindcss` + `@tailwindcss/postcss`, un `postcss.config.mjs` y `@import "tailwindcss"`; sin `tailwind.config` | verificado en la documentación |
| Subidas en FastAPI | `UploadFile` exige `python-multipart` | verificado en la documentación |
| Proxy de Next.js con cuerpos grandes | trunca en silencio por encima de 10 MB (`proxyClientMaxBodySize`) | verificado en la documentación |
| **No verificado** | árbol completo de dependencias transitivas y sus licencias (exige un *lock*); `npm audit` sobre un *lock* real; scripts de instalación de cada paquete; comportamiento real en Windows | se resuelve al instalar, con tu autorización |

## 2. Hallazgos que cambian decisiones
1. **TypeScript: no usar la última (7.0.2).** `eslint-config-next` exige `typescript >=4.8.4 <6.1.0` y `openapi-typescript` exige `^5.x`. **Fijar 5.9.3** (última 5.x).
2. **No se usará la CLI de shadcn.** Trae decenas de dependencias propias (entre ellas `undici`, `socks`, `execa`, `open`, `@dotenvx/dotenvx`) y descarga código al ejecutarla. Los componentes de shadcn son archivos pequeños: se **copian a mano** (Button, Card, Badge, Table…) con sus fuentes bajo MIT, sin la CLI.
3. **`fastapi 0.166.0` exige `opentelemetry-api`** (solo la API, sin exportadores; depende de `typing-extensions`). Es una dependencia nueva que no esperábamos. Se acepta y se registra en el *lock*; no se activa telemetría.
4. **Reutilizar `ui/data.py` desde la API arrastraría pandas y numpy** (ya instalados en el laboratorio, no en el núcleo). Cambio respecto al borrador: el adaptador de W1 **no importa `ui/data.py`**; lee directamente las tablas del resultado del motor. La capa de vistas sin pandas se extrae en W2 (ver `docs/web_architecture.md` §6, ya ajustado). Así `api/` depende solo de `rtslab` y no de Streamlit ni pandas.
5. **Aislamiento de entornos.** `starlette 1.10.0` ya está en `.venv` (lo trae Streamlit) y cumple `fastapi >=1.6.0`, pero conviene **no mezclar**: un entorno nuevo `.venv-web` para la API, con `rtslab` instalado en modo editable. El núcleo sigue probándose en `.venv`. Mantiene el laboratorio y el preflight de Codex intactos.
6. **Pruebas de navegador sin descargas:** `@playwright/test` puede usar el Edge ya instalado (`channel: 'msedge'`) y evitar la descarga de navegadores.
7. **Vitest/jsdom/Testing Library se aplazan a W2.** Vitest exige además `vite`. La lógica de evidencia de `<Metric>` va en una función pura que se prueba con el ejecutor de pruebas de Node y se cubre en la prueba de extremo a extremo.

## 3. Dependencias estrictamente necesarias para W1 (versiones fijadas)
### Python (entorno nuevo `.venv-web`)
| Paquete | Versión | Licencia | Propósito |
|---|---|---|---|
| fastapi | 0.166.0 | MIT | API HTTP, validación, OpenAPI |
| uvicorn | 0.56.0 | BSD-3 | Servidor ASGI en localhost (**sin** extras `[standard]`) |
| python-multipart | 0.0.34 | Apache-2.0 | Recibir subidas de archivos |
| *transitivas nuevas esperadas* | pydantic 2.14.4, pydantic-core 2.50.5, annotated-types 0.8.0, typing-inspection 0.4.5, annotated-doc 0.0.7, opentelemetry-api 1.46.1 | MIT / Apache-2.0 | Modelos y esquema del contrato |
| **dev:** httpx | 0.29.0 | BSD-3 | Cliente de pruebas de la API (+ httpcore 1.0.9, certifi 2026.11.20 [MPL-2.0], idna 3.21) |

Núcleo `rtslab` (sin cambios): `mgz 1.8.51`, `aocref 2.0.42`, `construct 2.8.16`, `tabulate 0.10.0`. Sin SQLAlchemy ni Alembic en W1: SQLite con la biblioteca estándar detrás de una interfaz de repositorio; se evalúan al llegar PostgreSQL (W3).

### Node (carpeta `web/`, gestor npm, versiones exactas, `package-lock.json` versionado)
| Paquete | Versión | Licencia | Propósito |
|---|---|---|---|
| next | 16.5.1 | MIT | Framework web (App Router) |
| react / react-dom | 19.3.1 | MIT | Interfaz |
| clsx | 2.1.1 | MIT | Composición de clases |
| tailwind-merge | 3.7.3 | MIT | Resolver conflictos de clases de Tailwind |
| **dev:** typescript | **5.9.3** | Apache-2.0 | Tipos (línea 5.x por compatibilidad de *peers*) |
| **dev:** @types/node 26.6.11, @types/react 19.3.3, @types/react-dom 19.3.0 | — | MIT | Tipos |
| **dev:** tailwindcss + @tailwindcss/postcss | 4.3.5 | MIT | Estilos (con `postcss` que ya trae Next) |
| **dev:** eslint 10.16.0 + eslint-config-next 16.5.1 | — | MIT | Calidad de código |
| **dev:** openapi-typescript | 7.13.0 | MIT | Tipos TS generados desde `api/openapi.json` (contrato) |
| **dev:** @playwright/test | 1.65.2 | Apache-2.0 | Prueba de extremo a extremo (usa Edge instalado) |

**Total: 3 dependencias Python de producción (+1 de pruebas) y 5 de Node de producción (+8 de desarrollo).**

### Aplazadas o descartadas (con motivo)
| Paquete | Decisión |
|---|---|
| shadcn (CLI) | **Descartada**: árbol grande y ejecuta código; componentes copiados a mano |
| radix-ui / @radix-ui/* | Aplazada: se añade **por componente** (Dialog, Tooltip…) cuando haga falta, no el metapaquete |
| class-variance-authority | Aplazada: una tabla de variantes en TS basta para W1 |
| lucide-react | Aplazada: iconos propios en SVG; sin iconos del juego |
| recharts | Aplazada a W2 (W1 no tiene gráficos); decisión Vega-Lite/Recharts allí |
| vitest, jsdom, @testing-library/react | Aplazadas a W2 |
| tw-animate-css | No necesaria |
| TypeScript 7.x | **Rechazada** (incompatible con los *peers* de ESLint config y openapi-typescript) |
| uvicorn[standard] | No necesaria en Windows/localhost |
| Redis, Celery, SQLAlchemy, Alembic | No necesarias en W1 |

## 4. Licencias
Todas las propuestas son MIT, Apache-2.0 o BSD-3, salvo `certifi` (MPL-2.0, solo en pruebas; no se redistribuye). **Falta revisar las transitivas con el *lock* real**, junto con el aviso de atribución exigido. No hay copyleft fuerte (AGPL/GPL) entre las propuestas.

## 5. Estructura del proyecto
```
rts-performance-lab/
  pyproject.toml          paquete `rtslab` instalable (núcleo: mgz, aocref, construct, tabulate)
  requirements-web.lock   pines exactos de la API (patrón actual de *.lock)
  src/rtslab/             núcleo (sin cambios de comportamiento)
  api/                    FastAPI: main, rutas, esquemas, repositorio, worker; openapi.json generado
  web/                    Next.js: app/, components/, lib/ (Metric, tokens), package.json + lock
  data/web/               datos de W1 (ignorada por Git, denegada a Codex como `data/`)
  run_web.bat             lanza api (8000), web (3000) y worker
```
- `api/` importa `rtslab`; `rtslab` **no** importa `api/` ni `web/`. Streamlit sigue en `src/rtslab/ui/`, congelado.
- Las pruebas del núcleo siguen con `unittest` en `.venv`. Las de la API con `unittest` y `httpx` en `.venv-web`. Las de la web con `@playwright/test`.
- Para Codex: el preflight tendría que ampliar la comprobación a `.venv-web` y `web/node_modules` (lectura) y exigir que **no haya red** al instalar; las instalaciones las hago yo con tu autorización, no Codex.

## 6. Política de instalación propuesta (aplicar solo tras tu aprobación)
1. Revisión previa por paquete: procedencia, scripts de instalación, mantenimiento.
2. Python: `pip install` con versiones exactas en `.venv-web`, generar `requirements-web.lock`, `pip check`, consulta OSV al *lock* completo.
3. Node: `npm install --ignore-scripts --save-exact`; luego `npm ci --ignore-scripts`; `npm audit` sobre el *lock*; revisar a mano los paquetes que **necesiten** scripts (p. ej. el binario nativo de SWC de Next) y autorizarlos uno a uno.
4. Sin `-y` ni opciones que omitan confirmaciones. Sin ejecutar nada en el sandbox de Codex.
5. Si el árbol transitivo real revela licencias, avisos o paquetes inesperados, se detiene y se informa.

## 7. Qué necesito que apruebes
1. Las listas de §3 (versiones y propósitos) y la exclusión de §3 "aplazadas o descartadas".
2. Crear `.venv-web` y la carpeta `web/`, y ejecutar la política de §6.
3. El ajuste del adaptador de W1 (sin `ui/data.py`, sin pandas) y el cambio de nombre/ubicación del archivo de datos `data/web/`.

## 8. Resultado de la instalación (2026-12-09)
Instalación según §6, en el worktree de Codex (rama `codex/w1-api`; nada nuevo en el repositorio principal salvo el entorno ignorado `.venv-web`). El laboratorio (`.venv`) no se tocó.

**Python (`.venv-web`, `requirements-web.lock`, 22 paquetes):** pines exactos de §3; transitivas reales = las previstas (+ `anyio 4.16.0`, `h11 0.16.0`, `click 8.5.1`, `starlette 1.10.0`, `typing-extensions 4.16.0`). `pip check`: sin conflictos. **OSV: ningún aviso en los 22.** Licencias: MIT, BSD-3, Apache-2.0, PSF-2.0, MPL-2.0 (`certifi`) y **`aocref` sin licencia declarada** (ya conocido: bloqueo comercial de `refdata`, `docs/web_architecture.md` §6). `aocref` y `mgz` (y `construct` en su versión fija) no publican rueda en PyPI para esos pines: pip reutilizó la rueda `py3-none-any` **construida localmente desde el código fuente y guardada en su caché** cuando se montó el laboratorio (mismos pines y mismo origen; no se volvió a construir). El resto se instaló solo con ruedas binarias.

**Node (`web/package-lock.json`):** `npm install --ignore-scripts --save-exact`; **ningún paquete declara scripts de instalación**; 472 entradas en el lock (390 instaladas en Windows; el resto, binarios de otras plataformas opcionales). `npm audit`: **0 vulnerabilidades**. Versiones instaladas = las de §3. `next 16.5.1`, `tsc 5.9.3`, `eslint 10.16.0`, `playwright 1.65.2`, `openapi-typescript 7.13.0` arrancan. `npm ci --dry-run` coherente con el lock.

**Licencias (análisis del lock): sin copyleft fuerte en lo propio; tres avisos a registrar para el despliegue (no bloquean localhost):**
| Paquete | Licencia | Dónde | Acción |
|---|---|---|---|
| `@img/sharp-win32-x64` (opcional de `next`, para optimizar imágenes) | Apache-2.0 **AND LGPL-3.0-or-later** (incluye libvips) | producción (opcional) | No se usa (`images.unoptimized: true`). Antes de desplegar: evitar instalarlo o cumplir la LGPL (aviso y sustituibilidad) |
| `lightningcss` (+ binario) y `axe-core` | MPL-2.0 (copyleft de archivo) | solo desarrollo | Sin redistribución; no afecta al producto |
| `caniuse-lite` | CC-BY-4.0 (datos) | producción de `next`/`browserslist` | Aviso de atribución si se redistribuye |
Menores: `argparse` (Python-2.0), `minimatch`/`graceful-fs` (BlueOak-1.0.0), `tslib` (0BSD): permisivas.

**No verificado:** vulnerabilidades aún no publicadas; el comportamiento en CI o en otros sistemas operativos; que el binario nativo de SWC funcione dentro del sandbox de Codex (si no, `next build` lo ejecuta Claude).

