# Integración de los motores en el producto

2026-12-13; actualizado con PI-0 y PI-1 el 2026-12-14. Cómo llevar al frontend Next.js las capacidades que pasaron el [benchmark](benchmark_results.md). **PI-0, PI-1 y PI-1.1 están implementados** ([PI-0](tasks/pi_0.md), [PI-1](tasks/pi_1.md), [PI-1.1](tasks/pi_1_1.md)); el Coach no consume motores espaciales ni tácticos. PI-2 a PI-4 siguen siendo diseño.

## Lo que condiciona el diseño
| Hecho | Consecuencia |
|---|---|
| La API **borra la grabación** al terminar el análisis (`api/worker.py`) | Los motores que necesitan comandos crudos u objetos iniciales se ejecutan **al subir**, no al leer como `strategy` |
| El análisis ya corre en un subproceso sin red, con límites de tiempo y memoria | Se reutiliza; no hace falta otro servicio |
| `signature()` invalida el análisis **entero** (`409 outdated_analysis`) | Cada motor lleva su propia versión: cambiar Tactical no puede invalidar Economy |
| La cabecera se valida en 68.9; los motores se midieron en **67.2** | Ninguna capacidad tiene hoy evidencia cuantitativa en el build del jugador |
| El catálogo solo existe para 188329 | Alcances y tiempos solo con el build exacto |

## Flujo
```
upload → subproceso: análisis actual ──→ matches (se guarda antes que nada)
         └→ un subproceso por motor: spatial · tactical · production
                                      └→ engine_results
GET /api/matches/{id}            contrato 6
GET /api/matches/{id}/map        terreno, TC, recursos iniciales, construcciones ordenadas
GET /api/matches/{id}/tactical   sugerencias, contacto, destinos, grupos
GET /api/matches/{id}/production edificios productores, órdenes, máximos, estimaciones
```
Endpoints separados porque son pesados y se cargan por pestaña; `GET /api/matches/{id}` no crece.

**Regla de aislamiento:** un motor que falla deja su sección en `failed`; el análisis base se guarda igual. Cada motor tiene un presupuesto de tiempo propio.

## Persistencia y caché
Tabla nueva `engine_results`:

| Columna | Contenido |
|---|---|
| `match_id`, `engine` | Clave |
| `engine_version`, `configuration`, `payload_version` | Identidad; p. ej. `tactical` `2`, `hostile_target/1+review/1`, `1` |
| `build`, `save_version`, `catalog_id`, `start` | Con qué se calculó |
| `status`, `reason` | Ver estados |
| `payload` | JSON comprimido; `NULL` si no hay resultado |

- Se escribe después de confirmar la partida, para que un motor no pueda impedir guardarla, y se borra con ella.
- Si la identidad guardada no es la vigente, se responde `not_computed` con `reason="reupload_required"`: sin la grabación no se puede recalcular. Volver a subirla ejecuta solo los motores ausentes, obsoletos o fallidos.
- **PI-1.1:** si el `catalog_id` guardado no es el vigente para su build (esquema 4 activo o ninguno), la sección es `not_computed` con `catalog_changed` y volver a subir la recalcula. Vale al activar y al desactivar. El análisis base no se invalida.
- El resultado es determinista, así que la fila **es** la caché; no hace falta otra.
- Medido en PI-0 (30 muestras públicas): proyección máxima 899 KB sin comprimir y 91 KB comprimidos por partida, con un tope de 8 MiB por motor.

## Contrato de cada sección
```json
{"engine": "tactical", "engine_version": 2, "configuration": "hostile_target/1+review/1",
 "build": 188329, "save_version": 68.9, "catalog_id": null,
 "status": "ok", "reason": null, "capabilities": [{"id": "tactical.contact", "state": "experimental"}],
 "limitations": ["ordered_destinations_only"], "data": {}}
```
| `status` | Significado | La web muestra |
|---|---|---|
| `ok` | Calculado | Datos, con su evidencia |
| `unsupported` | El formato, modo o mapa no está soportado (`not_duel`, `base_unknown`) | El motivo |
| `failed` | El motor falló (`engine_timeout`, `engine_memory`, `engine_output`, `engine_error`) | «No disponible para esta partida» |
| `not_computed` | Anterior al motor o a su versión | Invitación a volver a subirla |
| `gated` | Calculado, pero la capacidad no está habilitada para este build | Nada, salvo en modo experimental |

Ausente nunca es 0 ni lista vacía con sentido de «no hubo».

## Trazabilidad
Cada elemento conserva `evidence` (`observed`, `reconstructed`, `estimated`, `unknown`) y los `seq` y `t_ms` de las órdenes que lo originan, para que la interfaz pueda decir «según las órdenes de 14:02». Los textos visibles salen de catálogos de mensajes en inglés; el motor emite identificadores.

