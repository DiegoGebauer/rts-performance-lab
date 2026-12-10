@echo off
cd /d "%~dp0"
set PYTHONPATH=%~dp0src
set PYTHONUTF8=1
rem Las pruebas con grabaciones privadas se omiten: esta suite nunca las autoriza (ver tests/private_data.py).
set RTSLAB_ALLOW_PRIVATE_RECORDINGS=
".venv\Scripts\python.exe" -m unittest discover -s tests -v
