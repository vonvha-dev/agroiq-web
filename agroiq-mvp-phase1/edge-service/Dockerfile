# Mismos primeros pasos que ai-service/Dockerfile: Docker reutiliza su cache
# y no vuelve a descargar PyTorch, CUDA ni Ultralytics.
FROM pytorch/pytorch:2.8.0-cuda12.8-cudnn9-runtime
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt

# A partir de aqui, solo lo propio de la estacion de inspeccion
COPY app ./app
EXPOSE 8100
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8100"]