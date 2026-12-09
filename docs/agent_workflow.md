# Flujo de desarrollo con agentes

## Ciclo

1. **Claude diseña y planifica:** objetivo, archivos permitidos, criterios de aceptación y pruebas.
2. **El usuario aprueba** el plan.
3. **Codex implementa** en un worktree, con las restricciones de abajo.
4. **Claude audita y valida:** diff contra el plan, pruebas, Pyright y, si hay UI, Playwright en localhost.
5. **El usuario aprueba la integración.** Sin esa aprobación no hay commit en la rama de la fase, merge ni push.

Claude investiga, dirige lo visual (Frontend Design) y valida (Playwright). Esas herramientas no pasan a Codex: lo que necesite saber va escrito en la especificación.

## Modelos

| Uso | Modelo | Esfuerzo |
|---|---|---|
| Tarea sencilla | `gpt-6-luna` | `low` |
| Implementación habitual | `gpt-6-luna` | `medium` |
| Lógica compleja | `gpt-6.2-sol` | `medium` |
| Parser, algoritmos y cálculos críticos | `gpt-6.2-sol` | `high` |

`high` en Sol está autorizado de forma permanente para la última fila, solo dentro de un plan aprobado (decisión del usuario, 2026-12-08). Cualquier modelo o esfuerzo superior requiere autorización. Registrar modelo y esfuerzo de cada delegación.

## Aislamiento

El **worktree** (segunda carpeta de trabajo del mismo repositorio) separa los cambios de Codex y no contiene los archivos ignorados. **No es una frontera de seguridad:** quien impone los límites es el sandbox de Codex, y hay que comprobarlo en cada delegación.

```powershell
# primera vez: el worktree es siempre ..\<repo>-codex
git worktree add --detach ..\rts-performance-lab-codex feature/alpha-03-p0
# cada tarea (antes: `git -C ..\rts-performance-lab-codex status` debe estar limpio)
git -C ..\rts-performance-lab-codex switch -c codex/<tarea> feature/alpha-03-p0
# comprobar restricciones (sin modelo)
.\.venv\Scripts\python.exe scripts\codex_preflight.py
# delegar: repite la comprobación y solo lanza Codex si todo pasa
.\.venv\Scripts\python.exe scripts\codex_preflight.py <modelo> <esfuerzo> docs\tasks\<tarea>.md
```

En este proyecto las implementaciones se delegan así, con `codex exec`, y no con `/codex:rescue`: el plugin arranca Codex sin permitir restricciones por ejecución (decisión del usuario, 2026-12-08; no cambia las reglas globales).

Restricciones por ejecución, sin tocar la configuración global:
- Escritura solo en el worktree y en las carpetas temporales; sin red; `approval_policy="never"`, así que Codex no puede pedir más permisos.
- La API web (W1) usa `.venv-web` del repositorio principal, como `.venv`: el preflight comprueba que Codex **no** puede escribir en ninguno de los dos. Las instalaciones de dependencias (npm, pip) las hace Claude con aprobación; Codex no tiene red.
- Lectura denegada a `data/`, `config.local.toml`, `research/_local/`, `.playwright-cli/` y `.env` del repositorio principal.
- Sin MCP, plugins, conectores, búsqueda web, navegador, control del escritorio, subagentes, hooks, `notify` ni reglas de aprobación propias.
- Se retiran del entorno las variables cuyo nombre contiene KEY, SECRET, TOKEN, PASSWORD o CREDENTIAL.
- Solo se admiten los pares modelo/esfuerzo de la tabla y encargos de `docs/tasks/`. Las skills de `~/.agents/skills` siguen disponibles.

El lanzador se detiene sin delegar si algo no se cumple, si el worktree contiene `.codex/` o `.agents/`, o si una ruta privada existente no tiene su denegación.

### Permisos de Windows
Las denegaciones de lectura son ACL para el grupo `CodexSandboxUsers` (no afectan a tu usuario). **El lanzador nunca crea una nueva:** si falta, se detiene; añadirla requiere autorización. Para retirarlas: `icacls <ruta> /remove:d CodexSandboxUsers`. El propio sandbox de Codex concede además sus permisos de trabajo sobre el worktree y las temporales.

## Limitaciones de aislamiento de lectura
- El perfil concede **lectura sobre el resto del disco**: la denegación es una lista de exclusión, no de inclusión. Esto incluye, en principio, las grabaciones originales, la carpeta de Codex (con sus credenciales), otras carpetas de usuario y otros proyectos. No se ha comprobado qué lee realmente la cuenta del sandbox fuera de las rutas listadas.
- Del repositorio principal siguen legibles `.git/` (historial y autoría), `.claude/` y `.venv/`.
- Si `config.local.toml` apunta los datos a otra carpeta, esa carpeta no está protegida.
- Lo que Codex lee entra en el contexto del modelo, aunque sus comandos no tengan red. La única barrera ahí es la instrucción de `AGENTS.md`.
- El preflight prueba permisos con `codex sandbox`, el perfil resuelto y la validación de `codex exec`. No prueba la herramienta de edición en una sesión real: la auditoría del paso 4 no se omite.

## Especificación que recibe Codex

```markdown
Delegado por Claude. Plan aprobado por el usuario el <fecha>.
Objetivo:
Archivos que puedes modificar:
Fuera de alcance:
Requisitos y criterios de aceptación:
Pruebas: con PYTHONPATH=src, <repo principal>\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests
Tipos: pyright --pythonpath <repo principal>\.venv\Scripts\python.exe
Prohibido: commits, instalar dependencias, subagentes, leer datos privados.
Informa: cambios por archivo, pruebas ejecutadas, lo no verificado y desviaciones.
```

## Auditoría (paso 4)
- `git -C <worktree> status` y `diff`: cualquier archivo fuera de la lista invalida la entrega.
- Pruebas completas y comparación de Pyright con la rama base.
- Si cambian `metrics/` o `events/`, comparar métricas con la línea base de las grabaciones.
- Una sola ronda de correcciones; otra requiere autorización.
