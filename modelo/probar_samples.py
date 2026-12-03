"""Prueba predecir() con las fotos de samples/ y dibuja las cajas.

Uso (desde pc12-modelo, con .venv activado):
    python modelo/probar_samples.py

Guarda las imágenes con cajas en modelo/resultados/samples/ (sirven para el reporte y el demo).
"""

import json
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

from inferencia import predecir

RAIZ = Path(__file__).resolve().parents[1]
SALIDA = RAIZ / "modelo" / "resultados" / "samples"


def main() -> None:
    SALIDA.mkdir(parents=True, exist_ok=True)
    for foto in sorted((RAIZ / "samples").glob("*.jpg")):
        imagen = Image.open(foto)
        inicio = time.perf_counter()
        r = predecir(imagen)
        ms = (time.perf_counter() - inicio) * 1000
        print(f"\n{foto.name}  ({ms:.0f} ms)")
        print(json.dumps(r, ensure_ascii=False))

        # Dibujar el resultado sobre la foto original.
        lienzo = ImageOps.exif_transpose(imagen).convert("RGB")
        dibujo = ImageDraw.Draw(lienzo)
        grosor = max(4, lienzo.width // 250)
        fuente = ImageFont.load_default(size=max(24, lienzo.width // 30))
        for d in r["detections"]:
            x, y, w, h = d["bbox"]
            dibujo.rectangle([x, y, x + w, y + h], outline=(255, 0, 0), width=grosor)
            dibujo.text((x, max(0, y - fuente.size - 8)), f"{d['score']:.2f}", fill=(255, 0, 0), font=fuente)
        color = (220, 0, 0) if r["verdict"] == "DEFECTO" else (0, 160, 0)
        dibujo.text((20, 20), f"{r['verdict']}  conf {r['confidence']:.2f}", fill=color, font=fuente)
        lienzo.thumbnail((1200, 1200))
        lienzo.save(SALIDA / foto.name, quality=90)
    print(f"\nImágenes con cajas en: {SALIDA}")


if __name__ == "__main__":
    main()
