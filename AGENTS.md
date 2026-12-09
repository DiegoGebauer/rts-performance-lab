# AGENTS.md: RTS Performance Lab

Lee `README.md` y `ARCHITECTURE.md` antes de tocar código. No dupliques su contenido aquí. Las reglas globales del usuario (plan antes de implementar, autorización previa, privacidad) siguen vigentes y prevalecen si son más estrictas.

## Invariantes del proyecto
- Un replay contiene **comandos**, no estado. No inventes kills, deaths, recursos, housed ni producción real. Órdenes emitidas ≠ unidades producidas.
- Toda métrica lleva `evidence` (`observed`/`reconstructed`/`estimated`); la UI nunca muestra una estimación como observación ni un dato ausente como 0.
- Las grabaciones originales solo se leen (`rb`); nunca se modifican ni se suben.
- No cambies algoritmos de `metrics/` ni `events/` sin validación documentada y aprobación.
- Sin gRPC, certificados/claves de terceros, código AGPL, ni uso de CaptureAge como fuente automatizada. Solo partidas terminadas.
- No agregues licencia al repositorio ni dependencias sin aprobación; no hagas commit, push ni tags sin aprobación humana.

## Privacidad
No leas ni imprimas `config.local.toml`, `data/`, `research/_local/`, `.env`, credenciales. No incluyas SteamID, profile IDs, nombres de jugadores ni rutas personales en código, docs, tests ni mensajes.

## Flujo con agentes
Claude planifica y audita; Codex implementa en un worktree; el usuario aprueba el plan y la integración. Ver `docs/agent_workflow.md`.

## Comandos
`setup.bat` · `run_tests.bat` · `iniciar_alpha.bat`. Pruebas con `unittest` (`PYTHONPATH=src`); deben pasar sin grabaciones privadas.

## Convenciones
Código simple y modular, comentarios solo del porqué. Español en UI y docs; terminología competitiva en inglés. Commits `feat:|fix:|docs:|refactor:|test:|chore:`. Ver `CONTRIBUTING.md`.
