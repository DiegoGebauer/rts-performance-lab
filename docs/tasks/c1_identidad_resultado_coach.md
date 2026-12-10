# C1: Identidad y resultado automáticos + Informe del Coach v0

Aprobado por el usuario el 2026-12-10. Ejecutor: Codex `gpt-6.2-sol` `medium`, en el worktree `D:/Python/rts-performance-lab-codex` (rama `codex/r1b-web`, que contiene R1 sin commit). Una sola ronda de corrección. **No hagas commit.** Coordina y audita Claude.

## Objetivo
Que un jugador de AoE2 sepa en 30–60 s quién era, quién ganó, qué hizo bien, qué puede mejorar, qué momentos revisar y qué practicar. Las estadísticas y gráficos de R1 se conservan intactos como detalle secundario.

## Autorizaciones concedidas
- Escribir en `api/**`, `web/**` (salvo `web/public/**`), `src/rtslab/ingest/header.py`, el paso de datos de cabecera del motor (`src/rtslab/events/parse.py` solo para exponer `owner`, sin tocar la lógica de eventos ni de resultado) y pruebas nuevas en `tests/`.
- Leer el resto del repositorio. **No** leer `data/`, `research/_local/`, `config.local.toml` ni `assets/`.
- Sin dependencias nuevas, sin red, sin commit. No cambies algoritmos de `src/rtslab/metrics/` ni de `events/`.

## A. Perspectiva de la grabación (`owner`)
Regla validada por Claude en memoria con 77 de 77 grabaciones multijugador de save 68.9 / build 188329. Coincide en todas con el sufijo `(N)` que pone el juego al nombre del archivo.
- Busca en los primeros 20 000 bytes de la cabecera descomprimida un `k` tal que:
  - `raw[k]` ∈ 1..8 y `raw[k+1] == 0`, es decir, `owner` es un int16 LE;
  - `raw[k+2]` ∈ 2..9 (número de jugadores incluida Gaia) y `raw[k+4]` ∈ {0, 1};
  - el float32 LE en `raw[k-21:k-17]` está en (0.3, 4). Es la velocidad de juego; en las partidas validadas vale exactamente `ec51d83f`, 1.69.
- Acepta solo si hay **exactamente un** candidato, `save` ∈ `VALIDATED_SAVE`, `owner` es un jugador humano de `parse_players` y `raw[k+2] == humanos + 1`. Si algo falla, `owner = None`. En las 3 partidas validadas con un solo humano no hay candidato: deben dar `None`.
- Pruebas en `tests/` con bytes sintéticos: caso válido, cero candidatos, dos candidatos, `owner` que no es humano y versión no validada.

## B. Identidad, nombres y resultado
1. **Contrato:** `identity.recorder` (número o `null`, evidencia `observed`) y `identity.state` ∈ `manual | profile | recorder | unknown`. Prioridad:
   - elección manual;
   - perfil configurado y presente en la partida;
   - perfil **no** configurado y `owner` conocido → `recorder` (es un candidato, no una certeza);
   - si no → `unknown`.
   
   Si hay un perfil configurado que no participa en la partida, el estado es `unknown`; no se asume que el propietario sea el usuario.
2. **Recordar mi perfil con un clic:** un endpoint toma el número de participante de una partida y guarda en `settings` el **hash** de ese participante (`profile_hash`). El ID en claro no se guarda, no se muestra ni se pide. La comparación de identidad acepta el hash del ID configurado a mano o este `profile_hash`. `GET /api/profile` indica "perfil recordado desde una partida" sin enmascarar ningún ID. Al borrar el perfil se borran los dos. Se mantiene el rechazo de `Origin` ajenos.
3. **Cabecera de la web:**
   - Con `recorder`: "Te identificamos como {nombre} porque la grabación se guardó desde su partida", con los botones "Sí, soy yo" (fija la identidad y recuerda el perfil) y "No soy yo" (abre la elección manual).
   - Con `unknown`: la elección manual existente.
