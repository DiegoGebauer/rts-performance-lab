# SAGE S2b: exports de 60 s de las diez candidatas (2026-12-09)

Referencia **experimental**, no verdad absoluta (decisión 20). Continúa `research/sage_s2a.md`. Solo lectura y análisis; **no se modificó el parser ni el motor**. Los scripts viven fuera del repositorio.

## 1. Qué se descargó y bajo qué condiciones
| Punto | Detalle |
|---|---|
| Fuente | Dataset `Siewart/sage`, revisión fijada `4a5f43317d1afec1e49a0c6950cf10b09abc0f58`, carpeta `may2026/export/60000/<partida>/` |
| Archivos | Por partida: `…parquet.zip` y `descriptor.json`. **Solo Parquet**: el `.arrow.zip` contiene la misma información. 20 archivos, **6,84 MB** (la autorización cubría ≈ 20 MB) |
| Licencia | Exports **CC0** según la ficha del dataset (ya revisada en S0). Las grabaciones `.aoe2record` siguen las reglas de Microsoft (uso local/investigación; no se redistribuyen). **No hay restricción de acceso sin resolver** |
| Integridad | SHA-256 de los 10 `.parquet.zip` **coincide con el hash LFS** publicado por Hugging Face (10/10). Los 10 `descriptor.json` no son LFS (no hay hash publicable que comparar); se registró su SHA-256 |
| Ubicación | `data/external/sage/export60/<prefijo>/` junto a `manifest.json` (revisión, ruta de origen, tamaño, SHA-256, fecha). Ignorado por Git y separado de `data/app`, `data/raw` y `data/web` |
| No descargado | Exports de 1 s, `.arrow`, `.caderec`, otras partidas ni el dataset completo |

Cada zip trae 12 tablas: `players, research-states, entities, masters, world, fow, events, commands, map, settings, strings, descriptor`.

## 2. Por qué `age_ups` salía vacío (corrige S2a)
**No es incompatibilidad de build ni de formato.** El README de SAGE declara que el dataset `may2026` está anonimizado y que **el chat, incluidos los anuncios de edad, se sustituye por un marcador** (`<Player2 age up message>`). Nuestro motor busca el texto "advanced to the … Age" y, al no encontrarlo, no genera filas.

Prueba (10 partidas): las **36 llegadas de edad** que registra el export (`techStatus` = `completed`) **coinciden al milisegundo con los mensajes de chat del replay** (36/36), solo que con el texto sustituido. La duración `researching → completed` es 129,99 s (Feudal) y 159,99–160 s (Castillos), es decir, los tiempos nominales. Por tanto:
- La **estructura** del mensaje de edad es la misma en build 175278; solo falta el texto.
- Es un **fallo silencioso por diseño de la fuente**, no del parser. La lección para E5 sigue vigente: el motor debe declarar "llegada a edad: no disponible" cuando no puede detectarla, en vez de seguir calculando sin particiones por edad.
- **Riesgo nuevo, hipótesis sin verificar:** la detección depende de un texto en inglés. Si el juego guarda el anuncio en el idioma del cliente que grabó, los replays subidos por usuarios con otro idioma **no tendrían llegadas de edad**. Se puede comprobar con una sola grabación hecha con el juego en otro idioma (no disponible hoy). Alternativa sin texto: derivar la llegada de la orden de investigación de edad (130 s/160 s/190 s nominales) y marcarla `reconstructed`.

