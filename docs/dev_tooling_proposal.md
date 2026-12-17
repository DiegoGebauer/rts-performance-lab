# Propuestas del sistema de desarrollo (pendientes de aprobación)

**Estado (2026-12-11): puntos 1 y 5.4 aplicados; el resto sigue siendo propuesta.** Surge de la auditoría de solo lectura del 2026-12-11 y del flujo de tres niveles de `docs/agent_workflow.md`. No cambia las reglas de privacidad, seguridad ni el preflight, y no amplía permisos de ningún agente. Cada punto marcado «requiere autorización» necesita la aprobación expresa del usuario antes de ejecutarse.

## 1. `systematic-debugging` y `verification-before-completion` como skills independientes

**Aplicado.** Las copias están en `.claude/skills/` con su `LICENSE-superpowers.txt` y una línea de procedencia en cada archivo; Superpowers está en `false` solo en `.claude/settings.local.json` y sigue instalado globalmente. Lo siguiente describe lo propuesto y ejecutado.

Objetivo: conservar ambas y poder desactivar el plugin Superpowers completo **solo en este proyecto**, eliminando su hook de inicio y otras 13 skills que duplican nuestro flujo.

**Procedencia y licencia.** Plugin `superpowers` 7.0.2 (marketplace oficial de Claude), autor Jesse Vincent, licencia **MIT** (el archivo `LICENSE` del plugin la incluye). La MIT permite copiar y modificar a condición de conservar el aviso de copyright y el texto del permiso en las copias.

**Dependencias de cada skill** (verificadas leyendo las dos carpetas):

| Skill | Archivos | Dependencias externas |
|---|---|---|
| `verification-before-completion` | `SKILL.md` (3,6 KB) | Ninguna |
| `systematic-debugging` | `SKILL.md` (9,5 KB) + `root-cause-tracing.md`, `defense-in-depth.md`, `condition-based-waiting.md` | `SKILL.md` cita `superpowers:test-driven-development` (línea 177) y `superpowers:verification-before-completion` (189). Además `condition-based-waiting.md` remite a un ejemplo `.ts` y `root-cause-tracing.md` a un script `find-polluter.sh` |

**Propuesta de copia:**
1. Ubicación: `.claude/skills/<nombre>/` del proyecto. El `.gitignore` solo versiona los cinco `aoe2-*`, así que las copias quedarían locales y fuera del repositorio. Eso evita añadir texto de licencia de terceros al repositorio (regla de `AGENTS.md`); el aviso MIT se guarda junto a ellas en un `LICENSE-superpowers.txt` local.
2. Se copian los `SKILL.md` y los tres `.md` auxiliares. **No** se copian el ejemplo `.ts` ni `find-polluter.sh`: son material ejecutable sin uso en este proyecto, y se eliminan las dos frases que los citan.
3. Ediciones mínimas, anotadas en una línea de procedencia al inicio de cada archivo: la referencia a `superpowers:verification-before-completion` pasa al nombre local; la referencia a `test-driven-development` se sustituye por «escribe primero una prueba que falle»; «your human partner» se deja tal cual para no divergir del original.
4. Desactivar Superpowers en este proyecto: poner `superpowers@claude-plugins-official` en `false` en `.claude/settings.local.json` (archivo local, no versionado). El plugin está instalado con ámbito local, así que no afecta a otros proyectos. No se desinstala nada.
5. Las skills de otros proyectos no cambian. En proyectos donde Superpowers siga activo habrá dos versiones con nombre distinto (`systematic-debugging` y `superpowers:systematic-debugging`); no es conflicto.

Las dos skills siguen disponibles como skills del proyecto. Para volver atrás basta poner el plugin en `true` y borrar las dos carpetas.

## 2. Revisión de `ai-stage-gate`

- **Qué es:** proceso de revisión de hitos (Go/Kill/Pivot) para productos de IA, con seis etapas y comprobaciones de valor, viabilidad técnica, datos y ética. Hermana de `ml-system-design-review`.
- **Duplicidad con nuestro workflow:** ninguna real. Nuestro flujo gobierna incrementos de implementación (tres niveles, auditoría, integración); `ai-stage-gate` gobierna decisiones de producto entre etapas (idea, prototipo, beta, lanzamiento, escala).
- **Riesgo de confusión:** su «Fast Track» y nuestro «Fast Fix» suenan parecido. Son cosas distintas.
- **Recomendación:** conservarla global, sin uso en incrementos habituales. Candidata natural para hitos como el inicio de Machine Learning o de Player Intelligence, y el lanzamiento del micro-SaaS. Con `ml-system-design-review` forma el par para las fases de ML.

## 3. Skills de dominio futuras (actualizado el 2026-12-18)

**Creadas** en Skill Consolidation 1: `aoe2-game-state` y `aoe2-spatial-analysis`. **Evaluadas y sin crear**: `aoe2-combat-analysis` y `aoe2-player-modeling` (motivos en `docs/tasks/skill_consolidation_1.md`). El resto de esta sección es la propuesta original.

