# Arquitectura web: propuesta de transición (2026-12-09)

**Propuesta para aprobación. No se ha instalado, migrado ni creado nada.** Decisión de producto del 2026-12-09: micro-SaaS web de entrenamiento personalizado para AoE2, sin instalación, sin acceso a memoria, sin inyección, sin capturas, sin monitorización del equipo, sin credenciales de Steam/Microsoft, sin asistencia en vivo, con análisis posterior a la partida. Cuadro legal y de fuentes: `research/official_sources_matrix.md`. Estado de datos y fases: `docs/plan_motor_datos.md`, `ROADMAP.md`.

## 1. Qué cambia respecto al plan anterior
| Antes (escritorio) | Ahora (web) |
|---|---|
| El historial se llena solo vigilando la carpeta de replays (E4) | **Contradice los principios** (proceso en el equipo del usuario, instalación). La entrada es **la carga manual** (varios archivos a la vez, arrastrar una carpeta) y, en el futuro, sincronización **autorizada** si Microsoft/World's Edge la concede |
| Resultados en JSON locales + índice SQLite derivado | Persistencia detrás de una interfaz (repositorio); SQLite en localhost, PostgreSQL cuando haya perfiles |
| Streamlit como producto | Streamlit queda como **laboratorio interno**; el producto es la web |
| Se guardan nombres reales de jugadores en el resultado | Se guardan en local los nombres visibles; **los identificadores ajenos, solo como HMAC** (ver §4.6) |

La meta funcional "termino una partida y aparece sola" se **reformula** como: "subo la partida (o varias) y el análisis aparece en segundos". Si en el futuro hay un mecanismo oficial de autorización, la sincronización se enchufa al mismo canal de ingesta.

## 2. Candidatas evaluadas
| Pieza | Papel | Valoración | Riesgo / matiz |
|---|---|---|---|
| **Next.js + React + TypeScript** | Frontend | Adecuado: SSR, rutas, ecosistema, buena base para un SaaS. Node 26 y npm 11 ya están en el equipo | El Proxy/middleware de Next.js **almacena el cuerpo de la petición en memoria y lo trunca en silencio por encima de 10 MB** (documentación actual): **la subida de replays no debe pasar por él**; el navegador sube directo a la API o la ruta se excluye |
| **Tailwind + shadcn/ui** | Componentes y estilo | Adecuado: shadcn copia componentes al repo (sin dependencia de caja negra) y se adapta a nuestro sistema de diseño (`docs/ui_design_system.md`) | Versiones de Tailwind/shadcn: fijar en el spike W0 tras comprobar compatibilidad |
| **FastAPI + Python** | API | **Muy adecuado**: el motor es Python; se importa tal cual. OpenAPI automático (contrato para TypeScript). `UploadFile` recibe archivos y exige el paquete `python-multipart` (documentación actual) | Dependencias nuevas (FastAPI, Uvicorn, `python-multipart`): **requieren tu aprobación** |
| **PostgreSQL** | Persistencia futura | Adecuado para perfiles, historial y cola de trabajos | **No hace falta en W1.** Instalar un servidor local es coste sin valor hasta W3. El esquema se diseña compatible con Postgres desde el principio |
| **Procesamiento independiente** | Worker | Imprescindible: parsear un binario no confiable no puede vivir dentro del proceso web | Ver §4 |
| **Catálogo versionado y motor de recomendaciones desacoplados** | Núcleo | Ya hay base (catálogo por build inmutable; backlog del coach) | El catálogo actual deriva de archivos del juego: **bloqueo comercial** (ver §7) |

**Recomendación:** adoptar el conjunto propuesto con una sola salvedad de orden: **SQLite en localhost (W1–W2) y PostgreSQL en W3**, sin infraestructura de nube hasta la beta.

