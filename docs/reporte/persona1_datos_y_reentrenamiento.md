# Secciones de Persona 1 — Datos, Versionado y Política de Reentrenamiento

**Rol:** Persona 1 (Datos y reentrenamiento)  
**Estación:** PC12 Inyectado — Equipo Tenazas  
**Formato de referencias:** IEEE (consistente con Checkpoint 1)

---

## Sección A. Datos para producción, dataset del demo y versionado (DVC)

### A.1 Tabla de datos estimados para producción (PC12 Inyectado)

La Tabla 1 actualiza la estimación del Checkpoint 1 al formato de la entrega final para la estación **PC12 Inyectado** (una fila por defecto de inyectado, división `train/val/test` por machete físico y conversión a piezas físicas), manteniendo los supuestos de resolución mínima ($\delta_{\min} \ge 0.5\text{ mm}$) y captura multicámara/multiluz en cabina cerrada (L1 difusa con polarización cruzada, L2 rasante $15\text{–}20^\circ$, L3 *backlight* y L4 perfil con escala ArUco) [1]–[3].

| Defecto de inyectado | Luz / Vista | Tarea de ML | Imágenes requeridas | Split (`train / val / test`) por machete | Conversión a machetes físicos |
|---|---|---|---|---|---|
| **Mal inyectado** (huellas, color, humedad, líneas de flujo) | L1 (difusa), L2 (rasante) | Anomalías (EfficientAD-S); subtipo en fase 2 (EfficientNet-B0) | 120 con defecto (30 por subtipo) + 400 OK por luz | Defecto: 0 / 40 / 80 (solo val y test); OK: 300 / 40 / 60 por luz (aumentación $3\times \approx 900$) | 60 machetes con defecto ($\approx 2$ caras útiles/pieza) + 200 machetes OK (compartidos por luz) |
| **Óxido en hoja** | L1 (difusa + polarizador) | Anomalías (EfficientAD-S); % área oxidada | 80 con defecto + OK de L1 | Defecto: 0 / 30 / 50 | 40 machetes con defecto |
| **Mal desbarbado** | L3 (*backlight*) | Anomalías (EfficientAD-S) | 60 con defecto + OK de L3 | Defecto: 0 / 20 / 40 | 30 machetes con defecto |
| **Pollera tapada** | L3 (*backlight*, zona fija) | Anomalía lógica (EfficientAD-S) | 50 con defecto + OK de L3 | Defecto: 0 / 15 / 35 | 25 machetes con defecto |
| **Desface de cacha** | L4 (perfil + ArUco) | Segmentación (YOLO26-seg) + medición en mm | 120 con defecto + 60 OK etiquetadas (180) | 70 / 10 / 20 por machete: 126 / 18 / 36 (aumentación $3\times$ sin deformar escala) | 60 machetes con defecto + 30 OK (de las capturas L4) |
| **Dimensiones: largo y ancho** | L3 (cenital + ArUco) | Segmentación (YOLO26-seg) + medición en mm | 90 fuera de medida + 60 OK etiquetadas (150) | 70 / 10 / 20 por machete: 105 / 15 / 30 (aumentación $3\times$ preservando proporción) | 45 machetes fuera de medida + 30 OK (de L3) |
| **Dimensiones: espesor** | — | No aplica (calibrador / galga pasa-no pasa; futuro sensor láser) | 0 imágenes | — | 0 machetes |
| **Total producción PC12** | **L1–L4 (7 capturas/pieza)** | **EfficientAD-S + YOLO26-seg** | **1,920 imágenes** (1,400 OK reales + 520 con defecto) | **Sin fuga de datos:** split estricto por `machete_id` | **$\approx 460$ machetes físicos** ($\approx 200$ OK + $\approx 260$ con defecto) |

> **Nota sobre la Fase 2 (clasificador supervisado):** Cuando la línea opere en producción y acumule etiquetas confirmadas por Control de Calidad, el clasificador de subtipos de mal inyectado (`EfficientNet-B0`) requerirá $\ge 150$ imágenes etiquetadas por subtipo [4].

---

### A.2 Inventario y clasificación del dataset real del demo

Durante la visita a planta (11 de noviembre de 2026) se capturaron **575 fotografías crudas** de la estación PC12 mediante tres teléfonos móviles (`iPhone 12 Pro Max`: 228 `.HEIC`; `iPhone 13`: 136 `.HEIC` y 1 `.JPG`; `iPhone 14`: 210 `.jpeg`). Todas las imágenes `.HEIC` se convirtieron a `.jpg` y se normalizó la orientación EXIF para garantizar lectura uniforme en PyTorch/Anomalib.

