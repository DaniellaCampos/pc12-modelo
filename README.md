# PC12 Inyectado — Inspección visual de defectos asistida por IA (IMACASA)

**Equipo Tenazas** · Ingeniería de la IA · Ciclo 2-2026

Repositorio de la entrega final para la estación **PC12 Inyectado** operando en **modo (b)** (`POST /predict` devuelve veredicto y cajas de defectos).

---

## Estructura del repositorio

| Carpeta | Responsable | Contenido |
|---|---|---|
| `datos/` | Persona 1 | Imágenes de PC12 divididas por machete físico en `train/`, `test/` y `dudosos/` (versionadas con DVC) + `clasificacion_pc12.csv` |
| `samples/` | Persona 1 | 4 imágenes de prueba en vivo (`OK` y `DEFECTO`) para Persona 4 y el catedrático |
| `modelo/` | Persona 2 | Entrenamiento (PatchCore / EfficientAD-S), umbral, postproceso de cajas e `inferencia.py` |
| `app/`, `tests/`, `.github/workflows/` | Persona 4 | API FastAPI (`/health`, `/info`, `/predict`), pruebas de contrato, Dockerfile y CI |
| `ui/`, `docs/planta/` | Persona 3 | Interfaz web conectada al servicio y diagramas de planta / plan a 6 meses |
| `docs/reporte/` | Persona 1 (armado) | Secciones del reporte final (máx. 25 páginas, formato IEEE) |

---

## Acuerdos del día 1

### Contrato de `POST /predict` (modo b)
```json
{
  "verdict": "OK",
  "confidence": 0.95,
  "mode": "b",
  "detections": [
    { "bbox": [10, 20, 100, 80], "score": 0.91 }
  ],
  "image_size": [640, 480],
  "inference_ms": 46.8
}
```

### Interfaz `modelo/inferencia.py`
```python
def predecir(imagen: PIL.Image.Image) -> dict:
    """Devuelve verdict, confidence, detections e image_size.
    La API agrega mode e inference_ms."""
```

---

## Cómo descargar los datos versionados (DVC)

Las imágenes binarias en `datos/train/`, `datos/test/` y `datos/dudosos/` se versionan con **DVC** (no en Git). Ver [docs/datos_y_dvc.md](docs/datos_y_dvc.md).

```powershell
git pull
dvc pull
```
