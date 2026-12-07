@echo off
rem RTS Performance Lab Alpha 0.1: solo escucha en 127.0.0.1. Ctrl+C o cerrar esta ventana detiene la app.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (echo Primero ejecuta setup.bat & exit /b 1)
set PYTHONPATH=%~dp0src
set PYTHONUTF8=1
".venv\Scripts\python.exe" -m streamlit run src\rtslab\ui\app.py --server.port 8501 --server.address 127.0.0.1 --browser.gatherUsageStats false
