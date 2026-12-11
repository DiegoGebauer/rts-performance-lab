# C2b: Competitive Coach y nueva experiencia web (especificación)

Estado: **borrador para aprobación** (2026-12-11). No delegar hasta que el usuario lo apruebe.
- **Base:**
  - decisiones 64, 74–77;
  - `docs/product_acceptance_criteria.md` (N1–N3, E1–E3, M1–M2, V1–V2);
  - skill `aoe2-competitive-coach`;
  - dirección visual Obsidian (`docs/design/c2a/`), sin nuevas maquetas.
- **English-first y Coach-first.** Sin LLM ni ML en el producto: solo reglas interpretables.

## Qué cambia y por qué
El Coach actual (`api/coach.py`, `api/coach_rules.py` y `api/findings.py`) tiene cuatro problemas:
- genera frases en español dentro de la API;
- tiene su propia detección de aperturas, que duplica S1;
- algunas recomendaciones fijan objetivos de timing tomados del rival sin declarar el contexto;
- mezcla tablas de estrategia (counters) con la API, en contra de la decisión de K1 («sin tablas de reglas en `api/`»).

C2b separa las responsabilidades en tres capas:

```
src/rtslab/analysis/            api/                         web/
  investment (I1) ─┐                                          
  strategy (S1)   ─┼─> review.py (motor del Coach) ─> contrato 4 ─> mensajes EN + páginas Obsidian
  métricas, catálogo┘    ids + parámetros + evidencia   (calcula al leer)   (texto solo aquí)
```

## Capa 1: motor de interpretación (C2b.1)
- **Módulos:**
  - `src/rtslab/analysis/review.py`, puro;
  - `review_rules.py`, con reglas, umbrales con nombre y `REVIEW_RULES_VERSION`;
  - `counters.py`, la capa 2 de estrategia, que se traslada desde `api/coach_rules.py` con la fuente y el estado de cada fila.
- **Entrada:** hechos neutrales que arma la API desde el análisis guardado:
  - participantes, civs, identidad (`me`) y si el duelo está confirmado;
  - edades (clic y llegada), órdenes, Idle TC y actividad;
  - además, `summarize` de I1, `classify` de S1 y el catálogo.

  El motor no importa `api/` ni `web/`.
- **Salida:**

  ```text
  Review { review_rules_version, state: ready|limited|insufficient,
    players:[{player, strategy:{opening,transition,plan} (resumen de S1: status + labels), experimental:true}],
    findings:[{id, type: fact|estimate|difference|hypothesis|recommendation, priority:int (ordinal),
               players, params, evidence, section, t_s|null, sources:[i1|s1|metrics|catalog]}],
    practice:[≤2 recommendation ids], limits }
  ```
- **Primer paso, el inventario:** tabla con cada regla actual del Coach y de `findings.py` y su destino: se conserva, se cambia o se retira, con el motivo. Se retiran las recomendaciones con objetivos de timing sin una fuente declarada.
- **Reglas nuevas que integran S1 e I1** (identificadores orientativos):
  - `finding.strategy_read`, con la lectura de S1 por jugador;
  - `finding.castle_click_gap`, solo con aperturas comparables;
  - `finding.feudal_military_investment_gap`, con la inversión militar en Feudal en un duelo;
  - `finding.transition_without_upgrade`, por ejemplo Knights sin Bloodlines, con verificación del catálogo y redactado como hecho de órdenes;
  - `finding.villager_queue_gap`, con Idle TC estimado.
- **Pruebas** (solo sintéticas):
  - por cada regla: un caso positivo, un negativo cercano, el contexto que la desactiva y el dato ausente;
  - priorización y límites de la vista principal (3 hallazgos y 2 de práctica);
  - en team games, ninguna comparación sin un duelo o un par elegido;
  - ningún campo de causa ni de resultado;
  - paridad del inventario: cada regla que se conserva produce el mismo hallazgo que hoy en las fixtures existentes.

## Capa 2: API, contrato 4 (C2b.2)
- **Cambios del contrato:**
  - `coach` se sustituye por `review`, con identificadores y parámetros;
  - se añade `strategy`: el informe de S1 por participante, con `experimental: true`, `rules_version` y los límites.

  Ambos se calculan **al leer**, como la inversión (decisión 73), con las órdenes guardadas, el catálogo, el mapa (`header.map`) y la duración.
- **Lo que se retira de `api/`:** `coach.py`, `coach_rules.py` y la generación de texto de `findings.py`, una vez que estén en la capa 1.
- **Versiones y resultados antiguos:** el contrato pasa a 4 y la firma no necesita datos nuevos. Las partidas antiguas se conservan y responden `409 outdated_analysis`.
- **Fixtures sintéticas** (`coach_fixtures.py` → `web/e2e`):
  - 1v1 con aperturas comparables;
  - Fast Castle frente a Scouts, aperturas no comparables;
  - team game 4v4;
  - S1 en estado `mixed`, `ambiguous` e `insufficient_signals`;
  - sin catálogo;
  - inversión parcial.
- **Además:** regenerar `openapi.json` y `web/lib/api-types.ts`.
- **Pruebas:** la paridad entre motor y API, campo a campo, y los resultados antiguos.

