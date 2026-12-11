# C2b.3: estructura web Obsidian (encargo para Codex)

Delegado por Claude.
- **Plan aprobado** por el usuario el 2026-12-11. Visión general en `docs/tasks/c2b_competitive_coach.md`; este encargo prevalece en los detalles.
- **Ejecutor:** Codex `gpt-6.2-sol` `medium`, en el worktree `D:/Python/rts-performance-lab-codex`, rama `codex/s1`, que Claude actualiza con C2b.2 integrado.
- **No hagas commit.**

## Referencia visual obligatoria
Antes de escribir código, abre `docs/design/c2a/study.html` en la dirección **Obsidian** y las capturas `docs/design/c2a/screens/obsidian-*.png`, y lee `docs/design/c2a/README.md`.
- La maqueta es la **referencia directa** de la implementación: distribución, ancho, tamaño del contenido, densidad, cabecera, pestañas, paneles, tablas, etiquetas de evidencia y desplegables. **No** se trata de pintar el dashboard actual con otra paleta.
- **Lo que no se copia de la maqueta:** los datos y los textos de ejemplo. En particular, «Click Castle Age by 20:00» es un objetivo de timing inventado que el Coach no permite; el texto real sale del motor.

## Lee también
- **Skills:** `aoe2-competitive-coach` (redacción de hallazgos y prohibiciones), `aoe2-strategy-analyst` (estados de S1) y `aoe2-domain-expert` (terminología).
- **Contrato 4:** `api/README.md` y `web/lib/api-types.ts`.
- **Criterios:** `docs/coach_engine.md` y `docs/product_acceptance_criteria.md` (N1–N3, E1–E3, M1–M2, V1–V2).

## Objetivo
Montar el **armazón Obsidian**:
- tokens, cabecera, navegación, rutas en inglés con redirecciones, catálogo de mensajes y componentes compartidos;
- el **inventario de capacidades** que guiará C2b.4.

Al terminar, la aplicación debe seguir funcionando entera. Las pestañas nuevas pueden mostrar todavía el contenido actual, que C2b.4 sustituirá.

## 1. Tokens (`web/app/globals.css`)
- **Sustituye** la paleta actual (piedra, pergamino y dorado) por los tokens Obsidian de la maqueta: `--bg`, `--surface`, `--raised`, `--rule`, `--ink`, `--muted`, `--select`, `--special` y `--radius`, más las tipografías de sistema `--font-ui` y `--font-head` (Bahnschrift, con Segoe UI y `system-ui` como alternativas).
- **Colores con significado:**
  - jugadores de AoE2 (azul `#4a7fe8` y rojo `#e0483e` en 1v1, y la convención de 8 colores en team games);
  - recursos (`--food`, `--wood`, `--gold-res` y `--stone`).
- **`--special` (dorado):** solo enmarca «Practise next» y los elementos especiales. Es un borde, nunca un relleno, una barra ni un color de datos.
- **Diferencias:** sin verde ni rojo de estado; se escriben como texto («2:35 later», «−1,420 less»).
- **Ancho:** contenido centrado con un máximo de unos **1140 px**, como en la maqueta. A 1920 px, 2560 px y en ultrawide, el contenido **no se estira**: los márgenes crecen.
- **Móvil:** las pestañas se desplazan en horizontal y las tablas comparativas no se desbordan.
- **Accesibilidad:** foco visible con teclado, contraste AA en el texto y `prefers-reduced-motion`.
- **Limpieza:** elimina los estilos de la paleta anterior que queden sin uso.

## 2. Cabecera y navegación (`web/app/matches/[id]/layout.tsx`)
- **Barra superior:** «RTS Performance Lab», y a la derecha «Upload replay» y **«Data & Methodology»**, como enlaces secundarios.
- **Identidad del partido**, como en la maqueta:
  - a cada lado, el jugador con su `CivEmblem` (escudo local o marcador), el nombre o «You» y la civilización;
  - en el centro, el resultado, siempre con su evidencia y nunca inventado; si no se conoce, «Result unknown»;
  - debajo, la línea de contexto: cómo terminó, la duración, el mapa y el modo.
