# Abrir la aplicación web (localhost)

Requisitos ya instalados: `.venv-web` (Python) y `web/node_modules` (Node). No hace falta instalar nada ni tener Internet.

## Con un doble clic (tras integrar W1)
1. Abre la carpeta del proyecto y ejecuta `run_web.bat`. Se abren dos ventanas: la API (puerto 8000) y la web (puerto 3000).
2. En el navegador, abre **http://localhost:3000**.
3. Arrastra un archivo `.aoe2record` (o pulsa "Elegir archivo"), pulsa **Analizar grabación** y espera: verás "En cola → Analizando → Listo" y pasarás al análisis.
4. Para cerrar, cierra las dos ventanas.

## Sin integrar todavía (desde el worktree de Codex)
Dos terminales PowerShell:
```powershell
# Terminal 1: API
cd D:\Python\rts-performance-lab-codex
$env:PYTHONPATH = "src;."
& D:\Python\rts-performance-lab\.venv-web\Scripts\python.exe -X utf8 -m uvicorn api.main:create_app --factory --host 127.0.0.1 --port 8000
# Terminal 2: web
cd D:\Python\rts-performance-lab-codex\web
$env:NEXT_TELEMETRY_DISABLED = "1"
npm run dev
```

## Qué esperar y qué no
- Las partidas se procesan en tu equipo; nada sale a Internet. El archivo subido se borra al terminar el análisis; los resultados quedan en `data/web/` (ignorada por Git).
- Los rivales aparecen como "Jugador N": no se guardan nombres ni IDs.
- Grabaciones de otro parche (guardado distinto de 68.9) se analizan, pero se **ocultan** civilización, mapa, build, producción, Idle TC y build order con un aviso.
- Una grabación sin final confirmado se anuncia como "Grabación incompleta" o "Final sin verificar" antes de cualquier cifra.
- Límites: 25 MiB por archivo, 60 s y 1 GiB de memoria por análisis (configurables con variables `RTSLAB_WEB_*`, ver `api/README.md`).
