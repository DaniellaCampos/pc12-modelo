"""Servicio de inferencia PC12 Inyectado, modo (b)."""

import io
import secrets
import threading
import time
from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from PIL import Image, ImageOps
from pydantic import BaseModel, Field

from app.config import cargar_config

VERSION_SERVICIO = "2.1.0"
MODO = "b"
MAX_PIXELES = 50_000_000

config = cargar_config()

if config.backend == "real":
    from modelo.inferencia import predecir
else:
    from app.modelo_prueba import predecir

# Precarga: /health solo responde cuando el modelo ya está listo y probado.
predecir(Image.new("RGB", (640, 480), "gray"))

app = FastAPI(title="PC12 Inyectado - Equipo Tenazas", version=VERSION_SERVICIO)
if config.cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization"],
    )

seguridad = HTTPBasic()
candado_modelo = threading.Lock()  # una inferencia a la vez

Fraccion = Annotated[float, Field(ge=0, le=1)]


class Deteccion(BaseModel):
    bbox: Annotated[list[int], Field(min_length=4, max_length=4)]  # [x, y, w, h]
    score: Fraccion


class Prediccion(BaseModel):
    verdict: Literal["OK", "DEFECTO"]
    confidence: Fraccion
    mode: Literal["b"]
    detections: list[Deteccion]
    image_size: Annotated[list[int], Field(min_length=2, max_length=2)]  # [w, h]
    inference_ms: float


def autenticar(credenciales: Annotated[HTTPBasicCredentials, Depends(seguridad)]) -> None:
    usuario_ok = secrets.compare_digest(credenciales.username.encode(), config.usuario.encode())
    password_ok = secrets.compare_digest(credenciales.password.encode(), config.password.encode())
    if not (usuario_ok and password_ok):
        raise HTTPException(401, "Credenciales inválidas", {"WWW-Authenticate": "Basic"})


def abrir_imagen(contenido: bytes) -> Image.Image:
    """Abre la imagen en RGB y con la orientación EXIF ya aplicada.

    Las cajas y image_size se refieren a la imagen ya orientada, como la muestra el navegador.
    """
    try:
        imagen = Image.open(io.BytesIO(contenido), formats=["JPEG", "PNG"])
        if imagen.width * imagen.height > MAX_PIXELES:
            raise HTTPException(413, "La imagen tiene demasiados píxeles")
        return ImageOps.exif_transpose(imagen).convert("RGB")
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError) as error:
        raise HTTPException(400, "El archivo no es una imagen JPG o PNG válida") from error


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/info", dependencies=[Depends(autenticar)])
def info() -> dict:
    return {
        "equipo": "Equipo Tenazas",
        "estacion": "PC12 Inyectado",
        "version": VERSION_SERVICIO,
        "mode": MODO,
        "modelo": {"nombre": config.modelo_nombre, "version": config.modelo_version},
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.post("/predict", dependencies=[Depends(autenticar)])
def predict(file: Annotated[UploadFile, File()]) -> Prediccion:
    limite = config.max_mb * 1024 * 1024
    contenido = file.file.read(limite + 1)
    if len(contenido) > limite:
        raise HTTPException(413, f"La imagen supera {config.max_mb} MB")
    imagen = abrir_imagen(contenido)

    with candado_modelo:
        inicio = time.perf_counter()
        resultado = predecir(imagen)
        inference_ms = round((time.perf_counter() - inicio) * 1000, 1)

    return Prediccion(**resultado, mode=MODO, inference_ms=inference_ms)
