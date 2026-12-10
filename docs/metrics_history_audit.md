# Auditoría histórica de métricas (2026-12-10)

Fuentes: historial de Git (18 commits, de `f8a6503` Alpha 0.1 a `182a8dc`), `research/poc_results.md` (fases 1A, 1B y evaluación independiente), `research/housed_time.md`, `research/sage_s2b.md`, `research/sage_s2c.md`, `docs/investment_engine.md`, el laboratorio Streamlit (`src/rtslab/ui/`), la web (`web/PARITY.md`) y la API (`api/`). No se abrió ninguna grabación ni `data/`.

## Conclusión
- **Ningún algoritmo de métricas cambió desde Alpha 0.1.** `src/rtslab/metrics/metrics.py` es idéntico entre `f8a6503` y `HEAD`; las correcciones de la fase 1B ya estaban en la línea base. Los cambios posteriores tocan cabecera, cierre de partida, identidad y presentación.
- **No hay regresiones de cálculo.** Hay **tres capacidades que la web no expone** y que siguen vivas en el laboratorio o en la CLI: contraste con observaciones manuales, intervalos sin órdenes y huecos de Idle TC. El historial de partidas está pendiente (R2).
- **Lo que nunca tuvimos automáticamente:** recursos (recolectados, disponibles, flotantes), aldeanos reales, aldeanos ociosos, housed, producción efectiva, ejército vivo, bajas y daño. Housed e Idle TC se midieron **a mano** en pocas partidas, como referencia de validación.

## Matriz
Evidencia: **O** observada · **R** reconstruida · **E** estimada · **—** no disponible.

