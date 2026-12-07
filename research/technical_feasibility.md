# Viabilidad técnica (consulta: 2026-12-06)

## Modelo de un replay
Cabecera = estado inicial; cuerpo = **flujo de comandos de jugadores**, no estado tick a tick (README aoc-mgz, FAQ). Consecuencia: se ven órdenes emitidas, no recursos, vida ni posiciones reales. Eso exige simulación del motor o estimación.

## Parsers (metadatos GitHub API, 2026-12-06)
| Proyecto | Licencia | Último push | Estado | Notas |
|---|---|---|---|---|
| happyleavesaoc/aoc-mgz (`mgz`) | MIT | 2026-10-19 | Activo, 235★ | Parsers `fast` y `full`; `summary` y `model`. Soporte DE >26.21: header y body **fast** sí; body **full** no. Última release PyPI 1.8.26 (2024-07); master tiene commits posteriores. **Recomendado.** |
| AoEInsights/mgz-fast | MIT | 2026-02-27 | **Archivado** | Fork reducido de mgz (uv). Útil de referencia, no de dependencia. |
| aoe2ct/aoe2rec | MIT | 2026-12-03 | Activo, Rust | Port de mgz; README sin ejemplos (TODO). Alternativa de velocidad. |
| kaankiziltug/aoe2-openings, dj0wns/AoE_Rec_Opening_Analysis | MIT | 2026-10 / 2024 | Pequeños | Referencia de build orders sobre mgz. |
| MnHebi/AoE2DE-AI-Replay-Analyzer | GPL-3.0 | 2026-10 | C++ | Copyleft: solo referencia. |
| paulsena/Mayor-Menino-AoE2-Training-Report | GPL-3.0 | 2026-06 | HTML | Copyleft; solo ideas de informe. |
| karx/aoe2-game-parser | MIT | 2026-12-03 | HTML, 0★ | Poca madurez. |
| ustacode/aoe2-apis | MIT | 2026-07-10 | Catálogo | **Fuente secundaria no verificada**: contiene afirmaciones (hosts del backend, CaptureAge) que no contrasté. |

**Actualización Fase 1A:** mgz 1.8.51 NO parsea la cabecera de v101.103.57257 (save_version 68.9 > 66.6); el cuerpo `fast` sí (10/10). Ver `poc_results.md`.

## APIs
- No existe API oficial documentada. aoe2.net está descontinuado (según ustacode, sin verificar). El backend del cliente (`aoe-api.worldsedgelink.com`) es no documentado; usarlo con tu SteamID envía datos personales -> requiere tu autorización y revisión de términos. Alternativa de bajo riesgo: resultado deducido del replay.
- aoestats.io (volcados Parquet semanales): útil para baselines por elo; licencia/ToS por revisar.

## Local vs motor del juego
| Opción | Coste | Precisión | Riesgo |
|---|---|---|---|
| Parseo local de comandos (mgz) | Segundos/partida, CPU baja | Órdenes exactas; estados derivados por estimación | Roturas por parches (campos nuevos) |
| Reproducir en el motor (estilo CaptureAge) | Alto, requiere el juego y automatizar GUI | Estado real (recursos, idle, daño) | Frágil, términos del juego, no escalable en servidor |
| Híbrido: parseo + validación puntual en motor | Medio | Calibra estimaciones | Recomendado |

## Persistencia
Para <10^3 partidas: eventos en Parquet (pyarrow/polars) + DuckDB/SQLite para consultas. Pandas es suficiente en PoC; Polars por velocidad en lotes. Decisión final tras el PoC (no instalar ahora).

## Riesgos de mantenimiento
Cada parche cambia versión de guardado; mgz tardó/algunas partes siguen sin full-body para DE>26.21. Mitigación: fijar versión de mgz, tests con replays reales por versión, degradar con elegancia.

## Correcciones de la revisión Codex (2026-12-06)
- PyPI publica mgz 1.8.51 (2026-02-01), no 1.8.26 como indiqué antes; fijar versión al probar. El umbral 26.21 es `save_version`, y `VER 9.4` lo comparten varias ediciones: registrar `save_version`, `log_version`, build y cobertura por tipo de acción; vigilar `Action.ERROR`/`EOFError` tratados como fin normal.
- Hipótesis: mgz extrae avisos `AGE` del chat (tiempo de age-up registrado) y el postgame DE (`fast`) da tiempo y leaderboards; ganador por rendiciones en `model`. Ranked 1v1: verificar `rated`, modo y participantes. Admitir "resultado desconocido".
- Ninguna conclusión de este documento se ha ejecutado contra tus replays.

## Matriz de métricas
Clases: 1 observable · 2 reconstruible con precisión · 3 estimable con supuestos · 4 depende del motor · 5 no viable/no verificada. Todas son **hipótesis de lectura documental** hasta probarlas en el PoC.

| Métrica | Clase | Fundamento / cautela |
|---|---|---|
| Resultado | 2 (o 1 si hay postgame) | Postgame/resign en cuerpo; DE >26.21 sin verificar |
| Órdenes de producción, investigación, construcción, age-up (emisión) | 1 | Comandos con tiempo; **emitido != completado** (cancelaciones, falta de recursos) |
| Build order (orden y tiempo de emisión) | 2 | Emisión exacta; colocación != finalización |
| Avance de edad (momento de clic) | 1; finalización | 3 (tiempo de investigación conocido, sin pausas por falta de recursos no observadas) |
| Tecnologías solicitadas | 1 (orden) / 3 (completada) | Inicio, cola y cancelación inciertos |
| Unidades solicitadas (no composición viva) | 1 (orden) | Composición viva, bajas y producción efectiva: 4 |
| Idle TC total y por edad | 3 (experimental) | Modelar cola de TC con tiempos de entrenamiento y comandos; error acumulado |
| Intervalos sin órdenes económicas | 3 | Proxy de inactividad, no idle real |
| Idle de aldeanos | 5 | Estado unitario no está en el flujo de comandos; solo motor (4) |
| Tiempo bloqueado por población | 3–4 | Requiere pop real; estimación por unidades emitidas y casas |
| Recursos acumulados | 4 | Solo en motor (README mgz: "no sin reproducir") |
| Bajas y daño infligido/recibido, intercambios | 4 (5 con solo comandos) | Combate lo resuelve el motor; posibles totales postgame no verificados |
| Posiciones y movimientos | 3 | Destinos ordenados, no trayectorias reales |
| Momentos críticos | 3 | Derivados de eventos 1-3; heurísticas de reglas |
| Información visible por jugador | 4–5 | Niebla de guerra no registrada |
| Ubicaciones ordenadas de construcción | 1 | No implica edificio completado ni uso de recursos |

## Validación
1. Contra CaptureAge (el mismo replay): idle TC, recursos, age-up reales vs. estimados -> error medio por métrica. 2. Revisión manual en el visor del juego en 5 partidas con cronómetro. 3. Pantalla de estadísticas postgame del juego vs. totales del parser. 4. Tests de regresión con hashes de los resultados por versión.
Nota: usar CaptureAge manualmente es válido; automatizarlo/raspado requiere revisar sus términos.

## Preguntas abiertas
¿mgz fast-body parsea v101.103.57257 sin errores? ¿Existe postgame en esos archivos? ¿Cuántas partidas son ranked 1v1? ¿Qué error de idle TC es aceptable?
