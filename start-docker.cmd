@echo off
setlocal
cd /d "%~dp0"
docker info >nul 2>&1
if errorlevel 1 (
    echo Start Docker Desktop and try again.
    goto failed
)
if exist "shifrlab-amd64.tar" (
    docker load -i shifrlab-amd64.tar
    if errorlevel 1 goto failed
    docker compose up --no-build --pull never --wait
) else (
    docker compose up --build --wait
)
if errorlevel 1 goto failed
start "" "http://127.0.0.1:8080/"
exit /b 0

:failed
pause
exit /b 1
