# Esquema de datos (PoC, CSV en `data/processed/`, ignorado por Git)

Clave común: `match_id` = primeros 16 hex del SHA-256 de la grabación (identifica el contenido, evita duplicados).
Columna `evidence`: **observed** (comando/mensaje presente en el archivo; una orden NO es una acción completada) ·
**reconstructed** (combinación determinista de observados) · **estimated** (depende de supuestos). Tiempos en ms de reloj de partida (`t_ms`).

| Tabla | Contenido | Claves/columnas principales |
|---|---|---|
| `matches` | Metadatos | match_id, file, sha256, `game_version_file` (nombre), `game_version_header`, `save_version`, `header_validated`, `parser` (mgz real), `header_parser`, `refdata`, duration_ms, `usable`/`parse_complete`/`header_ok`/`end_confirmed`, `errors` (por etapa), `map_id/map_name/map_status` (id declarado en cabecera; MegaRandom no revela el mapa resuelto), n_players, `mode` (ranked_1v1/ranked_team/desconocido) + `mode_source`, leaderboard_ids, me, winner/my_result (solo 1v1 ranked), result_source, result_reliability, `game_build` (cabecera; vacío si el save no está validado), `rating_leaderboard_id`, speed_factor, parse_seconds |
| `players` | Jugadores | match_id, number (=player_id del cuerpo), name, profile_id, civ_id, `civ_status` (ok/not_found/ambiguous/version_no_validada), civ, rating_postgame/rank_postgame (del único leaderboard del modo y solo si el mapeo cuadra; sin contrastar con el juego) |
| `events` | Todos los comandos | match_id, seq, t_ms, player, action, evidence, params (JSON crudo de mgz) |
| `production_orders` | Cola de producción emitida | t_ms, player, unit_id, unit, amount, building_ids, category (villager/military_or_other/non_military) |
| `research_orders` | Investigaciones emitidas | t_ms, player, tech_id, tech, building_ids, is_age_up |
| `build_order` | Órdenes cronológicas (build/research/train) | t_ms, player, kind, what |
| `age_ups` | Edad: orden (observed), inicio efectivo (reconstructed = llegada − duración nominal), llegada (observed) | order_ms (=click_ms), effective_start_ms, arrival_ms, queue_wait_s, click_to_arrival_s, nominal_s, implied_speed |
| `idle_tc` | Tiempo SIN COLA estimado por edad (TC-segundos, suma de TCs) | player, age, batch_exponent (1.0 primario; 0.8 sensibilidad), idle_s = idle_inner_s + idle_tail_s (tramo hasta el fin de partida), n_tcs (v4: total de TC con órdenes de aldeanos de toda la partida, no por edad), n_tcs_identified / tc_active_s / tc_equivalent (v4: por edad, desde la primera orden modelada de cada TC; son órdenes, no edificios), idle_bound_s (v4: solo con los TC ya identificados), multi_target_orders, unknown_tc_orders, queue_resync_phantom_s (cola que el modelo creía y los avances de edad demostraron inexistente) |
| `idle_tc_gaps` | Huecos individuales, ya repartidos por edad | tc_id, kind (inner/tail), age, start_ms, end_ms, seconds |
| `order_gaps` | Intervalos >=30 s sin órdenes (cualquiera / económicas) | kind, start_ms, end_ms, seconds, n_gaps, total_gap_s |
| `timing` | Tiempos por partida | seconds, ok, parse_complete |

Versiones conservadas: juego (nombre de archivo + `VER`/`save_version` de cabecera), parser (`mgz==1.8.51` + parser de cabecera propio), datos de referencia (`aocref` dataset 100:33315, anterior al parche del juego: IDs nuevos aparecerían como `unit_<id>`/`tech_<id>`; en la muestra: 0).
Persistencia: CSV por simplicidad (no se instaló pyarrow). Migrar a Parquet cuando el volumen lo justifique.

Distinción de conceptos: **sin órdenes** (`order_gaps`, reconstruido) ≠ **sin cola** (`idle_tc`, estimado) ≠ **TC inactivo medido** (no disponible; requiere el motor).
