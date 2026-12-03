# AgroIQ — Fase 2B

Parche incremental sobre Fase 2A + corrección de navegación. Extraer las rutas en la raíz de `agroiq-web`, no dentro de agroiq-mvp-phase1. No reemplazar `.env`, pesos, datasets, V1/V2 ni Dockerfile. No usar `down -v`.

## Instalación desde CMD (carpeta agroiq-mvp-phase1)

```cmd
docker compose -f compose.yaml -f compose.gpu.yaml -f compose.vision.yaml -f compose.phase2.yaml build backend frontend
docker compose -f compose.yaml -f compose.gpu.yaml -f compose.vision.yaml -f compose.phase2.yaml up -d --no-build
docker compose -f compose.yaml -f compose.gpu.yaml -f compose.vision.yaml -f compose.phase2.yaml ps
curl.exe -f http://localhost:8080/api/health
```

Esperar a que arranque el backend antes de verificar el health. Flyway agrega V3; schemaVersion debe ser 3. Abrir http://localhost:3000 y Ctrl+F5. Si falla, revisar `docker compose -f compose.yaml -f compose.gpu.yaml -f compose.vision.yaml -f compose.phase2.yaml logs --tail=100 backend`. No borrar el volumen ni editar una migración aplicada.

## Flujo manual

Supervisor Ica: Configuración inicializa tres destinos y reglas de referencia por empresa. Los precios S/ 1.10, 1.60, 4.20 son ficticios. Se pueden agregar, renombrar, activar/desactivar y configurar reglas. Plagas queda sin regla por defecto; ningún destino constituye una certificación sanitaria.

Seleccionar un lote de prueba sin publicación. En Valorización, probar estimación solamente si todas sus inspecciones están revisadas. Es una proyección por conteo de frutas, no por peso medido; cantidades sin destino quedan sin asignar. Registrar luego peso real (en demo, valores sintéticos identificados como tales), máximo el peso del lote. En Publicación B2B, confirmar la aptitud declarada, precio y fecha de retiro, publicar una oferta por destino. Después de la primera publicación la valorización queda bloqueada; se pueden publicar otras fracciones ya guardadas.

Comprador aceite: Marketplace, seleccionar oferta, solicitar 200 kg si hay 300 disponibles. Supervisor: Pedidos B2B, aceptar y observar reserva. Completar entrega demo. La comisión es 4% del valor bruto redondeada a céntimos por pedido. A S/1.10/kg: bruto S/220.00, comisión S/8.80, neto S/211.20, saldo 100 kg. Una solicitud pendiente no reserva stock. Cancelar un pedido aceptado libera stock; un pedido completado es definitivo.

## Prueba automática opcional

Usa cuentas existentes del seed demo y crea un lote NUEVO de 400 kg cada ejecución. Deja registros visibles (incluye pedidos completados, rechazados y cancelados). No volver a correr si no deseas más datos de prueba. No usa el administrador ni necesita Internet. No modifica lotes anteriores.

```cmd
docker compose -f compose.yaml -f compose.gpu.yaml -f compose.vision.yaml -f compose.phase2.yaml cp agroiq_test_commerce.py ai-service:/tmp/agroiq_test_commerce.py
docker compose -f compose.yaml -f compose.gpu.yaml -f compose.vision.yaml -f compose.phase2.yaml exec ai-service python /tmp/agroiq_test_commerce.py
```

## Límites

Código nuevo pendiente de compilación completa y pruebas contra PostgreSQL real. No hay pagos, despacho físico ni facturación. No se implementa edición/retirada de ofertas ya publicadas ni publicación parcial de una fracción; el supervisor debe separar cantidades antes de publicar. Calibre ArUco y reportes siguen pendientes. No es un servicio listo para exposición pública en internet.
