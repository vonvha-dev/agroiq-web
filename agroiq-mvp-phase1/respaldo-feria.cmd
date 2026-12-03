@echo off
setlocal
cd /d "%~dp0"
set "FERIA=-f compose.yaml -f compose.gpu.yaml -f compose.vision.yaml -f compose.phase2.yaml -f compose.feria.yaml -f compose.edge.yaml"
if not exist backups mkdir backups
set "OUT=backups\agroiq-%RANDOM%-%RANDOM%"
if exist "%OUT%" exit /b 1
mkdir "%OUT%"
if errorlevel 1 exit /b 1
echo Guardando el contenido del PostgreSQL actualmente activo. No incluye .env.
docker compose %FERIA% exec -T postgres pg_dump -U agroiq -d agroiq -Fc > "%OUT%\agroiq.dump"
if errorlevel 1 goto fail
docker compose %FERIA% exec -T postgres pg_restore -l < "%OUT%\agroiq.dump" > "%OUT%\contenido.txt"
if errorlevel 1 goto fail
if not exist ai-service\models\avocado.pt goto fail
copy /y ai-service\models\avocado.pt "%OUT%\avocado.pt" >nul
if errorlevel 1 goto fail
echo Respaldo verificado estructuralmente: %OUT%
exit /b 0
:fail
echo Respaldo incompleto. No lo uses para restaurar hasta corregir el error.
exit /b 1
