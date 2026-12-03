"""Recorte automático de la cacha.

Por qué: en las fotos del dataset el fondo, el zoom y la posición del machete
cambian mucho. PatchCore marca como "raro" todo lo que no vio al entrenar, así
que el fondo le confundía. Los tres defectos de PC12 están en la cacha, de modo
que recortamos solo la cacha y la dejamos siempre en vertical.

Cómo lo detecta (visión clásica, sin entrenar nada):
  1. Busca píxeles "de cacha": negros/grises oscuros poco saturados, o rojos.
  2. Limpia la máscara y se queda con la mancha más grande.
  3. Le ajusta un rectángulo girado (puede estar en diagonal).
  4. Lo agranda un poco (MARGEN) y lo endereza para que quede vertical.

La función también devuelve una matriz para "deshacer" el recorte, que se usa
para dibujar las cajas del defecto sobre la foto original.
"""

import cv2
import numpy as np
from PIL import Image, ImageOps

# Tamaño de entrada del modelo: (alto, ancho). La cacha enderezada es unas 2.5 veces
# más alta que ancha. Lo usan entrenar.py, evaluar.py e inferencia.py.
TAMANO = (448, 192)

LADO_DETECCION = 800   # la detección se hace en una copia pequeña (más rápido)
MARGEN = 0.15          # agranda el rectángulo 15 % por lado para no cortar la cacha


def _mascara_cacha(rgb: np.ndarray) -> np.ndarray | None:
    """Devuelve una máscara (0/255) con la mancha que parece la cacha, o None."""
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    h, s, v = (hsv[..., i].astype(np.int16) for i in range(3))
    negro = (s < 75) & (v < 125)                        # plástico negro/gris oscuro
    rojo = ((h < 8) | (h > 170)) & (s > 120) & (v > 80)  # cachas rojas
    m = ((negro | rojo) * 255).astype(np.uint8)

    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (31, 31)))

    n, etiquetas, stats, _ = cv2.connectedComponentsWithStats(m)
    if n < 2:
        return None
    alto, ancho = m.shape

    def puntaje(i: int) -> float:
        x, y, w, hh, area = stats[i]
        bordes = (x == 0) + (y == 0) + (x + w >= ancho) + (y + hh >= alto)
        return area * (0.3 if bordes >= 2 else 1.0)  # castiga manchas pegadas a las esquinas

    mejor = max(range(1, n), key=puntaje)
    mascara = (etiquetas == mejor).astype(np.uint8) * 255
    return _crecer_si_delgada(hsv, mascara)


def _crecer_si_delgada(hsv: np.ndarray, mascara: np.ndarray) -> np.ndarray:
    """Si la mancha salió como una tira delgada, la agranda hacia el gris claro pegado a ella.

    Pasa con cachas de plástico gris más claro (por ejemplo M04): solo se detecta
    la sombra del borde y el recorte queda como una tira fina. En ese caso se
    aceptan también grises más claros (V < 165) que estén pegados a la tira, con un
    límite (máximo 6 veces el área original) para no comerse la hoja ni la mesa.
    """
    contornos, _ = cv2.findContours(mascara, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    (_, (w, h), _) = cv2.minAreaRect(max(contornos, key=cv2.contourArea))
    if max(w, h) / max(1.0, min(w, h)) <= 5:  # proporción normal de cacha: no se toca
        return mascara

    s, v = hsv[..., 1].astype(np.int16), hsv[..., 2].astype(np.int16)
    gris = ((s < 70) & (v < 165)).astype(np.uint8) * 255
    gris = cv2.morphologyEx(gris, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    gris = cv2.morphologyEx(gris, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)))
    gris = cv2.bitwise_or(gris, mascara)

    n, etiquetas, stats, _ = cv2.connectedComponentsWithStats(gris)
    ids, cuenta = np.unique(etiquetas[mascara > 0], return_counts=True)
    cuenta, ids = cuenta[ids > 0], ids[ids > 0]
    if len(ids) == 0:
        return mascara
    zona = ids[np.argmax(cuenta)]
    if stats[zona, 4] > 6 * (mascara > 0).sum():  # creció demasiado: mejor quedarse con la tira
        return mascara

    nueva = (etiquetas == zona).astype(np.uint8) * 255
    contornos, _ = cv2.findContours(nueva, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    rellena = np.zeros_like(nueva)
    cv2.drawContours(rellena, contornos, -1, 255, cv2.FILLED)  # rellena los huecos (remaches, logo)
    return rellena


def recortar_cacha(imagen: Image.Image) -> tuple[Image.Image, np.ndarray]:
    """Recorta la cacha y la deja vertical.

    Devuelve:
        recorte: imagen PIL de la cacha (más alta que ancha).
        deshacer: matriz 2x3 que lleva un punto (x, y) del recorte a la foto original.
    Si no encuentra la cacha, devuelve la foto completa (puesta en vertical).
    """
    imagen = ImageOps.exif_transpose(imagen).convert("RGB")
    original = np.array(imagen)
    alto, ancho = original.shape[:2]

    escala = LADO_DETECCION / max(alto, ancho)
    pequena = cv2.resize(original, (round(ancho * escala), round(alto * escala)), interpolation=cv2.INTER_AREA)
    mascara = _mascara_cacha(pequena)

    if mascara is None:
        centro, (w, h), angulo = (ancho / 2, alto / 2), (ancho, alto), 0.0
    else:
        contornos, _ = cv2.findContours(mascara, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        (cx, cy), (w, h), angulo = cv2.minAreaRect(max(contornos, key=cv2.contourArea))
        centro, w, h = (cx / escala, cy / escala), w / escala * (1 + 2 * MARGEN), h / escala * (1 + 2 * MARGEN)

    # Queremos el lado largo en vertical: si el rectángulo es más ancho que alto, giramos 90° más.
    if w > h:
        w, h, angulo = h, w, angulo + 90

    # Matriz que endereza la foto alrededor del centro de la cacha y la lleva al origen del recorte.
    m = cv2.getRotationMatrix2D(centro, angulo, 1.0)
    m[0, 2] += w / 2 - centro[0]
    m[1, 2] += h / 2 - centro[1]
    recorte = cv2.warpAffine(original, m, (int(round(w)), int(round(h))),
                             flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    deshacer = cv2.invertAffineTransform(m)
    return Image.fromarray(recorte), deshacer
