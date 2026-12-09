# Referencias visuales RTS Performance Lab

Abrir A.html, B.html, C.html con un navegador. Cada una tiene tres pestañas operativas y enlaces a las otras propuestas. Sin dependencias ni red. Datos ficticios. A prioriza diagnóstico personal, B comparación compacta y C secuencia temporal. Elegir o combinar layouts, no copiar literalmente. Preferencia inicial A + timeline de C. 

## Contratos de diseño
- Mantener toda métrica existente accesible, incluida validación técnica; las tres vistas son una muestra, no alcance completo. Build order, historial, actividad y Team Games se conservan. Team Games: selector individual, colores neutrales, sin equipos inventados. 
- Idle TC estimado individual, acumulado por centro, no comparación si amount ambiguo. Housed no disponible. No afirmar límites matemáticos de amount hasta validarlo; escenarios ilustrativos no son intervalos confirmados. Órdenes observadas, cantidades derivadas/estimadas, no producción efectiva. No inventar bajas, recursos ni inversión.
- Iconos: reutilizar activos locales existentes si procede, no redistribuir. Estas referencias no contienen assets del juego.
- Adaptar a Streamlit/Altair, preferir componentes nativos, validar 1280x720 y 1920x1080 mediante Playwright. No migrar framework ni instalar dependencias sin aprobación.
- Claude diseña especificaciones y audita; Codex implementa en worktree con preflight aprobado. No enviar datos privados a MCP externos. No cambiar parser ni métricas con el rediseño. Mantener motor de inversión y validación amount pendientes.

## Herramientas candidatas (no instaladas)
Figma MCP: https://developers.figma.com/docs/figma-mcp-server/ (contexto estructurado de diseños). 21st.dev: https://github.com/21st-dev/magic-mcp (inspiración/componentes React/Tailwind). shadcn: https://ui.shadcn.com/docs/mcp (registro de componentes). Streamlit: https://docs.streamlit.io/develop/concepts/design/best-practices. No incorporar React por una referencia estética. Frontend Design + Context7 + Playwright suficientes para esta etapa.
