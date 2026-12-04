"""Servidor local para la interfaz (Persona 3).

Sirve la interfaz (ui/) y las fotos de prueba (samples/) y reenvía /health, /info y /predict
al servicio real (por ejemplo, el túnel de ngrok). Así el navegador solo habla con localhost
y no hay problemas de CORS ni el aviso de ngrok. Solo usa la biblioteca estándar de Python.

Uso, desde la raíz del repositorio (pc12-modelo):
    python ui/servidor_local.py https://TU-URL.ngrok-free.dev

Luego abre http://localhost:8000/ui/ y en "Conexión" elige "Servicio real", deja la URL VACÍA
y escribe el usuario y la contraseña. Sin URL de destino, solo sirve los archivos.
"""

import sys
import urllib.error
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
DESTINO = (sys.argv[1] if len(sys.argv) > 1 else "").rstrip("/")
PUERTO = int(sys.argv[2]) if len(sys.argv) > 2 else 8000
RUTAS_API = ("/health", "/info", "/predict")
CABECERAS_A_REENVIAR = ("Content-Type", "Authorization", "X-API-Key", "Accept")


class Manejador(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(RAIZ), **kwargs)

    def _es_api(self) -> bool:
        return self.path.split("?")[0] in RUTAS_API

    def _reenviar(self) -> None:
        if not DESTINO:
            self.send_error(503, "Falta la URL del servicio: python ui/servidor_local.py https://TU-URL")
            return
        largo = int(self.headers.get("Content-Length") or 0)
        cuerpo = self.rfile.read(largo) if largo else None
        peticion = urllib.request.Request(DESTINO + self.path, data=cuerpo, method=self.command)
        for nombre in CABECERAS_A_REENVIAR:
            if self.headers.get(nombre):
                peticion.add_header(nombre, self.headers[nombre])
        peticion.add_header("ngrok-skip-browser-warning", "true")
        try:
            with urllib.request.urlopen(peticion, timeout=120) as r:
                estado, tipo, datos = r.status, r.headers.get("Content-Type", "application/json"), r.read()
        except urllib.error.HTTPError as e:  # 401, 404, 500... se devuelven tal cual
            estado, tipo, datos = e.code, e.headers.get("Content-Type", "text/plain"), e.read()
        except Exception as e:  # sin conexión, túnel apagado, etc.
            self.send_error(502, "No se pudo llegar al servicio: " + str(e))
            return
        self.send_response(estado)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(datos)))
        self.end_headers()
        self.wfile.write(datos)

    def do_GET(self):
        self._reenviar() if self._es_api() else super().do_GET()

    def do_POST(self):
        self._reenviar() if self._es_api() else self.send_error(405)


if __name__ == "__main__":
    print(f"Sirviendo {RAIZ} en http://localhost:{PUERTO}/ui/")
    print(f"Servicio de destino: {DESTINO or '(ninguno: solo archivos)'}")
    ThreadingHTTPServer(("", PUERTO), Manejador).serve_forever()