4. **El resultado no depende de la identidad:**
   - Siempre que haya ganador: "Ganó {nombre} ({civ}). {nombre} se rindió en el mm:ss".
   - Con `me`: título "Victoria" o "Derrota", con la nota "inferida de una rendición".
   - Sin ganador: "Ganador no determinado", con el motivo, que ya existe en `result.note`. No hay valor por defecto.
5. **Nombres:**
   - El proceso de análisis devuelve el nombre de cada participante al proceso padre, que lo guarda solo en la base SQLite local (columna nueva en `participants`), borrada junto con la partida.
   - La API los expone en `players[].name` (`null` si faltan) y la web los usa en lugar de "Jugador N".
   - Nunca aparecen en logs, mensajes de error, nombres de archivo, fixtures ni pruebas. Las fixtures usan nombres ficticios evidentes ("Demo Azul", "Demo Rojo").

## C. Informe del Coach v0
Módulo puro `api/coach.py`, calculado al leer, a partir de `StoredAnalysis`, las filas de build order guardadas y, si existe, el catálogo de la build. El catálogo se carga con `rtslab.knowledge.catalog.load`, en solo lectura y desde el directorio de datos de la API.

**Tipos de elemento** (`type`): cada elemento lleva título, detalle, evidencia, "cómo se calculó", jugador(es), minuto si aplica y la sección de detalle a la que enlaza.
- `fact`: hecho.
- `difference`: diferencia descriptiva con el rival.
- `verified_error`: error verificado.
- `hypothesis`: hipótesis estratégica.
- `recommendation`: recomendación.

**Estructura:** `coach = {state: ready | limited | insufficient, summary, strengths ≤3, improvements ≤3, moments ≤5, practice ≤2, hypotheses, notes}`. Los máximos no son cuotas: si no hay evidencia, la lista queda vacía.

**`insufficient`** cuando la versión de guardado no está validada, la partida está incompleta o no es un duelo confirmado. Entonces solo hay `summary` con hechos y una nota que explica por qué no hay recomendaciones. **`limited`** cuando falta la identidad: se redacta en tercera persona con nombres, sin "tú".

**Reglas (solo datos existentes):**
1. **Resumen:**
   - Hechos: resultado, civs, mapa, duración y cómo terminó.
   - Lectura de apertura de cada jugador (`hypothesis`), con reglas documentadas en el código:
     - Drush: 3 o más órdenes de milicia antes del clic a Feudal.
     - Fast Castle: ninguna orden militar entre la llegada a Feudal y el clic a Castillos, con ese clic antes de 3:00 tras Feudal.
     - Si no es ninguna de las dos, la clase dominante entre las órdenes militares de los 4:00 posteriores a Feudal: Scouts, Arqueros, Hombres de armas, Lanceros, Escaramuzadores o Torres (2 o más torres).
     - Si no hay datos, "sin lectura clara".
2. **Edades** (`difference`): Feudal, Castillos e Imperial frente al rival si la diferencia es de 30 s o más y ambos tienen el dato. No compares Feudal si alguno hizo Fast Castle.
3. **Mejoras económicas** (`difference`): Loom, Wheelbarrow, Hand Cart, Double-Bit Axe, Bow Saw y Horse Collar frente al rival, con un umbral de 60 s.
4. **Error verificado** (`verified_error`), el único tipo en v0: una mejora económica de esa lista **nunca investigada** si se cumplen todas estas condiciones:
   - la partida está completa;
   - el jugador estuvo 10 min o más en la edad que la habilita (Wheelbarrow, Double-Bit Axe, Bow Saw y Horse Collar en Feudal; Hand Cart en Castillos);
   - el catálogo confirma que la civ la tiene en esa build.
   
   Sin catálogo, o si la build no coincide, se rebaja a `fact`. Nunca se genera a partir de Idle TC.
