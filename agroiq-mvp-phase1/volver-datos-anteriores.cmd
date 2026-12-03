@echo off
setlocal
cd /d "%~dp0"
set "BASE=-f compose.yaml -f compose.gpu.yaml -f compose.vision.yaml -f compose.phase2.yaml -f compose.edge.yaml"
set /p "CONFIRM=Escribe VOLVER para cambiar al volumen original sin borrar el de feria: "
if /i not "%CONFIRM%"=="VOLVER" exit /b 1
docker volume inspect agroiq-mvp_pgdata >nul 2>&1
if errorlevel 1 (echo No encuentro el volumen original agroiq-mvp_pgdata. No se hara ningun cambio. & exit /b 1)
docker compose %BASE% -f compose.feria.yaml down
if errorlevel 1 exit /b 1
docker compose %BASE% up -d --no-build --pull never --wait --wait-timeout 240
if errorlevel 1 exit /b 1
start "" http://localhost:3000
