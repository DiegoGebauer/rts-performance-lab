# Revisión de soluciones externas (2026-12-14)

Investigación y arquitectura, sin implementación. Se consultaron metadatos, documentación y código público por la API de GitHub. **No se ejecutó ni se copió código ajeno, no se instaló nada y no se descargaron datos.** Complementa lo ya estudiado en `research/` ([referencias de dominio](../../research/aoe2_referencias_externas.md), [fuentes de datos](../../research/data_sources_briefing.md), [estado durante la reproducción](../../research/future_state_reconstruction.md), [licencias](../../research/licensing.md)); no lo repite.

## 1. Resumen ejecutivo

1. **Hay una fuente de evidencia que no usábamos, dentro de nuestras propias grabaciones.** El registro periódico `SYNC` trae 11 valores por jugador; leemos dos. `aoe2kit` documenta otros: número de objetos, suma de IDs de instancia, suma de tipos y suma de posiciones. Una sonda propia contra el estado de SAGE lo respalda: cuando entre dos muestras cambia un solo objeto, la suma de IDs señala **cuál** nació (94 %) o desapareció (76 %). Exploratorio, sobre tres partidas ya expuestas de 67.2, y hoy cubre pocas altas y bajas (19 % y 12 %).
2. **Para Civilization Intelligence no sirve adoptar ningún analizador existente.** Los dos que calculan estadísticas por civ están atrasados frente al build 188329 (uno además sin licencia). La pieza reutilizable es la librería que lee el DAT (`genieutils-py`), no sus resultados.
3. **No hay parser mejor que el nuestro para nuestro uso** ni ninguna forma nueva de obtener daño, recursos por tipo o posiciones de unidades.
4. **Esquema 4:** mantener Tactical sin catálogo (opción A).
5. **Siguiente bloque propuesto:** validar la lectura de `SYNC` en laboratorio. No necesita dependencias nuevas ni tiempo del Product Owner para empezar.

## 2. Matriz de reutilización

Orden: valor para Coach, Civilization Intelligence, transiciones, rush, PI-2, PI-3, parser y PI-4. Esfuerzo relativo: bajo, medio, alto.

| Capacidad | Hoy | Mejor externo | Ventaja | Esfuerzo | Riesgo | Validación necesaria | Decisión |
|---|---|---|---|---|---|---|---|
| Objetos creados y perdidos (Coach, rush, PI-2, PI-3) | Producción estimada desde colas; bajas desconocidas | Semántica de `SYNC` (`aoe2kit`; disposición de `aoc-mgz` PR 123) | Evidencia del motor dentro del replay | Medio | Cobertura baja; semántica sin verificar en 68.9 | §8 | **Reutilizar algoritmo** |
| Efectos de tecnologías y bonificaciones (CI, transiciones) | 56 civs con frases interpretadas, nada ejecutable | `genieutils-py` sobre el DAT instalado | Efectos exactos del build propio, todas las civs | Medio-alto | Dependencia LGPL nueva; leer un archivo del juego (legal sin resolver) | Frente a tooltips del juego en casos elegidos antes | **Adoptar la librería**, con autorización |
| Estadísticas efectivas por civ | Solo base | `chombat` (tablas y pruebas) | Casos de prueba de bonificaciones, Muisca incluida | Bajo | Datos del DAT, anteriores a 188329 | Comparar y explicar cada diferencia | **Validación diferencial** |
| Aritmética de daño y contrafactuales (transiciones) | No existe | Modelo de `chombat` (daño por clases, golpes, tiempos) | Fórmula probada y pequeña | Bajo para daño; alto para ejércitos | Sin posiciones ni kiteo | Casos cerrados contra el juego | **Adaptar** el daño; el combate de ejércitos, solo referencia |
| Mecánicas especiales de combate | No existe | `ddk220/aoe2-unit-analyzer` | Catálogo de casos difíciles y auditoría | — | Sin licencia | — | **Referencia técnica** |
| Rush Effectiveness | No existe | Ninguno | — | Medio | Atribuir causas | Muestra etiquetada | **Desarrollar** (sobre `SYNC`) |
| Aperturas | Strategy 4, sin validar con etiquetas | `aoe2-openings` (MIT, ya estudiado) | 25 reglas publicadas | Bajo | Umbrales sin validar | Discrepancias revisadas a mano | **Validación diferencial** |
| Recomendaciones y su utilidad | Coach 4, sin E2 | `Personalized-Elo-Coach` (XGBoost) | Ninguna aplicable | — | 141 partidas; importancia no es causa | — | **Descartar** |
| PI-2: momentos y contacto | 5 puntos validados (GO) | Ninguno superior | `SYNC` podría confirmar pérdidas | — | — | Evaluación nueva si cambia la señal | **Mantener** |
| Compatibilidad del parser (E5) | Cabecera propia 68.9 | `AoE-Kaitai`, `aoe2-record-viewer`, `aoe2rec` | Disposiciones de versiones nuevas | Bajo | Ninguno si solo se leen | Regresión propia | **Referencia técnica** |
| PI-4: seguimiento | No existe | Ninguno | — | — | — | — | **Desarrollar** |

