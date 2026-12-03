# AgroIQ - Fase 2A: identidad, lotes, inspecciones

Parche para la raíz de `agroiq-web`, en `feature/mvp-functional`, no para la subcarpeta de fase 1. Basado en el ZIP del frontend del usuario y las fases 1A/1B. No modifica Python, pesos, dataset, `.env` ni los Compose anteriores. No incluye `.git`, dependencias ni datos privados.

## Instalación (CMD Windows)

1. Cierra la demo si está abierta y guarda una copia de los archivos modificados, si los cambiaste desde el ZIP enviado. Extrae este ZIP dentro de la raíz de `agroiq-web`, conservando las rutas y aceptando reemplazar los archivos indicados. No reemplaces toda la carpeta del proyecto.
2. En CMD:

```cmd
cd /d "D:\Codigos que Practique\Proyecto_AgroIQ\agroiq-web\agroiq-mvp-phase1"
notepad .env
```

Conserva las variables anteriores. Añade estas dos líneas y sustituye el ejemplo por tu propia contraseña de al menos 12 caracteres y no más de 72 bytes (usa comillas simples si contiene `$` o `#`). No compartas el archivo:

```dotenv
AGROIQ_ADMIN_EMAIL=admin@agroiq.local
AGROIQ_ADMIN_PASSWORD='CAMBIA-ESTE-EJEMPLO'
```

El administrador se crea en el primer inicio de la versión 2. Cambiar `.env` después no cambia la contraseña ya almacenada. No publiques `.env` en Git.

3. Comprueba y levanta los servicios (internet para las dependencias de construcción, no para ejecutar la aplicación):

```cmd
docker compose -f compose.yaml -f compose.gpu.yaml -f compose.vision.yaml -f compose.phase2.yaml config --quiet
docker compose -f compose.yaml -f compose.gpu.yaml -f compose.vision.yaml -f compose.phase2.yaml up --build -d backend frontend
docker compose -f compose.yaml -f compose.gpu.yaml -f compose.vision.yaml -f compose.phase2.yaml ps
curl.exe -f http://localhost:8080/api/health
```

Flyway ejecuta `V2__business.sql`. La respuesta debe mostrar schemaVersion 2 y `modelLoaded:true`. No uses `down -v`. Navega a http://localhost:3000. Si frontend no arranca, mira logs y vuelve a iniciarlo cuando backend esté listo:

```cmd
docker compose -f compose.yaml -f compose.gpu.yaml -f compose.vision.yaml -f compose.phase2.yaml logs --tail=100 backend frontend
docker compose -f compose.yaml -f compose.gpu.yaml -f compose.vision.yaml -f compose.phase2.yaml up -d frontend
```

## Prueba de aceptación

- Desde el login, crea una cuenta de supervisor con un correo de prueba, empresa Packing A, contraseña >=12 caracteres. Intenta entrar antes de aprobar: debe rechazar. Entra como administrador y aprueba la solicitud, tras verificar la empresa. Cierra sesión e ingresa como supervisor.
- Crea lote, abre ficha, carga una fotografía y analiza. Debe conservar imagen, detecciones y latencia real en PostgreSQL. Prueba cámara en localhost. La primera predicción puede tardar.
- Abre clasificación, revisa la imagen y el recuadro, selecciona categoría final y escribe motivo. La IA no certifica exportación ni inocuidad. Sin detecciones no significa fruta sana.
- Comprueba ficha y dashboard; reinicia servicios sin eliminar volúmenes y verifica persistencia.
- Registra y aprueba un supervisor para Packing B. Debe ver sus propios lotes y recibir 404 si intenta consultar el código del lote de Packing A, incluso en la API. Un comprador no debe poder consultar lotes privados, y un operario no debe poder aprobar revisiones. Una petición sin token debe devolver 401.
- Con las imágenes Docker ya construidas y los pesos montados, desconecta Wi-Fi y repite la inspección. No dependas de Swagger CDN para la demo, usa el frontend local.

## Alcance y decisiones

Spring Boot usa Spring Security, BCrypt y tokens opacos de 12 horas guardados como hash. El navegador conserva el token en sessionStorage. No hay cookies de autenticación. El backend verifica rol y empresa en las rutas privadas; solicitudes de cuenta requieren aprobación explícita. El registro solicita nombre de empresa; el admin debe verificar pertenencia antes de aprobar una empresa existente (mismo nombre normalizado y tipo). No hay verificación por correo, rate limiting ni TLS; solo entorno local no expuesto. Los datos de imagen se almacenan en PostgreSQL (máximo 10 MiB) para simplificar el MVP, no en una nube. Una imagen se trata como una inspección de una fruta; el hash evita archivos idénticos en el mismo lote, no identifica la misma fruta con distintas fotos. El peso mostrado es el peso registrado del lote, no el peso realmente inspeccionado.

La Fase 2A contiene registro, aprobación, login, roles, lotes, trazabilidad, carga de imagen/webcam, inferencia por Java a FastAPI, revisión y dashboard básico. Todavía no contiene ArUco, valorización, catálogo configurable, stock/pedidos, PDF/Excel ni despliegue cloud. Las pantallas restantes siguen marcadas como en construcción. Se conserva Dexie en el repositorio para no romper la base histórica, pero las pantallas nuevas no lo usan. Se conserva el hash router y los estilos. Los tests E2E de la maqueta original necesitarán actualizarse al flujo autenticado. No ejecutar `npm run build:single` como demo offline de esta versión: necesita backend local.

La compilación y prueba integral deben realizarse en tu laptop; este parche se validó sintácticamente y no se ejecutó contra tus contenedores reales.
