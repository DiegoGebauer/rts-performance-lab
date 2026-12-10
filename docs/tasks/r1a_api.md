Delegado por Claude. **Plan aprobado por el usuario el 2026-12-09** (R1, dividido en R1a API y R1b web; este es el primero). Lee `AGENTS.md`, `api/README.md` y `docs/tasks/w1a_api.md` (contrato y seguridad de W1, que **se conservan**). Modelo `gpt-6.2-sol`, esfuerzo `medium`. Rama `codex/r1a-api` (desde `feature/alpha-03-p0`). Lanzador: `scripts/codex_preflight.py`.

## Por qué existe este encargo
W1 devolvía solo participantes, llegadas de edad, totales de aldeanos/casas, Idle TC y un build order truncado. El laboratorio Streamlit (`src/rtslab/ui/`) muestra mucho más y el usuario lo considera el mínimo del producto. **R1a recupera en la API todo lo que el motor ya calcula**, sin inventar nada que el motor no pueda obtener.

La **referencia ejecutable de qué cifras mostrar** es `src/rtslab/ui/data.py` (lógica de las vistas) y `src/rtslab/service.py` (qué guarda). Ese módulo importa pandas; la API **no** (`.venv-web` no lo tiene). Reimplementa la lógica en Python puro.

## Entorno (como W1; no instales nada, no hay red)
- Python de la API: `D:\Python\rts-performance-lab\.venv-web\Scripts\python.exe` (solo lectura). Python del laboratorio, con pandas y `rtslab.ui`: `D:\Python\rts-performance-lab\.venv\Scripts\python.exe` (solo lectura; sirve para la prueba de paridad).
- `PYTHONPATH=<worktree>\src;<worktree>`.
- Pruebas de la API: `PYTHONPATH=src;. <venv-web python> -X utf8 -m unittest discover -s api/tests -t .`
- Pruebas del núcleo (no deben cambiar): `PYTHONPATH=src <venv python> -X utf8 -m unittest discover -s tests`
- Tipos: `pyright --pythonpath <venv-web python> api` (sin diagnósticos nuevos).
- Sin grabaciones reales ni acceso a `data/`: pruebas **sintéticas**.

## Archivos que puedes crear o modificar
Solo `api/**`. Puedes añadir `api/views.py`, `api/findings.py`, `api/identity.py`, y ampliar los existentes. **Fuera de alcance:** `src/rtslab/**`, `tests/`, `scripts/`, `web/`, `requirements*.lock`, `docs/`, `.gitignore`. No cambies algoritmos de métricas ni del parser; si algo no se puede obtener con ellos, devuélvelo como `unknown` con motivo y repórtalo.

## Objetivo A: identificación del jugador propio
Es ayuda de presentación, **no autenticación ni verificación de identidad**; no uses esas palabras en mensajes.
1. **Perfil local** (la API es local, sin cuentas): tabla `settings` en el SQLite existente.
   - `GET /api/profile` → `{configured: bool, masked: string|null}` (p. ej. `"…123"`; nunca el ID completo en respuestas ni en logs).
   - `PUT /api/profile` `{profile_id: string}` (solo dígitos, 1–12). Guarda el ID en la base local (es del propio usuario) y responde igual que `GET`.
   - `DELETE /api/profile` lo borra.
2. **Reconocimiento sin guardar IDs ajenos.** El subproceso ya no descarta `profile_id` sin más: devuelve al proceso padre, **fuera del `MatchAnalysis`**, una lista `[{number, profile_id}]`. El padre calcula `HMAC-SHA256(sal_local, str(profile_id))`, guarda **solo el hash** en una tabla `participants(match_id, number, id_hash)` y descarta el ID. La sal se crea una vez (32 bytes aleatorios, en la base local) y no se exporta. El ID nunca aparece en la respuesta, en logs ni en `result_json`. (El archivo temporal de salida ya se borra en `finally`.)
3. **Resolución en lectura** (no al analizar, para que configurar el perfil después reconozca partidas ya analizadas): `identity = {state: "manual"|"profile"|"unknown", me: int|null, note: string|null}`.
   - Prioridad: selección manual > reconocimiento por perfil > desconocido.
   - Perfil configurado y **exactamente un** participante con hash igual → `profile`. Ninguno o varios → `unknown` con nota ("Tu Profile ID no aparece en esta partida." / "Más de un participante coincide.").
   - Sin perfil configurado → `unknown`, nota "Configura tu Profile ID o elige tu participante."
