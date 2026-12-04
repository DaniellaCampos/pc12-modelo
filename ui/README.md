# Dashboard de inspección PC12 (Persona 3)

Interfaz web para IMACASA, estación PC12 Inyectado. El operario sube la foto de una pieza, el sistema llama a `POST /predict` del servicio de IA y la pantalla muestra el veredicto **OK** o **DEFECTO**, la confianza y un recuadro sobre la zona sospechosa. Cada inspección queda guardada en un historial que se puede filtrar por día y borrar.

Es HTML, CSS y JavaScript simples. No hay que instalar nada, solo Python para abrirla.

## Qué hace

- Subir una foto (botón o arrastrando) o usar una de las fotos de muestra.
- Mostrar el veredicto, la confianza, el tiempo de análisis y los recuadros sobre la foto.
- Lista **Zonas detectadas** (pulsar una zona la resalta en la foto) y un panel oculto con la respuesta JSON del servicio.
- Contadores del periodo: piezas revisadas, OK, con defecto, tiempo promedio y porcentaje OK.
- Gráfico de piezas por día y resumen del periodo.
- Historial guardado en el navegador, con filtros **Hoy / 7 días / Todo**, buscador y borrado por fila o completo.
- Barra lateral que se recoge a íconos y se despliega al pasar el cursor, con el logo de IMACASA fijo arriba.
- Botón **Conexión** para elegir entre modo de prueba y servicio real.

## Archivos

| Archivo | Qué hace |
|---|---|
| `index.html` | La pantalla del dashboard |
| `estilos.css` | Colores de IMACASA, diseño compacto y animaciones |
| `app.js` | Subir foto, llamar al servicio, dibujar recuadros, historial, filtros y contadores |
| `config.js` | Valores por defecto (modo, URL, fotos de muestra). Sin contraseñas |
| `mock.js` | Respuestas simuladas con el contrato, para ensayar sin servicio |
| `servidor_local.py` | Servidor local: entrega la página y reenvía las llamadas al servicio real |
| `assets/` | Logo de IMACASA |

La carpeta `samples/` (en la raíz del repositorio) tiene las fotos de prueba que cargan los botones de muestra.

## Inicio rápido (sin servicio, modo de prueba)

Desde la raíz del repositorio:

```powershell
python -m http.server 8000
```

Abre `http://localhost:8000/ui/`. En modo de prueba las respuestas son simuladas y las inspecciones llevan la etiqueta "Simulada".

## Usarlo con el servicio real

El servicio de IA lo corre Persona 4 (o Persona 2) y lo publica con un túnel de ngrok. La dirección cambia cada vez que se reinicia el túnel.

### 1. Pedir los datos de conexión

Hacen falta tres cosas, que se piden al equipo y no se guardan en el repositorio:

- La **URL del túnel**, por ejemplo `https://algo.ngrok-free.dev`.
- El **usuario** (`imacasa`).
- La **contraseña**.

La autenticación del servicio es **Basic** (usuario y contraseña).

### 2. Arrancar el servidor local (recomendado)

Evita los errores de CORS y el aviso de ngrok. Desde la raíz del repositorio:

```powershell
python ui/servidor_local.py https://TU-URL.ngrok-free.dev
```

Por defecto usa el puerto 8000. Si está ocupado, indica otro al final:

```powershell
python ui/servidor_local.py https://TU-URL.ngrok-free.dev 8001
```

Abre `http://localhost:8000/ui/` (o el puerto que elegiste).

### 3. Conectar la pantalla

1. Pulsa **Conexión** en la barra lateral (o arriba a la derecha).
2. Modo: **Servicio real**.
3. URL: déjala **vacía** (el servidor local ya sabe a dónde reenviar).
4. Autenticación: **Basic**, usuario `imacasa` y la contraseña.
5. Pulsa **Guardar y probar**. El indicador pasa a verde con el nombre del servicio cuando responde.