Las 575 imágenes corresponden a **24 machetes físicos** (`M01`–`M24`), abarcando cuatro variantes constructivas presentes en planta: cacha inyectada texturizada, cacha inyectada lisa mate, cacha negra texturizada inyectada-remachada y cacha roja inyectada-remachada. La Tabla 2 resume la clasificación final registrada en `datos/clasificacion_pc12.csv`.

| Carpeta / Split | Machetes físicos | Fotos | Descripción y criterio |
|---|---:|---:|---|
| `datos/train/good/` | 9 | 218 | **Solo piezas OK** (`M01, M02, M03, M05, M09, M10, M11, M18, M21`) para entrenamiento no supervisado de detección de anomalías. |
| `datos/test/good/` | 4 | 40 | **Piezas OK reservadas para prueba** (`M04, M07, M16, M20`), sin traslape con `train`. |
| `datos/test/defect/mal_inyectado/` | 4 | 110 | Defectos evidentes de moldeo/acabado: líneas de flujo prominentes (`M22`), superficie rayada y logo borrado (`M13`), remache salido con plástico roto en cacha inyectada-remachada (`M12, M19`). |
| `datos/test/defect/mal_desbarbado/` | 2 | 31 | Rebaba grande colgando del cuello hoja-mango (`M24`) y grumo fundido en el lomo del cuello (`M17`). |
| `datos/test/defect/desface_de_cacha/` | 1 | 14 | Separación y desalineación visible entre ambas cachas sobre la espiga en vistas de perfil de talón y lomo (`M15`). |
| `datos/dudosos/` | 4 completos + vistas ocultas | 155 | Casos cosméticos menores (`M06, M08, M14, M23`: 123 fotos) y 32 vistas de caras opuestas/planas de piezas defectuosas donde el defecto no es visible desde ese ángulo. Se aíslan para no contaminar `train/good` ni distorsionar el umbral de `test`. |
| Descartadas (fuera de `train`/`test`) | — | 7 | 5 borrosas por movimiento (`IMG_5317`, `IMG_5350`, `IMG_5411`, `IMG_2840`, `IMG_2847`), 1 duplicado exacto por MD5 (`IMG_2191(1)`) y 1 mal encuadrada con la mano cubriendo el mango (`IMG_2828`). |
| **Total** | **24** | **575** | **568 válidas** (413 en `train/test` + 155 en `dudosos`) + **7 descartadas**. |

#### Control estricto contra fuga de datos (*data leakage*)
La división `train/test` se realizó **por machete físico (`machete_id`) y nunca por fotografía individual**, evitando que distintas tomas de una misma pieza aparezcan simultáneamente en entrenamiento y evaluación [5]. Además, se verificó por marca de tiempo y apariencia visual que la pieza `M19` (cacha `A11-18` con remache central salido) fue fotografiada consecutivamente tanto con `iPhone 13` (10:52) como con `iPhone 14` (10:53); todas sus capturas se mantuvieron unificadas en `test`. De igual forma, `M03` y `M11` (ambas con etiqueta amarilla IMACASA) se asignaron juntas a `train`.

Para la prueba en vivo con el catedrático se seleccionaron 4 imágenes nítidas de `test/` en `samples/`: una `OK` real (`sample_01_ok.jpg`, `M07_IMG_5373`), dos con defecto claro (`sample_02_defecto_mal_inyectado.jpg`, `M13_IMG_2220`; y `sample_03_defecto_mal_desbarbado.jpg`, `M24_IMG_2870`) y un caso honesto de falla (`sample_04_caso_falla_ok.jpg`, `M04_IMG_5334`, pieza `OK` donde el modelo arroja falso rechazo por reflejos y escasez de datos).

---

### A.3 Brecha entre el dataset del demo y lo necesario para producción

Aunque se capturaron **575 fotografías crudas** (más que las ~140 estimadas al inicio de la fase), el conjunto del demo sigue lejos de los requisitos de producción (**1,920 imágenes / $\approx 460$ machetes**):