## 3. Qué se pudo validar con 60 s (resultados medidos)
| Métrica o dato | Comparación | Resultado | Qué prueba y qué no |
|---|---|---|---|
| **BUILD** (tiempo, jugador, edificio, posición, constructores) | Nuestros 900 BUILD vs `commands.build` de SAGE | **900/900 iguales** | Nuestra interpretación coincide con la de SAGE **en build 175278 / guardado 67.2**. El aviso sobre `mgz` ≥ 57257 **no se reproduce** aquí. No prueba el build 188329 |
| BUILD → efecto | Cada BUILD frente a un `underConstruction` del mismo jugador en ±2 casillas y ≤ 120 s | **890/900 (98,9 %)** | Los 10 sin obra son plausibles (colocación cancelada o bloqueada); **no se investigó cada uno** |
| Órdenes de cola (`DE_QUEUE`) | Tiempo, jugador, unidad, `amount` y lista de edificios vs `commands.multiqueue` | **1 601/1 601 iguales** | Valida la **lectura de cada orden**. SAGE tiene 1 comando más (02280, a 1 685 696 ms, después de nuestro último instante): **descartamos un comando final**. Anotar como hueco de cola del cuerpo |
| `RESEARCH` | Tiempo, jugador y tecnología | **251/251 iguales** | Idem |
| Órdenes con varios edificios | 315 de 1 601 señalan más de un edificio; solo 15 tienen `amount > 1` | **No hay caso que distinga** "total" de "por edificio": en las 10 partidas ambas lecturas dan el mismo número | **El backlog #14 (`amount`) sigue sin resolver.** Exige `productionQueue.unitCount` a 1 s |
| Órdenes ≠ producido | Villagers ordenados a 5/10/15 min vs `civilianPop` | Órdenes superan a la población civil hasta en 9 unidades; nunca por debajo de `civilianPop − 3` (iniciales) | Confirma la regla "órdenes emitidas, no producidas" y da una **cota** verificable |
| Llegada a edad | Export vs chat | 36/36 al ms (ver §2) | Referencia exacta para validar `age_ups` cuando el texto exista |
| Inicio efectivo de la edad | `researching` del export vs nuestra orden | Difiere de la orden de 0,4 s a 10,6 s (cola del edificio) | Es lo que el motor llama `effective_start` (**reconstructed**). Se puede **medir su error** con estas partidas **tras** poder generar `age_ups` |
| Cabecera 67.2 | Patrones validados en 68.9 aplicados sobre 67.2 | **Build** (u32 en el byte 16): 175278 en 10/10 (coincide con el dataset). **Mapa**: Arabia en 10/10 (poca discriminación: las 10 son Arabia). **Civilización**: `not_found` en 20/20 | La compuerta de versión es **correcta y necesaria**: forzar el patrón de 68.9 no da civilizaciones erróneas, da ausencia. El anclaje de civilización cambió entre 67.2 y 68.9 |
| Housed (límite) | `players.population` frente a `maxPop` | **No usable aún**: `maxPop` toma valores 1–10 e incluso negativos, incompatibles con un tope de población (el README dice "Population cap"). Hay mesetas de `population` (p. ej. 40 → 40) compatibles con estar bloqueado | **Anomalía sin resolver**; no basar Housed en esa columna |

Conteo directo de lo que sí aparece en los exports (10 partidas): 24 554 muertes, 12 386 eventos de daño, 10 951 creaciones, 1 412 obras iniciadas, 1 392 terminadas, 1 332 guarniciones, 70 transacciones de mercado, 187 inicios de tecnología y 179 terminadas (+ 7 canceladas).

## 4. Diferencias de estructura entre build 175278 (SAGE) y 188329 (nuestras grabaciones)
Medidas sobre 10 + 14 grabaciones, **solo agregados** (sin nombres, rutas ni IDs):
| Aspecto | SAGE 175278 | Nuestras 188329 |
|---|---|---|
| Versión de guardado | 67.2 | 68.9 |
| Marca de cabecera | `VER 9.4` | `VER 9.4` (**no distingue builds**) |
| Cabecera comprimida / descomprimida | 0,47–0,51 MB / 4,0–4,6 MB | 0,64–1,74 MB / 4,7–**14,9 MB** (partidas de hasta 8 jugadores) |
| Cuerpo (operaciones) | se lee completo en 10/10 | se lee completo en 14/14 |
| Build | u32 en el byte 16 = 175278 (válido) | 188329 (válido) |
| Civilización | **ausente** (anclaje distinto) | presente |
| Mapa | coincide en las 10 (poco discriminante) | presente |
| Mensaje de edad | anonimizado en el dataset | texto inglés (hay llegadas) |
| Final (postgame) | 9/10 con postgame, 1 sin (`awaiting_end`) | 14/14 |
**Hallazgo con consecuencia directa para W1-API:** una cabecera real descomprime hasta **14,9 MB**; el límite de 16 MiB que había especificado deja un margen de solo 7 %. **Debe subir a 64 MiB** (la protección real contra bombas es el tope y el subproceso con memoria limitada, no un tope ajustado al caso típico).