5. **Centros urbanos adicionales en Castillos** (`difference`): número y minuto de las órdenes frente al rival. Son órdenes, no edificios terminados; dilo.
6. **Respuesta militar** (`hypothesis`):
   - Calcula la clase dominante de las órdenes del rival por edad.
   - Mira si existe tu primera orden de una contra y en qué minuto, según una tabla de contras propia, genérica y pequeña en `api/coach_rules.py`:
     - Arqueros → Escaramuzadores, Mangoneles, Caballería.
     - Scouts y Caballería ligera → Lanceros, Camellos.
     - Caballeros → Piqueros, Camellos, Monjes.
     - Hombres de armas e infantería → Arqueros.
     - Lanceros → Arqueros, Hombres de armas.
     - Águilas → Hombres de armas y Espadachines, Caballería.
     - Camellos → Lanceros, Arqueros.
     - Arqueros a caballo → Escaramuzadores.
     - Monjes → Caballería ligera.
     - Asedio → Caballería.
   - Las unidades únicas o desconocidas no generan alternativa.
   - Cada alternativa se comprueba contra el árbol del catálogo para tu civ y build: si la civ no la tiene, se omite; si está, "disponible para {civ} en la build {build}"; sin catálogo, "hipótesis por explorar: árbol no verificado".
   - La tabla declara que no considera bonificaciones de civ ni mejoras.
   - Nunca afirmes que algo fue la causa de la derrota.
7. **Momentos para revisar:** hasta 5, ordenados por minuto:
   - diferencias de edad grandes;
   - primera orden militar de cada jugador;
   - cambio de clase dominante del rival;
   - tu primera orden de contra;
   - la rendición;
   - el tramo de mayor Idle TC estimado, siempre como "estimación, para revisar" y nunca como diagnóstico.
8. **Para practicar:** hasta 2, solo a partir de un `verified_error` o de una `difference` de la regla 2 o 3 en contexto comparable. Cada una dice qué hacer, en qué momento y cómo comprobarlo en la siguiente grabación. Prohibido repetir solo la cifra; por ejemplo: "Investiga Wheelbarrow durante Feudal, antes de pulsar Castillos. Comprueba en tu próxima partida que aparece en el build order antes del clic a Castillos."

Órdenes ≠ producción: todo texto sobre unidades dice "pedidas" u "órdenes". Nada ausente se muestra como 0. Terminología de AoE2 en español con los términos competitivos en inglés (Feudal, Castillos, Imperial, Loom, Wheelbarrow, Fast Castle, Drush, idle TC, boom).

## D. Iconos locales (solo uso privado)
- `GET /api/icons/{category}?name=…`:
  - `category` ∈ {`civs`, `units`, `buildings`, `techs`, `ui`};
  - la resolución por nombre reutiliza `src/rtslab/ui/assets.py` (normalización y alias) sobre el directorio de iconos de la configuración (`RTSLAB_ASSETS_DIR` o `assets_dir`);
  - solo `.png`, `.webp` o `.jpg` (nunca SVG), de 300 KB como máximo;
  - la ruta resuelta debe quedar dentro del directorio;
  - cabeceras `X-Content-Type-Options: nosniff` y `Content-Security-Policy: default-src 'none'`;
  - 404 si no existe;
  - responde solo a clientes de `127.0.0.1` o `::1`.
- `GET /api/icons/status` → `{enabled, attribution}`. `enabled` es falso si la carpeta no existe; la atribución sale de `ATTRIBUTION.txt` o del texto de `rtslab.ui.app`.
- **Web:** un componente de icono que, si no hay icono, usa los SVG propios actuales (monogramas y marcas de edad). Se usa en la cabecera (emblemas de civ), en los elementos del Informe que nombran una unidad, tecnología o edificio, en las filas del build order, en la lista de unidades de Militar y en los recursos del mercado. Con iconos activos, el pie muestra la atribución de Microsoft.
- Ningún icono se copia a `web/public`, al repositorio, a fixtures ni a builds. Las pruebas usan una carpeta temporal con PNG sintéticos.