| Métrica | Histórico (Alpha 0.1 → W1) | Actual (C1, `e8699c2`) | Fuente | Algoritmo | Precisión conocida | Cambios | Posibles regresiones | Limitación pendiente |
|---|---|---|---|---|---|---|---|---|
| Duración, civilizaciones, build | O, laboratorio | O, web | Cabecera propia (68.9) y postgame | Parser de cabecera por patrones | Civs 40/40 y 20/20; build validado solo en 68.9 | E1: compuerta de versión; R1/C1: sin cambios | Ninguna | Frágil ante parches (otro guardado → se oculta) |
| Mapa | O | O | Cabecera (`rms_map_id`) | Dos campos iguales tras la lista de DLC | 1 contraste manual | — | Ninguna | Más contrastes |
| Resultado | R (rendición) | R, **independiente de la identidad** | `RESIGN` en duelo confirmado | Único `RESIGN` → gana el otro | Fiabilidad media; no cubre desconexión | C1 lo muestra sin identidad (R1 lo ocultaba) | Ninguna | Otras formas de final |
| Identidad («yo») | `profile_id` en `config.local.toml` | Perspectiva de grabación (`owner`) + confirmación + hash; manual | Cabecera | Regla estructural `owner` | 77/77 frente al sufijo del archivo | C1 | Ninguna | Partidas por equipos sin verificar |
| Avances de edad (orden, inicio efectivo, llegada) | O / R / O | Igual | Comandos y mensaje de chat | Orden; llegada − duración nominal | Llegadas ±0,4 s (independiente); 36/36 en SAGE; inicio efectivo con error 0,4–10,6 s medible en SAGE | — | Ninguna | Idioma del mensaje de edad |
| Build order (órdenes) | O | O, con filtros | Comandos `BUILD`, `DE_QUEUE`, `RESEARCH` | Lista cronológica; aldeanos y casas agrupados | SAGE: BUILD 900/900, colas 1 601/1 601, RESEARCH 251/251 (build 175278) | R1: vista completa; C1: normaliza `(acum. N)` | Ninguna | Orden ≠ finalización; equivalencia en 188329 |
| Aldeanos | **Órdenes** (O) | Órdenes (O) | `DE_QUEUE` de Villager | Conteo acumulado de órdenes | SAGE: se producen 56–94 % de los ordenados (media 0,73) | — | Ninguna | Recuento real, muertes, por recurso |
| Producción militar | **Órdenes** (O) | Órdenes (O), composición ordenada y clase dominante | `DE_QUEUE` | Conteo por unidad; `amount` sumado como total | Igual que aldeanos (no medido para militares) | R1: segunda lectura de cantidades; C1: clases por línea | Ninguna | Producción efectiva, bajas, ejército vivo |
| Tecnologías | Órdenes (O) | Órdenes (O); el Coach las usa con edad de desbloqueo | `RESEARCH` | Primera y última orden por tecnología | 251/251 en SAGE | C1: tabla provisional de edades | Ninguna | Completadas; cancelaciones; excepciones por civ |
| Idle TC | E (cola vacía estimada; escenarios n^1,0 y n^0,8) | E, por edad, con sensibilidad; **no como cota inferior** | Órdenes + duraciones nominales | Cola FIFO por TC, resincronizada en avances de edad | MAE 4,5 s (2 partidas, una de diagnóstico); **34,2 s/edad** en validación independiente; SAGE: subestima 6/6 (−9 a −329 s) | UI.1 y decisión 54 (presentación) | Ninguna en cálculo | `amount` aplicado a cada TC (E6a); órdenes que no se ejecutan |
| Huecos de Idle TC | E | **Solo en la hoja de validación (CLI)** | Igual | Igual | — | — | **No expuesto en la web ni en el laboratorio** | Mostrarlo en Data & Methodology |
| Intervalos sin órdenes (≥30 s) | R | **Solo en la hoja de validación (CLI)** | Comandos | Ausencia de comandos (no es inactividad) | — | — | **No expuesto en ninguna interfaz** | Decidir si aporta valor |
| Actividad (comandos por minuto) | O | O, completo y por tipo | Todos los comandos | Conteo por minuto de juego | Exacto como recuento; no es APM efectivo | R1 | Ninguna | Definir comandos «efectivos» |
| Mercado, borrados, campana | O | O | `BUY`, `SELL`, `DELETE`, `TOWN_BELL` | Conteo | Exacto como recuento | — | Ninguna | Saldo de recursos |
| Casas y TC adicionales | O (órdenes) | O; el Coach compara TC en Castillos | `BUILD` | Conteo | BUILD → obra 890/900 en SAGE | C1 | Ninguna | Finalización |
| Ratings del postgame | O | O, valor exacto (decisión 46) | Postgame `LEADERBOARDS` | Mapeo `number = player_id − 1` | Mapeo validado en 1B | — | Ninguna | — |
| Reloj / velocidad | R | R (Técnica) | Llegadas de edad | Mediana click → llegada | Factor 1,0000 | — | Ninguna | — |
| Inversión nominal | **Diseñada (3C), no implementada** | Igual | Catálogo + órdenes | `docs/investment_engine.md` | — | SAGE resolvió `amount` = total (con `amount = 1`) | — | Implementar (ver propuesta económica) |
| Housed | **—**; medido **a mano** en 1 partida (total) | — («no disponible») | Observación manual (juego o CaptureAge) | Ninguno | Proxy por casas falla (1B) | — | Ninguna | Ver Game State Engine |
| Aldeanos ociosos, recursos, flotación, ejército vivo, bajas, daño | — | — | — | — | — | — | Ninguna | Ver Game State Engine |
| Contraste con observaciones manuales | Laboratorio (`validation/manual.py`) | **Solo laboratorio** | `data/validation/manual_observations.json` (local) | Diferencias por métrica, sin rellenar | — | — | **No en la web** (por diseño en R1) | Mantener mientras exista el laboratorio |
| Historial de partidas | Laboratorio | **Pendiente (R2)** | Resultados guardados | — | — | — | **Hueco funcional de la web** | R2 |

## Automático frente a manual
| Registrado manualmente (juego o CaptureAge, en local) | Para qué | Dónde |
|---|---|---|
| Idle TC por edad y total | Validar el estimador (2 partidas de desarrollo + 1 independiente) | `data/validation/manual_observations.json`, detalle en `research/_local/` |
| Llegadas de edad, civs, mapa, resultado, duración | Validar metadatos | Igual |
| Housed total | Valorar viabilidad del housed | `research/_local/` |
| Tooltips de CaptureAge (definiciones de Idle TC y housed) | Definición de referencia | **Pendiente**: nunca se leyeron |

Todo lo demás se calcula automáticamente. Ninguna cifra manual se usa como dato de producto: solo como referencia de error.

## Para no perder capacidades
1. No retirar el laboratorio Streamlit mientras la web no tenga historial (R2) y contraste manual.
2. Llevar huecos de Idle TC e intervalos sin órdenes a **Data & Methodology** cuando se reorganice la navegación (no son hallazgos para el jugador).
3. Toda corrección de algoritmo (E6a) conserva el método anterior como sensibilidad durante una versión y publica el error antes y después.
