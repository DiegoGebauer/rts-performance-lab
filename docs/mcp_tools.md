# Herramientas MCP de Claude Code (Agent Workflow 2.1)

Fuente única de la configuración, las restricciones y las mediciones de los MCP que usa **Claude Code**. El flujo general y la regla de que Codex no usa MCP están en [agent_workflow.md](agent_workflow.md). Los registros viven en la configuración local de Claude Code (alcance local del proyecto), nunca en un archivo versionado, y los servidores se instalan fuera del repositorio.

## Decisión (2026-12-19)

| Herramienta | Uso | Estado |
|---|---|---|
| Playwright (`@playwright/test`) | Regresión e2e, capturas, API simulada. Es la herramienta principal | Principal |
| Context7 | Documentación pública de librerías que el código aún no usa | Adoptada |
| Serena MCP | Navegación semántica y dependencias entre símbolos | Bajo demanda |
| Chrome DevTools MCP | Diagnóstico visual, rendimiento y accesibilidad con evidencia de consola, red y trazas | Bajo demanda |

Ni Serena ni Chrome DevTools sustituyen a `git grep` ni a Playwright. Se activan cuando la pregunta lo justifica y se razona su salida: ninguna es verdad semántica absoluta.

## Cuándo usar cada una

- **Serena:** referencias de un símbolo con homónimos (p. ej. `idle_tc`, 31 referencias válidas frente a 128 coincidencias de texto), consumidores de un campo, cadena análisis → API → frontend. Para una cadena de texto única basta `git grep`.
- **Chrome DevTools:** trazas de rendimiento, issues de consola y de accesibilidad, desbordamientos y solapes medidos en el DOM. Para flujos y regresión, Playwright.
- Ambas solo sobre **fixtures sintéticos** y la API simulada de Playwright. Nunca sobre datos personales, grabaciones, el backend real ni sesiones autenticadas.

## Restricciones obligatorias

**Serena** (versión fijada `serena-agent` 2.1.0 en un entorno virtual aislado; `uv` 0.14.0 dentro de ese entorno porque el servidor de lenguaje de Python lo necesita):
- Interfaz de herramientas (`agent_interface: tools`), sin REPL; `read_only: true`; lista cerrada de 11 herramientas de lectura, navegación y diagnóstico (`read_file`, `list_dir`, `find_file`, `search_for_pattern`, `get_symbols_overview`, `find_symbol`, `find_referencing_symbols`, `find_implementations`, `find_declaration`, `get_diagnostics_for_file`, `get_diagnostics_for_symbol`). Sin edición ni shell.
- Proyecto = una **copia limpia** de código (`git archive` de un commit), sin `data/`, `research/_local/`, `research/_private/`, `.env` ni grabaciones. Un worktree por sí solo no es aislamiento.
- Telemetría, dashboard y reportes desactivados (`SERENA_USAGE_REPORTING=false`); caches, instalaciones y configuración confinadas al directorio de pilotos.
- Para que vea `api/`, el `pyrightconfig.json` **de la copia** añade `"api"` a `include`; el del repositorio no se modifica.

**Chrome DevTools** (`chrome-devtools-mcp` 1.17.0 con Chrome for Testing, que es el soporte oficial):
- `--isolated` (perfil temporal), `--headless`, sin navegador personal ni sesiones.
- `--usageStatistics=false`, `--performanceCrux=false`, `--fileNavigations=false`, variables `CHROME_DEVTOOLS_MCP_NO_USAGE_STATISTICS` y `…_NO_UPDATE_CHECKS`.
- Solo `http://localhost:3000/*` y `http://localhost:8100/*` (`--allowedUrlPattern` y `--host-resolver-rules` que resuelve solo `localhost`); sin `--slim`, porque bloquea consola, red y capturas.
- Los servidores locales (API simulada y Next en modo desarrollo) los arranca y los detiene Claude por PID.

Las métricas LCP/CLS salen de un servidor de desarrollo sin limitación de red y con CrUX desactivado: son de **laboratorio**, no de usuarios reales.

## Coste medido en el piloto

Seis tareas de navegación frente a `git grep`: Serena devolvió referencias más precisas en símbolos homónimos pero ≈3× más caracteres (≈71 000 frente a ≈22 500), con 39 s de arranque en frío, y sus definiciones ocupan ≈16 000 caracteres. Chrome DevTools expone 37 herramientas (≈34 000 caracteres de definiciones) y una captura de página completa tarda ≈42 s frente a unos segundos con Playwright. **No hay ahorro de tokens demostrado.** El coste de contexto dentro de Claude Code (herramientas diferidas, esquema cargado al usarlas) se mide en una sesión nueva tras registrar los servidores; se anota aquí al hacerlo.

## Activar y revertir (sin rutas personales)

```text
claude mcp add serena --scope local -- cmd /c <lanzador-de-serena>
claude mcp add chrome-devtools --scope local -- cmd /c npx -y chrome-devtools-mcp@1.17.0 <opciones de arriba>
claude mcp remove serena --scope local
claude mcp remove chrome-devtools --scope local
```

El lanzador de Serena fija `PATH`, `SERENA_HOME`, caches y las variables anteriores y apunta a la copia limpia. Para retirar todo, además, se borra el directorio de pilotos. Nunca se registran con alcance de proyecto ni en la configuración de Codex.

## Codex

Todos los MCP, plugins y conectores permanecen **deshabilitados** en las delegaciones: `scripts/codex_preflight.py` fuerza `enabled=false` para cada servidor y comprueba que ninguno queda activo. Un encargo no puede pedir una herramienta MCP.
