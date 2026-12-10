# Auditoría de R1 (R1a API + R1b web + una ronda de corrección), 2026-12-09

Ejecución: Codex `gpt-6.2-sol` `medium` (R1a, R1b y corrección), worktree `codex/r1a-api` → `codex/r1b-web`, sin commits de Codex. Auditoría: Claude. Estado: **sin integrar** (a la espera de aprobación).

## Alcance
R1a solo tocó `api/**`; R1b, `web/**` (más `package.json`/lock con Recharts 3.11.3, instalado por Claude: 37 paquetes MIT/ISC/BSD-3, sin scripts de instalación, 0 vulnerabilidades); la corrección, `web/**` y `api/findings.py`. Ni `src/rtslab/**`, ni `tests/`, ni el motor.

## Verificación
| Comprobación | Resultado |
|---|---|
| API (`.venv-web`) | 33 pruebas, 4 omitidas (requieren pandas) |
| Paridad numérica con `rtslab.ui.data` (`.venv`) | 4/4 |
| Núcleo | 133 pruebas, 5 omitidas (requieren grabaciones) |
| `web`: lint, typecheck, unit | correctos; 9/9 |
| `web` e2e (Edge, API simulada) | 28/28 (ejecutado por Codex) |
| Fixtures de la web frente al contrato real (`MatchAnalysis.model_validate_json`) | 9/9 válidos |
| Subida real de una muestra pública (SAGE, save 67.2, sin validar) por API y web | completa; la web degrada con claridad (catálogo sin validar, datos restringidos, sin cifras inventadas) |
| Privacidad | sin nombres ni IDs en respuestas ni base; solo hash HMAC por participante; el ID propio, en `settings` |
| Capturas | 28 (4 anchos × 7 secciones) revisadas por Claude; sin desbordamiento horizontal a 1280, 1920, 2560, 3440 y 3840 |
| Capturas de estados (sesión 2) | 24 más (4 anchos × Inicio, Ajustes, partida inexistente, contrato antiguo, save sin validar, participante sin identificar): sin desbordamiento ni errores de consola |

## Ronda de corrección (defectos de producto)
Build order con agrupación por defecto (paridad con Streamlit); sección Timeline con detalle de eventos abierto y en columnas; hallazgos sin redundancia; "que tu rival" en segunda persona; cabecera con una sola nota cuando faltan datos.

## Defectos menores conocidos
- El subtítulo de Inicio conserva el texto de W1 ("edades, órdenes e Idle TC") aunque R1 muestra mucho más.
- Inicio y Ajustes quedan casi vacíos en pantallas grandes: sin historial (R2), la portada es solo el formulario de subida.

## No verificado
- Una **partida real completa de build 188329** (única versión de guardado validada hoy): requiere autorización expresa para usar una grabación privada.
- Una advertencia de hidratación de React apareció una vez en modo desarrollo durante el flujo de subida; no se reprodujo en 9 recargas ni en `/` y `/ajustes`.
- Aislamiento POSIX de la API, y rendimiento con una partida real larga (la sintética de 45 min: 1,08 MB y 43 ms).

## Pendientes aceptados (ver `web/PARITY.md`)
Historial y selector de partidas (R2); emblemas e iconos del juego (restricción de assets); observaciones manuales y "reanalizar" (solo laboratorio); detección de la última partida (fuera de principio). Housed, recursos, población, ejército vivo, daño y bajas no se pueden obtener de una grabación.

## Para probarlo (sin integrar)
Ver `docs/web_quickstart.md` §R1.
