# C2b.4: páginas Obsidian (encargo para Codex)

Delegado por Claude.
- **Plan aprobado** por el usuario el 2026-12-11. Visión general en `docs/tasks/c2b_competitive_coach.md`; este encargo prevalece en los detalles.
- **Ejecutor:** Codex `gpt-6.2-sol` `medium`, en el worktree `D:/Python/rts-performance-lab-codex`, rama `codex/s1`, con C2b.3 integrado.
- **No hagas commit.** El usuario revisará el resultado en el worktree antes de integrarlo.

## Reanudación (2026-12-11)
La primera ejecución se detuvo por cuota a mitad del trabajo. **Continúa desde el estado actual del worktree.** No reescribas lo ya hecho, salvo para corregirlo. El estado completo está en `D:/Python/rts-performance-lab/docs/tasks/c2b_4_estado.md` (solo lectura).
- **Ya existe, sin commit:**
  - cambios en las páginas `data`, `economy`, `military`, `performance` y `strategy`;
  - en `build-order`, `events`, `review`, `comparisons`, `api.ts`, `build-order.ts` y `en.ts`;
  - componentes nuevos en `web/components/obsidian/` (`data`, `economy`, `match-data`, `military`, `performance` y `strategy`).
- **No compila:**
  - `typecheck` da 5 errores, en `economy.tsx` (el tipo `evidence` de `ComparisonRow` y `market.resources` opcional) y en `match-data.tsx` (el tipo del nombre de unidad);
  - `lint` da 38 errores, entre ellos `react/jsx-key`.
- **Sin empezar:** la retirada del Coach antiguo, las e2e del inventario y de los criterios, y las capturas.
- **Agrupación de la composición militar por línea:** usa una fuente existente, como los datos de línea que ya entrega la API o el catálogo. No crees en `web/` una tabla nueva de reglas del juego. Si no hay fuente, muestra las unidades sin agrupar e indícalo en el informe.
- **Huecos de órdenes:** la API no los entrega, así que no aparecen. No los inventes.

## Referencias obligatorias
- **Maqueta:** `docs/design/c2a/study.html` en la dirección Obsidian, más `screens/obsidian-*.png` y `README.md`. Es la referencia **directa** de distribución, ancho, tamaño, densidad y simplicidad de las comparaciones. Las páginas deben parecerse a ella, no al dashboard actual.
- **Componentes y tokens** de C2b.3: `web/components/obsidian/`, `web/lib/messages/en.ts` y `globals.css`.
- **Inventario de capacidades:** `docs/web_capabilities.md`. Implementa el destino de cada fila.
- **Skills:**
  - `aoe2-competitive-coach`: redacción, prioridades y prohibiciones;
  - `aoe2-strategy-analyst`: estados de S1;
  - `aoe2-replay-analytics`: órdenes frente a unidades;
  - `aoe2-domain-expert`: terminología.
- **Criterios:** `docs/product_acceptance_criteria.md` (N1–N3, E1–E3, M1–M2, V1–V2).

## Filosofía (del usuario; obligatoria)
- Es una herramienta de **entrenamiento** de AoE2, no un dashboard financiero.
- **Cada bloque responde a una pregunta del jugador.** Escríbela en un comentario sobre el componente de la página. Si dos bloques responden casi lo mismo, se conserva el más útil y el otro pasa a detalle bajo demanda o se fusiona.
- No todo necesita un gráfico: prefiere tablas, comparaciones directas, iconos, líneas de tiempo y textos breves. **Como máximo un gráfico temporal por pestaña.**
- **Se conservan los datos del motor, pero no se muestran todos a la vez:** lo secundario va plegado.
- **Texto:** todo en inglés y desde `messages/en.ts`. Las limitaciones aparecen una sola vez, en un desplegable o en Data & Methodology.
- **Prohibido:**
  - objetivos de timing inventados;
  - causas de victoria o derrota;
  - puntuaciones o índices de habilidad;
  - presentar una estimación como observación o un dato ausente como 0.

## Páginas
### Match Review (`/matches/[id]`)
Réplica de la estructura compacta de la maqueta, legible en 30 s, en este orden:
1. **Identidad y resultado:** viene del layout de C2b.3.
2. **«What stood out»:** los hallazgos de `review.headline` (≤3), con su tipo (Key difference, Observed fact, Estimate o Strategic hypothesis) y su `EvidenceTag`.
3. **«Practise next»:** las recomendaciones de `review.practice` (≤2), con borde `--special`. Es el único elemento dorado.
4. **«Strategy read»:** una fila por jugador con apertura, transición y plan de S1. Lleva la etiqueta **Experimental**, muestra `mixed`, `ambiguous` o `insufficient_signals` tal cual y enlaza a Strategy.
5. **«Key moments»:** la línea de tiempo `Lanes` con clics y llegadas de edad, la primera orden de cada línea de unidades y el final. Anota la diferencia clave si el motor emite `age_click_gap`. En móvil, lista vertical.
6. **«At a glance»:** tres filas comparativas (villagers ordered, Idle TC estimated, nominal investment), con la diferencia solo para un par válido.