## Gates de activación
Registro en `api/capabilities.py`: capacidad → evidencia en origen y comprobaciones exigidas por `(build, save_version)`; el servidor filtra al leer. Estados servidos: `enabled`, `experimental` y `gated`. Criterio de evidencia:

1. `independent_sample`: criterio fijado antes, partidas no usadas, en ese build.
2. `functional_check`: el Product Owner la comprobó en una partida propia de ese build ([cómo](product_owner_checks.md)).
3. `unverified_build`: solo detrás de `RTSLAB_WEB_EXPERIMENTAL=1`, con etiqueta visible.
4. `rejected`: no se muestra.

Pasa a la interfaz normal con **1 en el formato de origen y 2 en el build del jugador**, y con el mismo uso de catálogo con el que se evaluó: las sugerencias de revisión se midieron sin catálogo y la producción con él; en la otra configuración la salida cambia.

| Capacidad | 175278 / 67.2 | 188329 / 68.9 hoy | Para activarla |
|---|---|---|---|
| Terreno, TC, construcciones, fortificaciones | muestra independiente | sin verificar | Comprobación E1 |
| Recursos iniciales | no pasan | sin verificar | Muestra nueva |
| Destinos de órdenes | decodificación medida | sin verificar | E1: cero formatos no reconocidos |
| Contacto `hostile_target/1` | muestra independiente (0,92 / 0,88) | sin verificar | E1 |
| 5 sugerencias de revisión | muestra independiente (0,89 con daño) | sin verificar | E1 **y** etiquetado E2 (utilidad) |
| Edificio productor, máximo ordenado | muestra independiente | sin verificar | E1 y P1-B |
| Grupos de selección | desarrollo (9) | sin verificar | E1 |
| Unidades estimadas | experimental | sin verificar | P1-B y P1-C; siempre como intervalo |
| Capacidad de población | muestra independiente | sin verificar | P1-D |
| Cotas inferiores v3 | regresión (datos expuestos) | sin verificar | Muestra nueva |
| Reglas 2 de clasificación, Nomad | regresión | sin verificar | Muestra nueva |
| Presión, momentos amplios, lista completa, clase del objetivo | `rejected` | `rejected` | — |

`game_build` llega del parser en 68.9; en 67.2 no, y la puerta lo trata como desconocido.

## Ubicación en la interfaz (Obsidian y navegación actuales)
| Pestaña | Contenido | Componente |
|---|---|---|
| Match Review | Mapa con capas (destinos, contacto), deslizador y «5 moments to review» | Nuevo mapa; lista junto a `review.tsx` |
| Military | Grupos de selección y su composición conocida | Sección nueva |
| Economy / Strategy | Edificios productores y cronología de producción con intervalo | Ampliar `investment.tsx` o sección nueva |
| Data & Methodology | Motor, versión, cobertura, límites y puerta de cada capacidad | `ui.tsx` |

El mapa es lo único sin equivalente hoy. El laboratorio HTML (`tactical_map.html`) es referencia de interacción, no código a portar tal cual.

Las sugerencias se redactan como «Review this moment», nunca como error ni como causa del resultado.

**Como quedó PI-1:** el mapa es el último panel de Match Review y solo existe si alguna de sus capacidades es `experimental` o `enabled`; el modo se decide en la API, sin interruptor en la web. Data & Methodology añade «Map engines» con la misma condición. Los edificios se rotulan por número. La capa de contacto queda para PI-2.

**Como quedó PI-1.1:** los edificios llevan nombre y categoría resueltos al leer (`buildings` en `/map`); símbolos propios, sin iconos del juego; vista cenital y densidad de órdenes. Todo sigue rotulado como orden y detrás de las mismas puertas. [Capturas sintéticas](design/pi1_1/).

**Como quedó PI-2 (2026-12-15, solo experimental):** el mapa pasa a ser una herramienta de revisión táctica. Sigue detrás de las puertas: las capacidades de contacto y de puntos de revisión mantienen E1 y E2 y siguen `gated` sin modo experimental; las dos nuevas (`tactical.windows`, `tactical.building_links`) son `experimental` por origen y no pueden quedar `enabled`. `CHECKS` sigue vacío. [Capturas sintéticas](design/pi2/) · [Evaluación de señales para el Coach](pi2_coach_signals.md) · [encargos](tasks/pi_2_api.md) y [web](tasks/pi_2_web.md).
- **API (`pi2/1`, `payload_version` 2):** los destinos añaden `target_id`, `target_class`, `signals`, `near_building` (≤ 10 casillas, estimado) y `targets_initial_town_center`; los episodios de contacto añaden objetivos, motivos a favor y en contra y zona; `windows` expone las hipótesis del motor (`early_aggression`, `defensive_response`, `counter_activity`, `reinforcement`, `target_shift`, `withdrawal`, `multi_front`) con `claim=hypothesis` y `validation=not_validated`. El algoritmo táctico no cambió.
- **Mapa:** capas de contacto (anillo), puntos de revisión (pines 1–5, siempre visibles) y ventanas (hipótesis, **ocultas por defecto**); línea temporal «Moments» con tres filas y lista alternativa; panel de evidencia con motivos, evidencia en contra, objetivos identificados, órdenes relacionadas (que mueven el deslizador) y la nota «orders, not observed fights».
- **Edificio seleccionado:** «Rival orders related to this building» separa **Targeted by id** (solo TC iniciales; 61 de 61 correctos en SAGE) de **Destination within 10 tiles** («Proximity only · estimated»). Una construcción no tiene enlace por id.
- **Lenguaje:** una prueba unitaria impide las palabras de combate, daño o resultado en los textos nuevos; las ventanas se rotulan «Hypothesis · not validated» y sus tipos evitan «aggression» y «defensive» («Early movement», «Response»).
- **Límites:** 188329 sin verificar; E1 y E2 pendientes; ninguna etiqueta de ventana está validada; no hay combates, daño ni posiciones.

