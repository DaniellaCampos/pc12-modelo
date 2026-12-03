"""Paso 4 - Elegir el umbral y medir qué tan bien funciona el modelo.

Qué hace:
  1. Carga el modelo entrenado (modelo/weights/patchcore_pc12.ckpt).
  2. Le pasa los recortes de test/good (40) y test/defect (155).
  3. Cada foto recibe un puntaje de anomalía (más alto = más raro).
  4. Elige el umbral: a partir de qué puntaje se dice "DEFECTO".
  5. Calcula las métricas, guarda gráficas para el reporte y lista los errores.
  6. Guarda el umbral en modelo/umbral.json (lo usa predecir() en el Paso 6).

Usa la MISMA función que predecir() (inferencia.puntaje_y_mapa), así que los
puntajes de aquí son exactamente los que verá la API.

Uso (desde pc12-modelo, con .venv activado, DESPUÉS de entrenar):
    python modelo/evaluar.py
"""

import json
from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # guarda las gráficas en archivos, sin abrir ventanas
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image
from sklearn.metrics import roc_auc_score, roc_curve

from inferencia import UMBRAL_JSON, a_0_1, puntaje_y_mapa
from recorte import TAMANO

RAIZ = Path(__file__).resolve().parents[1]
RECORTES = RAIZ / "modelo" / "cache_recortes"
SALIDA = RAIZ / "modelo" / "resultados" / "evaluacion"
DATASET_VERSION = "v1.0-pc12-demo"


def puntajes_de_test() -> list[dict]:
    """Pasa todos los recortes de test por el modelo y devuelve su puntaje en bruto."""
    fotos = sorted((RECORTES / "test" / "good").glob("*.jpg")) + sorted((RECORTES / "test" / "defect").rglob("*.jpg"))
    filas = []
    for i, foto in enumerate(fotos, 1):
        bruto, _ = puntaje_y_mapa(Image.open(foto))
        filas.append({
            "foto": foto.name,
            "clase": foto.parent.name,               # good, mal_inyectado, mal_desbarbado, desface_de_cacha
            "machete": foto.name[:3],                # M04, M12, ...
            "defecto": int(foto.parent.name != "good"),
            "bruto": bruto,
        })
        if i % 50 == 0:
            print(f"  evaluadas {i}/{len(fotos)} fotos...")
    return filas


def elegir_umbral(y: np.ndarray, s: np.ndarray) -> float:
    """Umbral que mejor equilibra 'detectar defectos' y 'no dar falsas alarmas'.

    Se usa el índice de Youden: el punto de la curva ROC donde
    (defectos detectados %) - (buenas rechazadas %) es máximo.
    No usamos F1 porque hay 4 veces más fotos con defecto que buenas, y F1
    premiaría decir "DEFECTO" a todo.
    """
    fpr, tpr, umbrales = roc_curve(y, s)
    mejor = int(np.argmax(tpr - fpr))
    return float(umbrales[mejor])


