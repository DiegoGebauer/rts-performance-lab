# Contribuir

Equipo de dos personas y agentes de programación (Claude Code, Codex). Reglas mínimas.

## Ramas y commits
- `main`: siempre funcional (pruebas en verde). Nadie hace push directo salvo correcciones triviales de documentación.
- `feature/<tema>`, `fix/<tema>`, `docs/<tema>`: cortas, desde `main`.
- Commits pequeños y coherentes, prefijo `feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `chore:` y mensaje en español o inglés, en imperativo. Ejemplo: `fix: ordenar edades cronológicamente en la tabla`.

## Pull Requests
Todo cambio no trivial va por PR hacia `main`, revisado por la otra persona. El PR explica qué cambia y por qué, qué se probó y qué **no** se comprobó. Cambios de arquitectura: abrir antes un issue o una nota en `docs/architecture_review.md`; las decisiones relevantes se registran como ADR (`docs/adr/`) solo cuando se acuerdan.

## Pruebas
`run_tests.bat` debe pasar. Cada lógica nueva no trivial lleva su prueba. Las pruebas no pueden depender de grabaciones privadas: usa fixtures sintéticos o salta la prueba si faltan datos. No cambies algoritmos de métricas sin una validación documentada.

## Documentación
Actualiza `README.md`/`ARCHITECTURE.md` si cambia el comportamiento o la estructura. Mantén separado lo implementado de lo planificado.

## Protección de datos personales (obligatorio)
No subir: imágenes o iconos del juego (`assets/` está ignorada), grabaciones `.aoe2record` ni copias, `data/`, `config.local.toml`, SteamID, profile IDs, nombres de jugadores, rutas absolutas personales, credenciales, claves o certificados, observaciones manuales, logs de agentes. Antes de cada PR revisa `git status` y `git diff --stat`. Si algo sensible llega a un commit, avisa de inmediato: reescribir historial requiere acuerdo.
Datos de terceros (certificados o claves de otras herramientas, código AGPL) no entran al repositorio.

## Agentes de programación
Los agentes siguen `AGENTS.md`. Reglas: plan antes de implementar cambios amplios; no instalar dependencias ni hacer commits/push sin aprobación humana; no enviar datos del proyecto a servicios externos; el humano revisa todo diff generado por un agente; los logs y configuraciones de agentes no se versionan.