1. **Diversidad inter-pieza (24 vs. $\approx 460$ machetes):** Las 568 fotos válidas provienen de ráfagas multi-ángulo sobre solo 24 machetes físicos (9 OK en entrenamiento). La multiplicidad de ángulos de la misma pieza no sustituye la variabilidad real de lote, resina, desgaste de molde y acabado de hoja de cientos de machetes distintos.
2. **Cobertura incompleta del catálogo de defectos:** En la muestra de planta no se observaron casos de **óxido en hoja**, ni se contó con marcadores ArUco o calibración geométrica para entrenar/validar **dimensiones (largo y ancho)** con `YOLO26-seg`. Tampoco se tuvo una muestra dedicada de **pollera tapada** distinta de la rebaba en cuello (`M24`).
3. **Condiciones de captura no controladas:** Las fotos se tomaron a mano sobre mesa metálica con iluminación ambiental variable, reflejos especulares del acero y fondos cambiantes (incluyendo carrito verde en `M20` y manos del operador), en contraste con la cabina cerrada de planta con obturador global, polarización cruzada (L1), luz rasante (L2), *backlight* (L3) y perfil fijo (L4).
4. **Justificación del enfoque del demo:** Por esta brecha, el demo utiliza un modelo de detección de anomalías entrenado **únicamente con piezas OK** (PatchCore como línea base / EfficientAD-S) [1], [6], reservando todas las piezas con defecto visible para fijar el umbral y documentar honestamente los casos donde el reflejo o la escasez de datos inducen errores.

---

### A.4 Versionado de datos con DVC

Para garantizar trazabilidad exacta entre cada modelo entrenado en MLflow y la versión de datos utilizada, la carpeta `datos/` se versiona con **DVC (*Data Version Control*)** [7]:
* **Separación Git vs. DVC:** Git versiona únicamente metadatos livianos (`datos/clasificacion_pc12.csv`, `datos/dataset_manifest.json`, `.dvcignore`, `datos/*.dvc`, `samples/` y código), mientras que las carpetas binarias de imágenes (`datos/train/`, `datos/test/`, `datos/dudosos/`) quedan excluidas de Git en `.gitignore` y trackeadas mediante punteros `.dvc` con hash MD5.
* **Trazabilidad extremo a extremo:** Cada ejecución de entrenamiento registra `dataset_version` (`v1.0-pc12-demo`) y los hashes de `train.dvc`/`test.dvc` en MLflow, permitiendo reproducir cualquier veredicto en producción con `git checkout <commit> && dvc pull`.

---

## Sección B. Política de reentrenamiento y monitoreo en operación

### B.1 Disparadores de reentrenamiento (*triggers*)
El modelo en producción en el nodo *edge* de PC12 no se reentrena de forma continua sin control; se actualiza mediante ciclo MLOps bajo tres disparadores explícitos:
1. **Por volumen de datos etiquetados:** Al acumular $\ge 100$ machetes nuevos confirmados por Control de Calidad (o $\ge 50$ piezas nuevas de un defecto subrepresentado, p. ej., óxido en hoja o un nuevo modelo de cacha).
2. **Por calendario:** Revisión y recalibración programada mensual durante el piloto (meses 2–4) y trimestral en operación estable (meses 5–6).
3. **Por degradación o cambio de dominio:** Cuando el monitoreo detecte deriva sostenida en tasa de rechazo, caída de desempeño en auditorías de QA o cambio físico en planta (cambio de molde, nuevo proveedor de polipropileno, ajuste de luminarias de la cabina).

### B.2 Flujo de etiquetado por Control de Calidad (QA) sin fuga de datos
1. **Captura en operación:** El nodo *edge* guarda localmente en disco/SQLite todos los veredictos y sube al almacenamiento de objetos (S3/MinIO) el **100 % de las piezas clasificadas como `DEFECTO`**, el **100 % de la banda gris** (confianza cercana al umbral) y una **muestra aleatoria del 5–10 % de las piezas `OK`**.
2. **Confirmación humana de QA:** Semanalmente, el supervisor de calidad revisa estas capturas en el historial de la interfaz web y asigna el veredicto definitivo (`OK` o subtipo de defecto). Ninguna imagen entra al dataset de reentrenamiento con solo la predicción automática del modelo (*pseudo-label* sin validar).
3. **Regla anti-fuga por `machete_id`:** Cada captura hereda un `machete_id` único generado por el sensor de disparo (agrupando las 7 capturas L1–L4 de esa pieza física). Al incorporar piezas nuevas al dataset en DVC, la asignación a `train`, `val` o `test` se realiza **por `machete_id` completo y por ventana temporal/lote**, impidiendo que dos caras o luces de la misma pieza se repartan entre entrenamiento y prueba [5]. Además, se conserva un conjunto fijo de evaluación (*golden test set*) aislado para comparar versiones históricas en igualdad de condiciones.

