"""Aumento de datos: crea copias modificadas de las cachas buenas de entrenamiento.

Por cada recorte de train/good crea una copia:
  - puesta de cabeza (180°) o en espejo (como la otra cara de la cacha), y
  - con otra luz: más clara u oscura y con más o menos contraste (±20 %).
Las copias se guardan en modelo/cache_recortes/train/aumentadas/.
Las fotos de test NO se tocan, para que la evaluación siga siendo honesta.

Uso (desde pc12-modelo, con .venv activado, después de haber corrido entrenar.py una vez):
    python modelo/aumentar_datos.py
"""

import argparse
import random
import shutil
from pathlib import Path

from PIL import Image, ImageEnhance, ImageOps

RAIZ = Path(__file__).resolve().parents[1]
ORIGEN = RAIZ / "modelo" / "cache_recortes" / "train" / "good"
DESTINO = RAIZ / "modelo" / "cache_recortes" / "train" / "aumentadas"


def variar(imagen: Image.Image, azar: random.Random) -> Image.Image:
    # 1) Posición: de cabeza o en espejo.
    if azar.random() < 0.5:
        imagen = imagen.rotate(180)
    else:
        imagen = ImageOps.mirror(imagen)
    # 2) Luz: brillo y contraste entre 80 % y 120 %.
    imagen = ImageEnhance.Brightness(imagen).enhance(azar.uniform(0.8, 1.2))
    imagen = ImageEnhance.Contrast(imagen).enhance(azar.uniform(0.8, 1.2))
    return imagen


def main() -> None:
    parser = argparse.ArgumentParser(description="Crea copias aumentadas de train/good")
    parser.add_argument("--copias", type=int, default=1, help="copias por foto (más copias = más memoria)")
    args = parser.parse_args()

    if not ORIGEN.exists():
        raise SystemExit("No hay recortes. Corre primero: python modelo/entrenar.py")

    if DESTINO.exists():
        shutil.rmtree(DESTINO)  # empezar de cero cada vez
    DESTINO.mkdir(parents=True)

    azar = random.Random(42)  # semilla fija: siempre salen las mismas copias
    fotos = sorted(ORIGEN.glob("*.jpg"))
    for foto in fotos:
        imagen = Image.open(foto).convert("RGB")
        for i in range(1, args.copias + 1):
            variar(imagen, azar).save(DESTINO / f"{foto.stem}_aum{i}.jpg", quality=95)

    print(f"Listo: {len(fotos) * args.copias} fotos aumentadas en {DESTINO}")


if __name__ == "__main__":
    main()