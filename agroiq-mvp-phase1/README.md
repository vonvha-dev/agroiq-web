# AgroIQ — Fase 1A: infraestructura local

Este directorio es independiente para no sobrescribir la maqueta React. Colócalo dentro de agroiq-web y entra en él antes de ejecutar los comandos (CMD de Windows).

```cmd
copy .env.example .env
notepad .env
docker compose -f compose.yaml -f compose.gpu.yaml config --quiet
docker compose -f compose.yaml -f compose.gpu.yaml up --build -d
docker compose -f compose.yaml -f compose.gpu.yaml ps
curl.exe -f http://localhost:8000/health
curl.exe -f http://localhost:8080/api/health
```

Configura una contraseña de desarrollo antes de levantar PostgreSQL por primera vez. No subas `.env` a Git. La base de datos no tiene puerto público; las APIs están disponibles solamente en localhost. Esta fase no contiene autenticación ni operaciones de negocio, por lo que no debe exponerse a internet.

El primer arranque necesita internet para descargar imágenes y dependencias. La imagen PyTorch contiene el runtime CUDA 12.8; no instala CUDA en Windows. La prueba de GPU ejecuta una multiplicación matricial real. `modelLoaded: false` es esperado: no se ha integrado todavía el modelo de defectos. El endpoint de Java comprueba PostgreSQL, Flyway y FastAPI.

Si falla GPU, revisa logs y luego puedes iniciar en CPU sin el archivo adicional:

```cmd
docker compose -f compose.yaml -f compose.gpu.yaml logs --tail=100 ai-service
docker compose -f compose.yaml -f compose.gpu.yaml down
docker compose -f compose.yaml up --build -d
```

Para detener sin borrar datos: `docker compose -f compose.yaml -f compose.gpu.yaml down`. Nunca agregues `-v` si deseas conservar PostgreSQL. Ajusta el comando según el modo CPU/GPU usado.

Pendiente: integrar React (requiere revisar su estructura), autenticación, módulos de lotes/marketplace, modelo real y medición. Validación de este paquete: revisión estática, no ejecución Docker en el entorno de autoría.