## 3. Arquitectura objetivo
```mermaid
flowchart LR
  B["Navegador"] -->|"Next.js (React, TS)"| W["web/ (UI)"]
  B -->|"POST /api/uploads (directo)"| A["api/ FastAPI"]
  W -->|"GET /api/..."| A
  A --> Q[("jobs + matches (SQLite → Postgres)")]
  A -->|"encola"| K["worker (proceso aparte)"]
  K -->|"subproceso con límites"| C["núcleo rtslab: ingest · events · metrics · knowledge"]
  C --> Q
  Q --> A
  A -.->|"futuro"| R["motor de recomendaciones"]
  A -.->|"futuro, si se autoriza"| S["proveedor de metadatos / sincronización"]
```

### Estructura de repositorio propuesta (monorepo, sin mover el motor)
```
src/rtslab/            núcleo actual (se mantiene; se instala en editable con pyproject)
api/                   FastAPI: rutas, esquemas, repositorio, worker
web/                   Next.js: app, componentes, tokens del sistema de diseño
src/rtslab/ui/         Streamlit: laboratorio, congelado
```
El núcleo **no importa** `api/` ni `web/`. Un `pyproject.toml` (ya previsto en el roadmap P0) hace instalable `rtslab`.

## 4. Procesamiento seguro de grabaciones subidas
Un `.aoe2record` subido es una **entrada no confiable** de un tercero.
1. **Recepción:** límite de tamaño (propuesta 25 MB; los de SAGE miden 1,8–6,7 MB), comprobación de que empieza como una cabecera válida (el motor ya valida longitud y descompresión de la cabecera), sin confiar en nombre ni tipo MIME.
2. **Identidad:** SHA-256 del contenido → deduplicación; reenviar el mismo archivo devuelve el análisis existente.
3. **Completitud (E1):** `assess()` clasifica `complete | awaiting_end | end_unverified | unreadable`; solo `complete` se analiza por defecto, el resto se muestra con motivo.
4. **Análisis en subproceso** con tiempo y memoria acotados (el parseo ya consumió la fila entera de un postgame desconocido; un archivo hostil o corrupto no debe bloquear la API).
5. **Resultado y versiones (E2):** se guarda el resultado con la versión del motor, parser, esquema y catálogo.
6. **Privacidad (estado del código a 2026-12-15):** la base local guarda los nombres visibles de los participantes; de los identificadores ajenos, solo un HMAC con sal local; el texto del chat no se guarda (se usa para las llegadas de edad); el archivo subido se borra al terminar de procesarlo. **Pendiente antes de compartir el producto:** borrado por partida y revisar si los nombres de rivales deben persistirse.
7. **Cola:** en W1 un hilo/proceso local con tabla `jobs` (estados `queued/running/done/failed`, reintentos acotados); más adelante el mismo contrato con un worker independiente y la propia base de datos como cola. Sin Redis ni Celery.

## 5. Contrato de la API (primer incremento)
| Método y ruta | Función |
|---|---|
| `POST /api/uploads` (multipart; uno o varios archivos) | Valida, guarda temporal, crea trabajos. Devuelve `202` con `job_id` y, si el hash ya existe, el `match_id` existente |
| `GET /api/jobs/{id}` | Estado: `queued/running/done/failed`, motivo legible, `match_id` |
| `GET /api/matches/{id}` | Análisis de la partida (contrato v1, ver abajo) |
| `GET /api/matches` | Lista de partidas del navegador/sesión (en W1 sin cuentas) |
| `GET /api/health`, `GET /api/version` | Versiones de API, motor, esquema y catálogo |

**Contrato de evidencia (invariante, no negociable):** ningún valor numérico sale de la API sin su clase de evidencia. Forma propuesta en el esquema: `{"value": number|null, "evidence": "observed"|"reconstructed"|"estimated"|"unknown", "note": string|null}`. **Un dato ausente es `value: null` con `unknown`, nunca `0`.** En el frontend, el tipo de TypeScript hace imposible pintar la cifra sin su insignia. El OpenAPI de FastAPI genera esos tipos.