## 3. Evidencia técnica y referencias

### 3.1 Sonda de `SYNC` (propia, exploratoria)
Con `mgz` 1.8.51 ya instalado se leyeron las 88 palabras de cada muestra (8 jugadores × 11) y se compararon con los exports de 1 s de SAGE (01328, 01864, 02280; 175278 / 67.2). La definición de «objeto» (tipos 70 y 80 con `state` ≤ 2) se miró en 01328 y se aplicó sin cambios a las otras dos. Intervalo mediano entre muestras: 6,5 s.

| Palabra | Significado propuesto | Coincidencia exacta con el estado |
|---|---|---|
| 1 | existencias totales | ya evaluada: falla en el último tercio |
| 2 | suma de tipos de los objetos | 30–47 % |
| 6 | número de objetos | 46–55 %; error mediano 0–1 |
| 7 | suma de posiciones `(x+y)·100` | error relativo mediano 0,2–1,2 % |
| 10 | suma de IDs de instancia | 46–55 % |

El desfase de alineación y la definición de objeto limitan la coincidencia absoluta. La prueba útil es la de **cambios** (1 388 intervalos: 42 % sin cambio, 32 % con varios, 25 % con un cambio neto de un objeto):

| Con un cambio neto | Altas (291) | Bajas (59) |
|---|---|---|
| Las diferencias dan un ID y un tipo plausibles | 241 (83 %) | 42 (71 %) |
| De esas, el ID es el correcto (±2 s) | 227 (**94 %**) | 32 (**76 %**; 69–92 % por partida) |
| De esas, el tipo es correcto | 58 % | 55 % |
| Sobre todos los objetos de la partida | ≈ 19 % de las altas | ≈ 12 % de las bajas |

Lectura: el ID es informativo; el tipo no (hipótesis sin comprobar: el aldeano cambia de tipo al cambiar de tarea). Según `aoc-mgz`, una baja se registra cuando desaparece el cadáver, lo que explicaría parte del error. La primera muestra **no** coincide con los objetos iniciales de la cabecera (diferencias de 0–3 objetos por jugador, sin diagnosticar). En 68.9 las muestras se leen, pero el significado no está verificado.

Cómo llega `aoe2kit` a «muertes»: caídas del número de objetos y sustitución unidad→cadáver en la suma de tipos (`pkg/replay/deaths.go`, `data/corpse_units.json`). Lo declara «no atribución de bajas», y su propia prueba con verdad conocida encontró que ningún campo refleja las muertes causadas.

### 3.2 Repositorios con valor

Commit y fecha son los revisados. «DAT» significa que los datos derivan de la instalación del juego y siguen las reglas de contenido de Microsoft, sea cual sea la licencia del código.

