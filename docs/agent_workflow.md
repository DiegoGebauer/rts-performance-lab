# Flujo de desarrollo con agentes

Se trabaja por **bloques funcionales completos** (decisión del usuario, 2026-12-13). El usuario autoriza el bloque; dentro de él, Claude y Codex deciden los detalles. Las reglas de privacidad y seguridad del proyecto (`AGENTS.md`, sección «Aislamiento» y siguientes) prevalecen sobre este flujo, y ningún nivel amplía los permisos de los agentes.

## Responsabilidades

| Quién | Qué |
|---|---|
| ChatGPT | Arquitectura estratégica, dirección de producto, investigación externa, Ciencia de Datos y diseño de incrementos. Consulta el repositorio en GitHub |
| Claude Code | Arquitectura técnica, orquestación, correcciones menores, auditoría e integración |
| Codex | Implementación, pruebas y diagnóstico, con el modelo y esfuerzo de la sección siguiente |

## Prioridades

Ante un conflicto, en este orden (decisión del usuario, 2026-12-13): **1)** fiabilidad de datos y algoritmos, **2)** utilidad real para el Competitive Coach, **3)** calidad técnica y mantenibilidad, **4)** validez científica, **5)** velocidad de desarrollo, **6)** consumo de tokens. No se simplifica una solución técnicamente necesaria para ahorrar cuota, ni se añade complejidad sin valor demostrable.

## Modelos y esfuerzo

Se elige por la **dificultad real del problema**, no por el número de archivos.

| Codex | Para |
|---|---|
| `gpt-6-luna` `low` | Correcciones delegadas de bajo riesgo, cambios simples y repetitivos |
| `gpt-6-luna` `medium` | Frontend, UX/UI, visualizaciones, presentación, integraciones sencillas, refactorizaciones acotadas |
| `gpt-6.2-sol` `medium` | Backend y API, Knowledge Engine, ingeniería de datos convencional, algoritmos deterministas bien especificados, integración de motores, complejidad media |
| `gpt-6.2-sol` `high` | Alternativa para problemas complejos que no exijan Astra y fallback autorizado si Astra no está disponible o no resulta adecuado |
| `gpt-6.3-astra` `medium` | Arquitectura compleja, seguridad, diseño visual avanzado, Competitive Coach avanzado, integración compleja |
| `gpt-6.3-astra` `high` | Spatial Intelligence, Game State Engine, parser y estructuras binarias, reconstrucción de estados, diseño experimental, validación científica, Machine Learning complejo |

Astra se elige por **dificultad real, riesgo y valor esperado**, no por defecto: un backend, una API o una prueba convencional sigue siendo Sol `medium`, y la presentación, Luna. Autorizado el 2026-12-18 solo `gpt-6.3-astra` `medium` y `high`; **`xhigh`, `max`, `ultra`, Persistent mode y agentes adicionales no están autorizados** y requieren autorización expresa y un cambio del lanzador. El catálogo local de Codex (`codex debug models`) ofrece esos niveles, pero eso no los autoriza.

**Escalado autorizado:** dentro de un bloque Research & Critical ya autorizado se puede pasar de Sol `medium` a `high`, o de Astra `medium` a `high`, sin pedir permiso aparte, salvo que el encargo lo limite. Se registran la justificación y el esfuerzo usado. Autorización expresa del usuario para este proyecto, que sustituye aquí la regla global de autorización previa para `high`. No se repite una implementación correcta solo por usar un modelo más potente, ni se amplía el alcance por disponer de más razonamiento. Pasar de Sol a Astra (otro modelo, no otro esfuerzo) se decide por la dificultad real y se registra; no es un escalado automático. Los modelos o esfuerzos ajenos al lanzador siguen requiriendo autorización.

## Profundidad técnica y rigor