## 6. Estrategia de reutilización
| Módulo actual | Destino | Cómo |
|---|---|---|
| `events/`, `ingest/` (incl. E1), `metrics/`, `duel.py` | **Núcleo, sin cambios de comportamiento** | Se importan desde `api/` y el worker. Cualquier cambio de algoritmo sigue exigiendo validación y aprobación |
| `knowledge/` (catálogo por build, `overrides`, `catalog.diff`) | **Núcleo versionado** | El catálogo sigue siendo la única fuente de costes; se añade la matriz de compatibilidad por build (E5). **Bloqueo comercial:** ver §7 |
| `knowledge/refdata.py` (nombres vía `aocref`, sin licencia, dataset de otra versión) | **Reemplazar antes de cualquier uso comercial** | Nombres propios curados |
| `service.py` | **Se parte:** `analyze` (puro: bytes o ruta → resultado) se queda en el núcleo; el guardado y el trabajo pasan al repositorio/worker | Sin reescribir el cálculo |
| `storage/results.py`, `storage/store.py` | **Se sustituye por el repositorio** (E3 reevaluado, §9). Los JSON de `data/` se siguen leyendo en el laboratorio | Sin migración masiva |
| `ui/data.py` (501 líneas; **no importa Streamlit**, pero sí pandas) | **Fuente de la capa de vistas**: se extrae a `rtslab/views/` **sin pandas** (agrupación de órdenes, etiquetas, comparabilidad de idle TC, comparación cara a cara) y la API lo sirve ya resuelto | Se hace en W2, con sus pruebas actuales como red. **En W1 la API no lo importa** (arrastraría pandas; ver `docs/web_w0.md`) |
| `ui/app.py`, `pages.py`, `charts.py`, `theme.py`, `assets.py` | **Laboratorio interno (Streamlit), congelado:** solo correcciones | Los tokens de color/tipografía de `theme.py` se copian como diseño base de Tailwind |
| `docs/design/ui_mockup.html` y `docs/ui_design_system.md` | **Referencia visual y de reglas** del frontend web (jerarquía, evidencia, comparabilidad) | Sin iconos del juego (bloqueo comercial) |
| `validation/` (hojas de validación manual) | Procedimiento de calidad; se mantiene | Alimenta E6/E7 |
| `tests/` (unittest, sintético) | **Se conservan como red de seguridad**; se añaden pruebas de la API con el mismo estilo | `fastapi.testclient` exige `httpx`: nueva dependencia, a aprobar |
| Gráficos Altair (`charts.py`) | **No se reutilizan tal cual.** El frontend dibuja con una librería JS | Decisión en el spike W0: **Vega-Lite** (reutiliza las especificaciones) frente a **Recharts/visx** (más control de estilo). Recomiendo Recharts por coherencia con shadcn salvo que el spike muestre un coste alto |

## 7. Riesgos para un producto comercial
| Riesgo | Efecto | Mitigación |
|---|---|---|
| **Game Content Usage Rules**: promover un negocio comercial con Game Content exige permiso, "hasta ahora no se lo han dado a nadie" | Puede bloquear el cobro del producto | Beta privada **gratuita**; texto, arte y cifras propios; propuesta de contacto preparada y sin enviar (`research/proposal_world_edge.md`); consulta legal |
| Catálogo (costes, tiempos, nombres) derivado de archivos del juego (aoe2techtree/aocref) | Mismo bloqueo | Catálogo propio de cifras validadas por partida de control; alternativa: solicitar permiso explícito |
| Datos personales de rivales dentro de cada replay | Privacidad (RGPD y similares) | Hecho: IDs ajenos como HMAC, original borrado tras procesar, sin perfiles públicos. Pendiente: borrado por partida y decidir sobre los nombres guardados en local |
| **Builds distintos** (los usuarios subirán replays de cualquier parche) | Costes y métricas erróneos | Matriz de compatibilidad (E5): sin catálogo validado se suprime el cálculo de costes y se avisa. **Es el riesgo técnico más alto de la beta** |
| Archivos hostiles o corruptos | Caída o abuso | Subproceso con límites, tamaño máximo, validación estricta |
| Reglas de Microsoft sobre scraping de Stats | Responsabilidad | No se automatiza nada contra Stats; solo carga manual |
| Alcance | Retraso | Primer incremento reducido a "subir y ver" |

