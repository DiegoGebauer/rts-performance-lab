@echo off
setlocal
if not defined NEXT_TELEMETRY_DISABLED set "NEXT_TELEMETRY_DISABLED=1"
set "PYTHONPATH=%~dp0src;%~dp0.;%PYTHONPATH%"
if not exist "%~dp0.venv-web\Scripts\python.exe" (
    echo No se encontro .venv-web\Scripts\python.exe junto al lanzador.
    goto failed
)
if not exist "%~dp0web\node_modules\.bin\next.cmd" (
    echo No se encontro web\node_modules\.bin\next.cmd junto al lanzador.
    goto failed
)

call :probe API 8000 http://127.0.0.1:8000/api/version check
if errorlevel 2 (
    echo El puerto 8000 esta ocupado y no responde como la API de RTS Performance Lab.
    goto failed
)
set "api_missing=%errorlevel%"
if "%api_missing%"=="0" echo API already running

call :probe Web 3000 http://localhost:3000/ check
if errorlevel 2 (
    echo El puerto 3000 esta ocupado y no responde como la web de RTS Performance Lab.
    goto failed
)
set "web_missing=%errorlevel%"
if "%web_missing%"=="0" echo Web already running

if "%api_missing%"=="1" start "RTS Performance Lab - API" /D "%~dp0." cmd /k .venv-web\Scripts\python.exe -m uvicorn api.main:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log
if "%web_missing%"=="1" start "RTS Performance Lab - Web" /D "%~dp0web" cmd /k npm run dev -- --hostname localhost

call :probe API 8000 http://127.0.0.1:8000/api/version wait
if errorlevel 1 (
    echo La API no respondio en el puerto 8000 dentro del tiempo limite.
    goto failed
)
call :probe Web 3000 http://localhost:3000/ wait
if errorlevel 1 (
    echo La web no respondio en el puerto 3000 dentro del tiempo limite.
    goto failed
)

echo RTS Performance Lab: http://localhost:3000
echo Para cerrar los servidores, pulsa Ctrl+C en sus ventanas.
start "" "http://localhost:3000"
exit /b 0

:probe
powershell.exe -NoProfile -NonInteractive -Command ^
    "$timer = [Diagnostics.Stopwatch]::StartNew();" ^
    "do {" ^
    "  try {" ^
    "    $response = Invoke-WebRequest -Uri '%~3' -UseBasicParsing -MaximumRedirection 0 -TimeoutSec 3 -ErrorAction Stop;" ^
    "    if ('%~1' -eq 'API') {" ^
    "      $version = ConvertFrom-Json -InputObject $response.Content -ErrorAction Stop;" ^
    "      if ($version.api -is [string] -and $version.api -and $version.contract -is [string] -and $version.contract) { exit 0 }" ^
    "    } elseif ($response.Content -match '<title>RTS Performance Lab</title>') { exit 0 }" ^
    "  } catch {}" ^
    "  if ('%~4' -eq 'check') {" ^
    "    $listeners = [Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners();" ^
    "    if ($listeners.Port -notcontains %~2) { exit 1 }" ^
    "    if ('%~1' -ne 'Web' -or $timer.Elapsed.TotalSeconds -ge 20) { exit 2 }" ^
    "  }" ^
    "  Start-Sleep -Milliseconds 500" ^
    "} while ($timer.Elapsed.TotalSeconds -lt 60);" ^
    "exit 1"
exit /b %errorlevel%

:failed
pause
exit /b 1
