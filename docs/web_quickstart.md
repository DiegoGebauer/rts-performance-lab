# Abrir la aplicación web (localhost)

Requisitos ya instalados: `.venv-web` (Python) y `web/node_modules` (Node). No hace falta instalar nada ni tener Internet.

## Con un doble clic
1. Abre la carpeta del proyecto y ejecuta `run_web.bat`. Se abren dos ventanas: la API (puerto 8000) y la web (puerto 3000).
2. En el navegador, abre **http://localhost:3000**.
3. Arrastra un archivo `.aoe2record` (o pulsa "Elegir archivo"), pulsa **Analizar grabación** y espera: verás "En cola → Analizando → Listo" y pasarás al análisis.
4. La partida abre en el **Informe del Coach**. Si la grabación se guardó desde tu partida, te propone tu participante: pulsa "Sí, soy yo" una vez y queda recordado (solo se guarda un hash). "No soy yo" abre la elección manual. Las demás secciones (Resumen, Economía, Militar, Build order, Timeline, Actividad, Técnica) siguen en las pestañas.
5. Para cerrar, cierra las dos ventanas.

## Qué esperar y qué no
- Las partidas se procesan en tu equipo; nada sale a Internet. El archivo subido se borra al terminar el análisis; los resultados quedan en `data/web/` (ignorada por Git).
- Los nombres de los jugadores se muestran solo en localhost y se guardan únicamente en `data/web/`; nunca en logs ni en Git.
- El catálogo del árbol tecnológico se lee de `data/knowledge` y los iconos locales de la carpeta de assets configurada; si no están, el Informe funciona con símbolos neutros y lo indica.
- Las partidas analizadas con el contrato anterior (W1) no se muestran: hay que volver a subirlas.
- Grabaciones de otro parche (guardado distinto de 68.9) se analizan, pero se **ocultan** civilización, mapa, build, producción, Idle TC y build order con un aviso.
- Una grabación sin final confirmado se anuncia como "Grabación incompleta" o "Final sin verificar" antes de cualquier cifra.
- Límites: 25 MiB por archivo, 60 s y 1 GiB de memoria por análisis (configurables con variables `RTSLAB_WEB_*`, ver `api/README.md`).