**Sin `review` utilizable** (`state: insufficient`): un mensaje breve y los bloques con datos.

### Economy (`/economy`)
Sigue la sección Economy de la maqueta:
1. **«Resources invested»:** la tabla de Food, Wood, Gold y Stone, con el valor de cada jugador, la diferencia y la fila del total (E1). La metodología va en «How this is calculated».
2. **«Over time»:** un único `MetricChart` con un selector: All resources, Food, Wood, Gold y Stone (E3).
3. **«Where it went»:** barras pareadas por categoría.
4. **Bajo demanda:** mercado, cobertura, escenario de sensibilidad y lo que el inventario asigne a esta pestaña.

**Sin repeticiones:**
- los aldeanos van en Performance, no en Economy;
- las casas y la población, donde diga el inventario, en un solo sitio;
- la inversión militar, solo en Military.

### Military (`/military`)
Sigue la sección Military de la maqueta:
1. **«Units ordered»:** la composición por jugador, con `UnitIcon`, la línea y el número de órdenes, y una barra fina. Debajo, una vez, el aviso «Orders, not units alive. A line includes its upgrades».
2. **«Timings»:** tabla de hitos con la diferencia (llegada a Feudal, primera orden militar, mejoras clave, llegada a Castle, primera unidad de Castle y clic a Imperial). Una mejora no ordenada se muestra como «not ordered», sin juicio.
3. **«Military upgrades»:** fichas por jugador, en orden cronológico.
4. **«Military investment»:** plegado al final (M2).

**Lo que nunca se presenta como ejército producido, vivo o perdido:** las órdenes, el acumulado militar y cualquier otro dato del motor.

### Strategy (`/strategy`)
Completa la pestaña que en la maqueta era un marcador de posición, con el mismo lenguaje visual:
1. **Una tarjeta por jugador** con apertura → transición → plan. Cada nivel muestra:
   - su estado y sus etiquetas, con el texto del catálogo;
   - la ventana temporal;
   - la etiqueta **Experimental**, una sola vez por página, con una línea que remite a la metodología.
2. **«Why this read»:** desplegable por nivel con la evidencia a favor y en contra (`signal`, valor, umbral, momento y evidencia). Los límites de S1 aparecen una vez.
3. **«Build order»:** el build order completo, con iconos, filtro por jugador y paginación, con el componente actual adaptado a Obsidian. Los momentos estratégicos (clics de edad y primera orden de cada línea) quedan marcados en la lista.

En team games, el selector de participantes de C2b.3 decide qué tarjetas se muestran.

### Performance (`/performance`)
Rescata la simplicidad de la antigua pestaña Actividad:
1. **«Villager production»:** Idle TC estimado por edad para cada jugador, en tabla y con su etiqueta de evidencia, junto con los aldeanos ordenados por edad y en total.
2. **«Activity»:** un único gráfico de comandos por minuto, una línea por jugador, y los huecos de órdenes si el análisis los tiene.
3. **«Where to improve»:** los hallazgos de `review` con `section: "performance"` y sus recomendaciones, con el texto del catálogo. Sin hallazgos, la sección no aparece.
4. **Bajo demanda:** el detalle por TC y la sensibilidad de Idle TC.

Sin puntuaciones ni indicadores inventados.

### Data & Methodology (`/data`)
Fuera de la navegación principal. Agrupa:
- versiones (API, contrato, motores, reglas de S1 y del Coach, catálogo);
- procedencia, completitud, compatibilidad, sensibilidad y cobertura;
- la lista única de limitaciones;
- la metodología de cada métrica;
- el timeline completo de eventos.

Cada grupo es una sección plegable.

## Pendientes de la auditoría de C2b.3
- **Textos en español** que quedan en el armazón: «Cambiar»/«Cerrar» en la identidad de `components/match.tsx` y el pie de `app/layout.tsx`. Pasan al catálogo en inglés.
- **Cabecera:** «Result unknown — Unknown» repite el estado. Cuando el resultado es desconocido, no muestres además la etiqueta de evidencia.
- **Ajustes y la página de inicio** (`/`, `/ajustes`) adoptan los tokens y el inglés solo si es trivial. Si no, anótalo como pendiente: no son parte de este encargo.

## Retirada del Coach antiguo
Cuando ninguna página use `coach` ni `findings`:
- retíralos del contrato 4 (`api/schemas.py` y `api/main.py`);
- elimina `api/coach.py`, `api/coach_rules.py` y la generación de texto de `api/findings.py`, si nada más los usa;
- actualiza sus pruebas y `api/README.md`;
- regenera `openapi.json` y `api-types.ts`.