**Consolidación UX (2026-12-15, solo experimental):** tras la prueba del Product Owner con una partida real. [Capturas sintéticas](design/ux1/) y [de Military/Economy](design/ux2/); encargos [UX-1](tasks/ux_1_map.md), [corrección](tasks/ux_1_fix.md) y [UX-2](tasks/ux_2_review.md).
- **Moments:** una banda horizontal de altura fija (≤ 9 rem) con tres carriles; los eventos cercanos de contacto e hipótesis se agrupan en chips con listado para elegir uno; los 5 review moments no se agrupan, se separan si se solapan. Lista «Moments · N» con filtro y paginación. Probado con 5, 40 y 190 eventos y ≈ 3 000 destinos en 62 min.
- **Marcadores:** review moments `R1`…`R5` (bandera); Town Centers con glifo de casa y el nombre del jugador; ya no comparten números.
- **Map Replay:** Play/Pause, 1×–16×, ±30 s, Previous/Next review moment, slider sincronizado y modo expandido (Fullscreen o CSS). Solo reproduce cuándo se registraron los datos; seleccionar evidencia o mover el slider pausa. No hay posiciones, trayectorias ni movimiento continuo.
- **Órdenes netas (Military, Economy y timeline):** la composición tiene un control «Gross / Net · Experimental», bruta por defecto. En neta se ocultan las líneas totalmente canceladas, las parciales muestran «N ordered · M cancelled» con un tramo atenuado y la incertidumbre sale como «≤»; una línea cuya unidad no se pueda emparejar muestra «net unavailable», nunca 0. Los segmentos entre mejoras siguen en bruto. En Military hay además una serie acumulada neta (cancelaciones emparejadas restadas en el instante del comando). Economy añade «Villagers: N ordered · M net». Las tablas de cancelaciones son ahora el detalle desplegable «Cancellation details» (cerrado). Las retiradas por edificio eliminado no se restan de la serie (no tienen instante); sí del total.
- **Layout:** `--page-width` fluido (1760 px desde 1600 px de ventana, 2100 px desde 2200); dos columnas de paneles secundarios desde 1500 px. A 1920 el contenido usa ≈ 94 % del ancho útil y a 2560 ≈ 89 %.
- **Sin cambios:** capacidades y puertas, `CHECKS`, API, Coach y parser.

## Requisitos para PI-2
1. **E1** del Product Owner en 68.9, registrada en `api/capabilities.py` ([protocolo](product_owner_checks.md)).
2. **E2**: etiquetado a ciegas de 3 partidas, para llamar útiles a las sugerencias.
3. **Catálogo:** resuelto. Tactical se ejecuta siempre sin catálogo, como en su benchmark, aunque el esquema 4 esté activo (desde el 2026-12-14). Usarlo en Tactical exige medir las sugerencias en una muestra independiente nueva.
4. Contrato: cada punto enlaza sus `seq` y tiempos, se redacta «Review this moment» y no atribuye causa ni resultado.
5. Autorización del bloque.

## Orden incremental
| Paso | Entrega | Criterio de aceptación | Necesita |
|---|---|---|---|
| PI-0 | `engine_results`, ejecución aislada, registro de capacidades; sin interfaz | Un motor que falla no rompe la subida; tiempos y tamaños medidos | Autorización (API y contrato) |
| PI-1 | Mapa y destinos tras la puerta experimental | Estados desconocidos visibles; pruebas e2e con datos sintéticos | PI-0 |
| PI-2 | 5 sugerencias y contacto | Cada punto enlaza sus órdenes | PI-1, E1, E2. **Implementado como experimental (2026-12-15); las puertas siguen cerradas hasta E1 y E2** |
| PI-3 | Edificios productores y producción con intervalo | Ningún número sin evidencia ni horizonte; aviso de menor fiabilidad si hay cancelaciones sin ítem | PI-0, P1-B |
| PI-4 | Grupos en Military | — | PI-1 |

**No incluido:** posiciones reales, combates, bajas, daño, recursos recolectados, housed.
