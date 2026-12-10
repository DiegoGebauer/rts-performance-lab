# Referencias externas de dominio AoE2 (revisión: 2026-12-10)

Revisión de metadatos, licencia y documentación pública (README y estructura), sin descargar ni ejecutar código y sin importar datos. Son referencias para diseño, no fuentes del producto: cualquier dato que llegue al producto pasa por el catálogo o por la capa de estrategia curada, con fuente, build y prueba (`docs/knowledge_engine_v2.md`).

## Registro
| Proyecto | Licencia | Papel para nosotros | Condiciones |
|---|---|---|---|
| **kaankiziltug/aoe2-openings** | MIT | **Referencia prioritaria** para la futura clasificación de aperturas y estrategias (K2/C2). Patrón útil: reglas ordenadas e interpretables; la primera que coincide da la apertura con su `rule`, su motivo y sus señales; "Other" como salida. | Sus reglas y umbrales son **hipótesis por validar** con nuestra evidencia, por **civilización, mapa, ELO, parche y estilo de juego**: están ajustados en 1v1 y declaran sus límites (una orden en cola no es una unidad; los híbridos). No consta cómo cuenta las órdenes con `amount > 1` repartidas entre varios edificios. Si se reutiliza texto o código: aviso MIT y atribución. Su salida incluye profile IDs y nombres, algo que nosotros no reproducimos. |
| **OldFashioned1994/aoe2-coach** | MIT (archivo LICENSE; GitHub no la reconoce) | Referencia para **estructurar** bonificaciones de civ y estrategias: archivos de datos separados del código y cada número con su fuente. | **No se importan sus datos.** Proceden de terceros (estadísticas y builds) con condiciones propias, y del parche 162286. Su afirmación de que el ecosistema de estadísticas dejó de actualizarse el 2026-02-07 no está verificada. |
| **wraitii/build-order-workbench** | GPL-3.0 | Referencia **conceptual** para la clase "simulación" del Game State Engine: un DSL de build orders y un simulador económico. | Ni código ni datos sin revisar antes las obligaciones de la GPL; incorporarlos nos obligaría a publicar nuestro código. |
| akbar-33/aoe2-field-guide | Sin licencia (todos los derechos reservados) | Lectura. | No se reutiliza nada. |
| ustacode/aoe2-apis | MIT | Mapa del ecosistema de APIs (P9). | No es una fuente autorizada: la mayoría de las APIs que cataloga son no oficiales u obtenidas por ingeniería inversa. |
| aoe2.martondobos.com (AoE2 LLM Arena) | No declarada | Baja utilidad. Confirma que hay que separar el catálogo de lo que reciben los agentes. | Solo lectura; su tabla de contras está vacía y no indica parche. |

## mgz-fast (AoEInsights)
Lo usa aoe2-openings, que lo presenta como una versión de `mgz` que sigue los parches. Comprobación de metadatos:
- **Es el mismo proyecto que ya descartamos** (`research/technical_feasibility.md` y `research/data_sources_briefing.md` §2.3): `AoEInsights/mgz-fast`, un fork de `happyleavesaoc/aoc-mgz` reducido al parseo rápido de cabecera y cuerpo.
- **Versiones:** una sola, `mgz-fast 1.0.0`, publicada en PyPI el 2026-02-27. El repositorio está **archivado** desde ese mismo día. Su último commit cambia el nombre, adopta `uv`, recorta la biblioteca y añade el soporte de "Last Chieftains".
- **Compatibilidad:** el README declara "Definitive Edition (`.aoe2record`)" sin indicar versiones de guardado ni builds. No hay ninguna versión posterior a la actualización de febrero de 2026, así que **no declara compatibilidad con nuestro formato actual** (save 68.9 y posteriores; build 188329).
- **Conclusión:** sigue descartado como dependencia. No cambia nada respecto a `mgz 1.8.51` más nuestro parser de cabecera, ni para P2. Lo que dice aoe2-openings de que "sigue los parches" no se corresponde con el estado del repositorio. No se instaló ni se sustituyó nada.