- **Team games:**
  - el análisis guardado **no contiene el equipo** de cada jugador (ver `api/review.py`), así que no se agrupa por equipo ni se inventa: la lista de participantes muestra el nombre, el color y la civ de cada uno;
  - un **selector de dos participantes** fija la comparación directa, por defecto el usuario y otro participante si se conoce la identidad. El resto pasa a un segundo plano.
- **Pestañas:** **Match Review · Economy · Military · Strategy · Performance**, solo esas cinco (N1), con subrayado en la activa.

## 3. Rutas y redirecciones
| Ruta nueva | Contenido provisional (hasta C2b.4) |
|---|---|
| `/matches/[id]` (Match Review) | El contenido actual de Informe y Resumen |
| `/matches/[id]/economy` | Economía actual |
| `/matches/[id]/military` | Militar actual |
| `/matches/[id]/strategy` | Build order actual |
| `/matches/[id]/performance` | Actividad actual |
| `/matches/[id]/data` (Data & Methodology) | Técnica y timeline completo actuales |

Las rutas antiguas (`resumen`, `economia`, `militar`, `actividad`, `build-order`, `tecnica` y `timeline`) **redirigen** a las nuevas, conservando los parámetros, para que ningún enlace se rompa.

## 4. Catálogo de mensajes (`web/lib/messages/en.ts`)
- **Funciones puras** que convierten en texto inglés los identificadores del contrato 4:
  - hallazgos y recomendaciones de `review`, con sus `params`;
  - `type`, `habit` y `limits`;
  - etiquetas y estados de S1;
  - evidencia.
- **Reglas de redacción**, de la skill `aoe2-competitive-coach`:
  - hechos y diferencias, sin juicios;
  - `line_upgrade_not_ordered` se redacta como orden ausente que revisar («No Bloodlines order was recorded while 8 Knights were ordered — worth reviewing»), nunca como error;
  - las recomendaciones empiezan por un verbo de revisión o práctica, **sin tiempos objetivo**, salvo el del rival con la misma apertura cuando el motor lo da;
  - S1 siempre con «Experimental»; `mixed`, `ambiguous` e `insufficient_signals` se dicen tal cual.
- **Formato:** `mm:ss`, separador de miles y signo con «more/less» o «earlier/later».
- **Identificador desconocido:** un texto genérico y neutral, sin romper la página.
- **Cobertura:** cada identificador que pueden emitir los motores tiene su mensaje. Para comprobarlo, el script que genera `web/e2e/coach-fixtures.json` (en `api/tests/`) exporta también la lista completa de identificadores de `review_rules.RULES`, de las etiquetas de `strategy_rules` y de los límites conocidos. Es el único cambio permitido fuera de `web/`.

## 5. Componentes compartidos (`web/components/obsidian/`)
| Componente | Qué hace |
|---|---|
| `Panel` | Panel plano con título, subtítulo y etiqueta de evidencia a la derecha |
| `EvidenceTag` | Glifo más texto (● Observed, ◐ Reconstructed, ◌ Estimated); nunca solo color |
| `Methodology` | Desplegable «How this is calculated» |
| `PlayerKey` | Cuadro de color, nombre y `CivEmblem` |
| `ComparisonTable` | Filas con You, Opponent y «You vs opponent». La diferencia solo aparece en duelos confirmados o entre los dos participantes elegidos, nunca como suma de equipo. Un dato ausente se muestra como «—», nunca como 0 |
| `MetricChart` | Gráfico temporal de **una métrica a la vez**, con un selector de botones encima. Una línea escalonada por jugador, con su color y una etiqueta directa al final; tooltip con cruz al pasar el ratón; un solo eje; altura fija; ancho limitado por el contenedor; y una tabla alternativa accesible |
| `PairedBars` | Barras pareadas por categoría, como «Where it went» |
| `UnitIcon` | `LocalIcon` con un marcador de iniciales cuando no hay icono |
| `Lanes` | Línea de tiempo de dos carriles con marcadores de forma (llegada, clic, primera orden y final) y su leyenda, como «Key moments». En móvil pasa a una lista vertical |

**Reglas de visualización (skill dataviz):**
- color por entidad y nunca por rango;
- leyenda para dos series o más;
- el texto siempre en los colores de texto, no en el de la serie;
- los colores de recurso nunca codifican series;
- en team games, el participante elegido se resalta y los demás pasan a gris.

