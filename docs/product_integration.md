# Integración de los motores en el producto (diseño, sin implementar)

2026-12-13. Cómo llevar al frontend Next.js las capacidades que pasaron el [benchmark](benchmark_results.md). No cambia la API, la web ni el Coach: es el plan para un encargo posterior.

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
upload → subproceso: análisis actual ──→ matches (como hoy)
                    └→ por cada motor, aislado: spatial · tactical · production
                                                └→ engine_results
GET /api/matches/{id}            contrato 5, sin cambios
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
| `match_id`, `engine` | Clave, junto con `engine_version` |
| `engine_version`, `configuration` | p. ej. `tactical` `2`, `hostile_target/1+review/1` |
| `build`, `save_version`, `catalog_id` | Con qué se calculó |
| `status`, `reason` | Ver estados |
| `payload` | JSON comprimido; `NULL` si no hay resultado |

- Se escribe en la misma transacción que la partida y se borra con ella.
- Si el motor vigente es posterior al guardado, se responde `not_computed` con `reason="reupload_required"`: sin la grabación no se puede recalcular.
- El resultado es determinista, así que la fila **es** la caché; no hace falta otra.
- El tamaño del contrato táctico se mide en PI-0 antes de fijar límites de transporte (hoy 5 MiB comprimidos y 32 MiB expandidos).

## Contrato de cada sección
```json
{"engine": "tactical", "engine_version": 2, "configuration": "hostile_target/1+review/1",
 "build": 188329, "save_version": 68.9, "catalog_id": null,
 "status": "ok", "reason": null, "capability": "unverified_build",
 "limitations": ["ordered_destinations_only"], "data": {}}
```
| `status` | Significado | La web muestra |
|---|---|---|
| `ok` | Calculado | Datos, con su evidencia |
| `unsupported` | El formato, modo o mapa no está soportado (`not_duel`, `base_unknown`) | El motivo |
| `failed` | El motor falló | «No disponible para esta partida» |
| `not_computed` | Anterior al motor o a su versión | Invitación a volver a subirla |
| `gated` | Calculado, pero la capacidad no está habilitada para este build | Nada, salvo en modo experimental |

Ausente nunca es 0 ni lista vacía con sentido de «no hubo».

## Trazabilidad
Cada elemento conserva `evidence` (`observed`, `reconstructed`, `estimated`, `unknown`) y los `seq` y `t_ms` de las órdenes que lo originan, para que la interfaz pueda decir «según las órdenes de 14:02». Los textos visibles salen de catálogos de mensajes en inglés; el motor emite identificadores.

## Gates de activación
Registro en el código (p. ej. `api/capabilities.py`): capacidad → versión del motor, evidencia por `(build, save_version)` y nivel. Niveles:

1. `independent_sample`: criterio fijado antes, partidas no usadas, en ese build.
2. `functional_check`: el Product Owner la comprobó en una partida propia de ese build ([cómo](product_owner_checks.md)).
3. `unverified_build`: solo detrás de `RTSLAB_WEB_EXPERIMENTAL=1`, con etiqueta visible.
4. `rejected`: no se muestra.

Pasa a la interfaz normal con **1 en el formato de origen y 2 en el build del jugador**.

| Capacidad | 175278 / 67.2 | 188329 / 68.9 hoy | Para activarla |
|---|---|---|---|
| Terreno, TC, fortificaciones | muestra independiente | sin verificar | Comprobación E1 |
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

## Orden incremental
| Paso | Entrega | Criterio de aceptación | Necesita |
|---|---|---|---|
| PI-0 | `engine_results`, ejecución aislada, registro de capacidades; sin interfaz | Un motor que falla no rompe la subida; tiempos y tamaños medidos | Autorización (API y contrato) |
| PI-1 | Mapa y destinos tras la puerta experimental | Estados desconocidos visibles; pruebas e2e con datos sintéticos | PI-0 |
| PI-2 | 5 sugerencias y contacto | Cada punto enlaza sus órdenes | PI-1, E1, E2 |
| PI-3 | Edificios productores y producción con intervalo | Ningún número sin evidencia ni horizonte; aviso de menor fiabilidad si hay cancelaciones sin ítem | PI-0, P1-B |
| PI-4 | Grupos en Military | — | PI-1 |

**No incluido:** posiciones reales, combates, bajas, daño, recursos recolectados, housed.
