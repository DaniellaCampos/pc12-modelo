import io
import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import main

cliente = TestClient(main.app)
AUTH = (os.environ["API_USER"], os.environ["API_PASSWORD"])
SAMPLES = sorted((Path(__file__).parent.parent / "samples").glob("*.jpg"))


def imagen_bytes(tamano=(64, 48), formato="JPEG", **opciones) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", tamano, "gray").save(buffer, formato, **opciones)
    return buffer.getvalue()


def enviar(contenido: bytes, auth=AUTH):
    return cliente.post("/predict", files={"file": ("pieza.jpg", contenido)}, auth=auth)


def es_numero(valor) -> bool:
    return isinstance(valor, (int, float)) and not isinstance(valor, bool)


def verificar_contrato(datos: dict) -> None:
    assert set(datos) == {
        "verdict", "confidence", "mode", "detections", "image_size", "inference_ms",
    }
    assert datos["verdict"] in ("OK", "DEFECTO")
    assert es_numero(datos["confidence"]) and 0 <= datos["confidence"] <= 1
    assert datos["mode"] == "b"
    assert es_numero(datos["inference_ms"]) and datos["inference_ms"] >= 0
    ancho, alto = datos["image_size"]
    assert isinstance(ancho, int) and isinstance(alto, int)
    assert isinstance(datos["detections"], list)
    for deteccion in datos["detections"]:
        assert set(deteccion) == {"bbox", "score"}
        assert es_numero(deteccion["score"]) and 0 <= deteccion["score"] <= 1
        x, y, w, h = deteccion["bbox"]
        assert x >= 0 and y >= 0 and w > 0 and h > 0
        assert x + w <= ancho and y + h <= alto


def test_health_sin_credenciales():
    respuesta = cliente.get("/health")
    assert respuesta.status_code == 200
    assert respuesta.json() == {"status": "ok"}


@pytest.mark.parametrize("auth", [None, ("usuario-pruebas", "incorrecta"), ("otro", AUTH[1])])
def test_rutas_protegidas_responden_401(auth):
    assert cliente.get("/info", auth=auth).status_code == 401
    assert enviar(imagen_bytes(), auth=auth).status_code == 401


def test_info():
    respuesta = cliente.get("/info", auth=AUTH)
    assert respuesta.status_code == 200
    datos = respuesta.json()
    assert {"equipo", "estacion", "version", "timestamp"} <= set(datos)
    assert datos["mode"] == "b"
    assert datos["modelo"] == {"nombre": "modelo-de-prueba", "version": "0.0.0"}


def test_hay_samples():
    assert SAMPLES


@pytest.mark.parametrize("ruta", SAMPLES, ids=lambda ruta: ruta.name)
def test_predict_con_samples(ruta):
    respuesta = enviar(ruta.read_bytes())
    assert respuesta.status_code == 200
    verificar_contrato(respuesta.json())


@pytest.mark.parametrize("detecciones", [[], [{"bbox": [1, 2, 10, 8], "score": 0.8}]])
def test_predict_ok_y_defecto(monkeypatch, detecciones):
    resultado = {
        "verdict": "DEFECTO" if detecciones else "OK",
        "confidence": 0.8,
        "detections": detecciones,
        "image_size": [64, 48],
    }
    monkeypatch.setattr(main, "predecir", lambda imagen: resultado)
    datos = enviar(imagen_bytes()).json()
    verificar_contrato(datos)
    assert datos["verdict"] == resultado["verdict"]
    assert datos["detections"] == detecciones


def test_predict_acepta_png():
    assert enviar(imagen_bytes(formato="PNG")).status_code == 200


def test_predict_corrige_orientacion_exif():
    exif = Image.Exif()
    exif[0x0112] = 6  # foto de celular girada 90 grados
    assert enviar(imagen_bytes(exif=exif)).json()["image_size"] == [48, 64]


def test_predict_rechaza_archivos_invalidos():
    assert enviar(b"esto no es una imagen").status_code == 400
    assert enviar(imagen_bytes((640, 480))[:400]).status_code == 400  # JPG cortado
    assert cliente.post("/predict", auth=AUTH).status_code == 422  # falta "file"


def test_predict_rechaza_imagen_grande(monkeypatch):
    assert enviar(b"0" * (15 * 1024 * 1024 + 1)).status_code == 413
    monkeypatch.setattr(main, "MAX_PIXELES", 100)
    assert enviar(imagen_bytes()).status_code == 413


def test_cors_permite_la_interfaz():
    respuesta = cliente.options("/predict", headers={
        "Origin": "http://localhost:5500",
        "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "authorization",
    })
    assert respuesta.status_code == 200
    assert respuesta.headers["access-control-allow-origin"] == "http://localhost:5500"
