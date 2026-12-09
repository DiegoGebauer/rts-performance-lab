# API local de RTS Performance Lab

Desde la raíz del worktree, en PowerShell, con el entorno web ya preparado:

```powershell
$pythonWeb = "..\rts-performance-lab\.venv-web\Scripts\python.exe"
$env:PYTHONPATH = "src;."
& $pythonWeb -X utf8 -m uvicorn api.main:create_app --factory --host 127.0.0.1 --port 8000 --workers 1 --no-access-log
```

Envía un único archivo en el campo multipart `file` a `POST /api/uploads`.
Consulta `GET /api/jobs/{job_id}` hasta que termine y luego `GET /api/matches/{match_id}`.

SQLite guarda trabajos y análisis en `data/web`. `RTSLAB_WEB_DATA_DIR` permite cambiar esa carpeta.
La cabecera descomprimida tiene un límite de 64 MiB por defecto (`RTSLAB_WEB_MAX_HEADER_INFLATED_BYTES`).
Ajusta los demás límites con `RTSLAB_WEB_MAX_UPLOAD_BYTES`, `RTSLAB_WEB_ANALYSIS_TIMEOUT_S` y `RTSLAB_WEB_ANALYSIS_MEMORY_MB`.
Usa `RTSLAB_WEB_CORS_ORIGIN` para cambiar el único origen permitido. El valor inicial es `http://localhost:3000`.
Regenera el contrato con `& $pythonWeb -m api.export_openapi`.