| Repositorio | Commit / fecha | Código | Datos y assets | Observado en el código | Pruebas y dependencias | Límites |
|---|---|---|---|---|---|---|
| [chrae/aoe2kit](https://github.com/chrae/aoe2kit) | `753728235b64` (v0.4.5), 2026-11-11 | LGPL-3.0 | DAT aparte | `pkg/replay/deaths.go`, `syncstream.go`, `player_series.go`, `effective_units.go` (solo HP de la tabla efectiva de la cabecera); calibración por XS (`docs/SIDECAR.md`) | 195 archivos de prueba en Go; binario Go | Orientado a escenarios; fixtures de calibración no comprobadas por nosotros |
| [SiegeEngineers/genieutils-py](https://github.com/SiegeEngineers/genieutils-py) | `e1ff9db0b114`, 2026-04-28 | LGPL-3.0 | requiere el DAT del usuario | Su código no se revisó; `chombat` y `ddk220` lo importan para leer el DAT | No revisadas | Soporte del DAT de 188329 sin comprobar |
| [Crazybus/chombat](https://github.com/Crazybus/chombat) | `ca9d63b6b6cb`, 2026-04-01 | MIT | DAT (`utils/import_game_data.py`); aviso de Microsoft | `src/sim/CombatSim.ts` (`calculateDamage`, `run`), `data/bonuses.ts`, `data/techs.ts`, `data/civs.ts` | ≈ 30 pruebas vitest, con bonificaciones por civ | Paso 0,05 s; «participación» y «micro» como deslizadores; sin movimiento, proyectiles ni posiciones; datos anteriores a 188329 |
| [ddk220-light/aoe2-unit-analyzer](https://github.com/ddk220-light/aoe2-unit-analyzer) | `5628d1b9ab38`, 2026-06-12 | **sin licencia** | DAT (build 177723) | Aplica efectos del DAT por civ (`analysis/generate_reference.py`); bonos de equipo en parte a mano | 28 pruebas; `genieutils` | No reutilizable. Su auditoría halló datos erróneos en 6 de 13 mecánicas especiales |
| [TheCodeArtist/aoe2-battlesim](https://github.com/TheCodeArtist/aoe2-battlesim) | `660380a72206`, 2026-02-26 | Apache-2.0 | incorpora datos del anterior | API y barridos sobre un motor simplificado | Pruebas del worker | La licencia Apache no cubre el código sin licencia incorporado; usar su servicio enviaría datos fuera |
| [schwarzeszeux/AoE-Kaitai](https://github.com/schwarzeszeux/AoE-Kaitai) | `45bb12fc9b38`, 2026-10-11 | MIT | grabaciones de prueba de terceros | Definiciones de formato de 12.97 a 68.9, incluido el bloque `SYNC` | CI propia | No ejecutado |
| [ozansahal/aoe2-record-viewer](https://github.com/ozansahal/aoe2-record-viewer) | `bb6ba42bd121`, 2026-11-21 | MIT | incluye datos de `aocref` (sin licencia) | `src/parser/parse_rec.ts`, porte de `mgz` con correcciones de 68 | 2 pruebas | Series `SYNC`: solo existencias y objetos |
| [aoe2ct/aoe2rec](https://github.com/aoe2ct/aoe2rec) | `13ef5af81aa2`, 2026-12-03 | MIT | — | `actions.rs`, `header/`, patrones `.hexpat` | Pocas; Rust | Issues abiertas con operaciones desconocidas |
| [happyleavesaoc/aoc-mgz](https://github.com/happyleavesaoc/aoc-mgz) | `2592a1b0c548`, 2026-10-19 | MIT | — | `mgz.fast.sync` (documentado en la PR 123) | En uso | La PR 146 (`DE_QUEUE`) **no nos afecta**: nuestra versión usa otra disposición y `ingest/queue_commands.py` lee esos bytes aparte |
| [kaankiziltug/aoe2-openings](https://github.com/kaankiziltug/aoe2-openings) | `94b76b50fbbd`, 2026-10-02 | MIT | — | Ver estudio previo | — | Sin cambios desde nuestra revisión |

**Sin valor diferencial:** `karx/aoe2-game-parser` (`220c3c7b1229`; `mgz` incorporado y visor), `MnHebi/AoE2DE-AI-Replay-Analyzer` (`69e85728ef33`; GPL-3.0, `mgz` con interfaz Qt), `wraitii/build-order-workbench` (GPL-3.0; referencia económica ya anotada), `OldFashioned1994/aoe2-coach` y `ustacode/aoe2-apis` (ya estudiados), `tiuitobot/agelytics` (sigue sin existir: 404), `HSZemi/aoe2dat` (archivado, sin licencia), `liouh/aoe2rec` y `chris-h-sg/aoe2-squire` (ya estudiados), `sk8erlucas/aoe2-replays` (visor).

**Sobre independencia:** `aoe2-record-viewer`, `karx` y `MnHebi` derivan de `mgz`; `chombat`, `ddk220`, `battlesim` y `aoe2techtree` derivan del mismo DAT. Coincidir entre ellos no valida nada. La comparación de §3.1 sí usa una fuente distinta (estado del motor de SAGE).

### 3.3 Qué aporta el replay

| Tema | Clase de dato | Estado nuestro | Aporte externo |
|---|---|---|---|
| 68.9 y posteriores, cabecera | directo | parser propio | equivalente; referencia para E5 |
| Órdenes, selecciones reutilizadas | directo / reconstruido | contrastado con SAGE | nada superior |
| IDs de entidad | reconstruido | selecciones y enlaces | **`SYNC`: nacimiento y desaparición** |
| Cancelaciones / órdenes rechazadas | observado / **desconocido** | cancelaciones sí | rechazadas: `SYNC` podría delatarlas (orden sin alta), sin probar |
| Producción efectiva | estimada | colas | `SYNC` (parcial) |
| Estado tecnológico | observado (orden) | órdenes | nada |
| Transformaciones, conversiones, propietario | desconocido | — | `SYNC` mostraría baja y alta, sin probar |
| Monjes y reliquias | observado (órdenes) | posición inicial | nada |
| Población, housed, Idle TC | estimado / desconocido | capacidad e Idle TC estimados | nada: contar objetos no es población |
| Posiciones, daño | **desconocido** | — | solo suma agregada de posiciones; daño, nada |
| Bajas | desconocido | — | `SYNC` (parcial, sin atribución) |
| Simulación del motor | fuera de la grabación | descartada | CaptureAge e Insights, ya estudiados |

### 3.4 Civilization Intelligence

| Aspecto | En nuestro esquema 4 | Falta |
|---|---|---|
| Ataque y armadura por clases, alcance, recarga, velocidad, HP, visión | estadísticas base | modificadores |
| Costes, tiempos, árbol, restricciones, líneas únicas y regionales | sí | descuentos por civ |
| Bonificaciones de civ y equipo | frases; nada ejecutable | interpretación fiable y objetivos |
| Efectos de tecnologías (herrería, universidad) | **nada** | todo |
| Tecnologías gratuitas | frases interpretadas | aplicarlas |

Caso Muisca contra Teutons: de las 6 bonificaciones de cada civ se interpretan 2 (costes y tecnologías gratis). Las que deciden el caso, la armadura cuerpo a cuerpo extra de infantería y caballería teutonas y la de Champi y arqueros muiscas, **no están interpretadas**.

### 3.5 Transiciones y combate
Con efectos verificados se pueden afirmar hechos sin simular nada: daño por golpe, golpes para matar y coste en recursos de cada lado, en la edad y con las mejoras **ordenadas** por ambos. Para el caso: «con las mejoras ordenadas en ese momento, tu unidad hacía N de daño a la suya y tu arquero M». Eso informa una decisión y no atribuye la derrota.

Un escenario de combate necesita civs, edad, mejoras ordenadas con su hora, composición (ordenada o estimada) y **supuestos declarados** de cuántas unidades participan y con qué micro, con análisis de sensibilidad. La grabación no da posiciones: la ventaja de alcance y el kiteo, justo lo que separa arqueros de cuerpo a cuerpo, quedan fuera. No se presentará como reconstrucción de un combate real.

## 4. Limitaciones y riesgos

- **`SYNC`:** evidencia sobre 3 partidas expuestas; nada independiente ni en 68.9. Un parche puede cambiar la disposición sin avisar, y `mgz` llama conjeturas a estos campos. Si la cobertura no mejora con varios cambios por intervalo, el valor será pequeño.
- **Licencias:** de `aoe2kit` (LGPL-3.0) se toma conocimiento del formato, no código; se atribuye. `genieutils-py` como dependencia LGPL exige conservar su licencia y permitir sustituirla. Lo derivado del DAT queda local y fuera de Git. No es asesoría legal; el bloqueo comercial de [licensing.md](../../research/licensing.md) sigue igual.
- **Privacidad y seguridad:** nada de esto envía datos fuera ni exige red en ejecución. No se usaron servicios ajenos.
- **No verificado:** ninguna herramienta ajena se ejecutó; sus pruebas y cifras son las que declaran o las que se ven en el código.

## 5. Esquema 4 y Tactical

**Recomendación: opción A.** Spatial y Game State reciben el esquema 4; Tactical sigue sin catálogo, que es como se midieron sus sugerencias.

| Opción | Coste | Qué se gana o se pierde |
|---|---|---|
| **A** (recomendada) | Pequeño: elegir catálogo por motor en `engine_child` y en la comprobación de vigencia, con pruebas | Conserva la evidencia. Tactical pierde familias por línea, contexto de producción y alcances, que la web no muestra; los nombres se resuelven al leer |
| B: dos identidades dentro de Tactical | Medio y permanente | Más piezas, sin beneficio visible hoy |
| C: medir de nuevo con catálogo | Muestra nueva, descarga y cuota | Sin valor demostrado. Si `SYNC` cambia la señal de contacto habrá que evaluar de todos modos, y entonces se mide con el esquema 4 |

Hoy los motores solo reciben catálogo si el esquema 4 está activo (`api/catalogs.py`), así que no hay nada que corregir mientras siga sin activar. A debe implementarse **antes** de activarlo si se quieren las sugerencias. Nada externo ofrece una alternativa mejor.

## 6. Cambios propuestos al roadmap

- **Se mantienen:** PI-2 → PI-3 → PI-4, y E1, E2 y P1.
- **Se adelanta:** estado observado por `SYNC`, en laboratorio, antes de PI-3. No depende de E1 ni E2.
- **Se añade:** efectos verificados por civ (CI-0), que alimenta transiciones y Coach.
- **Se simplifica:** PI-3 puede apoyarse en altas observadas en lugar de refinar más el estimador de colas, solo si §8 pasa.
- **Se evita:** simulador de ejércitos propio o ajeno, cambio de parser, nuevos decodificadores, gRPC y coach por probabilidad de victoria.
- **Siguen dependiendo:** PI-2 de E1 y E2; el mapa fuera del modo experimental de E1; housed y órdenes rechazadas de P1.

## 7. Tres oportunidades prioritarias

1. **Lectura de `SYNC`** (reutilizar algoritmo): única vía hallada hacia producción efectiva y bajas sin motor del juego.
2. **`genieutils-py` sobre el DAT** (adoptar librería): desbloquea Civilization Intelligence para todas las civs y en el build propio. Requiere tu autorización de dependencia y de leer un archivo de la instalación.
3. **Modelo de daño de `chombat` y sus pruebas** (adaptar y contrastar): convierte esos efectos en hechos de matchup explicables.

## 8. Siguiente bloque recomendado: estado observado por `SYNC`

Research & Critical; Codex `gpt-6.2-sol` `high`. Solo laboratorio: sin API, web, Coach, `metrics/` ni `events/`; sin dependencias.

1. Leer las 11 palabras en `ingest/sync_samples.py`, sin cambiar la salida actual.
2. Derivar altas y bajas, primero con un cambio por intervalo y luego con varios, usando las órdenes de cola y los IDs ya conocidos.
3. Comprobaciones sin verdad de campo, que valen en 68.9: un ID nacido se selecciona después por el mismo jugador; uno desaparecido no vuelve a referenciarse (10 s de margen).
4. Desarrollo con las 3 partidas ya expuestas. Evaluación con una muestra nueva de exports de 1 s (**requiere autorizar la descarga**; antes se miden los tamaños).

Criterios fijados antes de medir, sobre la muestra nueva: altas con ID correcto ≥ 0,95; bajas ≥ 0,90; cobertura de altas ≥ 0,50; en 68.9, coherencia ≥ 0,95. Se pueden aprobar altas y rechazar bajas. **Si la cobertura no llega, se descarta** y se sigue con el estimador actual.

Aparte y pequeño, si lo autorizas: la opción A del §5.
