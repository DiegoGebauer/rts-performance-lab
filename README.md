# RTS Performance Lab

Motor local de análisis y coaching para **Age of Empires II: Definitive Edition**. Lee las grabaciones (`.aoe2record`) de partidas ya terminadas, extrae lo que el archivo realmente contiene y calcula métricas de macro y de build, **etiquetando qué es observado, reconstruido o estimado**.

**Proyecto experimental, no comercial y no oficial.** Está en fase Alpha, se desarrolla para uso personal y no es un producto. No está afiliado a Microsoft, World's Edge ni CaptureAge, ni cuenta con su respaldo. Age of Empires II: Definitive Edition © Microsoft Corporation. El repositorio es público para compartir el desarrollo; no incluye grabaciones, catálogos ni assets del juego.

## Problema
Un replay de DE guarda los **comandos** de los jugadores, no el estado del juego. No hay recursos, bajas ni aldeanos ociosos en el archivo, y el postgame solo trae duración y ranking. Muchas métricas que los jugadores quieren (idle TC, housed, K/D) o son estimaciones o no se pueden obtener de esta fuente. El proyecto las separa explícitamente en vez de presentar todo como cifra exacta.

## Estado (Alpha, experimental)
Funciona: ingesta con SHA-256 y deduplicación, parser propio de cabecera + cuerpo con `mgz`, métricas y dashboard Streamlit local.
El desarrollo vigente está en la rama `feature/alpha-03-p0`, con una web local (Next.js y FastAPI) además del laboratorio Streamlit. Las lecturas estratégicas, espaciales y tácticas son experimentales y no están validadas como exactas. Estado detallado: `docs/TECHNICAL_STATE.md`; plan: `ROADMAP.md`.
Rival, comparaciones y resultado solo aparecen en **1v1 ranked**; en partidas de equipo o sin ranking se muestran los participantes sin bandos.

| Funcionalidad | Evidencia |
|---|---|
| Civs, mapa, duración, modo, resultado | Observado; el resultado es **inferido** de una rendición |
| Avances de edad (orden y llegada) | Observado; inicio efectivo reconstruido |
| Órdenes de producción, investigación y construcción, build order | Observado (**órdenes emitidas, no unidades producidas**) |
| Idle TC por edad | **Estimado** (error medio ~34 s por edad en la única partida independiente validada) |
| Comandos por minuto | Observado (no es APM efectivo) |
| Comparación con tus observaciones manuales | Opcional, local |

## Limitaciones conocidas
Sin kills/deaths, recursos, housed, idle de aldeanos ni producción real. Las órdenes rechazadas (sin recursos o población) no se ven. Versión del juego validada: `101.103.57257.0` (save 68.9); otras versiones pueden fallar o degradar. Detalle en `research/` y `docs/architecture_review.md`.

## Stack
Python 3.11+ (probado 3.13) · `mgz` (MIT) + `construct` · `aocref` · Streamlit 1.68 + pandas · `unittest`. Todo local; sin APIs externas, sin telemetría. Versiones: `requirements.lock` (motor) y `requirements-ui.lock` (motor + UI).

## Instalación en Windows
```bat
git clone <url-del-repositorio> && cd rts-performance-lab
setup.bat            :: crea .venv, instala dependencias fijadas y crea config.local.toml
```
### Configurar las grabaciones y tu perfil
Edita `config.local.toml` (ignorado por Git; nunca lo subas):
- `replay_dir`: carpeta `savegame` de tu AoE2 DE (`.../Age of Empires 2 DE/<id de Steam>/savegame`).
- `my_profile_ids`: tu **profile_id de juego** (no el SteamID). Para verlo, con una partida tuya en la carpeta:
  `set PYTHONPATH=src` y `.venv\Scripts\python -c "import sys;from rtslab.events.parse import parse_replay as p;[print(x['number'],x['civ'],x['profile_id']) for x in p(sys.argv[1])['players']]" "<ruta a un .aoe2record>"`
  Elige el número que corresponda a tu civilización. Vacío = "tú/rival" y resultado propio desconocidos.

### Ejecutar
`iniciar_alpha.bat` abre http://127.0.0.1:8501 (solo localhost). Detener: Ctrl+C o cerrar la ventana.
Primer uso: **Analizar última partida** (analiza solo esa; no procesa el histórico).

### Pruebas
`run_tests.bat` (o `set PYTHONPATH=src` y `.venv\Scripts\python -X utf8 -m unittest discover -s tests -v`). Las pruebas con partidas reales se **omiten** si no hay grabaciones en `data/raw`; el resto usa fixtures sintéticos y no necesita ningún dato privado.

## Iconos opcionales
Puedes poner tus propios iconos en `assets/` o importar los de AoE2 para uso personal con `scripts/import_assets.py --accept-personal-use` (ver `assets/README.md` y `research/licensing.md`). Son opcionales, se leen en local, `assets/` está ignorada por Git y el repositorio no incluye ningún asset del juego.

## Catálogo de conocimiento opcional
`.venv\Scripts\python scripts\import_knowledge.py --accept-personal-use` importa costes y tiempos base del build registrado a `data/knowledge/` (ignorado por Git). Detalle y límites en `docs/knowledge_architecture.md`.

## Documentación
`ARCHITECTURE.md` (qué hay y qué se planea) · `CONTRIBUTING.md` · `ROADMAP.md` · `docs/` (esquema de datos, revisión de arquitectura, backlog, decisiones de producto, ADR) · `research/` (investigación y diseño; son notas de trabajo, no especificaciones).

## Privacidad
Los replays, resultados, historial y `config.local.toml` están en `.gitignore`. No subas grabaciones, IDs de perfil ni rutas personales. Ver `CONTRIBUTING.md`.

## Licencia
Sin licencia de software: **todos los derechos reservados**. Que el repositorio sea público permite verlo y bifurcarlo dentro de GitHub según sus condiciones, y no concede ningún otro derecho de uso, modificación o distribución. Los datos y contenidos del juego siguen las reglas de Microsoft. Ver `research/licensing.md` (consideraciones, no asesoría legal).