4. **Selección manual:** `PUT /api/matches/{match_id}/identity` `{player: int|null}` (`null` la borra; el número debe existir en la partida, si no `422 bad_request`). Tabla `identity_overrides(match_id, player)`.
5. Todas las rutas que **modifican** (`POST`, `PUT`, `DELETE`) rechazan un `Origin` distinto del configurado (como ya hace `POST /api/uploads`). CORS permite `GET, POST, PUT, DELETE` solo al origen configurado.

## Objetivo B: contrato v2 (`contract_version: "2"`)
`CONTRACT_VERSION` pasa a `"2"` y entra en la firma. **Las partidas guardadas con contrato 1 no se sirven como v2:** `GET /api/matches/{id}` responde `409` con código nuevo `outdated_analysis` y mensaje "Esta partida se analizó con una versión anterior del motor; vuelve a subir la grabación." (el original no se conserva, es una decisión de privacidad). `POST /api/uploads` de un archivo ya analizado con v1 **vuelve a analizarlo** (la firma cambió).

**Evidencia (invariante, sin cambios):** un dato ausente es `value: null` + `evidence: "unknown"`, nunca `0`. Los valores sueltos usan `Metric {value, evidence, note, unit}`. En **series y listas largas** la evidencia va **por fila o por serie**, no por celda (el JSON sería 5 veces mayor): campo `evidence` en la fila.

Mantén todo lo de v1 (`completeness`, `header`, `compatibility`, `players`, `age_ups`, `production`, `idle_tc`, `warnings`) y **añade**:

| Campo | Contenido | Fuente (como en Streamlit) |
|---|---|---|
| `identity` | ver Objetivo A | lectura |
| `header.duel_confirmed: bool` | `is_confirmed_duel(mode, n_players)` | `ui/data.py: is_duel` |
| `result` | `{state: "determined"\|"unknown", winner: int\|null, resigned: int[], source: str, reliability: str, evidence: "reconstructed"\|"unknown", note}`. Solo hay ganador en duelo confirmado con **un** `RESIGN` (lógica del motor `meta.winner`). **Nunca `my_result`**: lo deriva el cliente con `identity` | `meta.winner`, `result_source` |
| `age_ups[]` | añade `queue_wait_s`, `implied_speed` (Metric) | `age_ups` del motor |
| `comparison` | filas del "Frente a frente" para **todos** los participantes: `{key, label, evidence, values: [{player, metric}]}`. Filas: llegadas a Feudal/Castle/Imperial, primera orden militar, aldeanos pedidos hasta el minuto 10 (solo si dura ≥ 10 min y hay órdenes), unidades militares pedidas, casas ordenadas, comandos/min (no es eAPM) | `participant_rows` |
| `economy.villager_series`, `economy.house_series` | puntos `{player, minute, total, per_building}` acumulados (`per_building` = `null` si coincide con `total`), con `evidence` de serie. Mantén las **dos lecturas** de `amount` ("total" y "por edificio") como en `cum_orders`: siguen sin verificar y el contrato las separa | `cum_orders` |
| `economy.market` | por jugador `{buys, sells}` (Metric `observed`); `null` si no hay registro | `market_orders` |
| `military.units` | por jugador y unidad: `{player, unit, ordered_total, ordered_per_building, first_order_s}` | `unit_distribution` |
| `military.series` | acumulado militar como `economy.*_series` | `cum_orders(...,"military")` |
| `military.techs` | `{player, t_s, tech, is_military, evidence: "observed"}`; `is_military` según `MILITARY_TECHS` | `military_techs` |
| `build_order_totals` | `{player: n}` filas totales | `build_order` |
| `timeline` | eventos compactos `{player, t_s, kind: "age"\|"build"\|"research"\|"train"\|"market"\|"other", what, age, evidence}`: build order **sin entrenamientos de aldeanos** + llegadas de edad + mercado/rendición/borrado/campana, ordenados por `t_s` | `timeline_events` |
| `activity` | `per_minute: [{player, minute, commands}]` solo minutos **completos**; `commands_per_min: {player: Metric}` (`observed`, **no es eAPM**); `by_type: [{player, action, n}]` | `activity`, `commands_per_min`, `action_counts` |
| `limitations` | lista estática `[{code, text}]`: housed, recursos, población, ejército vivo, daño y bajas **no se pueden obtener de una grabación**; órdenes ≠ unidades producidas; Idle TC es una **estimación** (ver abajo) | `ui_design_system.md` §Veracidad |
| `technical` | `{parser, header_parser, refdata, result_schema, engine}` y `idle_sensitivity` (filas del exponente 0,8), sin errores crudos | `render_tecnica` (sin archivo, ruta ni SHA) |

