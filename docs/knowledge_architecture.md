# Base de conocimiento (2026-12-08)

El catálogo contiene identidad, nombres, costes y tiempos base, disponibilidad por civ y procedencia. El esquema 4 añade un registro de objetos, estadísticas y bonificaciones descriptivas. Evidencia de partida en `research/knowledge_base.md`.

## Principios
- Capa independiente: `knowledge/` no importa `events`, `metrics` ni `ui`. Recibe un build e IDs, devuelve datos.
- **Un catálogo inmutable por build y fuente**, sin fallback entre parches.
- Los datos de la fuente nunca se editan; nuestras verificaciones van aparte y conservan el valor original.
- Identidad `(kind, id)` tal como la emite el replay. Sin alias ni sustituciones sin equivalencia demostrada.
- Cada dato declara su estado. Es distinto del `evidence` de las métricas.

## Piezas

| Pieza | Ubicación | En Git |
|---|---|---|
| Almacén y consultas (independiente de la fuente) | `src/rtslab/knowledge/catalog.py` | sí |
| Adaptador de la fuente | `src/rtslab/knowledge/aoe2techtree.py` | sí |
| Correspondencia build → fuente y commit | `src/rtslab/knowledge/builds.json` | sí |
| Verificaciones propias y equivalencias de nombre de civ | `src/rtslab/knowledge/overrides/<build>.json` | sí |
| Importador | `scripts/import_knowledge.py` | sí |
| Catálogo (`catalog.json` + `manifest.json`) | `<data_dir>/knowledge/<build>/<fuente>-<commit>-s<esquema>/` | **no** (contenido del juego) |

```powershell
.\.venv\Scripts\python.exe scripts\import_knowledge.py --accept-personal-use
```
El manifiesto guarda repositorio, commit, SHA-256 de cada archivo leído, nota de licencia, avisos, esquema, build, fecha y hash del catálogo. Reimportar lo mismo no cambia nada; contenido distinto con la misma identidad se rechaza.

## Consultas
```python
cat, state = catalog.load(build, data_dir)   # state: ok | unsupported_build | not_imported | invalid
cat.fact("unit", 74, "cost")                 # Fact(value, status, source_value)
cat.available("Franks", "tech", 222)         # available | not_listed | unknown
catalog.diff(old.data, new.data)             # altas, cambios y bajas por tipo y civ
```

| `status` | Significado |
|---|---|
| `source` | Viene de la fuente, **sin contrastar** |
| `verified_replay` | Medido en grabaciones propias |
| `verified_game` | Comprobado por una persona en el juego |
| `conflict` | La fuente se contradice; `value` es `None` |
| `unknown_field` / `unknown_id` | No hay dato / no existe ese id |

Reglas de normalización:
- Un coste presente implica 0 en los recursos no nombrados; un coste vacío es desconocido.
- Las mejoras de línea (indexadas en la fuente por unidad destino) se consolidan por id de tecnología **solo si coste y tiempo coinciden**.
- `not_listed` no demuestra que una civ no pueda hacerlo: los edificios sustituidos y algunas unidades regionales quedan fuera del árbol.

Los costes y tiempos son **base**: sin bonificaciones de civilización, de equipo ni efectos de tecnologías.

## Cobertura actual (build 188329)
- Importado: 255 unidades, 40 edificios, 308 tecnologías, 56 civs; 0 conflictos.
- Frente a las 14 grabaciones locales: unidades 29/29; tecnologías 43/43 (8 sin nombre: la fuente no nombra las que solo existen como mejora de unidad); edificios 21/25 (faltan las variantes de puerta 490, 796, 800 y 804, que quedan sin resolver).
- Disponibilidad: 6 pares civ-entidad pedidos aparecen como `not_listed` (Camel Scout en cuatro civs, Mill de Poles, Monastery de Armenians) y 7 como `unknown` (las puertas).
- Nombres contrastados con aocref (fuente independiente): 85 de 85, con una diferencia de sufijo (`Trebuchet (Packed)`).
- **Verificado directamente:** solo los tiempos de Feudal, Castle e Imperial (`verified_replay`; la muestra de Imperial es de 3). **Todo lo demás es `source`.** Los costes no se pueden verificar desde un replay.
- Pendiente de contraste manual: la importación local puede acompañarse de una hoja `contraste_manual.md` en `<data_dir>/knowledge/188329/`; lo comprobado se registra en `overrides/188329.json` como `verified_game`.

