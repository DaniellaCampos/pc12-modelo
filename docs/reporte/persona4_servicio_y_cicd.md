# Secciones de Persona 4 — Servicio de inferencia, CI/CD y despliegue

**Rol:** Persona 4 (API, Docker, túnel y CI/CD)  
**Estación:** PC12 Inyectado — Equipo Tenazas  
**Formato de referencias:** IEEE (numeración local; Persona 1 la unifica)

> **Pendiente antes de exportar:** (1) URL del túnel; (2) captura del CI en verde; (3) capturas de las respuestas con el modelo real; (4) repetir el ejemplo de A.1 si Persona 2 corrige la escala de las cajas (ver A.5).

---

## Sección A. Servicio de inferencia

### A.1 Endpoints

El servicio continúa el del Checkpoint 1 y agrega `POST /predict`. Está escrito en Python con FastAPI [1], que valida la respuesta contra un esquema: si el modelo devuelve un campo faltante o de otro tipo, la API responde con error en lugar de entregar un resultado mal formado.

| Endpoint | Autenticación | Función |
|---|---|---|
| `GET /health` | No | Responde 200 con `{"status": "ok"}` |
| `GET /info` | Sí | Equipo, estación, versión, modo (b), nombre y versión del modelo, y timestamp |
| `POST /predict` | Sí | Recibe la imagen en el campo `file` y devuelve veredicto y cajas |

Respuesta de `/predict` en modo (b):

```json
{
  "verdict": "DEFECTO",
  "confidence": 0.87,
  "mode": "b",
  "detections": [{ "bbox": [1619, 370, 230, 216], "score": 0.789 }],
  "image_size": [4032, 3024],
  "inference_ms": 753.5
}
```

*Respuesta real de `sample_02_defecto_mal_inyectado.jpg` con PatchCore `v1.0-modelo`. La posición de la caja tiene el error descrito en A.5.*

### A.2 Recorrido de una petición

1. Se validan las credenciales; sin ellas responde 401.
2. Se comprueba el tamaño (máximo 15 MB y 50 megapíxeles) y que el archivo sea JPG o PNG.
3. Se aplica la orientación EXIF, porque los teléfonos suelen guardar la foto girada. Las cajas se expresan en píxeles de la imagen ya orientada, que es como la muestra el navegador.
4. Se llama a `predecir()` y se mide solo ese tiempo como `inference_ms`. No incluye la subida de la foto ni su decodificación.
5. Se valida y devuelve la respuesta. Las inferencias se ejecutan de una en una.

La API depende únicamente de la función `predecir()`. La variable `MODELO_BACKEND` elige entre el modelo de prueba y el real, y `/info` indica cuál está activo. El modelo se carga y se prueba al arrancar, por lo que `/health` no responde hasta que esté listo.

### A.3 Seguridad

Se usa HTTP Basic [2] porque se prueba con un solo comando `curl`. Basic no cifra las credenciales, por lo que el acceso externo debe hacerse por la URL HTTPS del túnel. La contraseña se lee de una variable de entorno, no está en el repositorio, y el servicio no arranca si falta. El contenedor corre con un usuario sin privilegios. Para producción haría falta un usuario por operario y un límite de intentos, que el demo no tiene.

### A.4 Docker

La imagen parte de `python:3.12-slim` e incluye el código, sus dependencias y los pesos; los datos y el archivo `.env` quedan fuera. PyTorch se instala solo para CPU, y MLflow y DVC no se incluyen porque el servicio no los usa. Los pesos se descargan del release `v1.0-modelo` y se verifican con su hash SHA-256, de modo que la imagen queda ligada a una versión exacta del modelo.

| Medición local (solo CPU) | Valor |
|---|---|
| Tamaño de la imagen con PatchCore | 4.19 GB en disco (1.19 GB comprimida) |
| Tamaño de la imagen con el modelo de prueba | 243 MB en disco |
| Memoria por contenedor | 1.0–1.1 GB |
| `inference_ms` (12 peticiones, las 4 fotos de `samples/`) | 694–1097 ms |
| Petición completa en local, sin túnel | 0.98–1.41 s |

La latencia en CPU supera el presupuesto de 500 ms que la política de reentrenamiento fija para el nodo *edge*. Es suficiente para el demo, pero para producción hará falta una GPU o un modelo más rápido.

### A.5 Resultados con `samples/` y límites conocidos

| Foto | Estado real | Veredicto | Confianza |
|---|---|---|---:|
| `sample_01_ok` | OK | OK | 0.678 |
| `sample_02_defecto_mal_inyectado` | Defecto | DEFECTO | 0.870 |
| `sample_03_defecto_mal_desbarbado` | Defecto | DEFECTO | 0.822 |
| `sample_04_caso_falla_ok` | OK | DEFECTO (falso rechazo) | 1.000 |