- Se usa el método que mejor resuelva cada problema (ingeniería y ciencia de datos espaciales, estadística, grafos, algoritmos temporales, simulación de eventos discretos, optimización, modelos probabilísticos, reconstrucción de estados, features, ML, recomendación, evaluación experimental), empezando por lo determinista e interpretable cuando baste. No es una lista de tareas, y la complejidad o el esfuerzo no descartan por sí solos una opción.
- Si la mejor solución necesita dependencias, fuentes, permisos o infraestructura nuevos, se **presenta con su justificación**; no se descarta en silencio ni se incorpora sin autorización.
- Siempre: referencias independientes, desarrollo separado de evaluación, baselines, métricas adecuadas, sensibilidad e incertidumbre, sin data leakage, reproducibilidad, compatibilidad por build y distinción entre observado, reconstruido, estimado e hipótesis. Un modelo más potente no sustituye la evidencia.

## Reuse Before Build

Antes de desarrollar un motor o componente significativo se comprueba si hay implementaciones públicas relevantes y se decide: adoptar, adaptar, reutilizar el algoritmo, usar de referencia, validar contra ellas, desarrollar o descartar. La comprobación es proporcional a la complejidad: no se exige en correcciones menores ni para lo ya estudiado (`research/` y [docs/research/](research/external_technology_review.md)). Se decide con lo que hace el código, no con el README, y se valoran la evidencia, la compatibilidad por build, la licencia del código y de los datos, la seguridad y el mantenimiento. Consultar código público no autoriza a ejecutarlo, instalarlo ni copiarlo.

## Autorización de bloque

Un bloque funcional autorizado puede incluir diagnóstico, diseño técnico, implementación, delegación a Codex, pruebas, auditoría, corrección de defectos, documentación, commit e integración local. Cubre **solo lo que nombra**.

- Dentro del alcance no se piden aprobaciones intermedias. Los detalles de implementación quedan a criterio de Claude y Codex, respetando requisitos y criterios de aceptación.
- Si el bloque autoriza la integración local y cumple sus criterios, se integra sin preguntar de nuevo. `main`, el merge y los PR no van incluidos salvo que se nombren; el push solo en los términos de «Sincronización».
- Se pide autorización adicional **solo** ante: cambio relevante de alcance; decisión arquitectónica irreversible o no contemplada; dependencia nueva; cambio de privacidad, seguridad o permisos; acceso a datos privados; riesgo legal; necesidad de cambiar algoritmos ajenos al bloque; incumplimiento significativo de los criterios; modelo o esfuerzo no autorizado (el escalado a Sol `high` de «Modelos y esfuerzo» ya lo está).

## Sincronización

Decisión del usuario, 2026-12-13.

**Contexto entre Claude Code, Codex y ChatGPT.** `docs/TECHNICAL_STATE.md` es el documento principal del estado vigente y el punto de entrada de ChatGPT, que consulta los demás en GitHub según necesidad. Al cerrar cada bloque funcional se actualizan en él estado técnico, capacidades, versiones, validaciones, limitaciones, commits y próximos pasos, y los demás documentos solo cuando cambian arquitectura, metodología, prioridades o producto. No se duplica documentación ni se recorta información técnica para acortarla. Sin acceso remoto, al Product Owner se le indican solo los archivos que deba reemplazar (por norma, `TECHNICAL_STATE.md`).

**GitHub.** Al cerrar un bloque auditado y autorizado, Claude puede publicar con push normal la rama `feature/alpha-03-p0` en `origin` (repositorio `DiegoGebauer/rts-performance-lab`, **público** desde el 2026-12-14 por decisión del usuario). Es además la rama por defecto del repositorio: cada push cambia la portada pública. Lo publicado queda visible al instante y no se puede retirar con seguridad, así que la revisión es previa al push:

1. `origin` es ese repositorio.
2. Se revisan los commits que se van a transmitir (`git log HEAD --not --remotes=origin`), no solo el árbol final: sin grabaciones, datasets, catálogos restringidos, iconos del juego, credenciales, configuración privada, datos personales (tampoco nicks, identificadores de partida ni rutas de usuario) ni texto o código de terceros sin licencia compatible; las capturas, solo sintéticas.
3. Las exclusiones de Git siguen cubriendo esas categorías.
4. **Paso obligatorio, sin excepciones:** con los commits ya creados y antes de cada push se ejecuta `python scripts/prepush_check.py` (correos, identificadores, términos de la lista local `data/private_eval/denylist.txt`, binarios y posibles cifras de datos privados en prosa, comentarios y mensajes). No se publica hasta haber leído cada aviso y descartado o corregido su causa. La herramienta no reconoce toda cifra, así que los documentos y especificaciones pendientes se leen igualmente. No es un hook: ejecutarla es responsabilidad de quien publica.
5. **Resultados y datos derivados de grabaciones propias no se publican**, tampoco agregados ni rangos: van a `data/private_eval/`. Los encargos de Codex que los necesiten se escriben sin ellos.
6. Las búsquedas se limitan a archivos versionados (`git grep`, `git ls-files`) o a rutas autorizadas; nunca búsquedas recursivas desde la raíz, que alcanzan `data/`.

