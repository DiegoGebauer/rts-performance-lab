@echo off
rem RTS Performance Lab: prepara el entorno (una sola vez). No necesita Claude Code, Codex ni claves de API.
cd /d "%~dp0"
where py >nul 2>nul && (set PY=py -3) || (set PY=python)
%PY% -c "import sys; sys.exit(0 if sys.version_info >= (3,11) else 1)" || (echo Se necesita Python 3.11 o superior ^(probado con 3.13^). & exit /b 1)
if not exist ".venv\Scripts\python.exe" %PY% -m venv .venv || exit /b 1
".venv\Scripts\python.exe" -m pip install --require-virtualenv -r requirements-ui.lock || exit /b 1
if not exist "config.local.toml" (copy config.example.toml config.local.toml >nul & echo Creado config.local.toml: edita replay_dir y my_profile_ids.)
echo Listo. Pruebas: run_tests.bat   ·   App: iniciar_alpha.bat
