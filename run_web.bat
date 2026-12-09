@echo off
setlocal
set "NEXT_TELEMETRY_DISABLED=1"
set "PYTHONPATH=src;."
if not exist "%~dp0.venv-web\Scripts\python.exe" (
    echo No se encontro .venv-web\Scripts\python.exe junto al lanzador.
    exit /b 1
)
start "RTS Performance Lab - API" /D "%~dp0." cmd /k .venv-web\Scripts\python.exe -m uvicorn api.main:create_app --factory --host 127.0.0.1 --port 8000
start "RTS Performance Lab - Web" /D "%~dp0web" cmd /k npm run dev -- --hostname localhost
echo RTS Performance Lab: http://localhost:3000