## Un parche nuevo
1. La cabecera declara el build (`meta.game_build`). Solo se lee en versiones de guardado validadas: si el parche cambia el formato, primero hay que validar el parser de cabecera (`VALIDATED_SAVE`); hasta entonces `game_build` es desconocido y no se usa ningún catálogo.
2. Revisar las [patch notes oficiales](https://www.ageofempires.com/news/) y añadir en `builds.json` el commit de la fuente que implementa ese build.
3. Importar. Se crea una carpeta nueva; los catálogos anteriores se conservan para las partidas antiguas.
4. `catalog.diff` entre ambos y contraste de los cambios con las patch notes.
5. Crear `overrides/<build>.json`. Las verificaciones del build anterior **no se copian** sin volver a comprobarlas.

El motor de análisis no cambia mientras el esquema se mantenga. Si cambia la forma de normalizar, se sube `SCHEMA`.

### Fuentes alternativas (registradas, no implementadas)
- `genieutils-py` (lectura de los archivos DAT) y lectura directa de la instalación del juego: pendientes de investigar viabilidad técnica, licencia y condiciones de uso; exigen dependencia nueva y aprobación. Darían efectos de tecnologías, que aoe2techtree solo describe en texto.
- Una fuente nueva es un adaptador nuevo que produce el mismo esquema y su propia entrada en `builds.json`; el importador actual solo conoce aoe2techtree.

## Calidad de datos y actualización por parche (dirección futura)
Registrado el 2026-12-13. **Nada de esta sección está implementado ni fija una arquitectura.** Origen: el defecto #27 ([backlog](tasks/c2b_5_estabilizacion_backlog.md)), con 107 de 109 mejoras de unidad sin nombre.

### Quality Gates
Comprobaciones antes de publicar un catálogo: integridad referencial, unicidad de identificadores, coherencia de líneas, disponibilidad por civilización, costes y tiempos, campos desconocidos, cobertura de nombres, diferencias entre builds y regresiones de los motores consumidores. Cada campo se declara **obligatorio u opcional**. Un dato desconocido queda desconocido: ni cero ni inventado.

### Actualización por parche
Procedimiento reproducible, sobre el manual de «Un parche nuevo»: detectar el parche oficial → identificar el build → confirmar que hay datos estructurados para ese build → importar en **staging** (área aislada, sin efecto en los análisis) → normalizar y validar → comparar con el anterior → revisar cambios en unidades, tecnologías y civs → probar los motores → aprobar y publicar → conservar los históricos.

| Trazabilidad | Hoy |
|---|---|
| Build, fuente, commit, esquema, hash del contenido, fecha | En el `manifest.json` de cada catálogo |
| Resultado de las validaciones | Solo los avisos del importador |

Se mantiene: una partida de un build anterior **no** se analiza con el catálogo más reciente, y un dato desconocido de un build no se rellena con otro sin evidencia y autorización.

### Datos que harán falta
Bonificaciones económicas y militares, team bonuses, tecnologías gratuitas y modificadores de producción e investigación (**K2**); HP, ataque, armadura, bonificaciones de ataque, alcance, visión, velocidad y efectos tecnológicos (Spatial, Tactical y Game State). Los **datos objetivos del juego** llevan fuente y build; las **reglas e hipótesis estratégicas** propias se mantienen aparte.

### Dependencias y límites
| Pieza | Relación |
|---|---|
| K1 | Catálogo actual; aoe2techtree como fuente principal y aocref como complemento |
| K2 | Estadísticas de aoe2techtree y modificadores descriptivos en esquema 4 |
| E2 | El catálogo aún no entra en las firmas de los resultados guardados |
| E5 | Matriz de compatibilidad por build y `check_updates` de solo lectura ([plan_motor_datos.md](plan_motor_datos.md)) |

La licencia del código de una fuente no autoriza por sí sola el uso comercial de sus datos o activos; siguen las restricciones de [licensing.md](../research/licensing.md).

## Contratos para el análisis militar (definidos, sin implementar)

| Concepto | Contrato | Falta |
|---|---|---|
| Transición de mejora | `civ, tech_id, unidad_origen, unidad_destino, edad`. El catálogo ya tiene `upgrades_units` (tecnología → destinos) | origen y edad desde los árboles |
| Línea | Cadena de transiciones **por civ**; nunca global | lo anterior |
| Efecto de tecnología | `tech_id, objetivos (unidades o clases), atributo, valor, status`. Distinto de la transición | fuente estructurada o curación manual |
| Orden frente a unidad | Una orden es `observed`; la unidad completada **no es observable**. Qué miembro de la línea está activo solo se afirma a partir de tecnologías completadas que el llamador aporte con su evidencia; solo con órdenes es `estimated` o desconocido | |
| Inversión nominal | Por orden: `jugador, t_ms, kind, id emitido, amount, coste base (Fact), modifiers_applied=False, evidence="estimated"`. Cada mejora cuenta una vez por jugador y `tech_id`. Coste desconocido = excluido y contado en la cobertura, nunca 0. Se rotula "valor nominal base ordenado", nunca gasto ni ejército vivo | semántica de `amount` (backlog #14) antes de sumar nada |

Cuando una métrica consuma el catálogo, cada resultado guardará `catalog.id` y la versión de las verificaciones usadas.

### Efectos de producción medidos fuera del catálogo
El Game State experimental mantiene su propio registro (`analysis/production_modifiers.py`): `id`, tipo (`units_per_entry`, `train_rate`, `research_rate`, `build_rate`, `free_unit_on_research`), condición (ítem o edificio, civilización, tecnología), valor, estado (`verified_reference` o `candidate`) y fuente con su build. Solo se aplican los verificados. Los bonos de equipo se leen de `modifiers` del esquema 4 como candidatos, sin copiarlos.

**Pendiente para el catálogo:** «unidades por entrada de cola» y «unidad gratuita al investigar» no tienen campo en el esquema 4 ni aparecen en sus frases de bonificación. Si una segunda métrica los necesita, deben pasar al catálogo como hechos verificados con build y procedencia.

## Siguientes incrementos
1. Verificar modificadores de coste uno a uno antes de considerar su aplicación.
2. Tecnologías → unidades beneficiadas y efectos de armadura.

**Fuera por ahora:** motor de inversión, clasificación estratégica, extracción desde el juego, automatización de parches, RAG y agentes.

## Esquema 4 local

`import_knowledge.py` sigue generando el esquema 3. El esquema 4 complementa los nombres de aoe2techtree con los nombres localizados de HALFON. Si ambas fuentes dan nombres diferentes, guarda el de HALFON como `name_alt`. El registro `objects` usa IDs de tipo de objeto y toma la categoría de la clase y el tipo que declara HALFON. El espacio de IDs de tecnología y el de instancias del replay son distintos. Las dos fuentes derivan del mismo DAT.

`stat(kind, id, field)` consulta estadísticas base de aoe2techtree. `category(object_id)` consulta el registro. Ambas devuelven un `Fact` con estado de procedencia o de dato desconocido. El adaptador distingue valores mostrados, entre ellos el alcance, de atributos internos como la recarga o el alcance mínimo. Las dimensiones y la huella quedan desconocidas. `spatial_categories()` entrega el mapa de IDs y categorías con el identificador del catálogo.

`civ_texts` conserva la descripción original. `bonus_lines` registra las frases admitidas y descartadas. `modifiers(civ)` devuelve los modificadores interpretados y su frase de origen. La gramática exige que encaje la frase completa. Solo una coincidencia inequívoca de nombres permite asignar IDs: `target_resolution` es `exact` (edificios, incluidas sus variantes homónimas, o tecnologías gratuitas y avances de edad), `named_unit_only` (la unidad nombrada; la fuente no permite enumerar sus mejoras) o `unresolved`. Una tecnología nunca es objetivo de un coste u otra estadística, porque puede llamarse como un grupo. Los modificadores llevan `executable: false` y los motores no los aplican. `bonus_coverage` resume frases totales, interpretadas y resueltas. `age_mode` distingue efectos que empiezan en una edad de los valores asociados a edades concretas.

### Prerrequisitos

En el esquema 3 los nodos `BuildingTech`/`BuildingNonTech` guardan `link_id` como edificio, aunque suele ser la tecnología o unidad previa del árbol. No se cambia, para no alterar resultados vigentes. El esquema 4 lo resuelve con los nodos del mismo árbol (`knowledge/requirements.py`); si no puede decidirlo, `requires` queda desconocido, y una unidad que se entrena en varios edificios lleva `any_of`. El requisito es el nodo previo del árbol de la fuente: no está comprobado en el juego.

### Preparar y activar un parche

`--dest` permite elegir el directorio de datos. El valor predeterminado viene de la configuración local.

```powershell
python scripts/knowledge.py stage --build <build> --src <aoe2techtree> --halfon-src <halfon> --accept-personal-use
python scripts/knowledge.py diff --build <build>
python scripts/knowledge.py activate --build <build> --yes
python scripts/knowledge.py status
python scripts/knowledge.py deactivate --build <build>
```

`check` consulta el HEAD remoto de cada fuente y lo compara con el commit registrado. `stage` usa checkouts limpios de los commits registrados. `--download` solicita descargar las fuentes para las que falte un checkout local. El proceso genera el catálogo dos veces, compara los SHA-256 y escribe `gates.json` en la carpeta del candidato bajo `knowledge/_staging/<build>/`. `stage` devuelve esa ruta relativa y la cobertura de bonificaciones. Los archivos de entrada y sus hashes, commits y notas de licencia quedan en el manifiesto con la versión del importador. `diff` muestra altas, bajas y cambios del candidato respecto del catálogo vigente.

`activate` vuelve a ejecutar los controles. Los errores detienen la publicación. La generación aprobada se copia al directorio del build y un reemplazo atómico de `active.json` selecciona la carpeta y su hash. Un puntero inválido devuelve `invalid`. Sin puntero, `load()` selecciona el mayor esquema disponible hasta el 3. `deactivate` retira el puntero y conserva las generaciones. El catálogo se lee en cada consulta, sin reiniciar; las proyecciones de Spatial y Game State calculadas con otra configuración quedan en `catalog_changed` hasta volver a subir la grabación. `load_folder()` verifica el hash de una carpeta explícita, incluso en staging.

El identificador del esquema 4 incorpora ocho caracteres del hash de catálogo. En cualquier esquema, con hechos verificados propios cargados incorpora también `+v` y ocho caracteres del hash canónico de los hechos efectivos.
