FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HF_HOME=/opt/hf
WORKDIR /srv

# OpenCV necesita estas bibliotecas del sistema
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Versiones tomadas de requirements.txt (Persona 2): PyTorch SOLO CPU y sin mlflow ni dvc
COPY requirements.txt requirements-api.txt ./
RUN grep -E '^torch(vision)?==' requirements.txt > /tmp/torch.txt \
    && pip install --no-cache-dir -r /tmp/torch.txt --index-url https://download.pytorch.org/whl/cpu
RUN grep -E '^(anomalib|opencv-python)==' requirements.txt > /tmp/modelo.txt \
    && pip install --no-cache-dir -r /tmp/modelo.txt -r requirements-api.txt

# La carpeta se crea antes: si la crea ADD, hereda el chmod 644 y el usuario no puede entrar
RUN mkdir -p modelo/weights

# Pesos del release v1.1-modelo (recorte de cacha mejorado). Si cambian, la construcción falla por el hash.
ADD --chmod=644 --checksum=sha256:7d67cc6ed7bea37940018e02fea44ebe57547c84ccdd2c86bfc43145bb2a2425 \
    https://github.com/DaniellaCampos/pc12-modelo/releases/download/v1.1-modelo/patchcore_pc12.ckpt \
    modelo/weights/patchcore_pc12.ckpt

# Cargar el modelo una vez deja en la imagen la red base que Anomalib descarga
COPY modelo modelo
RUN python -c "from modelo.inferencia import cargar_modelo; cargar_modelo()"

COPY app app

ENV HF_HUB_OFFLINE=1 MODELO_BACKEND=real MODELO_NOMBRE=PatchCore MODELO_VERSION=v1.1-modelo

RUN useradd --create-home servicio
USER servicio

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=90s \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4)"]

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
