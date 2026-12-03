"""Comprueba /health y un /predict real desde dentro del contenedor (python -m app.verificar)."""

import base64
import io
import json
import os
import urllib.request

from PIL import Image

URL = "http://127.0.0.1:8000"


def main() -> None:
    with urllib.request.urlopen(f"{URL}/health", timeout=5) as respuesta:
        assert json.load(respuesta) == {"status": "ok"}

    imagen = io.BytesIO()
    Image.new("RGB", (640, 480), "gray").save(imagen, "JPEG")
    cuerpo = (
        b'--pc12\r\nContent-Disposition: form-data; name="file"; filename="prueba.jpg"\r\n'
        b"Content-Type: image/jpeg\r\n\r\n" + imagen.getvalue() + b"\r\n--pc12--\r\n"
    )
    credenciales = f"{os.getenv('API_USER', 'imacasa')}:{os.environ['API_PASSWORD']}"
    peticion = urllib.request.Request(
        f"{URL}/predict",
        data=cuerpo,
        headers={
            "Authorization": "Basic " + base64.b64encode(credenciales.encode()).decode(),
            "Content-Type": "multipart/form-data; boundary=pc12",
        },
    )
    with urllib.request.urlopen(peticion, timeout=60) as respuesta:
        assert json.load(respuesta)["mode"] == "b"
    print("verificacion correcta")


if __name__ == "__main__":
    main()
