Delegado por Claude. Plan aprobado por el usuario el 2026-12-13: este encargo es el plan, implementa directamente.
Nivel: Research & Critical. Modelo y esfuerzo: gpt-6.2-sol high (segmentación espacio-temporal y contrato).

# Tactical Intelligence, estabilización: puntos de revisión, deduplicación, variante congelada y laboratorio

Lee `docs/tactical_engine.md`. Todo sigue siendo experimental y sin conectar al producto.

## Archivos (solo estos)
`src/rtslab/analysis/{tactical.py, military.py, tactical_map.html}`, `scripts/{tactical_report.py, validate_tactical_sage.py}`, `tests/test_tactical.py`. Puedes crear `src/rtslab/analysis/tactical_review.py` si mantiene `tactical.py` legible. No toques parsers (`ingest/`), Game State, API, web, Coach, catálogo ni documentación.

## Contexto medido
- En la partida de desarrollo hay episodios de hasta 199 s con órdenes cada pocos segundos en la misma zona, y el daño real también dura más de 2 minutos. **El episodio largo es coherente: no lo partas.** El problema es que un «momento» de 5 minutos no dice dónde mirar.
- Los momentos actuales unen eventos encadenados sin límite (hasta 11 min).
- En la cronología aparecen varias filas idénticas de `counter_activity` a la misma hora: se emite un evento por cada par de episodios.
- El usuario ve, en la ventana final, eventos con hora de inicio antigua sin saber que son episodios anteriores que se solapan.
- Exigir objetivo rival identificado (`Options(proximity=False)`) dio precisión 0,89 y recall 0,88, de forma exploratoria.
- `DE_ATTACK_MOVE` (69/69) y `DE_AUTOSCOUT` (9/9) seleccionan solo militares.

## Requisitos

### A. Deduplicación
`counter_activity`, `target_shift` y `multi_front`: **un evento por (episodio, tipo)**, con `related_episodes` (lista ordenada; sustituye a `related_episode`). Sin perder evidencia. `ALGORITHM_VERSION = 2`.
Los `moments` actuales son el **baseline** y deben conservar exactamente su selección, ventana, centro, señales y puntuación que antes de deduplicar (por ejemplo, calculándolos sobre la lista sin deduplicar y remapeando los ids de evento). Añade una prueba con varios pares que lo demuestre.

### B. Puntos de revisión (`review_moments`, capa nueva sobre los episodios; no modifica episodios ni eventos)
Candidatos, recorriendo en orden las órdenes de cada episodio:

| Motivo | Cuándo | Peso |
|---|---|---|
| `first_identified_target` | primera orden con `hostile_target` del episodio | 3 |
| `new_target_category` | objetivo de una categoría (`enemy_villager`, `enemy_building`, `enemy_military`) aún no vista en el episodio; no en la primera | 2 |
| `resumed_after_pause` | orden con objetivo rival ≥ 20 s después de la anterior con objetivo rival | 2 |
| `target_area_shift` | orden con objetivo rival a ≥ 20 casillas de la anterior con objetivo rival | 1 |
| `group_joined` | primera orden de un grupo nuevo en el episodio, con ≥ 3 IDs, y no es la primera del episodio | 1 |
| `approach_without_target` | episodio sin ninguna orden con objetivo rival: su primera orden | 0,5 |

Los motivos de una misma orden forman un solo candidato. Se suman además, por candidato y una vez cada uno: `rival_orders_nearby` (órdenes de un episodio rival a ±30 s y ≤ 25 casillas, +1), `fortification_ordered` (`forward_fortification` a ±30 s y ≤ 25 casillas, +1), `production_change_nearby` (mismo contexto que usan los momentos, ±30 s, +0,5).
**Supresión de no máximos** (sin encadenar): ordena por puntuación, después por número de órdenes con objetivo rival en [t, t+30 s], IDs distintos en ese tramo y hora; acepta un candidato solo si no hay otro aceptado a < 45 s y ≤ 25 casillas. Los descartados se cuentan en el aceptado (`absorbed`, `absorbed_reasons`) sin cambiar su puntuación.
Cada punto: `id, rank, t_ms, from_ms (t−10 s), to_ms (t+30 s), point, zone, players, evidence_tier` (`identified_target` | `proximity_only`), `reasons, score, episodes` (ids y su intervalo), `order_seqs` (órdenes de esos episodios en la ventana), `claim: "review_suggestion"`, `validation`, `limitations`. Se devuelven todos en orden cronológico; `rank` ≤ 8 son los principales. `validation: "not_validated"`. Parámetros en una dataclass o constante única, exportados en el JSON con identificador `review/1`.

### C. Variante congelada de objetivo rival
`FROZEN_VARIANTS = {"hostile_target/1": Options(proximity=False)}` (resto de valores actuales, explícitos). El JSON incluye `variants["hostile_target/1"]`: `status: "frozen_unvalidated"`, `options`, `events` (sus `contact_candidate`, con `validation: "not_validated"`), y `comparison` con las candidatas vigentes: recuentos `baseline, variant, shared_orders, baseline_only_orders, variant_only_orders` (por `seq` de orden). No cambia el resultado principal. Una prueba debe fijar las opciones exactas y el resultado sobre un caso sintético, para que cualquier cambio de reglas se note.