## E. Dirección visual (acotada; sin rediseño de R1)
- **Tokens:**
  - fondo de piedra oscura cálida `#1d1a16`;
  - paneles `#29241d`;
  - texto pergamino `#e8dcc0`;
  - acento oro `#c9a227`;
  - jugadores con los colores del juego por número: 1 azul `#3f74e0`, 2 rojo `#e0483d`, y del 3 al 8 los del juego si aparecen;
  - recursos: comida `#c8553d`, madera `#8b5a2b`, oro `#d4af37`, piedra `#9a9a9a`.
  
  Son cambios de tokens, no de maquetación, en el resto de secciones.
- **Elemento memorable único:** la cabecera de veredicto del Informe, con los dos emblemas enfrentados, "Victoria" o "Derrota" (o "Ganó {nombre}") en serif grande y debajo una frase de cómo terminó.
- **Orden del Informe:**
  1. veredicto;
  2. lectura de la partida en dos líneas;
  3. "Lo que funcionó" y "Para mejorar", en dos columnas;
  4. "Momentos para revisar": franja temporal de 0 a la duración con marcas numeradas en orden de tiempo, y la lista debajo;
  5. "Para la próxima partida";
  6. "Hipótesis por explorar";
  7. enlaces a las secciones de detalle.
  
  Como máximo un gráfico pequeño de apoyo, en "Momentos".
- **Rutas:** el Informe es la ruta por defecto `/matches/[id]`. El Resumen de R1 pasa a `/matches/[id]/resumen`. Pestañas: Informe, Resumen, Economía, Militar, Build order, Timeline, Actividad, Técnica.
- **Tipo de elemento:** etiqueta en palabras, en minúsculas iniciales ("Error verificado", "Hipótesis"), nunca en mayúsculas. "Cómo se calculó" en un desplegable.

## Criterios de aceptación y pruebas
1. Pasan las pruebas del núcleo, de la API, de paridad y de la web (lint, typecheck, unit y e2e), sin grabaciones privadas.
2. **Fixtures sintéticas**, cada una con su prueba de API y su e2e:
   - victoria con perfil;
   - derrota con `recorder`;
   - perfil configurado ausente → `unknown` con ganador visible;
   - sin RESIGN → ganador no determinado y sin práctica basada en el resultado;
   - save no validado → `insufficient` sin recomendaciones;
   - Fast Castle frente a Feudal (sin comparar Feudal);
   - Wheelbarrow nunca investigada con catálogo (`verified_error`) y sin catálogo (`fact`);
   - alternativa militar disponible, ausente en la civ y sin catálogo.
3. **Prueba de "nada inventado":** en `insufficient` y `limited` no hay `verified_error` ni `recommendation` sin base; ningún texto contiene cifras de un jugador sin dato.
4. "Recordar mi perfil" no guarda el ID en claro: la prueba inspecciona `settings`.
5. **Prueba de privacidad:** con nombres ficticios, ninguno aparece en logs capturados ni en mensajes de error.
6. **Iconos:**
   - `..`, rutas absolutas, categorías fuera de la lista, SVG y archivos grandes → 404 o 400;
   - un cliente que no sea localhost recibe 403;
   - la web funciona sin iconos.
7. Capturas del Informe en 1920, 2560, 3440 y 3840 (con y sin iconos sintéticos) y de las demás secciones sin desbordamiento.
8. Informa de los cambios por archivo, las pruebas y su resultado, lo no verificado y las desviaciones.

## Fuera de alcance
C2 (benchmarks), R2, E6a, E7, recursos recolectados, población, housed, ejército vivo, daño y bajas, SAGE, descargas, dependencias nuevas, GUID de partida.