**Idle TC** (decisión del usuario, 2026-12-09): sigue siendo **`estimated`**. **No lo presentes ni lo describas como cota inferior** ni afirmes sesgo alguno. Añade a `limitations` y a `idle_tc` una nota fija: "Estimación, no medición: supone colas nominales sin cancelaciones, rechazos por recursos o población, ni bonos de civilización. Las comparaciones con otra versión del juego mostraron diferencias; su magnitud y sentido en este build no están validados." Conserva `comparable` e `issues` tal cual.

**Build order completo con paginación:** `GET /api/matches/{id}/build-order?player=<n>&offset=0&limit=200` (`limit` ≤ 500, `player` opcional) → `{total, offset, limit, rows: [{player, t_s, kind, what, qty_total, qty_per_building, age, evidence}]}`. `qty_*` solo para entrenamiento (`null` si no aplica). Las filas se guardan completas en la base (nada de truncar a 80); el `MatchAnalysis` solo lleva `build_order_totals`. Respeta el límite de salida del subproceso (5 MiB): si hace falta, comprime la representación, no recortes datos.

## Objetivo C: hallazgos descriptivos (`findings`)
Se calculan **en lectura** con `api/findings.py`, función pura sobre el `MatchAnalysis` almacenado (sin red ni estado), para que se puedan mover luego al motor de recomendaciones. Cada hallazgo: `{id, kind: "descriptive"|"limitation", title, detail, players: int[], values: [{player, metric}], evidence, limitation: string|null}` en español, **neutral** (sin "mejor/peor/error/deberías", sin causas).

| id | Condición | Contenido |
|---|---|---|
| `age_arrival_<age>` | una fila por edad alcanzada por alguien | duelo confirmado, ambos la alcanzaron → "X llegó a Feudal N s antes que Y" (`observed`); si no, qué participantes la alcanzaron. Igualdad → "a la vez" |
| `first_military_order` | hay órdenes militares | tiempos y diferencia (`observed`; "pedida", no producida) |
| `villagers_by_10` | `comparison` lo trae | cifras por jugador (`reconstructed`) |
| `houses_ordered` | hay casas | recuentos (`observed`) |
| `commands_per_min` | hay actividad | cifras (`observed`), aclarando que no es eAPM |
| `idle_tc_peak` | `idle_tc` con valores | edad con mayor estimación por jugador (`estimated`), con la nota de limitación; si `comparable` es falso, no compares jugadores y dilo |
| `military_composition` | hay `military.units` | las 3 unidades más pedidas por jugador (`reconstructed`) |
| `military_techs` | hay techs | recuento por jugador (`observed`) |
| `market_use` | hay registro de mercado con operaciones | compras y ventas (`observed`) |
| `unavailable_scope` | siempre, `kind: "limitation"` | lo que no se puede concluir con una grabación |