## 5. Qué exige una resolución temporal superior (S2c, no ejecutado)
| Pregunta | Qué falta | Dato |
|---|---|---|
| **Idle TC** (error del estimador) | Estado de los TC cada segundo: cola vacía o no | `entities` a 1 s |
| **`amount` con varios edificios** | Cuántas unidades entran en cada cola tras una orden con N edificios | `entities.productionQueue.unitCount` a 1 s |
| Housed (tiempo bloqueado) | Población y tope por segundo, y aclarar `maxPop` | `players` a 1 s |
| Efecto de BUILD con 100 % de cobertura | Estado de obras por segundo | `entities`/`events` (ya hay `events` a ms) |
Tamaño: 54 MB (partida #1), 169 MB (#1, #2 y #7). Idle TC y `amount` bastan con 2–3 partidas. **No se descarga sin tu autorización.**

## 6. Cómo distinguir incompatibilidad de ausencia real de eventos
Regla propuesta para el motor y para la validación (hipótesis de diseño, no implementada):
1. **Existencia de la fuente.** Si la fuente de un dato no está (texto del mensaje, anclaje de civilización, tabla), el dato es `unknown` con motivo, **nunca 0 ni "no ocurrió"**.
2. **Control cruzado.** Antes de afirmar "ausencia", comprobar una señal independiente: p. ej., si no hay `age_ups` pero sí órdenes `RESEARCH` de edad, **hay incompatibilidad de la fuente, no ausencia**; si no hay ni órdenes de edad, la ausencia es plausible.
3. **Compuerta por versión** (ya existe para cabecera): resultado `compatibility: validated | unvalidated | unknown_build` y lista de métricas suprimidas (W1-API lo implementa para cabecera).
4. **Prueba de integridad por partida**: un conjunto de invariantes (llegadas de edad ≤ duración; órdenes de edad con llegada o sin ella declaradas; BUILD con obra) y la lista de las que fallan.
Ejemplos medidos hoy: 10/10 partidas SAGE tienen órdenes de edad y 0 `age_ups` → incompatibilidad de la fuente (texto), no "ninguna llegada".

## 7. Uso para el entrenador y límites
- **Sirve para validar:** lectura de comandos (BUILD, colas, investigaciones), llegada a edad, y el error del inicio efectivo de edad (reconstruido) cuando haya `age_ups`.
- **Sirve como características (no como métricas nuestras):** población, recursos flotantes, civiles/militares, totales recolectados, muertes y daño. Un replay **no** contiene esos valores; nunca mostrarlos como "observados" a partir de un replay del usuario.
- **Límites:** 1v1 ranked de un solo mes y build; Elo suelo-redondeado (≥ 2500 → 2500; 2200–2499 al centenar; < 2200 al 50) y nivel 1700–2500, **fuera del público inicial** (800–1600); `maxPop` anómalo; los exports derivan de una herramienta de terceros (CaptureAge) y no son verdad absoluta.
- **Licencia para el producto:** los exports CC0 pueden usarse libremente para validar o calibrar; **no se mezclan con los datos del producto** ni se redistribuyen las grabaciones.

## 8. Recomendaciones y decisiones
1. El límite de descompresión de W1-API (especificado en 16 MiB antes de esta medición) **sube a 64 MiB**; se corrige en la auditoría de W1-API.
2. E5: añadir el **control cruzado** de §6 y declarar `age_ups` "no disponible" con motivo.
3. Comprobar con **una grabación en otro idioma** si el anuncio de edad está localizado (la única forma de resolver la hipótesis de §2).
4. Antes de apoyar el coach en las casas ordenadas, quedan por contrastar `amount` y los 10 BUILD sin obra; ambos con S2c.
5. S2c (1 s, 2–3 partidas, 54–169 MB) **solo si lo autorizas**.