**Condición:** las capacidades que aportaban siguen cubiertas según el inventario de `docs/coach_engine.md`. Si alguna no lo está, no la retires: informa.

## Pruebas y validación visual
- **e2e de los criterios** N1–N3, E1–E3, M1–M2 y V1–V2, y una **e2e del inventario** que comprueba que cada capacidad de `docs/web_capabilities.md` es accesible en su destino.
- **e2e de los escenarios sintéticos:**
  - 1v1 comparable;
  - Fast Castle frente a Scouts;
  - 4v4 sin identidad;
  - S1 en estado `mixed`, `ambiguous` e `insufficient_signals`;
  - sin catálogo;
  - inversión parcial.
- **Capturas sintéticas** de Match Review, Economy, Military, Strategy, Performance y Data & Methodology:
  - con el escenario 1v1, solo a **1920×1080 (Full HD)** y **2560×1440 (QHD)**, más una comprobación básica a **1366×768** si es sencilla (sin capturas de cada vista si no aporta);
  - con el 4v4, solo Match Review y Strategy a 1920×1080;
  - en `docs/design/c2b/screens/`, nombradas `<vista>-<ancho>.png`.
- **Comprobaciones a esos anchos:**
  - el contenido ≤ 1140 px y centrado;
  - sin desbordamiento horizontal;
  - los gráficos con altura fija y sin estirarse.
- **Pospuesto** por decisión del usuario, para ahorrar tokens: las auditorías específicas de ultrawide, 4K, tablet y móvil. Conserva el diseño responsive existente sin optimizar cada dispositivo, y no adaptes las e2e existentes de 390 px salvo que fallen por los cambios.
- **Sin repeticiones:** no repitas pruebas ni capturas. Ejecuta cada suite una vez al final, más una repetición de `w1` si falla.
- **Accesibilidad:** foco visible y navegación con teclado por pestañas, selectores y desplegables; movimiento reducido.

## Criterios de aceptación
| # | Criterio |
|---|---|
| A1 | Las cinco pestañas y Data & Methodology implementan el orden y el contenido descritos |
| A2 | Como máximo un gráfico temporal por pestaña; ningún bloque repite la pregunta de otro (comentario con la pregunta en cada bloque) |
| A3 | Ninguna capacidad del inventario se pierde (e2e) |
| A4 | Todo el texto visible de las páginas nuevas viene de `messages/en.ts` y está en inglés |
| A5 | Ningún objetivo de timing, causa de resultado, puntuación, 0 por dato ausente ni estimación presentada como observación |
| A6 | S1 marcado Experimental, con evidencia a favor y en contra accesible |
| A7 | Órdenes distinguidas de unidades producidas o vivas en Military y Strategy |
| A8 | Capturas a 1920×1080 y 2560×1440 (y 1366×768 básica); contenido ≤ 1140 px centrado, sin desbordamiento horizontal |
| A9 | Coach antiguo retirado sin perder capacidades, o un informe de por qué no |
| A10 | lint, typecheck, unit, e2e y las suites de la API y del núcleo pasan |

## Comandos (en el worktree)
```powershell
cd web; npm run lint; npm run typecheck; npm run test:unit; npm run test:e2e
$env:PYTHONPATH="src;."; D:\Python\rts-performance-lab\.venv-web\Scripts\python.exe -X utf8 -m unittest discover -s api/tests -t .
$env:PYTHONPATH="src"; D:\Python\rts-performance-lab\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests
```
- `w1` es inestable desde antes: repítela una vez si falla y anótalo.
- Si el puerto 3000 o el 8100 está ocupado por un proceso que no lanzaste, no lo detengas: informa.

## Restricciones
- Escritura en `web/`, `docs/design/c2b/`, `docs/web_capabilities.md`, y en `api/` solo para la retirada del Coach antiguo.
- Sin commits, instalaciones, red ni subagentes.
- Sin recursos gráficos del juego en el repositorio: solo `LocalIcon`.
- Sin datos privados.
- No toques el parser ni los motores.

## Si tienes que detenerte antes de terminar
Por ejemplo, por cuota.
- **Deja todos los cambios en el worktree:** no reviertas ni borres nada.
- **Escribe el estado en `docs/tasks/c2b_4_estado.md`:**
  - qué páginas y criterios quedaron completos;
  - qué falta;
  - qué pruebas ejecutaste y con qué resultado;
  - los defectos conocidos.
- **Detén los servidores que lanzaste,** por PID.

## Informe final
- **Cambios** por página y por criterio (A1–A10).
- **La pregunta de cada bloque.**
- **Lo que se fusionó o plegó**, y por qué.
- **Resultados** de los comandos y lista de capturas.
- **Lo no verificado** y las desviaciones.
