# AgroIQ — Fase 4: interfaz de gestión

Aplicar sobre Fase 3A aprobada y todos los parches anteriores. Extraer en la raíz agroiq-web. Reemplaza 8 archivos de frontend; no modifica base de datos, API, IA, modelos ni archivos de configuración. No agregar dependencias.

## Instalación (CMD desde agroiq-mvp-phase1)

```
docker compose -f compose.yaml -f compose.gpu.yaml -f compose.vision.yaml -f compose.phase2.yaml build frontend
docker compose -f compose.yaml -f compose.gpu.yaml -f compose.vision.yaml -f compose.phase2.yaml up -d --no-deps --no-build frontend
```

Abrir http://localhost:3000 y Ctrl+F5. No ejecutar down -v.

## Cambios
- Inicio de sesión con identidad visual AgroIQ.
- Menú lateral por rol; se adapta a pantalla pequeña. Preferencia claro/oscuro local al navegador.
- Dashboard con avance de revisión, categorías, lotes recientes, y datos comerciales solo para supervisor. Las inspecciones son conteos de imágenes; las ventas y comisiones son de demostración. Actualizar consulta las APIs existentes; no es instantánea transaccional.
- Listado con búsqueda y filtro de revisión, ficha con indicadores y trazabilidad en hora de Lima cuando es posible interpretar la fecha.
- Tarjetas comerciales, estados de pedidos, estilos comunes de tablas, formularios y avisos. Se preservan los contratos y eventos comerciales.
- Conserva BarraPasos, captura, clasificación, reportes y los parches anteriores; aplica estilos globales a esas pantallas.

## Comprobaciones rápidas
1. Supervisor Ica: Dashboard. Comparar pesos, inspecciones y totales comerciales con reportes y pedidos. Actualizar.
2. Lotes: buscar por código/procedencia, filtrar pendientes y revisados, abrir ficha y volver a todos los lotes.
3. Claro/oscuro: alternar desde menú, recargar. Reducir ventana para comprobar menú y tablas.
4. Operario: captura y aviso de resultado; sin reportes ni indicadores comerciales; supervisor revisa.
5. Comprador: Marketplace, solicitar una cantidad válida. Supervisor: aceptar/completar o cancelar. Confirmar avisos de stock.
6. Supervisor Cañete: aislamiento de datos. Admin: aprobaciones. Reportes: descargar PDF y XLSX. Probar offline.

## Alcance de las pruebas
Sintaxis TSX y pruebas con datos fijos del render de dashboard, filtros y restricción visual para operario. Previsualización HTML con estilos en Chromium, no ejecución completa de React. La instalación de dependencias exactas no pudo completarse en el entorno de desarrollo (caché npm incompleta); la compilación completa y pruebas con backend real corresponden al entorno local. No se afirma certificación de accesibilidad ni seguridad adicional. La siguiente fase es la validación integral y preparación de la feria.