Si algo falla se detiene **solo** la sincronización y se informa; el historial no se reescribe sin autorización. Nunca: push o merge a `main`, force push, cambios de visibilidad, cambios en el PR #1, publicar datos restringidos ni usar credenciales fuera de los mecanismos habituales de Git. Otra rama requiere autorización. Codex no tiene red ni hace operaciones remotas.

## Cierre de cada delegación

Al terminar la auditoría, antes de dar la delegación por cerrada (comprobación de solo lectura; informa, no corrige):

```powershell
.\.venv\Scripts\python.exe scripts\dev_precheck.py --closeout
```

1. **Integración:** la implementación está integrada (cambios aplicados y confirmados en la rama de la fase, o descartados con autorización) y la rama del worktree está contenida en ella.
2. **Estado del worktree:** `git -C <worktree> status`. Sin cambios pendientes. Si los hay, se informa de ellos; **no se descartan** (ni los de otra delegación) sin autorización.
3. **Procesos:** los que nombran el worktree (un `codex exec`, servidores de pruebas). Se detienen, por PID, solo los que inició esta delegación; los ajenos (la aplicación de escritorio de Codex, sesiones del usuario) no se tocan.
4. **Informe:** se dice si el worktree queda disponible para reutilizarse o qué lo impide. Con la delegación sin cerrar, no se lanza otra en el mismo worktree.
5. **Registro:** se completa la línea de `quota_log.md`.

## Claude Code 2.1.352: qué se aprovecha

Revisado el 2026-12-18 contra el registro de cambios oficial; 2.1.352 es la última versión publicada y la instalada. Solo se incorpora lo que aporta valor sin ampliar permisos.

| Novedad | Decisión |
|---|---|
| Los agentes de workflow continúan donde se quedaron tras un límite de uso o al reanudar | Vale para trabajo de Claude. Una delegación a Codex es un proceso aparte: tras un límite, antes de relanzar se comprueba el worktree con `--closeout` y no se repite una implementación ya hecha |
| Procesos en segundo plano (más de un minuto, subagentes detenidos, `claude --bg --resume`) | Se aplica el cierre de delegación: solo se detienen los procesos propios, por PID |
| Worktrees: seguridad al eliminar y `EnterWorktree` en runners autohospedados | Sin cambio: el worktree de Codex lo gestiona el lanzador y no se elimina ni reutiliza con cambios pendientes |
| `/code-review --stack` (rama y las apiladas, hallazgos por rama) | Disponible para revisar ramas apiladas, que hoy no hay (`codex/<tarea>` se integra en la rama de la fase). Sin `--comment`: no se publica en GitHub sin autorización |
| Compactación (menos crecimiento de transcripciones, `/compact` conserva el historial en pantalla) | Mejora automática; no requiere cambios |
| Reglas de denegación y consulta por parámetro de una herramienta MCP | No se aplica: Codex no usa MCP (se fuerza en el preflight) y los permisos de Claude no se editan. Los MCP de Claude Code están en [mcp_tools.md](mcp_tools.md) |
| `OTEL_LOG_TOOL_NAMES`, `pluginRedirects` y novedades de plugins | No se activan: telemetría y plugins nuevos no están autorizados |

Una única sesión principal orquesta; las revisiones independientes y las delegaciones aisladas se hacen solo cuando están justificadas.

## Cuota y contexto

El objetivo es evitar trabajo redundante, no limitar capacidades.

