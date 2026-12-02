# Inspección visual de defectos asistida por IA — Estación PC12 Inyectado (IMACASA)

**Entrega Final — Equipo Tenazas**  
**Fecha:** Diciembre 2026  
**Estación:** PC12 Inyectado (integrable con PC08 Enderezado y PC10 Montaje)  
**Formato de citas:** IEEE (unificado en todo el documento)  
**Límite máximo del reporte:** **25 páginas** (incluyendo figuras, tablas y referencias; usar márgenes estándar y tablas compactas).

---

## Presupuesto de páginas sugerido (máx. 25 páginas)

| Sección | Responsable | Páginas aprox. | Estado |
|---|---|---:|---|
| Portada, resumen ejecutivo e índice | Persona 1 (armado) | 1–2 | Pendiente portada con URL final |
| 1. Alcance declarado (modo b) y justificación | Persona 2 | 1–2 | Pendiente de Persona 2 |
| 2. Datos para producción, dataset del demo y versionado (DVC) | **Persona 1** | 4–5 | **Listo** (`persona1_datos_y_reentrenamiento.md`) |
| 3. Pipeline de inferencia, entrenamiento, ejemplos honestos y MLflow | Persona 2 | 4–5 | Pendiente de Persona 2 |
| 4. Servicio de inferencia (`/predict`), Docker, CI/CD y despliegue sin interrupción | Persona 4 | 3–4 | Pendiente de Persona 4 |
| 5. Interfaz para IMACASA, esquema en planta y arquitectura (PC12 + PC08/PC10) | Persona 3 | 3–4 | Pendiente de Persona 3 |
| 6. Política de reentrenamiento y monitoreo en operación | **Persona 1** | 2–3 | **Listo** (`persona1_datos_y_reentrenamiento.md`) |
| 7. Plan de desarrollo a 6 meses | Persona 3 | 3–4 | Pendiente de Persona 3 |
| Referencias (formato IEEE unificado) | Persona 1 (unificación) | 1–2 | Base IEEE lista en sección de P1 |

---

## Portada (datos a completar antes de exportar a PDF)
* **Asignatura:** Ingeniería de la IA — Ciclo 2-2026
* **Docente:** Alfonso Alvarenga
* **Equipo:** Equipo Tenazas
  * Daniella Maria Campos Anderson (`KEY_000008`)
  * Rebeca Michelle Castro Pineda (`KEY_000013`)
  * Rodrigo Jose Marroquin Quijada (`KEY_000039`)
  * Aracely Verenice Varela Barrera (`KEY_000066`)
* **URL pública del túnel:** `<completar Persona 4>`
* **Credenciales de prueba (`/info`, `/predict`):** usuario `imacasa` · contraseña `<completar Persona 4>`
* **Repositorio Git / Release / DVC:** `<completar enlace al repo>`

---

## Checklist de integración (Persona 1 — Armado final)
- [ ] Recibir secciones de Persona 2, Persona 3 y Persona 4.
- [ ] Convertir todas las citas dispersas (si alguien usó APA) a formato **IEEE numérico `[1]`, `[2]`, ...** consecutivo por orden de aparición, manteniendo consistencia con el Checkpoint 1.
- [ ] Verificar que los comandos `curl` de prueba en vivo y capturas de ejemplo (caso OK, caso DEFECTO con cajas y caso donde el modelo falla) estén legibles.
- [ ] Verificar que el PDF exportado no exceda **25 páginas**.