Fuera de un duelo confirmado, los hallazgos describen participantes sin compararlos. La **primera persona** ("tú") la pone el cliente con `identity`; la API habla de números de jugador.

## Seguridad y privacidad (sin regresiones)
Todo lo de `docs/tasks/w1a_api.md` sigue vigente (límites de tamaño y de cabecera inflada, subproceso con tiempo y memoria, JSON validado, sin retención del original, sin red, alias `Jugador N`). Además:
- La respuesta y la base **no contienen nombres, IDs de perfil, rutas, nombres de archivo ni chat**. Lista blanca en el subproceso. El `profile_id` solo viaja subproceso → padre, y del padre solo se guarda el hash.
- Los eventos que salen del subproceso se reducen ahí a lo estrictamente necesario (acciones `RESIGN/DELETE/BUY/SELL/TOWN_BELL`, conteo por minuto y por tipo): no se expone la lista completa de comandos.
- El tamaño de salida del subproceso sigue acotado y validado con los esquemas antes de guardar.

## Criterios de aceptación
1. **Paridad numérica** con el laboratorio: `api/tests/test_parity.py` construye un `res` sintético (como `service.analyze`: tablas `production_orders`, `research_orders`, `build_order`, `age_ups`, `idle_tc`, `timeline_extra`, `activity`, `action_counts`, `meta`, `players`) y compara las cifras de `api/views.py` con las de `rtslab.ui.data` (`face_to_face`/`participant_rows`, `cum_orders`, `unit_distribution`, `military_techs`, `market_orders`, `timeline_events`, `activity`, `commands_per_min`). `api/views.py` es **Python puro** (solo biblioteca estándar; sin pydantic ni pandas) para poder ejecutarse en ambos intérpretes; la prueba se ejecuta con `.venv` (que tiene pandas) y se **omite con mensaje claro** si pandas no está.
2. El contrato nuevo valida con `extra="forbid"`; OpenAPI regenerado en `api/openapi.json` (`export_openapi.py`).
3. Identidad: perfil configurado después de analizar reconoce la partida; sin perfil → `unknown`; coincidencia doble → `unknown`; selección manual prevalece y se puede borrar; el `profile_id` **no** aparece en ninguna respuesta, log ni tabla (prueba con cadenas sembradas, también en `participants`).
4. `result.winner` solo en duelo confirmado con un único `RESIGN`; nunca `my_result`.
5. Partida sin edades, sin mercado, sin actividad o sin militar: los bloques salen vacíos o `unknown` con motivo, nunca `0`; la API no se rompe.
6. Contrato 1 guardado → `409 outdated_analysis`; re-subida lo re-analiza.
7. Build order completo paginado: totales correctos, `limit` > 500 → `422`, `player` inexistente → lista vacía con `total` 0.
8. Hallazgos: cada `id` de la tabla con su caso y su caso "no aplica"; ninguno usa lenguaje valorativo (prueba con lista de palabras prohibidas); `idle_tc_peak` jamás contiene "cota", "mínimo" ni "subestim".
9. Idle TC: la nota de limitación está presente y la evidencia sigue siendo `estimated`.
10. Pruebas de seguridad de W1 intactas y en verde; pruebas del núcleo sin cambios; Pyright sin diagnósticos nuevos.
11. **Rendimiento:** un resultado sintético de ~45 min (≈ 3 000 filas de build order por jugador) se serializa por debajo de 2 MiB en `MatchAnalysis` y se sirve en menos de 300 ms.

## Prohibido
Commits, instalar dependencias, subagentes, leer datos privados (`data/`, `config.local.toml`, `research/_local/`, `.env`), editar `src/rtslab/**`, `web/`, locks o `docs/`.

## Informa
Cambios por archivo según los criterios, pruebas ejecutadas y resultado (API y núcleo), diagnósticos de Pyright, lo no verificado, desviaciones y cualquier dato que el motor **no** pudo proporcionar. Esquema de las tablas nuevas.
