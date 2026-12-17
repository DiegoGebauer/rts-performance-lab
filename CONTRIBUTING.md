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

## CI

GitHub Actions ejecuta núcleo y API con Python 3.13 en Windows y Linux, y la web en Linux con Node 26. Si falla Windows o la web, falla el workflow; las variantes Linux de Python son solo informativas. Que se exija para fusionar depende de la configuración de GitHub. No ejecuta Playwright, el build de producción de Next.js ni pruebas con grabaciones privadas, y no construye ni instala wheel o sdist: el modo comprobado es el checkout. Python 3.13 es la única versión probada (`README.md` y `setup.bat` aún dicen 3.11).
Para reproducirlo en local, crea dos entornos virtuales con Python 3.13 e instala `requirements-ui.lock` en `.venv` y `requirements-web.lock` en `.venv-web` con `python -m pip --require-virtualenv install -r <lock>`.

- Núcleo en Windows con `run_tests.bat`. En Linux, ejecuta `PYTHONPATH=src PYTHONUTF8=1 .venv/bin/python -m unittest discover -s tests -v`. La paridad de la API con Streamlit necesita pandas, así que se ejecuta con `.venv` desde la raíz: `python -m unittest api.tests.test_parity` con `PYTHONPATH=src;.` (Windows) o `src:.` (Linux).
- API desde la raíz con `python -m unittest discover -s api/tests -t .` en `.venv-web`, `PYTHONUTF8=1` y `PYTHONPATH=src;.` en Windows o `PYTHONPATH=src:.` en Linux. Mantén `RTSLAB_ALLOW_PRIVATE_RECORDINGS` sin valor para ambas suites.
- Web desde `web/` con `npm ci --ignore-scripts`, `npm run typecheck`, `npm run lint` y `npm run test:unit`. Comprueba los tipos del contrato con `npm run gen:api` y `git diff --exit-code -- lib/api-types.ts`.

## Documentación
Actualiza `README.md`/`ARCHITECTURE.md` si cambia el comportamiento o la estructura. Mantén separado lo implementado de lo planificado.

## Protección de datos personales (obligatorio)
No subir: imágenes o iconos del juego (`assets/` está ignorada), grabaciones `.aoe2record` ni copias, `data/`, `config.local.toml`, SteamID, profile IDs, nombres de jugadores, rutas absolutas personales, credenciales, claves o certificados, observaciones manuales, logs de agentes. Antes de cada PR revisa `git status` y `git diff --stat`. Si algo sensible llega a un commit, avisa de inmediato: reescribir historial requiere acuerdo.
Datos de terceros (certificados o claves de otras herramientas, código AGPL) no entran al repositorio.

## Agentes de programación
Los agentes siguen `AGENTS.md`. Reglas: plan antes de implementar cambios amplios; no instalar dependencias ni hacer commits/push sin aprobación humana; no enviar datos del proyecto a servicios externos; el humano revisa todo diff generado por un agente; los logs y configuraciones de agentes no se versionan.