- Partir de los documentos vigentes: no reconstruir decisiones tomadas, repetir investigaciones resueltas ni leer archivos completos sin necesidad.
- No repetir pruebas sin cambios que lo justifiquen.
- Agrupar tareas relacionadas y delegar funcionalidades completas, no microtareas.
- Una especificación compacta por bloque; sin planes ni diagnósticos duplicados.
- Claude corrige directamente los defectos menores que detecte al auditar. Una sola ronda automática de corrección entre agentes.
- Pruebas específicas durante el desarrollo; suites obligatorias al cierre.
- La documentación se actualiza una vez, al cerrar el bloque. En `quota_log.md` se registra lo disponible: modelo y esfuerzo, tokens, delegaciones, rondas de corrección, criterios cumplidos, regresiones y capacidades entregadas. Los tokens no miden por sí solos la productividad.
- Nada de esto relaja el aislamiento, el preflight, la privacidad, la validación independiente de motores, parser y algoritmos críticos, ni los criterios científicos.

## Niveles de trabajo

El nivel se elige por **complejidad y riesgo**, no por el número de archivos o líneas. En caso de duda, el nivel superior. Un cambio pequeño que toque algoritmos de `metrics/` o `events/`, el parser, un contrato de API, dependencias, privacidad o permisos nunca es Fast Fix.

| Nivel | Cuándo | Quién implementa | Plan | Auditoría y pruebas |
|---|---|---|---|---|
| **Fast Fix** | Corrección o ajuste dentro de un alcance ya aprobado y de bajo riesgo: presentación, texto, pruebas, documentación, defecto con causa identificada | Claude, directamente y con el contexto ya cargado. Si se delega: `gpt-6-luna` `low` | Ninguno adicional: el alcance aprobado es el plan | Tipos, lint y pruebas del área; e2e filtrado (ver «Pruebas») |
| **Feature** | Funcionalidad acotada, con especificación en `docs/tasks/` | `gpt-6-luna` `medium` para presentación e integración sencilla; `gpt-6.2-sol` `medium` para motores, API y lógica con estado | Especificación dentro del bloque autorizado | Auditoría enfocada: diff contra los criterios, pruebas específicas, una suite de regresión pertinente y capturas solo de las vistas tocadas |
| **Research & Critical Engineering** | Parser, algoritmos de `metrics/` y `events/`, motores de estado, cualquier dato que exija validación contra una verdad de campo | `gpt-6.2-sol` `medium` o `high` según la dificultad («Modelos y esfuerzo») | Criterios de validación fijados antes de medir, en el bloque autorizado | Validación independiente (una revisión de solo lectura, distinta de quien implementó), verdad de campo, suite completa en el worktree, Pyright frente a la base y comparación de métricas |

Reglas comunes:
- Una tarea pequeña con el alcance ya aprobado no necesita planificación adicional. Un encargo delegado ya es un plan aprobado: la especificación lo declara y Codex implementa sin volver a pedirlo.
- Claude resuelve directamente las correcciones menores que el usuario haya autorizado (típicamente, defectos con causa conocida detectados en la auditoría). Delegar una ronda más cuesta más cuota que corregirlas.
- Una sola ronda automática de corrección entre agentes; otra requiere autorización.
- Sin autorización del usuario (la del bloque vale) no hay commit en la rama de la fase ni merge. El push sigue «Sincronización».
- Modelos y esfuerzos admitidos por el lanzador: `gpt-6-luna` (`low`, `medium`), `gpt-6.2-sol` (`medium`, `high`) y `gpt-6.3-astra` (`medium`, `high`). Cualquier otro (por ejemplo `gpt-6.2-astra`, o `xhigh`/`max` en cualquier modelo) requiere autorización y un cambio del lanzador. Registrar modelo y esfuerzo de cada delegación.

Claude investiga, dirige lo visual y valida con sus herramientas; esas herramientas no pasan a Codex: lo que necesite saber va escrito en la especificación.

## Comprobación previa

Antes de empezar, según lo que la tarea necesite:

0. **Atajo:** `scripts/dev_precheck.py` (solo lectura) hace las comprobaciones 2 a 5 según las banderas que se le pasen; no sustituye al preflight ni lo debilita:
   ```powershell
   .\.venv\Scripts\python.exe scripts\dev_precheck.py --worktree --web --servers --spec docs\tasks\<tarea>.md --model <modelo> --effort <esfuerzo>
   ```