## Capa 3: interfaz Obsidian (C2b.3 estructura, C2b.4 páginas)
- **C2b.3, estructura:**
  - **Tokens Obsidian** en `globals.css`: sustituyen la paleta actual y conservan los colores de jugador y de recurso; el dorado queda solo como `--special`.
  - **Navegación:** Match Review · Economy · Military · Strategy · Performance. Data & Methodology va como enlace secundario.
  - **Rutas:** las rutas en español actuales **redirigen** a las nuevas, para que ningún enlace se rompa.
  - **Catálogo de mensajes** `web/lib/messages/en.ts`, que convierte los identificadores del Coach en texto.
  - **Componentes compartidos:** `EvidenceTag`, `Methodology` (desplegable), `PlayerKey` con `CivEmblem` (escudo local o marcador), `ComparisonTable`, `MetricChart` (una métrica, jugadores por color) y `UnitIcon` (`LocalIcon` con marcador).
- **C2b.4, páginas:**

  | Pestaña | Contenido principal | Detalle bajo demanda |
  |---|---|---|
  | **Match Review** | Resultado, «What stood out» (3), «Practise next» (≤2, dorado), Key moments y At a glance | Lo que hoy está en Informe y Resumen |
  | **Strategy** | Por jugador: apertura, transición y plan de S1 con estado, evidencia y etiqueta *experimental* | Build order completo |
  | **Economy** | Tabla de comparación de inversión, gráfico de una métrica (recursos, aldeanos pedidos) y «Where it went» | Mercado, cobertura y escenario de sensibilidad |
  | **Military** | Composición con iconos, timings con la diferencia, mejoras ordenadas | Inversión militar y acumulado militar |
  | **Performance** | Idle TC por edad, actividad y huecos de órdenes | Detalle por TC |
  | **Data & Methodology** | Contenido actual de Técnica, metodologías y timeline completo | — |

- **Team games:** selector de participante y comparación directa solo entre dos participantes elegidos, sin sumas de equipo.
- **Capacidades existentes:** ninguna se pierde. Una prueba e2e recorre el inventario de las métricas actuales y comprueba que cada una sigue accesible, aunque sea en un desplegable.
- **Pruebas:**
  - e2e de N1–N3, E1–E3, M1–M2 y V1–V2;
  - capturas sintéticas a 1440 y 390 px;
  - teclado y foco visibles, contraste y movimiento reducido.

## Validación futura de S1 (V-S1), sin ejecutar todavía
1. El usuario elige un conjunto de partidas ranked (objetivo ≥ 20, sobre todo 1v1 en Arabia, más algunas de otros mapas) y **autoriza cada grabación por nombre**.
2. **Antes de ver la salida de S1**, el usuario etiqueta por participante la apertura, la transición y el plan con la taxonomía, más «unclear». En 1v1 etiqueta a ambos jugadores; en team games, solo a sí mismo.
3. Claude ejecuta S1 en memoria. Los resultados quedan fuera de Git y nunca se usan como fixtures.
4. **Métricas:**
   - precisión y exhaustividad por etiqueta;
   - matriz de confusión;
   - tasa de `insufficient_signals` y `ambiguous`;
   - contraste con CaptureAge cuando esté disponible.
5. **Calibración:** se separan las partidas en calibración y evaluación **por partida**, para evitar data leakage. Un cambio de umbral sube `RULES_VERSION` y se mide sobre las partidas de evaluación.
6. Una etiqueta deja de ser *experimental* solo si cumple los criterios que el usuario apruebe antes de medir.

## Fuera de alcance
LLM o ML en el producto, K2, R2, cambios del parser, ampliar S1 (sus límites están en la decisión 77), descargas o dependencias nuevas y grabaciones privadas.

## Encargos propuestos para Codex (secuenciales, un worktree)
| Encargo | Modelo y esfuerzo | Permisos | Depende de | Entrega |
|---|---|---|---|---|
| **C2b.1** Motor del Coach | `gpt-6.2-sol` `medium` | Escritura en el worktree: `src/rtslab/analysis/review*.py`, `counters.py`, `tests/test_review.py`, `docs/coach_engine.md` | — | Inventario, motor, pruebas y ejemplo sintético |
| **C2b.2** API contrato 4 | `gpt-6.2-sol` `medium` | Escritura en `api/`, sus pruebas, `openapi.json`, `web/lib/api-types.ts` y las fixtures | C2b.1 integrado | Contrato, fixtures y paridad |
| **C2b.3** Estructura web Obsidian | `gpt-6.2-sol` `medium` | Escritura en `web/` (estructura, tokens, mensajes, componentes y redirecciones) | C2b.2 integrado | Navegación y componentes con e2e |
| **C2b.4** Páginas | `gpt-6.2-sol` `medium` | Escritura en `web/` (páginas y e2e) | C2b.3 integrado | Las seis vistas, la prueba de capacidades y las capturas |

- **Proceso en cada encargo:** preflight, auditoría de Claude, una ronda de corrección como máximo y la aprobación del usuario antes de integrar.
- **Skills que se citan:** `aoe2-competitive-coach`, `aoe2-strategy-analyst`, `aoe2-domain-expert` y `aoe2-replay-analytics`.
- **Prerrequisito:** el worktree debe partir de `feature/alpha-03-p0` actualizado.
