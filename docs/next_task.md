# Próximo encargo propuesto: K1, catálogo v2 y mensajes del motor (2026-12-10, pendiente de aprobación)

## Por qué este primero
- Corrige datos que hoy pueden ser **falsos** para algunas civs: edades y requisitos de una tabla manual que no conoce las excepciones (caso Armenians).
- Es la base de la inversión nominal (I1), que necesita el edificio de producción para clasificar la inversión.
- No toca `metrics/` ni `events/`, así que puede ir en paralelo con E6a (archivos distintos).
- No crea gráficos.

## Objetivo
1. El catálogo guarda, por build y por civ, la edad de desbloqueo, el edificio, los requisitos, las transiciones de línea y las sustituciones (`docs/knowledge_engine_v2.md`, esquema 2).
2. El Coach toma esas reglas del catálogo y se retiran las tablas duplicadas de `api/coach_rules.py`.
3. Los textos sobre datos ausentes dicen «nuestro motor actual no puede obtener… de forma fiable».

## Paso 0, compuerta (K-P1)
Leer los árboles por civ del commit de aoe2techtree ya fijado en `builds.json` y confirmar que traen edad, edificio, requisitos y sustituciones **por civ**. Casos: Armenians (línea de milicia y Monastery) y una civ sin excepciones. **Si no los traen, se detiene y se informa**: no se curan a mano.

## Alcance
| Se puede tocar | Fuera |
|---|---|
| `src/rtslab/knowledge/aoe2techtree.py`, `catalog.py` (`SCHEMA = 2`, nuevas consultas `age_for(civ, kind, id)`, `requires`, `building`, `line`), pruebas de `knowledge` | `metrics/`, `events/`, `ingest/` |
| `api/coach.py`, `api/coach_rules.py` (solo retirar tablas de reglas y consumir el catálogo), pruebas de la API y fixtures sintéticas | Cambiar reglas del Coach más allá de la fuente de las edades y requisitos |
| Textos: `api/adapter.py` (6 mensajes, líneas 24–29), `api/coach.py` (recolección y mejoras ordenadas), `web/components/idle-tc.tsx:23`, `web/components/sections.tsx:140,147`, `src/rtslab/ui/pages.py:157` | Rediseño, navegación, idioma inglés (C2) |
| Reimportar el catálogo 188329 a una carpeta nueva (esquema 2), conservando la de esquema 1 | Borrar catálogos anteriores |

## Requisitos
- Sin fallback entre builds ni civs; un campo ausente es «sin verificar», nunca un valor por defecto.
- El esquema 1 sigue legible; la API usa el 2 si existe.
- Las tablas estratégicas (`COUNTERS`, `COUNTER_METHOD`, `ECON_CONTEXT`) se quedan, marcadas como conocimiento curado.
- Sin datos privados en pruebas ni fixtures; el catálogo y los iconos siguen fuera de Git.

## Criterios de aceptación y pruebas
1. `catalog.diff` esquema 1 frente a 2: sin cambios en nombres, costes ni tiempos.
2. Armenians: la mejora a Long Swordsman en Feudal (si K-P1 lo confirma) y Monastery sustituido; civ de control con valores estándar.
3. Bow Saw en Castillos y Pikeman con requisito y edad correctos para todas las civs que lo tengan.
4. Las fixtures sin excepciones producen el mismo Coach que hoy; una fixture sintética de Armenians cambia solo donde debe.
5. Test que falla si `api/` define tablas de edades o requisitos.
6. Ningún texto de la web ni de la API dice que la grabación «no permite» conocer un dato (test de texto).
7. Pruebas del núcleo, de la API (`unittest`), lint, `tsc` y e2e completas en verde.

## Autorizaciones que harían falta
- Descargar de nuevo **el mismo commit** de aoe2techtree para el paso 0 y la reimportación (uso personal, como en 3B).
- Delegar la implementación en Codex `gpt-6.2-sol` `medium` (tú pediste no delegar todavía).
- Instalar `recharts` en `web/node_modules` del repositorio principal (`npm ci` con el lock ya aprobado) para que `run_web.bat` funcione allí; independiente de K1.
