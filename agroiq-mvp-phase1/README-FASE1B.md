# AgroIQ Fase 1B: inferencia local
Extraer el contenido en la carpeta agroiq-mvp-phase1 existente (aceptar reemplazo de Dockerfile, requirements.txt, .dockerignore y app/main.py). No reemplaza compose.yaml, compose.gpu.yaml, .env ni backend.

Desde CMD en agroiq-mvp-phase1:

    docker compose -f compose.yaml -f compose.gpu.yaml -f compose.vision.yaml up --build -d ai-service
    curl.exe -f http://localhost:8000/model/info

Si obtienes pesos de detección YOLO compatibles con Ultralytics, confiables y autorizados, guárdalos como ai-service/models/avocado.pt. No renombres un archivo ONNX a PT ni uses pesos COCO como si fueran de defectos. Los archivos .pt pueden ejecutar código al cargarse: usa solo fuentes confiables. Reinicia el servicio y comprueba model/info.

Alternativa: dataset Roboflow Universe difamuflih/avocado-defect-detection-k0vvs versión 1 (CC BY 4.0 para dataset). Descarga ZIP YOLOv11 (o YOLOv8 detection TXT) y extrae en ai-service/datasets/avocado con data.yaml, train/images, train/labels, valid/images, valid/labels y test si existe. Conserva la atribución y licencia. El script crea data.local.yaml con rutas del contenedor; no altera etiquetas. Primer entrenamiento descarga pesos iniciales oficiales y requiere internet.

    docker compose -f compose.yaml -f compose.gpu.yaml -f compose.vision.yaml stop ai-service
    docker compose -f compose.yaml -f compose.gpu.yaml -f compose.vision.yaml run --rm --no-deps ai-service python -m app.train --epochs 25 --batch 8
    docker compose -f compose.yaml -f compose.gpu.yaml -f compose.vision.yaml up -d ai-service
    curl.exe -f http://localhost:8000/model/info
    curl.exe -f -F "file=@ai-service/datasets/avocado/test/images/ARCHIVO.jpg" http://localhost:8000/predict

Sustituye ARCHIVO.jpg por el nombre de una foto reservada del test. También se puede probar desde http://localhost:8000/docs. Si no existe test, reserva imágenes independientes antes de medir. No uses imágenes de entrenamiento para reportar exactitud. Revisa resultados.csv, curvas y matriz de confusión en ai-service/runs. No hay métricas garantizadas. El endpoint conserva detecciones y sugiere solo daño mecánico o de piel con umbral provisional 0.60; todo requiere revisión. Calibre, plagas y exportabilidad no quedan resueltos con este modelo. No determina inocuidad.

Comparación online: prueba las mismas fotos en https://universe.roboflow.com/difamuflih/avocado-defect-detection-k0vvs y registra etiquetas, confianza y latencia; las cuotas y acceso dependen de tu cuenta. La aplicación local no llama a ese servicio. Prueba desconectando Wi-Fi y reiniciando ai-service; no reconstruyas imágenes sin internet. No publiques pesos ni dataset en Git.
