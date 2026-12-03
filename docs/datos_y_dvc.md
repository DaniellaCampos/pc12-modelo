# Guía de datos, estructura y versionado DVC — Estación PC12 Inyectado

**Responsable:** Persona 1 (Datos y reentrenamiento)  
**Versión de dataset:** `v1.0-pc12-demo`

---

## 1. Estructura de carpetas entregada

```text
datos/
├── clasificacion_pc12.csv     # Tabla maestra de las 575 fotos (Git)
├── dataset_manifest.json      # Resumen de conteos y splits sin fuga (Git)
├── train/
│   └── good/                  # 218 imágenes .jpg (9 machetes físicos OK) [DVC]
├── test/
│   ├── good/                  # 40 imágenes .jpg (4 machetes físicos OK) [DVC]
│   └── defect/
│       ├── mal_inyectado/     # 110 imágenes .jpg (4 machetes físicos) [DVC]
│       ├── mal_desbarbado/    # 31 imágenes .jpg (2 machetes físicos) [DVC]
│       └── desface_de_cacha/  # 14 imágenes .jpg (1 machete físico) [DVC]
└── dudosos/                   # 155 imágenes .jpg excluidas de train/test [DVC]
    ├── mal_inyectado_menor/   # M06 (19), M08 (16)
    ├── mal_desbarbado_menor/  # M14 (14), M23 (74)
    └── vista_oculta_*/        # 32 vistas donde el defecto está oculto en esa cara

samples/                       # 4 imágenes de prueba en vivo para Persona 4 (Git)
├── sample_01_ok.jpg                      # M07_IMG_5373.jpg (OK real)
├── sample_02_defecto_mal_inyectado.jpg   # M13_IMG_2220.jpg (DEFECTO: mal_inyectado)
├── sample_03_defecto_mal_desbarbado.jpg  # M24_IMG_2870.jpg (DEFECTO: mal_desbarbado)
└── sample_04_caso_falla_ok.jpg           # M04_IMG_5334.jpg (OK real donde el modelo falla → DEFECTO)
```

---

## 2. Reglas de uso para Persona 2 y Persona 4

* **Persona 2 (Modelo de visión):**
  * Entrenar **solo con `datos/train/good/`** (218 imágenes OK de 9 machetes físicos, orientación EXIF normalizada a vertical y formato `.jpg`).
  * Fijar umbral y calcular métricas contra **`datos/test/good/`** (40 OK) y **`datos/test/defect/`** (155 con defecto visible).
  * No usar `datos/dudosos/` en `train/` ni para fijar el umbral principal, ya que contiene casos cosméticos menores y caras opuestas donde el defecto no es visible.
  * Registrar en MLflow el parámetro `dataset_version = "v1.0-pc12-demo"` y el hash MD5 de `datos/train.dvc` y `datos/test.dvc`.
* **Persona 4 (API y pruebas en vivo):**
  * Usar las 4 imágenes de `samples/` para las pruebas de contrato y la demostración en vivo con `curl -F file=@samples/...`. Ninguna imagen de `samples/` pertenece a `train/`.

---

## 3. Cómo versionar y subir el repositorio (Git + DVC)

Las carpetas de imágenes (`datos/train/`, `datos/test/`, `datos/dudosos/`) e `Inyección/` están excluidas de Git en `.gitignore` para no saturar el repositorio (~1.5 GB).

Para inicializar Git y DVC antes del primer `git push`:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/setup_dvc.ps1
```

Esto genera `datos/train.dvc`, `datos/test.dvc`, `datos/dudosos.dvc` y `datos/.gitignore`. Luego solo haces:

```powershell
git add .gitignore .dvcignore .dvc/ datos/.gitignore datos/*.dvc datos/clasificacion_pc12.csv datos/dataset_manifest.json samples/ docs/ scripts/
git commit -m "feat(datos): clasificacion PC12 y estructura DVC v1.0-pc12-demo"
```

Cuando el equipo configure un almacenamiento remoto (Google Drive, S3 o MinIO):

```powershell
dvc remote add -d storage <url_del_remoto>
dvc push
```

Quien clone el repositorio después solo ejecuta `git pull && dvc pull` para descargar exactamente la misma versión de datos con la que se entrenó el modelo.
