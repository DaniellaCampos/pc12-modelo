"""Paso 7 - Registrar el modelo en MLflow (parte de MLOps).

Qué guarda en MLflow:
  - Parámetros: modelo, red base, tamaño de entrada, coreset, umbral, método del umbral.
  - Métricas: AUROC, recall de defectos, tasa de falsas alarmas, exactitud, aciertos por tipo.
  - Etiquetas: versión del dataset, huellas DVC de train y test, commit de Git.
  - Archivos: umbral.json, gráficas del Paso 4 y la tabla de puntajes.
  - El modelo completo (pesos + código de predecir) en el Registro de Modelos,
    con el nombre "pc12-patchcore" y el alias "champion".

Cada vez que se reentrene, se corre este script y queda una nueva versión.
Así se puede comparar "champion" (el que está en producción) contra el nuevo
("challenger") y volver atrás si el nuevo sale peor.

Uso (desde pc12-modelo, con .venv activado, DESPUÉS de entrenar.py y evaluar.py):
    python modelo/registrar_mlflow.py

Ver los resultados en el navegador:
    mlflow ui --backend-store-uri sqlite:///mlflow.db
    (abrir http://127.0.0.1:5000)
"""

import argparse
import json
import re
import subprocess
from pathlib import Path

import mlflow
import mlflow.pyfunc
from mlflow.tracking import MlflowClient

from recorte import MARGEN, TAMANO

RAIZ = Path(__file__).resolve().parents[1]
MODELO = RAIZ / "modelo"
NOMBRE_MODELO = "pc12-patchcore"
EXPERIMENTO = "pc12-inyectado"


class ModeloPC12(mlflow.pyfunc.PythonModel):
    """Envoltura para que MLflow sepa cargar el modelo y llamar a predecir().

    Entrada: lista de rutas a fotos. Salida: lista de respuestas de predecir().
    """

    def load_context(self, context):
        import inferencia

        inferencia.PESOS = Path(context.artifacts["pesos"])
        inferencia.UMBRAL_JSON = Path(context.artifacts["umbral"])
        inferencia.cargar_modelo.cache_clear()
        inferencia.cargar_umbral.cache_clear()

    def predict(self, context, model_input, params=None):
        from PIL import Image

        from inferencia import predecir

        rutas = model_input if isinstance(model_input, list) else model_input.iloc[:, 0].tolist()
        return [predecir(Image.open(r)) for r in rutas]


def huella_dvc(archivo: Path) -> str:
    """Lee el md5 que DVC guardó para una carpeta de datos (identifica la versión exacta)."""
    texto = archivo.read_text(encoding="utf-8")
    return re.search(r"md5:\s*(\S+)", texto).group(1)


def commit_git() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=RAIZ,
                              capture_output=True, text=True, check=True).stdout.strip()
    except Exception:
        return "desconocido"


def main() -> None:
    parser = argparse.ArgumentParser(description="Registra el modelo PC12 en MLflow")
    parser.add_argument("--tracking", default=f"sqlite:///{(RAIZ / 'mlflow.db').as_posix()}",
                        help="dónde guarda MLflow su base de datos")
    parser.add_argument("--artefactos", type=Path, default=RAIZ / "mlartifacts",
                        help="carpeta donde MLflow guarda los archivos")
    parser.add_argument("--coreset", type=float, default=0.1, help="el mismo valor usado en entrenar.py")
    args = parser.parse_args()

    config = json.loads((MODELO / "umbral.json").read_text(encoding="utf-8"))
    metricas = config["metricas"]

    mlflow.set_tracking_uri(args.tracking)
    if mlflow.get_experiment_by_name(EXPERIMENTO) is None:
        mlflow.create_experiment(EXPERIMENTO, artifact_location=args.artefactos.resolve().as_uri())
    mlflow.set_experiment(EXPERIMENTO)

    with mlflow.start_run(run_name=f"patchcore-{config['dataset_version']}") as run:
        mlflow.log_params({
            "modelo": "PatchCore (Anomalib)",
            "red_base": "wide_resnet50_2",
            "capas": "layer2,layer3",
            "tamano_entrada": f"{TAMANO[0]}x{TAMANO[1]}",
            "coreset_sampling_ratio": args.coreset,
            "recorte": f"cacha automatico (margen {MARGEN})",
            "umbral_bruto": config["umbral_bruto"],
            "metodo_umbral": config["metodo"],
            "modo_salida": "b (veredicto + cajas)",
        })
        mlflow.log_metrics({
            "auroc": metricas["auroc"],
            "recall_defectos": metricas["recall_defectos"],
            "tasa_falsas_alarmas": metricas["tasa_falsas_alarmas"],
            "exactitud": metricas["exactitud"],
            "precision": metricas["precision"],
            **{f"aciertos_{clase}": d["porcentaje"] for clase, d in config["por_clase"].items()},
        })
        mlflow.set_tags({
            "dataset_version": config["dataset_version"],
            "dvc_md5_train": huella_dvc(RAIZ / "datos" / "train.dvc"),
            "dvc_md5_test": huella_dvc(RAIZ / "datos" / "test.dvc"),
            "git_commit": commit_git(),
            "estacion": "PC12 Inyectado",
            "responsable": "Persona 2 - Modelo de vision",
        })

        mlflow.log_artifact(str(MODELO / "umbral.json"))
        evaluacion = MODELO / "resultados" / "evaluacion"
        for nombre in ["curva_roc.png", "histograma_puntajes.png", "puntajes_test.csv"]:
            if (evaluacion / nombre).exists():
                mlflow.log_artifact(str(evaluacion / nombre), artifact_path="evaluacion")

        print("Guardando el modelo en MLflow (copia los pesos de ~330 MB, tarda un poco)...")
        info = mlflow.pyfunc.log_model(
            name="modelo_pc12",
            python_model=ModeloPC12(),
            artifacts={
                "pesos": str(MODELO / "weights" / "patchcore_pc12.ckpt"),
                "umbral": str(MODELO / "umbral.json"),
            },
            code_paths=[str(MODELO / "inferencia.py"), str(MODELO / "recorte.py")],
            pip_requirements=str(RAIZ / "requirements.txt"),
            registered_model_name=NOMBRE_MODELO,
        )

    # El modelo recién registrado pasa a ser el "champion" (el que se usa en producción).
    cliente = MlflowClient()
    version = info.registered_model_version
    cliente.set_registered_model_alias(NOMBRE_MODELO, "champion", version)
    cliente.set_model_version_tag(NOMBRE_MODELO, version, "dataset_version", config["dataset_version"])

    print("\n================ PASO 7: MLFLOW ================")
    print(f"Run:            {run.info.run_id}")
    print(f"Modelo:         {NOMBRE_MODELO} versión {version} (alias 'champion')")
    print(f"AUROC:          {metricas['auroc']}")
    print(f"Dataset:        {config['dataset_version']}")
    print("\nPara verlo:  mlflow ui --backend-store-uri sqlite:///mlflow.db")


if __name__ == "__main__":
    main()
