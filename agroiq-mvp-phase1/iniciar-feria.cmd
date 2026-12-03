@echo off
setlocal
cd /d "%~dp0"
if exist .env for /f "usebackq eol=# tokens=1,* delims==" %%a in (".env") do if /i "%%a"=="AGROIQ_FERIA_VOLUME" if not defined AGROIQ_FERIA_VOLUME set "AGROIQ_FERIA_VOLUME=%%b"
if not defined AGROIQ_FERIA_VOLUME set "AGROIQ_FERIA_VOLUME=agroiq-feria-pgdata"
if /i "%AGROIQ_FERIA_VOLUME%"=="agroiq-mvp_pgdata" (echo Usa volver-datos-anteriores.cmd para el volumen original. & exit /b 1)
echo Volumen de datos: %AGROIQ_FERIA_VOLUME%
set "FERIA=-f compose.yaml -f compose.gpu.yaml -f compose.vision.yaml -f compose.phase2.yaml -f compose.feria.yaml -f compose.edge.yaml"
docker volume inspect "%AGROIQ_FERIA_VOLUME%" >nul 2>&1
if errorlevel 1 (echo Primero ejecuta preparar-feria.cmd y verifica Docker Desktop. & exit /b 1)
if not exist ai-service\models\avocado.pt (echo Falta el modelo avocado.pt. & exit /b 1)
docker compose %FERIA% up -d --no-build --pull never --wait --wait-timeout 240
if errorlevel 1 exit /b 1
docker compose %FERIA% exec -T postgres sh -c "test -f /var/lib/postgresql/data/.agroiq-feria-ready"
if errorlevel 1 (echo La carga de feria no esta confirmada. Revisa la preparacion o usa un volumen nuevo. & exit /b 1)
for /l %%i in (1,1,30) do (
  curl.exe -fsS --max-time 8 http://localhost:8080/api/health >nul 2>&1
  if not errorlevel 1 goto ready
  timeout /t 2 /nobreak >nul
)
echo Backend no disponible. Revisa docker compose ps y logs backend.
exit /b 1
:ready
curl.exe -fsS http://localhost:8080/api/health
echo.
start "" http://localhost:3000