def main() -> None:
    SALIDA.mkdir(parents=True, exist_ok=True)
    filas = puntajes_de_test()
    y = np.array([f["defecto"] for f in filas])
    bruto = np.array([f["bruto"] for f in filas])

    auroc = roc_auc_score(y, bruto)
    umbral_bruto = elegir_umbral(y, bruto)
    # Escala para pasar el puntaje a 0-1 (umbral = 0.5): el rango típico de puntajes en test.
    escala = float(np.percentile(bruto, 95) - np.percentile(bruto, 5)) or 1.0
    s = np.array([a_0_1(b, umbral_bruto, escala) for b in bruto])  # 0-1, umbral en 0.5
    for f, p in zip(filas, s):
        f["puntaje"] = float(p)
    pred = (bruto >= umbral_bruto).astype(int)

    # Matriz de confusión
    vp = int(((pred == 1) & (y == 1)).sum())  # defecto detectado (bien)
    fn = int(((pred == 0) & (y == 1)).sum())  # defecto que se escapó (lo más grave)
    fp = int(((pred == 1) & (y == 0)).sum())  # buena rechazada (falsa alarma)
    vn = int(((pred == 0) & (y == 0)).sum())  # buena aceptada (bien)

    metricas = {
        "auroc": round(auroc, 3),
        "exactitud": round((vp + vn) / len(y), 3),
        "recall_defectos": round(vp / (vp + fn), 3),          # % de defectos detectados
        "tasa_falsas_alarmas": round(fp / (fp + vn), 3),      # % de buenas rechazadas
        "precision": round(vp / (vp + fp), 3) if vp + fp else 0.0,
        "matriz": {"VP": vp, "FN": fn, "FP": fp, "VN": vn},
    }
    por_clase = {}
    for clase in sorted({f["clase"] for f in filas}):
        sub = [f for f in filas if f["clase"] == clase]
        aciertos = sum((f["bruto"] >= umbral_bruto) == bool(f["defecto"]) for f in sub)
        por_clase[clase] = {"fotos": len(sub), "aciertos": aciertos, "porcentaje": round(aciertos / len(sub), 3)}

    # ---- Mostrar resultados ----
    print("\n================ PASO 4: RESULTADOS ================")
    print(f"AUROC: {metricas['auroc']}   (1 = perfecto, 0.5 = azar)")
    print(f"Umbral elegido: {umbral_bruto:.3f} en bruto  (= 0.5 en la escala 0-1)")
    print(f"Defectos detectados: {vp}/{vp + fn} ({metricas['recall_defectos']:.0%})")
    print(f"Buenas rechazadas por error: {fp}/{fp + vn} ({metricas['tasa_falsas_alarmas']:.0%})")
    print(f"Exactitud total: {metricas['exactitud']:.0%}")
    print("\nAciertos por tipo:")
    for clase, d in por_clase.items():
        print(f"  {clase:18s} {d['aciertos']:3d}/{d['fotos']:3d}  ({d['porcentaje']:.0%})")

    errores_fp = sorted([f for f in filas if f["defecto"] == 0 and f["bruto"] >= umbral_bruto], key=lambda f: -f["bruto"])
    errores_fn = sorted([f for f in filas if f["defecto"] == 1 and f["bruto"] < umbral_bruto], key=lambda f: f["bruto"])
    print("\nPeores falsas alarmas (buenas marcadas como DEFECTO):")
    for f in errores_fp[:5]:
        print(f"  {f['foto']:20s} puntaje {f['puntaje']:.3f}")
    print("Peores defectos que se escaparon (marcados como OK):")
    for f in errores_fn[:5]:
        print(f"  {f['foto']:20s} {f['clase']:18s} puntaje {f['puntaje']:.3f}")

    # ---- Gráficas para el reporte ----
    fpr, tpr, _ = roc_curve(y, bruto)
    plt.figure(figsize=(5, 5))
    plt.plot(fpr, tpr, label=f"PatchCore (AUROC = {auroc:.2f})")
    plt.plot([0, 1], [0, 1], "--", color="gray", label="Azar")
    plt.xlabel("Buenas rechazadas (tasa de falsas alarmas)")
    plt.ylabel("Defectos detectados (recall)")
    plt.title("Curva ROC - PC12 Inyectado")
    plt.legend()
    plt.tight_layout()
    plt.savefig(SALIDA / "curva_roc.png", dpi=150)
    plt.close()

    plt.figure(figsize=(7, 4))
    bins = np.linspace(0, 1, 26)
    plt.hist(s[y == 0], bins=bins, alpha=0.6, label="Buenas (test/good)")
    plt.hist(s[y == 1], bins=bins, alpha=0.6, label="Con defecto (test/defect)")
    plt.axvline(0.5, color="red", linestyle="--", label="Umbral")
    plt.xlabel("Puntaje de anomalía (0-1)")
    plt.ylabel("Número de fotos")
    plt.title("Distribución de puntajes")
    plt.legend()
    plt.tight_layout()
    plt.savefig(SALIDA / "histograma_puntajes.png", dpi=150)
    plt.close()

    # ---- Guardar ----
    with open(SALIDA / "puntajes_test.csv", "w", encoding="utf-8") as archivo:
        archivo.write("foto,clase,machete,defecto,bruto,puntaje\n")
        for f in filas:
            archivo.write(f"{f['foto']},{f['clase']},{f['machete']},{f['defecto']},{f['bruto']:.4f},{f['puntaje']:.4f}\n")

    UMBRAL_JSON.write_text(json.dumps({
        "umbral_bruto": round(umbral_bruto, 4),
        "escala": round(escala, 4),
        "metodo": "youden (max recall - tasa_falsas_alarmas) sobre test",
        "tamano_entrada": list(TAMANO),
        "dataset_version": DATASET_VERSION,
        "fecha": datetime.now().isoformat(timespec="seconds"),
        "metricas": metricas,
        "por_clase": por_clase,
    }, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"\nGráficas y tabla en: {SALIDA}")
    print(f"Umbral guardado en:  {UMBRAL_JSON}")


if __name__ == "__main__":
    main()