## 8. Localhost sin infraestructura de nube
- Una sola máquina, tres procesos: `api` (Uvicorn, puerto 8000), `web` (Next dev, puerto 3000) y `worker`. Un script `run_web.bat` los lanza (por ahora solo especificado).
- Datos en `data/web/` (ignorada por Git, protegida igual que `data/` para Codex).
- SQLite en W1–W2; PostgreSQL al llegar W3, con la misma capa de repositorio y esquema compatible (evitar funciones propias de SQLite).
- CORS limitado a `http://localhost:3000`. Sin cuentas en W1; sin telemetría ni servicios externos.
- Las dependencias de Node y de Python se **aprueban y se fijan** (lock) antes de instalar; nada se instala hasta tu autorización.

## 9. Reevaluación de E3 y E4
- **E3 (índice SQLite)** pasa a ser **la capa de persistencia del repositorio** (partidas, trabajos, versiones, errores), con esquema compatible con Postgres. Sigue siendo útil para el laboratorio local (reconstruye desde los JSON) y es la base de W1. Se **especifica después de E2 y de W0**, no antes.
- **E4 (detección automática por vigilancia de carpeta)** **sale de la ruta comercial**: choca con "sin instalación obligatoria" y "sin procesos de monitorización del equipo". Queda como **opción del laboratorio del propietario** (Streamlit local), sin prioridad. Se aprovechan sus piezas de diseño (diario de trabajos, deduplicación, recuperación) en el pipeline de subida.
- **E1** se mantiene: la fiabilidad de una grabación es independiente de su origen. `snapshot_stable` aplica al laboratorio; `assess()` y el postgame tolerante aplican a las subidas.
- **E2** sube de prioridad: sin versiones por resultado no hay recomendaciones reproducibles ni reanálisis seguro.
- **E5** sube: es el control de calidad frente a replays de cualquier build.

## 10. Plan incremental
| Fase | Contenido | Resultado | Depende de |
|---|---|---|---|
| **W0** | Spike (≤ 3 días): comprobar versiones y compatibilidad (Next, Tailwind, shadcn, FastAPI), decidir librería de gráficos, esqueleto vacío en rama, `pyproject.toml` | Decisiones registradas; nada de producto | tu aprobación de dependencias |
| **W1** | **Subir una grabación, procesarla y ver el análisis** (especificación: `docs/tasks/w1_subir_y_ver.md`) | Primer incremento web | W0, E1 integrado |
| W2 | Vista del análisis completa, capa `views/`, privacidad por diseño (alias, sin retención), carga múltiple | Paridad útil con el laboratorio | W1, E2 |
| W3 | Cuentas e historial, PostgreSQL, "esta soy yo", perfil | Beta privada posible | W2, E3 |
| W4 | Coach v0 (reglas) con métricas válidas, recomendaciones con evidencia | Propuesta de valor | W3, E7 |
| W5 | Sincronización autorizada (solo si hay autorización escrita) | — | respuesta de Microsoft/World's Edge |

## 11. Calendario tentativo (condicionado)
La meta es **beta web privada en febrero de 2027** y **posible lanzamiento comercial en marzo**. Mi estimación, con la incertidumbre que corresponde:
- **Beta privada gratuita en febrero: alcanzable** si W0–W3 se ejecutan sin retrasos mayores; el principal riesgo técnico es la diversidad de builds (E5) y el trabajo de privacidad de W2.
- **Lanzamiento comercial en marzo: depende de un factor que no controlamos**: la respuesta de Microsoft/World's Edge sobre el uso de contenido del juego en un servicio de pago. Si no llega o es negativa, el producto comercial exige **contenido enteramente propio**, lo que añade trabajo. Recomiendo tratar marzo como fecha de **decisión go/no-go**, no de compromiso.
- El Coach v0 de la beta se limita a lo que ya es observado o reconstruido; no espera a resolver todas las métricas.
