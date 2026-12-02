import io
import logging
import os
import sys
import time
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Lock

import torch
import numpy as np
from app.measurement import measure, unavailable
from fastapi import FastAPI, File, HTTPException, UploadFile
from PIL import Image, ImageOps, UnidentifiedImageError
from ultralytics import YOLO

log = logging.getLogger(__name__)
MAX_BYTES = 10 * 1024 * 1024
Image.MAX_IMAGE_PIXELS = 20_000_000
lock = Lock()


def suggest(labels):
    # Only an advisory mapping, never an export/food safety decision.
    names = {x.lower().replace('_', ' ').strip() for x in labels}
    if 'physical damage' in names:
        return 'DANO_MECANICO'
    if 'black or brown spots' in names:
        return 'DANO_PIEL'
    return None


@asynccontextmanager
async def lifespan(app: FastAPI):
    device = os.getenv('AI_DEVICE', 'cpu')
    if device not in {'cpu', 'cuda'}:
        raise RuntimeError('AI_DEVICE must be cpu or cuda')
    if device == 'cuda' and not torch.cuda.is_available():
        raise RuntimeError('CUDA requested but unavailable')
    x = torch.tensor([[1., 2.], [3., 4.]], device=device)
    if (x @ x).cpu().tolist() != [[7., 10.], [15., 22.]]:
        raise RuntimeError('Tensor smoke test failed')
    app.state.runtime = {
        'status': 'UP', 'service': 'agroiq-ai', 'device': device,
        'torchVersion': str(torch.__version__), 'cudaRuntime': torch.version.cuda,
        'pythonVersion': sys.version.split()[0],
        'gpu': torch.cuda.get_device_name(0) if device == 'cuda' else None,
        'tensorTest': 'PASS', 'modelLoaded': False,
    }
    app.state.model = None
    app.state.model_error = None
    path = Path(os.getenv('AI_MODEL_PATH', '/app/models/avocado.pt'))
    if path.is_file():
        try:
            model = YOLO(str(path), task='detect')
            model.to(device)
            app.state.model = model
            app.state.runtime['modelLoaded'] = True
        except Exception:
            log.exception('Error loading local model')
            app.state.model_error = 'MODEL_LOAD_FAILED'
    yield


app = FastAPI(title='AgroIQ Vision', version='0.2.0', lifespan=lifespan)


@app.get('/health')
def health():
    return app.state.runtime


@app.get('/model/info')
def model_info():
    model = app.state.model
    if model is None:
        return {'modelLoaded': False, 'status': app.state.model_error or 'NOT_CONFIGURED'}
    return {'modelLoaded': True, 'status': 'READY', 'provider': 'local-yolo',
            'model': 'avocado.pt', 'classes': model.names, 'device': app.state.runtime['device']}


@app.post('/predict')
def predict(file: UploadFile = File(...)):
    model = app.state.model
    if model is None:
        raise HTTPException(503, 'No hay un modelo local cargado. Instala avocado.pt y reinicia ai-service.')
    raw = file.file.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise HTTPException(413, 'Imagen demasiado grande (máximo 10 MiB)')
    try:
        with Image.open(io.BytesIO(raw)) as source:
            if source.format not in {'JPEG', 'PNG', 'WEBP'} or source.width * source.height > 20_000_000:
                raise ValueError('Formato o dimensiones no admitidos')
            image = ImageOps.exif_transpose(source).convert('RGB')
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        raise HTTPException(422, 'Imagen inválida. Usa JPEG, PNG o WEBP.')
    with lock:
        started = time.perf_counter()
        result = model.predict(source=image, device=app.state.runtime['device'], imgsz=640,
                               conf=0.25, verbose=False)[0]
        detections = []
        for box in result.boxes:
            label = result.names[int(box.cls.item())]
            detections.append({'label': label, 'confidence': round(float(box.conf.item()), 5),
                               'bbox': [round(float(v), 2) for v in box.xyxy[0].cpu().tolist()]})
        elapsed = round((time.perf_counter() - started)*1000, 2)
    try:
        measurement = measure(np.asarray(image))
    except Exception:
        log.exception('Measurement failed; preserving YOLO prediction')
        measurement = unavailable('No se pudo medir el calibre; la clasificación sigue disponible.')
    candidate = suggest([d['label'] for d in detections if d['confidence'] >= 0.60])
    return {'provider': 'local-yolo', 'modelVersion': 'avocado.pt', 'device': app.state.runtime['device'],
            'imageWidth': image.width, 'imageHeight': image.height, 'detections': detections,
            'suggestedCategory': candidate, 'reviewRequired': True,
            'inspectionStatus': 'PENDIENTE_REVISION', 'inferenceTimeMs': elapsed,
            'measurement': measurement}
