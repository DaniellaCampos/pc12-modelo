"""Modelo de prueba: misma firma que modelo/inferencia.py, con resultados INVENTADOS.

Sirve para construir la API y la interfaz mientras Persona 2 entrega el modelo real.
El veredicto sale de un hash de la imagen: no dice nada sobre la pieza.
"""

import hashlib

from PIL import Image


def predecir(imagen: Image.Image) -> dict:
    ancho, alto = imagen.size
    miniatura = imagen.convert("RGB").resize((16, 16))
    semilla = hashlib.sha256(miniatura.tobytes()).digest()

    # La misma imagen da siempre la misma respuesta; salen casos OK y DEFECTO.
    detecciones = []
    if semilla[0] % 2:
        x = int(ancho * (0.1 + 0.4 * semilla[1] / 255))
        y = int(alto * (0.1 + 0.4 * semilla[2] / 255))
        caja = [x, y, max(1, ancho // 5), max(1, alto // 5)]
        detecciones.append({"bbox": caja, "score": 0.91})

    return {
        "verdict": "DEFECTO" if detecciones else "OK",
        "confidence": 0.91 if detecciones else 0.95,
        "detections": detecciones,
        "image_size": [ancho, alto],
    }
