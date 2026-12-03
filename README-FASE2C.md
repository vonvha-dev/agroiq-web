# AgroIQ – Fase 2C (medición aproximada)

Extraer en la raíz agroiq-web. No reemplaza archivos de modelos, datos, backend Java, migraciones ni comercio.

Desde agroiq-mvp-phase1 (CMD):

```
docker compose -f compose.yaml -f compose.gpu.yaml -f compose.vision.yaml -f compose.phase2.yaml build ai-service frontend
docker compose -f compose.yaml -f compose.gpu.yaml -f compose.vision.yaml -f compose.phase2.yaml up -d --no-build
docker compose -f compose.yaml -f compose.gpu.yaml -f compose.vision.yaml -f compose.phase2.yaml exec ai-service python -m unittest app.test_measurement -v
```

Abrir localhost:3000, Ctrl+F5, ir a un lote → Inspeccionar fruta → Abrir marcador imprimible. Imprimir al 100%, verificar 50 mm del cuadrado negro, recortar conservando el borde blanco. Cámara perpendicular, fondo blanco mate, una sola fruta y luz uniforme. Para reducir error de paralaje, mantener el marcador aproximadamente a la altura de la sección más ancha de la fruta (por ejemplo con un soporte blanco mate que no añada contornos visibles). Separar marcador y fruta. Verificar las dimensiones con regla o calibrador. No asumir que una fruta es apta para exportación por su medida.

La medición se guarda en el JSON original de la predicción. Inspecciones previas conservadas; nuevas sin marcador se guardan normalmente y muestran un motivo. No se asigna automáticamente una clase comercial ni se estima masa. No hace falta una nueva migración. La segmentación usa contraste con fondo blanco; otras escenas, sombras, perspectiva y fruta tridimensional pueden producir errores incluso cuando se devuelve una medida. El tiempo de inferencia existente sigue midiendo YOLO, no incluye medición ni transporte HTTP. No se ha modificado el entorno de OpenCV instalado por Ultralytics; requiere API ArUco >=4.7. Si no está disponible, se devuelve motivo sin bloquear la clasificación.
