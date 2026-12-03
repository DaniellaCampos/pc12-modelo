"""Pasos 5 y 6 - Función predecir(): la "puerta" entre el modelo y la API.

Contrato (ver README):
    predecir(imagen: PIL.Image.Image) -> dict con
        verdict      "OK" | "DEFECTO"
        confidence   0.0-1.0  (qué tan seguro está del veredicto)
        detections   [{"bbox": [x, y, w, h], "score": 0.0-1.0}, ...]  en píxeles de la foto original
        image_size   [ancho, alto] de la foto original
    La API (Persona 4) agrega "mode" e "inference_ms".

Cómo funciona:
    1. Recorta la cacha y la endereza (recorte.py).
    2. PatchCore da un puntaje de anomalía y un mapa de calor de la cacha.
    3. Veredicto: puntaje >= umbral (modelo/umbral.json, Paso 4) -> DEFECTO.
    4. Cajas (modo b): zonas del mapa que pasan el umbral -> rectángulos,
       que se llevan de vuelta a la foto original.

Nota: usamos el puntaje "en bruto" de PatchCore. El post-procesado automático de
Anomalib lo recorta a 0.5-1.0 con un umbral propio que quedó mal calibrado.

Uso rápido:
    from PIL import Image
    from modelo.inferencia import predecir
    print(predecir(Image.open("samples/sample_01_ok.jpg")))
"""

import json
import sys
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
import torch
from PIL import Image, ImageOps
from torchvision.transforms.v2 import functional as F

CARPETA = Path(__file__).resolve().parent
sys.path.insert(0, str(CARPETA))  # para importar recorte.py esté donde esté quien llama

from recorte import TAMANO, recortar_cacha  # noqa: E402

PESOS = CARPETA / "weights" / "patchcore_pc12.ckpt"
UMBRAL_JSON = CARPETA / "umbral.json"

AREA_MINIMA = 0.01   # zonas más pequeñas que el 1 % de la cacha se descartan (ruido)
MAX_CAJAS = 3        # como máximo se reportan las 3 zonas más fuertes


@lru_cache(maxsize=1)
def cargar_modelo():
    """Carga el modelo una sola vez (la primera llamada tarda unos segundos)."""
    from anomalib.models import Patchcore

    dispositivo = "cuda" if torch.cuda.is_available() else "cpu"
    modelo = Patchcore.load_from_checkpoint(PESOS, map_location=dispositivo).eval().to(dispositivo)
    return modelo, dispositivo


@lru_cache(maxsize=1)
def cargar_umbral() -> tuple[float, float]:
    """Lee el umbral y la escala que eligió evaluar.py (Paso 4)."""
    config = json.loads(UMBRAL_JSON.read_text(encoding="utf-8"))
    return config["umbral_bruto"], config["escala"]


def a_0_1(valor_bruto: float, umbral_bruto: float, escala: float) -> float:
    """Pasa un puntaje en bruto a 0-1, con el umbral exactamente en 0.5."""
    return float(np.clip((valor_bruto - umbral_bruto) / escala + 0.5, 0.0, 1.0))


@torch.no_grad()
def puntaje_y_mapa(recorte: Image.Image) -> tuple[float, np.ndarray]:
    """Pasa un recorte de cacha por PatchCore. Devuelve (puntaje en bruto, mapa de calor)."""
    modelo, dispositivo = cargar_modelo()
    recorte = recorte.copy()
    recorte.thumbnail((TAMANO[1] * 3, TAMANO[0] * 3))  # igual que en el entrenamiento
    x = F.to_dtype(F.to_image(recorte.convert("RGB")), torch.float32, scale=True)
    x = F.resize(x, list(TAMANO), antialias=True).unsqueeze(0).to(dispositivo)
    salida = modelo.model(modelo.pre_processor(x))
    return float(salida.pred_score.flatten()[0]), salida.anomaly_map.squeeze().float().cpu().numpy()


def predecir(imagen: Image.Image) -> dict:
    umbral_bruto, escala = cargar_umbral()

    imagen = ImageOps.exif_transpose(imagen).convert("RGB")
    ancho, alto = imagen.size

    # 1) Recortar la cacha y 2) pasarla por PatchCore.
    recorte, deshacer = recortar_cacha(imagen)
    puntaje_bruto, mapa = puntaje_y_mapa(recorte)
    recorte.thumbnail((TAMANO[1] * 3, TAMANO[0] * 3))
    rec_ancho, rec_alto = recorte.size

    # 3) Veredicto y confianza.
    puntaje = a_0_1(puntaje_bruto, umbral_bruto, escala)
    es_defecto = puntaje >= 0.5
    confianza = puntaje if es_defecto else 1.0 - puntaje

    # 4) Cajas (solo si hay defecto).
    detecciones = []
    if es_defecto:
        zonas = (mapa >= umbral_bruto).astype(np.uint8)
        if zonas.sum() < AREA_MINIMA * mapa.size:  # el mapa está suavizado: tomar la zona más caliente
            zonas = (mapa >= 0.9 * mapa.max()).astype(np.uint8)
        n, etiquetas, stats, _ = cv2.connectedComponentsWithStats(zonas)
        sx, sy = rec_ancho / mapa.shape[1], rec_alto / mapa.shape[0]
        for i in range(1, n):
            x0, y0, w, h, area = stats[i]
            if area < AREA_MINIMA * mapa.size:
                continue
            # Esquinas de la caja en el recorte -> en la foto original (puede estar girada).
            esquinas = np.array([[x0, y0], [x0 + w, y0], [x0, y0 + h], [x0 + w, y0 + h]], dtype=np.float64)
            esquinas *= [sx, sy]
            orig = cv2.transform(esquinas[None], deshacer)[0]
            ox0, oy0 = np.clip(orig.min(axis=0), 0, [ancho, alto])
            ox1, oy1 = np.clip(orig.max(axis=0), 0, [ancho, alto])
            if ox1 - ox0 < 2 or oy1 - oy0 < 2:  # caja fuera de la foto
                continue
            score = a_0_1(float(mapa[etiquetas == i].max()), umbral_bruto, escala)
            detecciones.append({
                "bbox": [int(ox0), int(oy0), int(ox1 - ox0), int(oy1 - oy0)],
                "score": round(score, 3),
            })
        detecciones = sorted(detecciones, key=lambda d: -d["score"])[:MAX_CAJAS]

    return {
        "verdict": "DEFECTO" if es_defecto else "OK",
        "confidence": round(confianza, 3),
        "detections": detecciones,
        "image_size": [ancho, alto],
    }
