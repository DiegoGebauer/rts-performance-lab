# AGENTS.md: RTS Performance Lab

Lee `README.md` y `ARCHITECTURE.md` antes de tocar código. No dupliques su contenido aquí. Las reglas globales del usuario (plan antes de implementar, autorización previa, privacidad) siguen vigentes y prevalecen si son más estrictas.

## Invariantes del proyecto
- Un replay contiene **comandos**, no estado. No inventes kills, deaths, recursos, housed ni producción real. Órdenes emitidas ≠ unidades producidas.
- Toda métrica lleva `evidence` (`observed`/`reconstructed`/`estimated`); la UI nunca muestra una estimación como observación ni un dato ausente como 0.
- Las grabaciones originales solo se leen (`rb`); nunca se modifican ni se suben.
- No cambies algoritmos de `metrics/` ni `events/` sin validación documentada y aprobación.
- Sin gRPC, certificados/claves de terceros, código AGPL, ni uso de CaptureAge como fuente automatizada. Solo partidas terminadas.
- No agregues licencia al repositorio ni dependencias sin aprobación; no hagas commit, push ni tags sin autorización humana (la de un bloque vale solo para lo que nombra). Excepción permanente y acotada para Claude: publicar la rama de la fase al cerrar un bloque auditado, según `docs/agent_workflow.md` «Sincronización». Codex no hace operaciones remotas.

## Privacidad
No leas ni imprimas `config.local.toml`, `data/`, `research/_local/`, `.env`, credenciales. No incluyas SteamID, profile IDs, nombres de jugadores ni rutas personales en código, docs, tests ni mensajes. Los resultados y datos derivados de grabaciones propias, agregados incluidos, no se publican. Busca con `git grep`/`git ls-files` o en rutas autorizadas, nunca recorriendo el disco desde la raíz.
`research/_private/` (ignorada por Git) guarda las investigaciones de competidores, precios, diferenciación comercial y borradores de contacto: las nuevas van ahí. Claude puede leerlas y editarlas; Codex no. Su contenido no se traslada a archivos versionados ni a encargos.

## Flujo con agentes
Se trabaja por bloques funcionales: la autorización del usuario aprueba el plan y lo que nombre (incluidos, si constan, commit e integración local). Claude orquesta y audita; Codex implementa en un worktree, sin commits. La calidad y la fiabilidad van antes que el ahorro de cuota: modelos, escalado y prioridades en `docs/agent_workflow.md`.

## Skills de dominio AoE2
`.claude/skills/aoe2-*/SKILL.md` es la fuente única de procedimientos de dominio para Claude y Codex. Claude las carga bajo demanda. Codex lee el `SKILL.md` que cite su encargo, y de sus referencias solo las que necesite. Son guías de desarrollo: no forman parte del producto, del Knowledge Engine ni del recomendador, y no guardan datos del juego.

## Comandos
`setup.bat` · `run_tests.bat` · `iniciar_alpha.bat`. Pruebas con `unittest` (`PYTHONPATH=src`); deben pasar sin grabaciones privadas. Las que usan partidas reales obtienen sus rutas de `tests/private_data.py` y se omiten salvo `RTSLAB_ALLOW_PRIVATE_RECORDINGS=1`, que solo define el usuario para una ejecución concreta.

## Convenciones
Código simple y modular, comentarios solo del porqué. Producto English-first (decisión 64): las reglas analíticas emiten identificadores y el texto visible saldrá de catálogos de mensajes; la UI actual sigue en español y no se traduce sin un encargo. Documentación interna en español; terminología competitiva en inglés (`research/competitive_glossary.md`). Commits `feat:|fix:|docs:|refactor:|test:|chore:`. Ver `CONTRIBUTING.md`.