Usa Recharts, que ya está instalado. No añadas dependencias.

## 6. Inventario de capacidades (`docs/web_capabilities.md`)
- **Contenido:** una tabla con **cada bloque visible** de las páginas actuales (Informe, Resumen, Economía, Militar, Actividad, Build order, Técnica y Timeline), con la pregunta del jugador que responde, su destino en C2b.4 y el motivo.
- **Destinos posibles:**
  - una pestaña nueva, como bloque principal;
  - un detalle bajo demanda;
  - Data & Methodology;
  - **fusionado**, cuando dos bloques responden la misma pregunta: se conserva el más útil.
- **Ningún dato del motor se pierde:** si un bloque se fusiona, su dato sigue accesible en otro.
- **Uso:** C2b.4 se implementa con esta tabla, y una e2e la recorre.

## 7. Ajuste del lanzador (`run_web.bat`)
- **Título de la web:** el lanzador reconoce la web por `<title>RTS Performance Lab</title>`. Conserva ese título en el layout raíz o ajusta el marcador en ambos sitios a la vez.
- **Instancia en frío:** en modo `check`, una web de `next dev` que ya está en marcha puede tardar más de 3 s en compilar la primera petición. Así, el lanzador la tomaría por un programa ajeno y se detendría. Cuando el puerto esté ocupado, reintenta la identificación durante unos 20 s antes de concluir que el programa es ajeno.
- **Verificación:** igual que en C2b.2, con un `RTSLAB_WEB_DATA_DIR` temporal, deteniendo solo tus procesos por PID.

## Criterios de aceptación
| # | Criterio |
|---|---|
| A1 | La navegación muestra solo las cinco pestañas; Data & Methodology es un enlace secundario (N1, N2) |
| A2 | Cada ruta antigua redirige a la nueva (e2e) |
| A3 | Cabecera con escudos, nombres, civs, resultado con evidencia y contexto; en team games, lista de participantes **sin agrupación por equipo** (el contrato no tiene equipos) y selector de dos participantes |
| A4 | Contenido ≤ 1140 px y centrado a 1440, 1920 y 2560 px; sin desbordamiento horizontal a 390 px (e2e) |
| A5 | Tokens Obsidian; el dorado solo en `--special`, sin rellenos dorados ni amarillos en los datos |
| A6 | Catálogo de mensajes: cobertura completa de los identificadores exportados (prueba unitaria); ningún texto con «failed», «mistake», «because you lost» ni tiempos objetivo |
| A7 | Componentes con pruebas unitarias o e2e: la diferencia solo con un par válido, «—» para un dato ausente, una métrica a la vez y la etiqueta de evidencia |
| A8 | Las e2e existentes, adaptadas a las rutas nuevas, siguen pasando; ninguna capacidad desaparece (las páginas provisionales conservan todo) |
| A9 | `docs/web_capabilities.md` completo |
| A10 | Teclado: foco visible en pestañas, botones y desplegables; movimiento reducido respetado |
| A11 | Capturas sintéticas del armazón a 1440 y 390 px en `web/test-results/` o `docs/design/c2b/` (solo con datos sintéticos) |
| A12 | `run_web.bat` reconoce una web ya en marcha aunque la primera petición tarde, y sigue sin detener procesos |

## Comandos (en el worktree)
```powershell
cd web; npm run lint; npm run typecheck; npm run test:unit; npm run test:e2e
$env:PYTHONPATH="src;."; D:\Python\rts-performance-lab\.venv-web\Scripts\python.exe -X utf8 -m unittest discover -s api/tests -t .
```
- `w1` es inestable desde antes: repítela una vez si falla y anótalo.
- Las e2e usan el puerto 3000 y la API falsa en el 8100. Si el 3000 está ocupado por un proceso que no lanzaste, no lo detengas: informa.

## Restricciones
- Escritura solo en `web/`, `docs/web_capabilities.md`, `docs/design/c2b/`, el script de fixtures de `api/tests/` y `run_web.bat`.
- Sin commits, instalaciones, red ni subagentes.
- Sin recursos gráficos del juego en el repositorio: los iconos solo vienen de `LocalIcon`.
- Sin datos privados.

## Informe final
Cambios por archivo según A1–A11, el inventario, comandos con resultados, capturas, lo no verificado y las desviaciones.