La contraseña se guarda solo en la pestaña del navegador y se pierde al cerrarla. Nunca se escribe en el repositorio.

### 4. Cerrar y volver a abrir

- Para cerrar el servidor local: `Ctrl + C` en la terminal donde corre.
- Para volver a abrirlo: repite el comando del paso 2.
- Si el túnel de ngrok se reinició y la URL cambió, cierra el servidor y arráncalo de nuevo con la URL nueva. No hay que tocar el código.

## Usarla día a día

1. Abre la página y revisa que **Conexión** esté en verde.
2. Sube la foto de la pieza (o usa una muestra).
3. Lee el veredicto y mira el recuadro sobre la zona sospechosa.
4. La inspección queda guardada en el historial. Úsalo para repasar el día, filtrar por veredicto o borrar pruebas.

## Historial

Cada inspección se guarda en el navegador (IndexedDB: resultado y foto reducida), así que sobrevive a recargar la página.

- Filtros **Hoy / 7 días / Todo** y buscador (número de pieza, fecha o veredicto).
- Papelera por fila y **Borrar todo** (piden confirmación).
- Es local de cada navegador y computadora. No se comparte entre equipos. Un historial compartido necesita que la API lo guarde (por ejemplo en SQLite): queda como mejora.

## Contrato que consume

`POST /predict`, campo `file` (multipart). Respuesta:

```json
{ "verdict": "DEFECTO", "confidence": 0.87, "mode": "b",
  "detections": [ { "bbox": [x, y, w, h], "score": 0.87 } ],
  "image_size": [ancho, alto], "inference_ms": 46.8 }
```

`bbox` va en píxeles de la foto original. La interfaz usa `image_size` para que los recuadros calcen sobre la imagen. El nombre del defecto no viene en el contrato del modo (b).

También usa `GET /health` y `GET /info` para mostrar el estado y el nombre del servicio.

## Compartir el dashboard con otras personas

El historial y la contraseña son locales de cada navegador, pero la página se puede compartir:

- **Opción simple:** que la API de Persona 4 sirva la carpeta `ui/` y `samples/` como archivos estáticos (con `StaticFiles` de FastAPI). Así quien tenga el enlace del túnel abre la página, y como todo sale del mismo origen no hay problemas de CORS.
- **Sin tocar la API:** abrir un segundo túnel hacia el servidor local (puerto 8000 u 8001) y compartir esa URL.

En ambos casos quien la abra tiene que escribir el usuario y la contraseña en **Conexión**.

## Problemas frecuentes

| Qué se ve | Qué hacer |
|---|---|
| Indicador en rojo o "sin conexión" | Revisa que el túnel de ngrok siga activo y que la URL del comando sea la actual |
| Error 401 | Usuario o contraseña incorrectos en **Conexión** |
| Error 404 al subir foto | La URL apunta a otra ruta o el servicio no está arriba |
| Página de aviso de ngrok o error de CORS | Usa el servidor local (`servidor_local.py`), no la conexión directa |
| El puerto ya está en uso | Arranca con otro puerto: `... URL 8001` y abre ese puerto |
| Las fotos de muestra no cargan | Abre la página desde la raíz del repositorio para que exista `samples/` |
| Se perdió la contraseña al cerrar la pestaña | Es normal: se guarda solo mientras la pestaña está abierta |

## Pendientes y mejoras

- Historial compartido entre equipos (hace falta guardarlo en la API).
- Cambiar la contraseña de demostración del servicio por una más fuerte antes de la entrega.
- Confirmar con QA qué piezas de muestra son buenas y cuáles tienen defecto, para etiquetarlas bien (la foto 04 hoy da una falsa alarma).
- Nombrar el tipo de defecto (hoy el servicio solo dice OK o DEFECTO y la zona).

## Contexto

Entrega final de Ingeniería de la IA, equipo Tenazas, reto IMACASA, estación PC12 Inyectado. Esta carpeta es la parte de interfaz (Persona 3). El modelo y el servicio están en el resto del repositorio.