1. **Delegación a Codex:** el preflight es obligatorio y se repite al lanzar (sección «Aislamiento»). Sin él no se delega.
2. **Estado Git:** `git status` del repositorio y del worktree; el worktree debe estar limpio y en la rama esperada.
3. **Puertos, si la tarea levanta servidores** (e2e, capturas, API): 3000 (web), 8000 (API) y 8100 (API simulada) deben estar libres.
   ```powershell
   Get-NetTCPConnection -State Listen -LocalPort 3000,8000,8100 -ErrorAction SilentlyContinue
   ```
   Si hay un proceso, se identifica y se informa. Nunca se detiene uno que el usuario haya iniciado (por ejemplo `run_web.bat`): se le pide que lo cierre. Solo se detienen, por PID, los procesos que inició el propio agente.
4. **Entorno:** `.venv` y `.venv-web` del repositorio principal; `node_modules` del worktree para el trabajo web.
5. **Autorizaciones:** la especificación (o el mensaje del usuario) lista lo autorizado: alcance, nivel, modelo y esfuerzo, commits e integración. Si falta una, no se empieza esa acción.

## Pruebas

Se conserva toda la cobertura existente; lo que cambia es **qué se ejecuta y cuándo**.

| Alcance | Se ejecuta |
|---|---|
| Fast Fix web | `npm run typecheck`, `npm run lint`, `npm run test:unit` y el e2e del área (`npx playwright test e2e/<archivo>` o `-g "<título>"`) |
| Capturas | `RTSLAB_SHOTS=economy,military,performance,4v4` selecciona las vistas; sin la variable se ejecutan todas |
| Feature web | Lo anterior más la suite e2e relacionada (i1, c1, r1b, inventory, w1 según el área) |
| Python acotado | `unittest` del módulo afectado, en el worktree |
| Research & Critical, o antes de integrar un cambio de motor o parser | **Suite completa obligatoria** en el worktree (`PYTHONPATH=src`, nunca en el repositorio principal) y Pyright frente a la rama base |

Los servidores de Playwright usan puertos fijos; no se ejecutan dos suites a la vez. `RTSLAB_ALLOW_PRIVATE_RECORDINGS` no se define nunca desde un agente.

## Skills y herramientas: activación selectiva

La especificación indica en una línea `Skills:` cuáles aplican; Codex lee solo esas. Claude las carga bajo demanda según la tarea.

| Tarea | Skills de dominio |
|---|---|
| Parser, métricas o eventos | `aoe2-replay-analytics`, `aoe2-data-validation` |
| Catálogo, disponibilidad, contras, costes | `aoe2-domain-expert` |
| Clasificación de estrategia | `aoe2-strategy-analyst` |
| Redacción del Match Review, hallazgos, Key moments y su registro en contrato y catálogo web | `aoe2-competitive-coach` |
| Game State Engine: colas, cancelaciones, órdenes netas, cotas, producción | `aoe2-game-state` (con `aoe2-replay-analytics`) |
| Análisis espacial y táctico, recursos, destinos y Tactical Map | `aoe2-spatial-analysis` |
| Validación con verdad de campo, datos privados, publicación | `aoe2-data-validation` |

Herramientas, siempre bajo demanda y sin ampliar permisos:
- `frontend-design`: solo para una pantalla nueva. El frontend Obsidian actual es suficiente para esta etapa.
- `dataviz`: solo para un gráfico nuevo; los tokens de Obsidian prevalecen sobre su paleta.
- Playwright: la suite `@playwright/test` es la regresión; `playwright-cli` solo para explorar una vista nueva.
- Context7: solo para APIs de librerías que el código aún no usa (Next, React, Recharts, Playwright, FastAPI).
- Serena MCP (navegación semántica y dependencias) y Chrome DevTools MCP (diagnóstico visual, rendimiento y accesibilidad): **solo Claude Code, bajo demanda y con las restricciones de [mcp_tools.md](mcp_tools.md)**, que es su fuente única. No sustituyen a `git grep` ni a Playwright; sin ahorro de tokens demostrado.
- Pyright: en trabajo Python y en la auditoría de Feature y Critical.
- `systematic-debugging`: Feature y Critical con un fallo no trivial o tras dos intentos fallidos. `verification-before-completion`: antes de afirmar «terminado» en Feature y Critical; en Fast Fix basta ejecutar y leer el comando de verificación. Ambas viven como skills independientes en `.claude/skills/` (copias locales, no versionadas; MIT, procedencia en cada carpeta) y el plugin Superpowers está desactivado solo en este proyecto.
- `ml-system-design-review` y `ai-stage-gate` (globales): para las fases de Machine Learning y para hitos de producto, no para los incrementos habituales.

