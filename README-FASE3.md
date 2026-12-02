# AgroIQ — Fase 3: reportes y aviso de inspección

Requisitos: Fase 2A, 2B, 2C y correcciones aplicadas. Extraer este ZIP en la raíz agroiq-web. Solo modifica frontend; no modifica la base de datos, el modelo, las dependencias, el backend, ni las configuraciones Docker.

Desde agroiq-mvp-phase1, con Docker Desktop activo:

    docker compose -f compose.yaml -f compose.gpu.yaml -f compose.vision.yaml -f compose.phase2.yaml build frontend
    docker compose -f compose.yaml -f compose.gpu.yaml -f compose.vision.yaml -f compose.phase2.yaml up -d --no-deps --no-build frontend

Abrir http://localhost:3000 y Ctrl+F5.

## Pruebas
- Operario o supervisor: carga una imagen nueva en un lote. Al terminar, aparece aviso no modal con enlace; pulsa y comprueba que se muestra solo el análisis recién guardado. Pulsa Ver todas las inspecciones del lote. Revisa que el supervisor conserva sus controles de revisión. Una imagen duplicada debe mostrar error, no éxito.
- Supervisor Ica: Reportes > General de mi empresa > Descargar PDF y Descargar Excel. Abrir ambos; comparar peso, número de lotes, inspecciones, stock, ventas brutas completadas, comisión registrada y neto con Dashboard/Pedidos B2B.
- Seleccionar lote con inspecciones y pedidos. Descargar ambos formatos. Verificar secciones, medidas si existen, valorización guardada, ofertas, pedidos y trazabilidad. Excel incluye hojas independientes y valores numéricos; los datos textuales no se exportan como fórmulas. No incluye fotos originales.
- Supervisor Cañete: repetir; solo datos propios. Operario y comprador no tienen opción Reportes (las APIs comerciales mantienen sus permisos existentes). Con Wi-Fi apagado, descargar nuevamente.

## Alcance técnico
Generación local desde el navegador, consultando API autenticada existente. No requiere librerías nuevas; PDF de texto paginado y XLSX OOXML de hojas múltiples. No incluye fotos, firma ni un corte transaccional único entre endpoints. Las cifras comerciales son de demostración, comisión efectiva solo en COMPLETED. Reportes disponibles para supervisor. No se modifica el esquema 3.

Validación en desarrollo: sintaxis TS/TSX, verificación estricta del módulo de archivos, exportación PDF de varias páginas y comprobación de texto extraído, estructura ZIP/XML del XLSX y celdas numéricas. Build completo y ejecución con la base local pendientes.