Se crean con la tarea de investigación de su motor (nivel Research & Critical), con `skill-creator`, de unos 3–5 KB cada una, y sin guardar datos del juego (el conocimiento sigue viviendo en el catálogo).

| Skill futura | Cubre | Relación con las existentes |
|---|---|---|
| `aoe2-game-state` | Game State Engine, Technology State Engine, housed y producción militar bloqueada, recursos y producción efectiva: qué se puede reconstruir de los comandos, reglas de simulación y niveles de evidencia | Absorberá la sección «Requiere reconstruir el estado» de `aoe2-replay-analytics` y `research/game_state_engine.md` |
| `aoe2-spatial-analysis` | Posicionamiento y análisis espacial: coordenadas, mapas, ubicación de edificios y movimientos | Nueva; depende de lo que el parser exponga (no se modifica ahora) |
| `aoe2-combat-analysis` | Counters, cambios de composición y contraataques | Continuación de `aoe2-competitive-coach` y `aoe2-domain-expert` (los contras son hipótesis, no hechos) |
| `aoe2-player-modeling` | Player Intelligence, historial de partidas y fuentes de características para ML (por ejemplo Investment by age) | Se coordina con `ml-system-design-review`; privacidad de datos de jugadores por defecto |

## 4. Armonización propuesta de las reglas globales

**No se modifican los archivos globales.** Texto propuesto, para que lo revises; cada cambio indica en qué archivo iría.

**`~/.codex/AGENTS.md`, sección «Flujo y alcance»**, tras «Antes de implementar, presenta un plan y espera mi aprobación…»:
> Excepción: un encargo delegado por Claude cuya especificación declara un plan aprobado ya es ese plan; impleméntalo directamente sin volver a presentarlo.

**`~/.claude/CLAUDE.md`, sección «Rol»**, al final:
> Autorización permanente para correcciones menores: dentro de un alcance ya aprobado, resuelve directamente (sin delegar) los ajustes de presentación, texto, pruebas y documentación y los defectos con causa identificada. Nunca para algoritmos, parser, contratos de API, dependencias, privacidad o permisos. Informa de lo que cambiaste.

**`~/.claude/CLAUDE.md`, sección «Delegación a Codex»**, sustituir la primera viñeta por:
> Delega las implementaciones aprobadas mediante el plugin oficial de Codex (`/codex:rescue`), salvo las que te haya autorizado a hacer directamente o que el proyecto canalice por otro lanzador. Las reglas de aislamiento del proyecto prevalecen siempre. Si no está disponible o falla, infórmame.

**`~/.claude/CLAUDE.md`, tabla de modelos**, añadir una nota bajo la tabla:
> La complejidad y el riesgo deciden el modelo, no el número de archivos o líneas. Para motores se parte de `gpt-6.2-sol` `medium`; `high` solo con justificación y autorización. Los pares que el lanzador de un proyecto admita pueden ser un subconjunto de esta tabla.

**`~/.claude/CLAUDE.md`, sección «Revisión»**, añadir:
> Tras la auditoría, lo menor y con causa conocida lo corrige Claude directamente si lo he autorizado; una nueva ronda de Codex solo con mi autorización.

**`~/.claude/CLAUDE.md`, sección «Skills, MCP y contexto»**, añadir:
> Las skills y plugins se activan por tarea según el flujo del proyecto; un plugin que obligue a invocar skills «ante un 1 % de probabilidad» no se usa como política por defecto.

**Reglas de privacidad:** la fuente canónica es `AGENTS.md` del proyecto y la sección «Seguridad, privacidad y costos» del global; las skills y documentos remiten a ellas en lugar de repetirlas. Ningún texto de esta propuesta las relaja.

**Conflicto que decide el usuario:** la regla global dice que `high` requiere autorización previa y el proyecto tenía una autorización permanente (2026-12-08) para parser y algoritmos críticos. `docs/agent_workflow.md` ahora exige justificación en el plan y autorización al aprobarlo, que es la lectura más estricta.

## 5. Decisiones de configuración

1. ~~Crear las copias de las dos skills y desactivar Superpowers en este proyecto~~ (aplicado, punto 1).
2. Aplicar el texto de armonización a los dos archivos globales (punto 4). **Pendiente de autorización**, después de revisar el diff.
3. Descartado por ahora: quitar la copia global de `frontend-design` y desconectar conectores; se conservan para otros proyectos.
4. ~~Crear `scripts/dev_precheck.py`~~ (aplicado: solo lectura, complementa a `codex_preflight.py`; pruebas en `tests/test_dev_precheck.py`).
5. Pendiente, sin autorización: archivar en `docs/tasks/archive/` las especificaciones de incrementos cerrados. No es una prioridad: no cargan contexto salvo en una búsqueda.