Al dibujar las cajas sobre las fotos se detectó que `inferencia.py` reduce el recorte antes de calcular la escala, pero usa la matriz del recorte sin reducir, y las cajas salen desplazadas. En una copia de prueba sin esa reducción, las cajas caen sobre la pieza y los veredictos no cambian. La corrección está pendiente de Persona 2. Aun con la escala corregida, la caja de `sample_03` señala el talón del mango y no la rebaba: el veredicto acierta, pero la ubicación no.

### A.6 Prueba en vivo

```powershell
curl.exe -i https://<URL>/health
curl.exe -i https://<URL>/info
curl.exe -i -u "imacasa:<PASSWORD>" https://<URL>/info
curl.exe -i -u "imacasa:<PASSWORD>" -F "file=@samples/sample_01_ok.jpg" https://<URL>/predict
```

Códigos esperados: 200, 401, 200 y 200.

---

## Sección B. Integración continua (CI)

En cada `push`, GitHub Actions [3] ejecuta dos trabajos. El segundo solo corre si el primero pasa:

1. **Pruebas:** linter (`ruff`) y pruebas del contrato (`pytest`).
2. **Docker:** construye la imagen, muestra su tamaño, levanta el contenedor y comprueba `/health` y un `/predict` con el modelo real.

Las 17 pruebas usan el modelo de prueba para ser rápidas y cubren: `/health` sin credenciales, 401 en `/info` y `/predict`, los campos y tipos de `/predict` con las cuatro fotos de `samples/`, que las cajas queden dentro de la imagen, la orientación EXIF, los archivos inválidos o demasiado grandes y el acceso desde la interfaz web. Verifican el **formato** de la respuesta, no la precisión del modelo.

La publicación de la versión nueva es manual, con un comando. Es intencional: el nodo está en la planta y conviene que una persona elija el momento del cambio.

---

## Sección C. Despliegue sin tumbar el servicio

Se usa un esquema azul/verde [4]. El túnel apunta siempre a un proxy nginx fijo, y detrás hay dos contenedores: uno activo y otro para la versión siguiente.

```text
Túnel HTTPS ──> nginx (fijo) ──> pc12-azul   (versión activa)
                          └ ─ ─> pc12-verde  (versión nueva, en verificación)
```

1. `scripts/desplegar.ps1` levanta la versión nueva en el contenedor inactivo.
2. Comprueba `/health` y un `/predict` completo, porque un servicio puede estar vivo y tener el modelo roto.
3. Si pasa, recarga nginx para mover el tráfico. La recarga deja que los procesos anteriores terminen las peticiones en curso [5].
4. Si falla, el tráfico no se mueve.
5. El contenedor anterior sigue encendido, y `-Volver` regresa a él.

**Resultados de la prueba local** (fotos enviadas a `/predict` sin pausa y sin túnel; corridas 1, 2 y control con el modelo de prueba y tres clientes, corrida 3 con PatchCore y dos clientes):

| Escenario | Peticiones | Fallidas |
|---|---:|---:|
| Corrida 1: un despliegue, una vuelta atrás y una versión rota | 857 | 1 |
| Control: 60 s sin cambios | 593 | 0 |
| Corrida 2: un despliegue y 10 vueltas atrás | 691 | 0 |
| Corrida 3: PatchCore, un despliegue y 4 vueltas atrás | 97 | 0 |

La versión rota fue rechazada y el servicio siguió respondiendo con la anterior. La petición fallida de la corrida 1 no aparece en el registro de nginx y parece haber agotado el límite de 20 s del cliente. No se pudo reproducir ni confirmar la causa; es posible que coincidiera con una recarga. Por eso se recomienda que la interfaz reintente una vez si `/predict` no responde.

El esquema protege ante cambios de versión, no ante fallas de la computadora, de Docker o del túnel. Además, mantener dos contenedores encendidos duplica la memoria del modelo: unos 2.2 GB en total con PatchCore.

---

## Referencias (formato IEEE)

[1] S. Ramírez, “FastAPI.” [Online]. Available: https://fastapi.tiangolo.com  
[2] J. Reschke, “The ‘Basic’ HTTP authentication scheme,” RFC 7617, IETF, Sep. 2015. [Online]. Available: https://www.rfc-editor.org/rfc/rfc7617  
[3] GitHub, “GitHub Actions documentation.” [Online]. Available: https://docs.github.com/en/actions  
[4] M. Fowler, “Blue green deployment,” Mar. 2010. [Online]. Available: https://martinfowler.com/bliki/BlueGreenDeployment.html  
[5] nginx, “Controlling nginx.” [Online]. Available: https://nginx.org/en/docs/control.html
