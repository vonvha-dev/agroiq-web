@echo off
setlocal
cd /d "%~dp0"
set "BASE=-f compose.yaml -f compose.gpu.yaml -f compose.vision.yaml -f compose.phase2.yaml -f compose.edge.yaml"
set "FERIA=%BASE% -f compose.feria.yaml"
if not defined AGROIQ_FERIA_VOLUME set "AGROIQ_FERIA_VOLUME=agroiq-feria-pgdata"
if /i "%AGROIQ_FERIA_VOLUME%"=="agroiq-mvp_pgdata" (echo El volumen original no se puede usar para la feria. & exit /b 1)
if not exist .env (echo Falta .env. Consulta README.md. & exit /b 1)
if not exist ai-service\models\avocado.pt (echo Falta el modelo avocado.pt. & exit /b 1)
docker info >nul 2>&1
if errorlevel 1 (echo Abre Docker Desktop. & exit /b 1)
docker volume inspect "%AGROIQ_FERIA_VOLUME%" >nul 2>&1
if not errorlevel 1 (echo El volumen de feria ya existe. No se borra ni se vuelve a poblar. Usa iniciar-feria.cmd o elige un nuevo nombre. & exit /b 1)
echo Se creara el volumen nuevo: %AGROIQ_FERIA_VOLUME%
echo Los datos anteriores se conservaran en su volumen original. Se detendran los contenedores actuales.
set "CONFIRM="
set /p "CONFIRM=Escribe FERIA para continuar: "
if /i not "%CONFIRM%"=="FERIA" exit /b 1
docker compose %FERIA% config --quiet
if errorlevel 1 goto fail
echo Compilando imagenes con los cambios finales. Se necesita internet si faltan dependencias.
docker compose %BASE% build backend frontend ai-service edge-service
if errorlevel 1 goto fail
docker compose %BASE% down
if errorlevel 1 goto fail
docker compose %FERIA% up -d --no-build --pull never --wait --wait-timeout 240
if errorlevel 1 goto fail
docker compose %FERIA% cp agroiq_poblar_feria.py ai-service:/tmp/agroiq_poblar_feria.py
if errorlevel 1 goto fail
docker compose %FERIA% cp feria-assets ai-service:/tmp/agroiq-feria-assets
if errorlevel 1 goto fail
docker compose %FERIA% exec ai-service python /tmp/agroiq_poblar_feria.py
if errorlevel 1 goto fail
docker compose %FERIA% exec -T postgres sh -c "touch /var/lib/postgresql/data/.agroiq-feria-ready"
if errorlevel 1 goto fail
echo CARGA LISTA. Inicia sesion con supervisor.ica@agroiq.local.
start "" http://localhost:3000
exit /b 0
:fail
echo La preparacion no termino. NO borres volumenes. Revisa el error. Si la carga fue parcial, elige un volumen nuevo o vuelve a los datos anteriores.
exit /b 1