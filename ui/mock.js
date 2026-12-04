// Respuestas SIMULADAS que respetan el contrato de POST /predict (modo b).
// Solo sirven para ensayar la interfaz cuando el servicio real no está disponible.
// No son resultados del modelo: la interfaz lo avisa con un banner.
window.PC12_MOCK = {
  async predict(file, size) {
    await new Promise((r) => setTimeout(r, 1100));
    const [w, h] = size;
    let hash = 0;
    for (const c of file.name + file.size) hash = (hash * 31 + c.charCodeAt(0)) >>> 0;
    const defecto = hash % 2 === 0;
    const base = { mode: "b", image_size: [w, h], inference_ms: +(40 + (hash % 90) / 10).toFixed(1) };
    if (!defecto) {
      return Object.assign({ verdict: "OK", confidence: +(0.88 + (hash % 10) / 100).toFixed(3), detections: [] }, base);
    }
    const bw = Math.round(w * 0.14), bh = Math.round(h * 0.2);
    const bx = Math.round(w * (0.3 + (hash % 40) / 100)), by = Math.round(h * (0.3 + (hash % 20) / 100));
    const score = +(0.72 + (hash % 25) / 100).toFixed(3);
    return Object.assign({ verdict: "DEFECTO", confidence: score, detections: [{ bbox: [bx, by, bw, bh], score }] }, base);
  }
};