Skills de dominio **creadas**: `aoe2-game-state` y `aoe2-spatial-analysis` (Skill Consolidation 1, 2026-12-18). **Evaluadas y sin crear** por falta de procedimientos consolidados: `aoe2-combat-analysis` (counters y progresión ya viven en `aoe2-competitive-coach` y `aoe2-domain-expert`; los hechos de combate son teóricos y sin proveedor de efectos verificado) y `aoe2-player-modeling` (un solo bloque descriptivo, Player Performance v1, sin fase de ML). Se crean cuando dos bloques repitan el mismo procedimiento y el usuario lo apruebe. Ver `docs/dev_tooling_proposal.md`.

### Mantenimiento de las skills (ligero)
Al cerrar un bloque, antes del commit y en el mismo commit, Claude se pregunta en un minuto: ¿el desarrollo aportó un procedimiento repetible, un error frecuente o un criterio de detención nuevos, o dejó desactualizada una afirmación de una skill?
1. **Dónde vive:** una regla o un contrato, en el código y su documento técnico; una decisión, en `product_decisions.md`; el estado, en `TECHNICAL_STATE.md`; un procedimiento, error frecuente o criterio de detención reutilizables, en la skill. La skill enlaza al documento y no copia cifras ni reglas.
2. **Cómo:** edita solo la sección afectada; `SKILL.md` conciso (unos 6 KB como máximo) con detalle bajo demanda en las referencias; sin duplicar `AGENTS.md`, `CLAUDE.md` ni los documentos técnicos.
3. **Comprueba** que las rutas que cita existen (`git ls-files`) y que el registro de esta tabla sigue vigente.
4. **Anota** en el «Resultado» del encargo una línea `Skill delta:` (ninguno, o la skill y la sección). Una skill nueva, o un archivo de referencia nuevo dentro de una skill, necesita aprobación y su entrada en `.gitignore`.
Las skills las edita Claude; Codex solo lee las que cita la línea `Skills:` del encargo.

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
- Lectura denegada a `data/`, `config.local.toml`, `research/_local/`, `research/_private/`, `.playwright-cli/` y `.env` del repositorio principal.
- Sin MCP, plugins, conectores, búsqueda web, navegador, control del escritorio, subagentes, hooks, `notify` ni reglas de aprobación propias.
- Se retiran del entorno las variables cuyo nombre contiene KEY, SECRET, TOKEN, PASSWORD o CREDENTIAL.
- Solo se admiten los pares modelo/esfuerzo del lanzador y encargos de `docs/tasks/`. El preflight comprueba además que cada par exista en el catálogo local de Codex (`codex debug models`), porque un encargo vacío no valida el modelo. Las skills de `~/.agents/skills` siguen disponibles.

Al delegar, el lanzador pide a Codex los eventos `--json`, los reenvía tal cual y añade una línea `REGISTRO` con el modelo y esfuerzo **solicitados**, la duración, el código de salida y el uso que Codex informa (entrada, entrada en caché, salida y razonamiento). El uso de `turn.completed` es acumulativo, así que se informa el último evento y nunca se suman. Los eventos no traen el modelo efectivo: se lee, solo de **esta** delegación (el archivo de sesión cuyo nombre lleva el id del hilo), el modelo y el esfuerzo de `turn_context` y el total de tokens, sin leer nada de la conversación. El registro dice si lo efectivo coincide con lo solicitado y si el uso coincide con el del registro de Codex; si no es observable, lo dice (`no observable`). Lo que el modelo diga de sí mismo no es evidencia. Ninguna restricción cambia.