### B.3 Compuerta *Champion / Challenger* y protocolo de *rollback*
Ningún modelo nuevo reemplaza directamente al modelo activo (*champion*):
1. **Entrenamiento y registro:** El modelo candidato (*challenger*) se entrena sobre una nueva versión inmutable de datos en DVC (`v1.x`) y se registra en MLflow con sus hiperparámetros, umbral calibrado y métricas.
2. **Compuerta *offline*:** El *challenger* solo es elegible si frente al *champion* sobre el *golden test set*:
   * Iguala o supera el **F1 / Recall en defectos críticos** (priorizando no dejar pasar defectos graves, i.e., falsos negativos $\le$ límite acordado con QA).
   * Mantiene la **tasa de falsos rechazos** dentro del umbral operativo ($\le 3\text{–}5\%$) para no frenar la línea.
   * Cumple el presupuesto de latencia en el PC *edge* ($\le 500\text{ ms}$ extremo a extremo por pieza).
3. **Despliegue en sombra (*shadow*) y promoción *blue/green*:** El *challenger* corre primero en paralelo en modo sombra sobre tráfico real de la estación (registrando veredictos sin mostrarlos al operario) durante 3–5 turnos. Al aprobar, se promueve mediante despliegue sin interrupción (levantando el contenedor nuevo, verificando `GET /health` y conmutando el enrutamiento).
4. **Rollback automático o manual:** Si durante las primeras 48–72 horas tras la promoción la tasa de rechazo se dispara por encima de $\mu + 3\sigma$, la latencia supera el SLA o QA reporta fallas repetidas, se revierte inmediatamente al contenedor y versión *champion* anterior en MLflow/Docker.

### B.4 Monitoreo de degradación del modelo (*model & data drift*)
Para detectar degradación antes de que afecte la producción, la API y el tablero de calidad monitorean continuamente:
* **Deriva de predicciones (*prediction drift*):** Tasa diaria/por turno de `DEFECTO` vs. línea base histórica de la línea PC12 y desplazamiento en la distribución del puntaje de anomalía (distancia al umbral de decisión).
* **Desempeño real auditado:** Tasa de falsos positivos (piezas buenas apartadas por el modelo y liberadas por QA) y falsos negativos detectados en el muestreo aleatorio de `OK`.
* **Deriva de datos (*data drift*):** Variación en brillo medio, contraste, nitidez (varianza del Laplaciano) —útil para detectar polvo en lentes o falla en una barra LED L1–L3— y aparición de nuevos códigos/colores de cacha no vistos en `train`.
* **Salud operativa del servicio:** Latencia `inference_ms` por captura, uso de memoria/GPU en el nodo *edge* y tamaño de la cola local SQLite ante caídas de red.

---

## Referencias (formato IEEE)

[1] K. Batzner, L. Heckler, and R. König, “EfficientAD: Accurate visual anomaly detection at millisecond-level latencies,” in *Proc. IEEE/CVF Winter Conf. Appl. Comput. Vis. (WACV)*, 2024, pp. 128–138.  
[2] R. Sapkota, R. H. Cheppally, A. Sharda, and M. Karkee, “YOLO26: Key architectural enhancements and performance benchmarking for real-time object detection,” *arXiv preprint arXiv:2509.25164*, 2025.  
[3] S. Garrido-Jurado, R. Muñoz-Salinas, F. J. Madrid-Cuevas, and M. J. Marín-Jiménez, “Automatic generation and detection of highly reliable fiducial markers under occlusion,” *Pattern Recognit.*, vol. 47, no. 6, pp. 2280–2292, 2014.  
[4] M. Tan and Q. V. Le, “EfficientNet: Rethinking model scaling for convolutional neural networks,” in *Proc. Int. Conf. Mach. Learn. (ICML)*, 2019, pp. 6105–6114.  
[5] S. Kapoor and A. Narayanan, “Leakage and the reproducibility crisis in machine-learning-based science,” *Patterns*, vol. 4, no. 9, art. 100804, 2023.  
[6] K. Roth, L. Pemula, J. Zepeda, B. Schölkopf, T. Brox, and P. Gehler, “Towards total recall in industrial anomaly detection,” in *Proc. IEEE/CVF Conf. Comput. Vis. Pattern Recognit. (CVPR)*, 2022, pp. 14318–14328.  
[7] Iterative, “DVC: Data Version Control — Git for Data & Models.” [Online]. Available: https://dvc.org/doc
