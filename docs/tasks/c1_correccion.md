# C1: ronda de corrección (única)

Mismo worktree, rama `codex/r1b-web`, sin commit. Mismas autorizaciones y límites que `docs/tasks/c1_identidad_resultado_coach.md`, más `api/settings.py` para el punto 3. Claude auditó C1 con una grabación real de build 188329, en memoria. No se te entregan sus datos; los defectos se describen con formatos genéricos.

## Defectos de datos reales (prioridad alta)
1. **Los aldeanos cuentan como tropas.** En datos reales las filas de entrenamiento tienen la forma `"Villager x1 (acum. 1)"`, `"Militia x5"` o `"Spearman x1"`. `coach.unit()` solo quita `x1` y deja `"Villager (acum. 1)"`, que no está en `NON_MILITARY`. Consecuencias: "Primera orden militar: Villager" en el 0:00, la clase desconocida domina las ventanas y ambas aperturas salen "sin lectura clara", y no se generan hipótesis militares.
   - Normaliza el nombre quitando la cantidad y el sufijo `(acum. N)`.
   - Ninguna unidad de `NON_MILITARY` puede ser militar.
2. **Unidades sin clase** (únicas o regionales).
   - Nunca cuentan como clase `None` al decidir la clase dominante.
   - Si en un tramo predominan órdenes de una unidad sin clasificar, el Coach lo dice como hecho ("predominaron las órdenes de {unidad}, sin clasificar en la tabla genérica") y no genera contras ni la usa para la lectura de apertura.
3. **El catálogo nunca se encuentra en la API.**
   - `load_catalog(build, config.data_dir)` busca en `data/web/knowledge/…`, pero el laboratorio importa los catálogos en `<repo>/data/knowledge/…`.
   - Añade `catalog_dir` a la configuración: por defecto `ROOT / "data"`, con `RTSLAB_WEB_CATALOG_DIR` para cambiarlo. Usa ese directorio, solo en lectura.
   - Prueba con un catálogo sintético en un directorio temporal.
4. **Dependencias de las mejoras.** No marques "Sin orden de Hand Cart" si falta Wheelbarrow; el problema de origen es Wheelbarrow. Usa la regla general de no marcar una mejora cuyo requisito de la lista tampoco se ordenó.
5. **"Lo que funcionó" queda vacío aunque haya mérito.** Si tú ordenaste una mejora de la lista y el rival no la ordenó tras estar 10 min o más en su edad (partida completa), añade una `difference` en `strengths`: "Ordenaste {tech} en el mm:ss; {rival} no la ordenó". En modo `limited`, la misma diferencia en tercera persona.

## Informe: prioridad y repeticiones
6. **Momentos** (máximo 5). Prioridad:
   1. diferencias de edad de 30 s o más;
   2. cambio de clase dominante del rival;
   3. tu primera orden compatible, o la ausencia de una orden compatible;
   4. primeras órdenes militares;
   5. el tramo con mayor Idle TC estimado;
   6. la rendición, solo si quedan huecos, porque ya está en el veredicto.
   
   Un momento que procede de una hipótesis lleva un texto breve ("Primera orden de Escaramuzadores frente a Arqueros; ver hipótesis") y no repite el detalle completo.
7. **Hipótesis**: máximo 3. Primero las de una alternativa sin orden compatible, después las de respuesta tardía.
8. **Ubicación**: las `difference` del resumen (centros urbanos) se muestran en el bloque "Lectura de la partida", nunca bajo "Hipótesis por explorar". Quita el "—" colgante tras la duración.
9. **Ancho de columna**: a 2560 px o más, la columna del Informe pasa a un máximo de unos 1400 px, con el texto a la escala de las demás secciones. No hay otros cambios visuales.

## Pruebas nuevas
- **Fixture de forma real** (sintética, nombres ficticios):
  - filas `"Villager x1 (acum. N)"`;
  - mayoría de órdenes de una unidad única sin clase en un jugador;
  - el rival con `"Militia x5"` y `"Archer x1"`;
  - edades con diferencias menores de 30 s;
  - el rival sin Wheelbarrow ni Hand Cart;
  - tú sin Bow Saw;
  - catálogo sintético disponible.
- **Resultado esperado:**
  - ningún "Villager" en textos militares;
  - lectura de apertura del rival legible;
  - `strengths` con Wheelbarrow;
  - `improvements` con Bow Saw como `verified_error`;
  - sin Hand Cart;
  - práctica de Bow Saw;
  - 3 hipótesis como máximo;
  - ningún momento con texto duplicado de una hipótesis.
- La prueba del catálogo con `catalog_dir` de la que habla el punto 3.
- Repite lint, typecheck, unit, e2e y las capturas del Informe en los cuatro anchos.

Informa de los cambios por archivo, las pruebas y su resultado, lo no verificado y las desviaciones.
