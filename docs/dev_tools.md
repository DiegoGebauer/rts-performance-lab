# Herramientas de desarrollo (opcionales)

## Pyright
`pyrightconfig.json` apunta a `.venv`. Ejecutar `pyright.cmd` en la raíz.

### Baseline de errores de tipado (2026-12-08, pyright 1.1.414)
Registro, no objetivo de esta fase. Criterio: un cambio no debe aumentar la cifra de los archivos que toca. Categorías sin el prefijo `report`.

**`src/`: 79**
| Archivo | Total | Categorías |
|---|---|---|
| `events/parse.py` | 39 | AttributeAccessIssue 27, ArgumentType 5, OptionalMemberAccess 3, OperatorIssue 1, OptionalSubscript 1, AssignmentType 1, GeneralTypeIssues 1 |
| `ui/pages.py` | 25 | AttributeAccessIssue 21, CallIssue 3, ArgumentType 1 |
| `ui/data.py` | 8 | ArgumentType 5, OptionalMemberAccess 2, CallIssue 1 |
| `ui/app.py` | 5 | ArgumentType 2, CallIssue 1, OptionalSubscript 1, IndexIssue 1 |
| `metrics/metrics.py` | 1 | OptionalOperand 1 |
| `ui/charts.py` | 1 | ArgumentType 1 |

**`tests/` y `scripts/`: 70**
| Archivo | Total | Categorías |
|---|---|---|
| `tests/test_service.py` | 39 | ArgumentType 15, IndexIssue 8, CallIssue 7, OptionalSubscript 7, OperatorIssue 2 |
| `tests/test_ui.py` | 21 | ArgumentType 7, IndexIssue 5, OptionalSubscript 4, CallIssue 3, OptionalMemberAccess 2 |
| `tests/test_assets.py` | 6 | OptionalMemberAccess 6 |
| `tests/test_import_assets.py` | 3 | OptionalMemberAccess 2, ArgumentType 1 |
| `scripts/import_assets.py` | 1 | OptionalMemberAccess 1 |

La mayoría de `events/parse.py` viene de un `dict` `meta` de tipos mezclados que Pyright infiere de forma estrecha.

## Playwright CLI (revisión visual local)
`@playwright/cli` 0.1.25 (Microsoft, Apache-2.0; depende de una versión alpha de `playwright`). Instalado fuera de Git, sin `package.json` en el proyecto:
```powershell
npm.cmd install --prefix .claude\tools\playwright-cli "@playwright/cli@0.1.25" --save-exact --ignore-scripts
.claude\tools\playwright-cli\node_modules\.bin\playwright-cli.cmd install --skills
```
Requiere Node ≥ 20 y usa el Edge instalado. `install` descarga además FFmpeg y winldd a la carpeta de usuario `ms-playwright`.

Configuración local `.playwright/cli.config.json` (ignorada por Git; sin ella no hay restricciones):
```json
{
  "browser": {
    "browserName": "chromium",
    "isolated": true,
    "launchOptions": {
      "channel": "msedge",
      "args": ["--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1",
               "--disable-features=msImplicitSignin", "--disable-sync"]
    }
  },
  "network": { "allowedOrigins": ["http://127.0.0.1:8501", "http://localhost:8501"] }
}
```
Comprobado: localhost carga, `https://example.com` se bloquea y el perfil es `<in-memory>`.

Reglas: definir `NO_UPDATE_NOTIFIER=1`; no usar `attach` (`--extension`/`--cdp`), `--persistent` ni `--profile`, que alcanzan perfiles personales; ejecutar desde la raíz para que se aplique la configuración. La Skill preaprueba los comandos `playwright-cli`, y esta restricción de red es una salvaguarda, no un aislamiento de seguridad.
