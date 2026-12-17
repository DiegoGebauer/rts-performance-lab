---
name: aoe2-spatial-analysis
description: Trabajar con el análisis espacial y táctico de RTS Performance Lab sobre grabaciones AoE2: coordenadas de órdenes, objetos iniciales y recursos, bases y zonas, destinos de órdenes, episodios y puntos de revisión, y su mapa en la web (Tactical Map). Úsala al tocar analysis/spatial*.py, resources.py, tactical*.py, military.py, ingest/initial_objects.py, start_positions.py o unit_commands.py, las capas map.* y tactical.* de la API, o web/lib/map.ts y los componentes del mapa.
---

# Análisis espacial y táctico AoE2

Skill de desarrollo para Claude y Codex. No forma parte del producto. Detalle: `docs/spatial_engine.md` y `docs/tactical_engine.md`. Privacidad y grabaciones: `aoe2-data-validation` §1.

## Cuándo se activa
Una tarea que usa posiciones (de órdenes o de la cabecera), recursos del mapa, zonas, destinos, contacto o puntos de revisión, o que dibuja o filtra el Tactical Map.

## Alcance y límites
- **Solo hay coordenadas de órdenes y de la cabecera.** BUILD trae `x`,`y`; las órdenes de unidades traen destino y objetivo; la cabecera da objetos iniciales y el TC de cada jugador. **Nunca hay posiciones reales de unidades, combates, bajas, daño ni tipo de la mayoría de las unidades.**
- Un destino es el lugar al que se ordenó ir, no dónde estuvo la unidad. No se dibuja ni se nombra como posición, trayectoria ni presencia.
- Experimental y tras Capability Gates (`map.*`, `tactical.*`; `map.initial_resources` no superó E1; `tactical.windows` y `building_links` son experimentales). La web explica siempre un bloqueo; nunca deja una pestaña en blanco.
- Validado en build 175278 / save 67.2, solo 1v1 con final confirmado. En 68.9 / 188329 las estructuras y la extracción de objetos iniciales no están verificadas.
- La orientación frente al minimapa sigue sin verificar: el mapa ofrece isométrica y cenital sin afirmar cuál coincide con el juego.

## Piezas (reutiliza antes de construir)
| Pieza | Función |
|---|---|
| `ingest/initial_objects.py`, `start_positions.py` | Objetos iniciales y TC desde la cabecera, solo lectura, con diagnósticos |
| `analysis/resources.py` | Agrupa oro, piedra, bayas y madera por enlace simple; las listas incompletas se declaran en `incomplete_categories` (bayas, madera, pastoreo y caza no son completas) |
| `analysis/spatial.py` | Bases (cabecera o estimada), zonas `home`/`forward`/`intermediate`, `territorial_pressure` como **hipótesis** |
| `spatial_view.py`, `spatial_compose.py`, `spatial_strategy.py` | Modelo del mapa y composición con estrategia |
| `ingest/unit_commands.py`, `analysis/military.py`, `tactical.py`, `tactical_review.py` | Selecciones (incluidas las reutilizadas), episodios, eventos con `claim` y `validation`, puntos de revisión `review/1` |
| `api/engine_views.py`, `api/capabilities.py` | Capas y puertas publicadas |
| `web/lib/map.ts`, `web/components/obsidian/map*.tsx` | Proyección isométrica/cenital, niveles de detalle (`detailLevel`), ventanas del Coach compartidas con Match Review |

## Procedimiento
1. **Pregunta y evidencia:** ¿qué coordenada la sostiene? Si exige posición de unidades o resultado de combate, no existe: decláralo.
2. **Reutiliza** el motor y el contrato (`tactical.experimental/1`, `review/1`). Un consumidor muestra `claim` y `validation`, y **no promueve** a Match Review eventos `failed` o `hypothesis` como afirmaciones.
3. **Umbrales con nombre** y sensibilidad medida; el alcance de torres y castillos es el base del catálogo (`range_status`), no el efectivo.
4. **Pruebas sintéticas** de geometría (límites del mapa, coordenadas fuera de rango, repeticiones `repeat_of_seq`, selecciones reutilizadas). Grabaciones privadas, nunca.
5. **Web:** las capas respetan las puertas; el nivel de detalle es presentación (umbral en una constante probada); los iconos de unidad solo si la identidad es conocida; el tiempo compartido y la numeración de ventanas salen del cálculo común de `web/lib/`. Reutiliza `EngineNotices` y los mensajes de bloqueo.
6. Cambiar un resultado versiona el algoritmo (`algorithm_version`) y la identidad de la salida.

## Fuentes autorizadas
`docs/spatial_engine.md`, `docs/tactical_engine.md`, `research/spatial_intelligence_feasibility.md`, `docs/sync_intelligence.md` (SYNC es un indicio, no verdad), muestras SAGE públicas (`data/external/sage`), catálogo público (`data/knowledge`), observación del usuario con su grabación nombrada.

## Criterios de validación
- Verdad de campo SAGE con desarrollo y evaluación separados (el prefijo `01328` es de desarrollo): precisión ≥ 0,95, recall ≥ 0,90, cobertura por ID ≥ 0,90 y mediana de error ≤ 1 casilla por categoría con al menos 10 objetos.
- Puntos de revisión y ventanas: etiquetado ciego del usuario (E1 y E2) antes de abrir una puerta; sin eso siguen `not_validated`.
- Una muestra que sirvió para diseñar es exploratoria. Los resultados derivados de grabaciones propias no se publican.

## Errores frecuentes
- Presentar un destino como posición, o inventar contacto, bajas o «pelea».
- Confundir las dos proyecciones o los ejes; dar la orientación por buena.
- Tratar una lista de recursos incompleta como completa; ganado propio como Gaia.
- Usar el alcance base como alcance efectivo; sumar coordenadas fuera de `[0, dimensión)`.
- Dibujar más marcas de las legibles al ampliar (el detalle semántico existe para evitarlo).

## Detente y consulta si
Necesitas posiciones reales o el DAT, abrir una Capability Gate, otro build sin validar, una grabación sin nombrarla, o cambiar el parser. Un cambio de contrato o de mensajes de la web es un encargo propio.

## Referencias (lee solo la que necesites)
| Necesitas | Lee |
|---|---|
| Objetos, recursos, bases, escenarios | `docs/spatial_engine.md` |
| Episodios, review points, ablaciones | `docs/tactical_engine.md` |
| Integración en el producto y puertas | `docs/product_integration.md`, `docs/TECHNICAL_STATE.md` |
| Diseño visual y mapa web | `docs/ui_design_system.md`, `docs/tasks/visual_2.md`, `docs/tasks/visual_3.md` |
| Conocimiento del juego (catálogo) | `aoe2-domain-expert` |