### D. Clases
Añade `DE_ATTACK_MOVE` y `DE_AUTOSCOUT` a las acciones militares. Ningún otro cambio de clasificación. `tactical.build` añade `unit_names` (id de unidad o raíz de línea → nombre de `refdata`) para las familias presentes.

### E. Laboratorio (`tactical_map.html`)
1. **Puntos de revisión** como lista principal (hora, jugadores, motivos, nivel de evidencia, «dentro de un episodio de mm:ss–mm:ss»). Pulsar uno muestra su ventana de 40 s (añade esa opción de ventana). Conmutador para ver los momentos amplios anteriores.
2. **Cronología** en dos bloques: «Empieza en la ventana» y «Empezó antes y sigue en la ventana» (plegado), con intervalo `mm:ss → mm:ss` y número de órdenes del episodio dentro de la ventana («sin órdenes en la ventana» si es 0).
3. **Coherencia:** mapa, cronología, grupos, lista y panel responden a los mismos filtros y ventana. Grupos: solo los que tienen órdenes visibles. Una selección que deja de ser visible se limpia.
4. Filtros nuevos: tipo de orden; clase (todas, solo militares identificados, con alguna desconocida).
5. **Vista «Densidad»** además de «Marcadores»: cuadrícula de 4, 8 o 16 casillas (8 por defecto), cuenta **destinos ordenados** (no unidades) con la ventana y los filtros; con ambos jugadores cada celda se divide por jugador; intensidad por raíz cuadrada relativa al máximo, con leyenda del máximo; pulsar una celda muestra recuentos por jugador, tipo de orden y órdenes con clase desconocida. Texto fijo: «Densidad de destinos ordenados. No representa presencia de tropas, control del territorio, daño ni intensidad de combate.»
6. **Grupos:** distingue «IDs distintos asociados durante toda su existencia (no es el tamaño del ejército)», IDs de la última orden visible, reparto por clase de ambos, familias con nombre, IDs sin clasificar y «Unidades vivas: desconocido».
7. Selector de candidatas a contacto: vigentes o variante `hostile_target/1` («exploratoria, sin validar»), con la línea de comparación.
Sigue autónomo, sin red, escapado, sin animaciones ni trayectorias, texto en español, usable a 600 px de ancho.

### F. `tactical_report.py`
El resumen de consola lista los puntos de revisión principales (hora, J1/J2, motivos) y la comparación de la variante.

### G. Validador
- `--manifest archivo.json` opcional: `{"build", "development", "evaluation", "fine", "independent": bool}`; sin él, los valores actuales con `independent: false`. Para otro build no exijas 175278 (usa el del manifiesto).
- Nuevas métricas, con referencia = eventos de daño entre jugadores. **Se fijan antes de evaluar.** Un ancla en `t` acierta si hay daño en [t−10 s, t+30 s] a ≤ 20 casillas. Anclas comparadas: `review` (5 principales por `rank`, y aparte todas), `moments` (inicio de los 5 actuales), `volume` (inicio de las 5 ventanas por número de órdenes) y `episode_start` (inicio de cada `contact_candidate`).
  - **RV1:** precisión de los 5 principales ≥ 0,80 y mayor que `moments` y que `volume`.
  - **RV2:** fracción de episodios de daño significativos (≥ 3 eventos) con un punto de revisión (todos) en [inicio−45 s, inicio+15 s] a ≤ 25 casillas ≥ 0,50, y precisión de todos los puntos ≥ precisión de `episode_start` + 0,10.
  - Descriptivo: puntos por partida, absorbidos, precisión por `evidence_tier`, duración mediana y máxima de los momentos actuales.
  - n mínimo agregado 20; si no, `pass: null`.
- Variante `hostile_target/1`: mismas métricas que T6, criterio precisión ≥ 0,75, recall ≥ 0,70 y F1 ≥ principal + 0,05. `pass` solo si `independent`; si no, `null` con `reason: "exposed_data"`.
- T1–T14 no cambian de definición.

## Criterios de aceptación y autorizaciones
A–G con pruebas sintéticas (puntos de revisión: cada motivo, supresión sin encadenado, episodio largo con varios puntos y sin partirse, determinismo; densidad y filtros al menos por presencia y datos; manifiesto). Suite completa en el worktree (`PYTHONPATH=src`, `<repo principal>\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests`) sin fallos y Pyright sin diagnósticos nuevos. Las hipótesis RV1–RV2 las evalúa Claude; que fallen no es un fallo del encargo, ajustar parámetros para que pasen sí lo sería.
Autorizaciones: escribir solo en los archivos listados del worktree.
Skills: aoe2-replay-analytics, aoe2-data-validation, aoe2-domain-expert.
Prohibido: commits, instalar dependencias, subagentes, red, leer `data/` o grabaciones.
Informa: cambios por archivo, decisiones, pruebas y resultados, lo no verificado y desviaciones.
