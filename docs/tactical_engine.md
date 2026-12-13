# Tactical Intelligence (experimental, algoritmo 1)

Analiza **dónde, cuándo y contra qué objetivos aparentes** dio órdenes militares cada jugador. Una grabación contiene órdenes, no estado: nada aquí es una posición real, un combate, una baja ni una intención. No está conectado al producto (ni API, ni web, ni Coach).

## Cómo ejecutarlo

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts\tactical_report.py "<grabación>" `
  --catalog data\knowledge\_staging\188329\aoe2techtree-e56728e76b7d-s4-6a4e18228e02 `
  --html data\reports\tactico.html --json data\reports\tactico.json
```

Solo 1v1 con final confirmado. `--catalog` es opcional (líneas de mejora, alcances y contexto de producción; debe ser del mismo build). `--until m:ss` recorta la partida. Las salidas deben ser archivos nuevos. El HTML es autónomo, sin recursos externos y sin nombres ni datos de cuenta.

## Componentes

| Módulo | Qué hace |
|---|---|
| `ingest/unit_commands.py` | Decodifica las selecciones de 19 tipos de comando, con el mismo `seq` que `events.parse`. No toca el parser productivo |
| `analysis/military.py` | Dueño, clase, familia y grupos de las entidades |
| `analysis/tactical.py` | Señales, episodios, eventos, momentos y contrato `tactical.experimental/1` |
| `analysis/tactical_map.html`, `scripts/tactical_report.py` | Laboratorio |
| `scripts/validate_tactical_sage.py` | Validación T1–T14 |

## Datos recuperados (build 175278 / save 67.2)

- **Selecciones de unidades** por comando, con destino, objetivo, puntos de ruta, formación, postura y orden especial.
- **Selecciones reutilizadas:** `MOVE` y `ORDER` con contador −1 repiten la última selección de ese par de comandos del mismo jugador. `mgz` las devuelve vacías: son dos tercios de los movimientos (9 058 de 13 662 en evaluación). Recuperadas, coinciden 9 058/9 058 en `MOVE` y 1 330/1 331 en `ORDER` (en el caso restante la referencia tiene una unidad menos). Un `MOVE` de la grabación no aparece en la referencia.
- `SPECIAL` y `UNGARRISON`: `mgz` lee sus IDs un byte antes.
- `SPECIAL` byte 25: vale 0 o 1. Significado sin verificar. **El lector del Game State exige 0** y descarta los demás.

**Sin recuperar:** posiciones reales de las unidades, tipo de la mayoría de las unidades, combates, bajas, daño, recursos.

## Entidades y grupos

| Dato | Regla | Evidencia |
|---|---|---|
| Dueño | El jugador que selecciona el ID; cabecera para objetos iniciales | `reconstructed` / `observed` |
| Clase | Aldeano (construye, repara o recolecta), edificio (produce, investiga), militar (formación, postura, patrulla…), animal (cabecera); si no, `unknown` | `reconstructed` |
| Familia | Solo si hasta su primera selección el jugador había pedido una única línea militar | `reconstructed` |
| Grupo | Selecciones sucesivas con Jaccard ≥ 0,5 en 120 s | `reconstructed` |

Una unidad que deja de aparecer en los comandos **no** es una baja.

## Señales y eventos

Una orden militar es *candidata a contacto* si apunta a un objeto rival identificado, o su destino está a ≤ 10 casillas de un edificio ordenado, TC inicial o economía rival. Las candidatas se agrupan en episodios (≤ 30 s, ≤ 20 casillas).

| Tipo de evento | Clase | Estado |
|---|---|---|
| `contact_candidate`, `economic_pressure_candidate`, `building_pressure_candidate` | patrón de órdenes | **validación fallida** (precisión insuficiente) |
| `forward_fortification`, `fortification_exposure` (alcance nominal) | geométrico | sin validar |
| `early_aggression`, `defensive_response`, `counter_activity`, `reinforcement`, `target_shift`, `withdrawal`, `multi_front` | hipótesis | sin validar (sin referencia posible; ver [tactical_labeling.md](tactical_labeling.md)) |

Cada evento lleva `id, type, claim, evidence, validation, player, start_ms, end_ms, zone, entities, target, supporting, contradicting, limitations, algorithm_version`. Los identificadores están en inglés y el texto visible sale de la plantilla.

## Validación

Referencia: exports SAGE. 1 partida de desarrollo (`01328`) y 9 de evaluación; criterios fijados antes de evaluar (`docs/tasks/tactical_1.md`). Contacto real: episodios de eventos de daño entre los dos jugadores. SAGE no es independiente del equipo que fijó las reglas de decodificación en desarrollo, pero los eventos de daño de evaluación no se habían inspeccionado.

### Resultados (9 partidas de evaluación)

| Id | Qué mide | Resultado | Criterio | Veredicto |
|---|---|---|---|---|
| T1 | Decodificación, por acción | 16 de 18 acciones exactas; `SPECIAL` IDs 815/816; `UNGARRISON` objetivos 375/383 | ≥ 0,999 | **no pasa** |
| T2 | Dueño | 1 243/1 243 | ≥ 0,99 | pasa |
| T3 | Clase: militar, aldeano, edificio; recall militar | 290/290, 630/630, 305/307; 0,72 | ≥ 0,95, 0,95, 0,99; 0,50 | pasa |
| T4 | Familia | 71/71; cubre 26 % | ≥ 0,95 | pasa |
| T5 | Clase del objetivo de `ORDER` | 0,942; cubre 82 % | ≥ 0,95 | **no pasa** |
| T6 | Contacto: precisión / recall / F1 | 0,55 / 0,99 / 0,71 (baseline «avance»: F1 0,59) | ≥ 0,60 / 0,60 / +0,05 | **no pasa** (precisión) |
| T7 | Presión económica | 0,22 / 1,00 / 0,35 | ≥ 0,50 / 0,50 | **no pasa** |
| T8 | Presión sobre edificios | 0,41 / 1,00 / 0,59 | ≥ 0,50 / 0,60 | **no pasa** |
| T9 | Error espacial de los aciertos | mediana 5,0 casillas | ≤ 10 | pasa |
| T10 | Señal − primer daño | mediana −19 s | −45 a +15 s | pasa |
| T11 | 5 momentos: con daño / cobertura | 0,79 / 0,72 (baseline por volumen de órdenes: 0,71 / 0,72) | ≥ 0,80 / 0,40 y mejor en ambos | **no pasa** |
| T12 | Cohesión de grupos | 0,86 casillas (azar 10,4) | ≤ 8 y ≤ 0,5 × azar | pasa |
| T13 | Destinos `MOVE` a los que llega la mitad del grupo en 60 s | 75 % de 2 577 | descriptivo | — |
| T14 | Cálculo por partida | ≤ 0,15 s | ≤ 10 s | pasa |

Lectura:
- **El recall alto no es mérito suficiente.** Con 336 episodios predichos para 128 reales, casi todo contacto queda cubierto. Los controles temporales (±300 s) aciertan 0,24–0,28 de precisión: la señal informa, pero casi la mitad de las candidatas no coincide con ningún daño.
- **T5:** ningún objetivo predicho como rival resultó no serlo. De los 157 fallos, 96 son objetos que se dan por Gaia y en la referencia ya son del jugador (probablemente ganado convertido), 14 el caso inverso y 47 objetivos rivales con la subclase equivocada o desconocida.
- **Órdenes con clase desconocida:** 15 % (1 % en desarrollo).

### Ablaciones y sensibilidad (T6)

| Variante | Precisión | Recall | F1 |
|---|---|---|---|
| Principal | 0,55 | 0,99 | 0,71 |
| Sin recuperar selecciones reutilizadas | 0,66 | 0,93 | 0,77 |
| Solo clase `military` | 0,54 | 0,98 | 0,70 |
| Sin señal de objetivo rival | 0,48 | 0,98 | 0,65 |
| **Sin señales de proximidad (solo objetivo rival)** | **0,89** | **0,88** | **0,89** |

Radio 5–15, hueco 15–60 s y distancia 15–30 mueven la precisión solo entre 0,53 y 0,61: el problema es la **señal de proximidad**, no los umbrales.

La variante de solo objetivo rival es un **resultado exploratorio**: estaba entre las ablaciones previstas, pero elegirla después de ver la evaluación invalida estos datos como prueba. Es la hipótesis principal del siguiente incremento y necesita partidas nuevas. No se ha adoptado.

### Cambios posteriores a la primera ejecución
La primera ejecución dio T1 con 7 acciones fallidas. Correcciones, todas de medición o decodificación, sin tocar señales ni umbrales:
1. El validador emparejaba por orden y un sobrante desplazaba el resto: ahora empareja por instante.
2. La referencia agrupa `DELETE` y `BACK_TO_WORK` (llamado `gobacktowork`) y guarda los puntos de ruta como ternas.
3. `SPECIAL` con byte 25 = 1 (4 comandos) se rechazaba.
4. `UNGARRISON` incluía huecos `0xFFFFFFFF` como IDs (3 comandos).

T2–T14 no cambiaron de veredicto.

## Limitaciones
- **Los momentos pueden durar varios minutos** (hasta 11): unen episodios encadenados sin duración máxima. El informe salta al primer minuto y muestra el rango. Acotarlos requiere un incremento con su validación.
- El empate de puntuación entre momentos favorece a los más tempranos.
- El ganado propio puede aparecer como Gaia.
- Sin catálogo, la familia usa el ID de unidad pedido; el catálogo del build 175278 no existe.
- 68.9 sin verificar: estructuras, extracción de objetos iniciales y reutilización de selección.

## Contrato para una integración futura
`tactical.build` devuelve JSON determinista (`schema`, `players`, `orders`, `episodes`, `events`, `moments`, `groups`, `entities`, `coverage`). Para no presentar una hipótesis como hecho, el consumidor debe mostrar `claim` y `validation`, y **no promover** a Match Review eventos `failed` o `hypothesis` como afirmaciones. Destino previsto: momentos y mapa en Match Review; grupos en Military; cobertura y limitaciones en Data & Methodology.
