"""Paso 3 - Entrenar PatchCore para la estación PC12 Inyectado (modo b).

Qué hace:
  1. Recorta la cacha de cada foto de datos/train y datos/test (ver recorte.py)
     y guarda los recortes en modelo/cache_recortes/ (solo la primera vez).
  2. Guarda una hoja de revisión (modelo/cache_recortes/revision_recortes.jpg)
     para comprobar a ojo que los recortes salieron bien.
  3. Aprende SOLO con los recortes de train/good (machetes buenos).
  4. Se evalúa con los recortes de test/good y test/defect.
  5. Guarda el modelo entrenado en modelo/weights/patchcore_pc12.ckpt.

Uso (desde la carpeta pc12-modelo, con el entorno .venv activado):
    python modelo/entrenar.py
"""

import argparse
import random
from pathlib import Path

from anomalib.data import Folder
from anomalib.engine import Engine
from anomalib.models import Patchcore
from PIL import Image, ImageDraw
from torchvision.transforms import v2

from recorte import TAMANO, recortar_cacha

# Carpeta raíz del repo (pc12-modelo), calculada desde la ubicación de este archivo.
RAIZ = Path(__file__).resolve().parents[1]

# TAMANO (alto, ancho) de entrada del modelo está definido en recorte.py.
# Más grande = ve defectos más pequeños, pero usa más memoria y tarda más.

# Subcarpetas que se usan. "dudosos" NO está, así que el modelo nunca la ve.
SPLITS = ["train/good", "test/good", "test/defect"]


def preparar_recortes(datos: Path, destino: Path) -> None:
    """Recorta la cacha de cada foto y la guarda en destino, con la misma estructura de carpetas."""
    fotos = [f for split in SPLITS for f in sorted((datos / split).rglob("*.jpg"))]
    nuevos = 0
    for i, foto in enumerate(fotos, 1):
        salida = destino / foto.relative_to(datos)
        if salida.exists():
            continue
        salida.parent.mkdir(parents=True, exist_ok=True)
        recorte, _ = recortar_cacha(Image.open(foto))
        recorte.thumbnail((TAMANO[1] * 3, TAMANO[0] * 3))  # no hace falta guardarlo a 12 MP
        recorte.save(salida, quality=95)
        nuevos += 1
        if nuevos % 50 == 0:
            print(f"  recortadas {i}/{len(fotos)} fotos...")
    print(f"Recortes listos: {len(fotos)} fotos ({nuevos} nuevas) en {destino}")


def hoja_de_revision(destino: Path, cantidad: int = 40) -> Path:
    """Arma una imagen con recortes al azar para revisarlos a ojo."""
    recortes = sorted(destino.rglob("*.jpg"))
    recortes = [r for r in recortes if r.name != "revision_recortes.jpg"]
    random.Random(0).shuffle(recortes)
    ancho, alto, columnas = 96, 224, 10
    filas = (min(cantidad, len(recortes)) + columnas - 1) // columnas
    hoja = Image.new("RGB", (ancho * columnas, (alto + 14) * filas), "white")
    dibujo = ImageDraw.Draw(hoja)
    for i, r in enumerate(recortes[:cantidad]):
        x, y = (i % columnas) * ancho, (i // columnas) * (alto + 14)
        hoja.paste(Image.open(r).resize((ancho, alto)), (x, y + 14))
        dibujo.text((x + 2, y + 1), r.stem[:14], fill="black")
    ruta = destino / "revision_recortes.jpg"
    hoja.save(ruta)
    return ruta


def main() -> None:
    parser = argparse.ArgumentParser(description="Entrena PatchCore para PC12 Inyectado")
    parser.add_argument("--datos", type=Path, default=RAIZ / "datos", help="carpeta con train/ y test/")
    parser.add_argument("--recortes", type=Path, default=RAIZ / "modelo" / "cache_recortes")
    parser.add_argument("--salida", type=Path, default=RAIZ / "modelo" / "resultados", help="registros y gráficas")
    parser.add_argument("--pesos", type=Path, default=RAIZ / "modelo" / "weights" / "patchcore_pc12.ckpt")
    parser.add_argument("--coreset", type=float, default=0.1, help="porción de parches que guarda la memoria (0-1)")
    args = parser.parse_args()

    # 1) Recortar la cacha de todas las fotos (solo la primera vez tarda).
    preparar_recortes(args.datos, args.recortes)
    print(f"Revisa los recortes en: {hoja_de_revision(args.recortes)}")

    # Si existen fotos aumentadas (aumentar_datos.py), también se usan para aprender.
    carpetas_normales = ["train/good"]
    if (args.recortes / "train" / "aumentadas").exists():
        carpetas_normales.append("train/aumentadas")
        print("Usando también las fotos aumentadas.")

    # 2) Dónde están los recortes y cómo se preparan (reducirlos al TAMANO elegido).
    datos = Folder(
        name="pc12_inyectado",
        root=args.recortes,
        normal_dir=carpetas_normales,   # para aprender: solo machetes buenos (+ aumentadas)
        normal_test_dir="test/good",    # para probar: buenos que el modelo nunca vio
        abnormal_dir="test/defect",     # para probar: con defecto (incluye sus 3 subcarpetas)
        augmentations=v2.Resize(TAMANO, antialias=True),
        train_batch_size=8,
        eval_batch_size=8,
        num_workers=0,                  # 0 = sin procesos extra; es lo más estable en Windows
        val_split_mode="same_as_test",  # el umbral definitivo lo calculamos nosotros en el Paso 4
        seed=42,
    )

    # 3) El modelo: PatchCore con una red ya entrenada (wide_resnet50_2) para extraer rasgos.
    modelo = Patchcore(
        coreset_sampling_ratio=args.coreset,
        pre_processor=Patchcore.configure_pre_processor(image_size=TAMANO),
    )

    # 4) Entrenar (llenar la memoria con los parches de cachas buenas) y evaluar.
    engine = Engine(default_root_dir=args.salida)
    engine.fit(model=modelo, datamodule=datos)
    resultados = engine.test(model=modelo, datamodule=datos)

    # 5) Guardar el modelo entrenado.
    args.pesos.parent.mkdir(parents=True, exist_ok=True)
    engine.trainer.save_checkpoint(args.pesos)

    print("\n=== Resultado en test (40 buenas + 155 con defecto) ===")
    for nombre, valor in resultados[0].items():
        print(f"  {nombre}: {valor:.3f}")
    print(f"\nModelo guardado en: {args.pesos}")


if __name__ == "__main__":
    main()
