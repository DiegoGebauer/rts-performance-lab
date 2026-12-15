# RTS Performance Lab

Análisis y coaching para **Age of Empires II: Definitive Edition** a partir de tus grabaciones (`.aoe2record`) de partidas ya terminadas. Extrae lo que el archivo realmente contiene y **etiqueta cada dato como observado, reconstruido o estimado**.

**Proyecto experimental, no comercial y no oficial.** Está en fase Alpha, se desarrolla para uso personal y no es un producto. No está afiliado a Microsoft, World's Edge ni CaptureAge, ni cuenta con su respaldo. Age of Empires II: Definitive Edition © Microsoft Corporation. El repositorio es público para compartir el desarrollo; no incluye grabaciones, catálogos ni assets del juego.

## El problema
Un replay de DE guarda los **comandos** de los jugadores, no el estado del juego. No contiene recursos, bajas ni aldeanos ociosos. Muchas métricas que los jugadores quieren (idle TC, housed, K/D) son estimaciones o no se pueden obtener de esta fuente. El proyecto las separa explícitamente en vez de presentarlo todo como cifra exacta.

## Qué hace hoy
Una web local (Next.js + FastAPI + SQLite): subes una o varias grabaciones, revisas cada partida y consultas tu historial local. Las pantallas de partida están en inglés; la portada y Ajustes, todavía en español.

| Pantalla | Contenido | Evidencia |
|---|---|---|
| Match Review | Qué hiciste bien, qué mejorar, lectura estratégica y qué practicar, con la evidencia de cada punto | Reglas experimentales; su precisión no está validada |
| Economy | Inversión nominal por recurso según lo ordenado | **Estimada** (coste base, sin bonificaciones) |
| Military | Composición **ordenada** por línea y sus mejoras, tiempos clave | Observada y reconstruida |
| Strategy | Apertura, transición y plan; build order | Estimada; build order observado |
| Performance | Aldeanos ordenados, Idle TC y comandos por minuto | Idle TC **estimado**; comandos por minuto no es APM efectivo |
| Data & Methodology | Versiones, catálogo y límites del análisis | — |

Rival, comparaciones y resultado solo aparecen en **1v1 ranked**. El resultado se infiere de una rendición.

**En modo experimental** (ninguna capa está validada para mostrarse por defecto): mapa de la partida con terreno, recursos iniciales, órdenes de construcción y fortificación y destinos ordenados. No muestra posiciones de unidades ni combates.

Además hay un laboratorio local en Streamlit y motores en investigación (espacial, táctico y de estado de juego), con sus resultados y sus fallos documentados.

## Lo que no hace
- No conoce bajas, daño, recursos recolectados, población, housed ni producción real. Una **orden** no demuestra que la unidad o el edificio llegara a existir, y las órdenes rechazadas no se ven.
- No hay asistencia en vivo: solo partidas terminadas.
- Versión validada: save 68.9 (`101.103.57257.0`), catálogo del build 188329. Con otra versión oculta datos o degrada, y lo avisa.
- Las reglas de estrategia y coaching no se han validado con partidas etiquetadas.

Estado detallado y resultados: [`docs/TECHNICAL_STATE.md`](docs/TECHNICAL_STATE.md). Plan: [`ROADMAP.md`](ROADMAP.md). La rama por defecto, `feature/alpha-03-p0`, es la de desarrollo; `main` conserva la primera Alpha.

## Instalación en Windows
Requiere Python 3.11+ (probado 3.13) y Node.js (probado 26). Los pasos de la web salen de los archivos de dependencias versionados; no se han probado todavía en un clon limpio.

```bat
git clone https://github.com/DiegoGebauer/rts-performance-lab.git && cd rts-performance-lab
py -3 -m venv .venv-web
.venv-web\Scripts\python -m pip install -r requirements-web.lock
cd web && npm ci --ignore-scripts && cd ..
run_web.bat
```

`run_web.bat` arranca la API (puerto 8000) y la web (puerto 3000) solo en tu equipo y abre http://localhost:3000. Se detienen cerrando sus ventanas. Para ver las capas experimentales, en PowerShell y con los servidores cerrados:

```powershell
$env:RTSLAB_WEB_EXPERIMENTAL = "1"; .\run_web.bat
```

### Catálogo de conocimiento (opcional)
Costes, nombres y líneas de unidades se importan a `data/knowledge/`, ignorado por Git, con `scripts/import_knowledge.py --accept-personal-use`. El esquema ampliado se prepara y activa con `scripts/knowledge.py`: [`docs/knowledge_architecture.md`](docs/knowledge_architecture.md). Sin catálogo, parte del análisis queda como no disponible.

### Laboratorio Streamlit
`setup.bat` crea `.venv` y `config.local.toml`; `iniciar_alpha.bat` abre http://127.0.0.1:8501. En `config.local.toml` (ignorado por Git, nunca lo subas) van `replay_dir`, tu carpeta `savegame`, y `my_profile_ids`, tu profile_id de juego (no el SteamID).

### Iconos opcionales
Puedes poner tus propios iconos en `assets/` o importar los del juego para uso personal con `scripts/import_assets.py --accept-personal-use` ([`assets/README.md`](assets/README.md)). El repositorio no incluye ningún asset del juego.

### Pruebas
`run_tests.bat` (núcleo), y en `web/`: `npm run typecheck`, `lint`, `test:unit` y `test:e2e`. Las pruebas usan datos sintéticos y se omiten las que requieren grabaciones reales.

## Documentación
[`ARCHITECTURE.md`](ARCHITECTURE.md) · [`CONTRIBUTING.md`](CONTRIBUTING.md) · `docs/` (estado, decisiones, contratos de motores) · `research/` (notas de investigación; no son especificaciones).

## Privacidad
El análisis se hace en tu equipo y no envía datos a servicios externos; los importadores opcionales descargan sus fuentes de GitHub. Las grabaciones, los resultados y `config.local.toml` están en `.gitignore`. No subas grabaciones, IDs de perfil ni rutas personales.

## Licencia
Sin licencia de software: **todos los derechos reservados**. Que el repositorio sea público permite verlo y bifurcarlo dentro de GitHub según sus condiciones, y no concede ningún otro derecho de uso, modificación o distribución. Los datos y contenidos del juego siguen las reglas de Microsoft. Ver [`research/licensing.md`](research/licensing.md) (consideraciones, no asesoría legal).
