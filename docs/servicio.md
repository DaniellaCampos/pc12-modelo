# Servicio de inferencia PC12 (Persona 4)

| Ruta | Autenticación | Respuesta |
|---|---|---|
| `GET /health` | No | `{"status": "ok"}` |
| `GET /info` | HTTP Basic | Equipo, estación, versión, modo, modelo y timestamp |
| `POST /predict` | HTTP Basic | Contrato del README; la imagen va en el campo `file` |

Errores de `/predict`: `400` no es un JPG/PNG válido, `401` credenciales, `413` imagen demasiado grande, `422` falta `file`.

**Coordenadas:** `bbox` es `[x, y, w, h]` en píxeles enteros de la imagen original, ya con la orientación EXIF aplicada. `predecir()` recibe la imagen completa en RGB; si el modelo la reduce, debe devolver las cajas a la escala original.

## Ejecutar con Docker

Copiar `.env.example` a `.env` y definir `API_PASSWORD`. Luego:

```powershell
docker build -t pc12-api:2.1.0 .
powershell -ExecutionPolicy Bypass -File scripts/desplegar.ps1 -Imagen pc12-api:2.1.0
ngrok http 8000
```

## Pruebas locales

```powershell
pip install -r requirements-dev.txt
ruff check
pytest
```

## Prueba en vivo

En PowerShell usar `curl.exe`; en Linux o Mac, `curl`. Reemplazar `<URL>` y `<PASSWORD>`.

```powershell
curl.exe -i https://<URL>/health
curl.exe -i https://<URL>/info
curl.exe -i -u "imacasa:<PASSWORD>" https://<URL>/info
curl.exe -i -u "imacasa:<PASSWORD>" -F "file=@samples/sample_01_ok.jpg" https://<URL>/predict
curl.exe -i -u "imacasa:<PASSWORD>" -F "file=@samples/sample_02_defecto_mal_inyectado.jpg" https://<URL>/predict
curl.exe -i -u "imacasa:<PASSWORD>" -F "file=@samples/sample_03_defecto_mal_desbarbado.jpg" https://<URL>/predict
curl.exe -i -u "imacasa:<PASSWORD>" -F "file=@samples/sample_04_caso_falla_ok.jpg" https://<URL>/predict
```

Códigos esperados: 200, 401 y luego 200 en todos. Veredictos con `v1.1-modelo`: OK, DEFECTO y DEFECTO en las tres primeras. La cuarta es el **caso honesto de falla** elegido en `samples/` (ver `docs/datos_y_dvc.md`).

## Modelo

La imagen incluye PatchCore (`v1.1-modelo`). Los pesos se descargan del release de GitHub durante la construcción y se verifican por hash. Para cambiar de modelo, actualizar en el `Dockerfile` la URL, el hash y `MODELO_VERSION`.

Para desarrollar sin el modelo, poner `MODELO_BACKEND=prueba`: los resultados son **inventados** y `/info` lo indica como `modelo-de-prueba`. Las pruebas de `pytest` usan ese modo.

## Desplegar una versión nueva

El túnel apunta siempre al proxy nginx (`pc12-proxy`, puerto 8000) y no se reinicia. Detrás hay dos contenedores: `pc12-azul` y `pc12-verde`.

```powershell
docker build -t pc12-api:2.2.0 .
powershell -ExecutionPolicy Bypass -File scripts/desplegar.ps1 -Imagen pc12-api:2.2.0
```

El script levanta la versión nueva, comprueba `/health` y un `/predict`, y solo entonces mueve el tráfico. Si la verificación falla, el tráfico no se mueve. Para regresar a la versión anterior:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/desplegar.ps1 -Volver
```

Un despliegue fallido reemplaza al contenedor inactivo, así que después de uno fallido `-Volver` ya no tiene una versión anterior sana: hay que desplegar su imagen de nuevo.

**Límite conocido:** en las pruebas con carga, 1 petición se quedó colgada hasta el límite de 20 s durante la primera corrida. No se repitió en las corridas posteriores. Ver la sección del reporte.