Un modelo opcional no disponible en el catálogo local de Codex solo bloquea las delegaciones a **ese** modelo; para los demás es un aviso.

El lanzador se detiene sin delegar si algo no se cumple, si el worktree contiene `.codex/` o `.agents/`, o si una ruta privada existente no tiene su denegación.

### Permisos de Windows
Las denegaciones de lectura son ACL para el grupo `CodexSandboxUsers` (no afectan a tu usuario). **El lanzador nunca crea una nueva:** si falta, se detiene; añadirla requiere autorización. Para retirarlas: `icacls <ruta> /remove:d CodexSandboxUsers`. El propio sandbox de Codex concede además sus permisos de trabajo sobre el worktree y las temporales.

## Limitaciones de aislamiento de lectura
- El perfil concede **lectura sobre el resto del disco**: la denegación es una lista de exclusión, no de inclusión. Esto incluye, en principio, las grabaciones originales, la carpeta de Codex (con sus credenciales), otras carpetas de usuario y otros proyectos. No se ha comprobado qué lee realmente la cuenta del sandbox fuera de las rutas listadas.
- Del repositorio principal siguen legibles `.git/` (historial y autoría), `.claude/` y `.venv/`.
- Si `config.local.toml` apunta los datos a otra carpeta, esa carpeta no está protegida.
- Lo que Codex lee entra en el contexto del modelo, aunque sus comandos no tengan red. La única barrera ahí es la instrucción de `AGENTS.md`.
- El preflight prueba permisos con `codex sandbox`, el perfil resuelto y la validación de `codex exec`. No prueba la herramienta de edición en una sesión real: la auditoría no se omite.

## Especificación que recibe Codex

```markdown
Delegado por Claude. Plan aprobado por el usuario el <fecha>: este encargo es el plan, implementa directamente.
Nivel: Feature | Research & Critical. Modelo y esfuerzo: <modelo> <esfuerzo>.
Objetivo:
Archivos que puedes modificar:
Fuera de alcance:
Requisitos y criterios de aceptación:
Skills: <las aoe2-* que apliquen; ninguna si no aplica>
Pruebas (filtradas al alcance): con PYTHONPATH=src, <repo principal>\.venv\Scripts\python.exe -X utf8 -m unittest <módulo> (la suite completa es obligatoria en Research & Critical y antes de integrar cambios de motor o parser; el encargo la pide en esos casos)
Tipos: pyright --pythonpath <repo principal>\.venv\Scripts\python.exe
Prohibido: commits, instalar dependencias, subagentes, leer datos privados.
Informa: cambios por archivo, pruebas ejecutadas, lo no verificado y desviaciones.
```

## Auditoría
- `git -C <worktree> status` y `diff`: cualquier archivo fuera de la lista invalida la entrega.
- Pruebas según el nivel (tabla «Pruebas») y, en Feature y Critical, comparación de Pyright con la rama base.
- Si cambian `metrics/` o `events/`, comparar métricas con la línea base de las grabaciones.
- Una sola ronda de correcciones; otra requiere autorización. Lo menor y con causa conocida lo corrige Claude directamente si el usuario lo autoriza.

## Registro de cuota por incremento

Una línea por incremento en `docs/quota_log.md`. Sin telemetría externa: Claude la rellena al cerrar el incremento, copiando el uso de la línea `REGISTRO` del lanzador. La cuota es aproximada, leída a mano de `/usage` o del panel de Codex, y solo se anota si es observable. Los tokens, los créditos y la cuota de suscripción **no se convierten entre sí**. Si falta un dato, no bloquea el cierre; no se repite un desarrollo para comparar modelos: el rendimiento se compara con las tareas reales, de forma progresiva.

```markdown
| Fecha | Incremento | Nivel | Implementó (modelo y esfuerzo) | Rondas | Cuota aprox. (Claude / Codex) | Nota |
```

Desde el 2026-12-18 hay además una tabla de **registro detallado** (modelo y esfuerzo, tokens de entrada, en caché, salida y razonamiento, duración, intentos y rondas, defectos, criterios de aceptación y cuota observable). Las filas anteriores no se reescriben.

La nota solo explica sobrecostes (una ronda extra, pruebas repetidas, compactación del contexto) para decidir qué ajustar.
