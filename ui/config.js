// Valores por defecto de la interfaz. NO pongas contraseñas aquí: se escriben en el botón "Conexión".
window.PC12_CONFIG = {
  // "mock": respuestas simuladas (sirve para ensayar sin servicio). "real": llama a POST /predict.
  mode: "mock",
  // URL base del servicio (el túnel). Vacío = el mismo servidor que sirve esta página.
  apiUrl: "",
  // Dónde están las fotos de prueba, relativo a ui/index.html (requiere servir desde la raíz del repo).
  samplesBase: "../samples/",
  samples: [
    { file: "sample_01_ok.jpg", label: "Muestra OK" },
    { file: "sample_02_defecto_mal_inyectado.jpg", label: "Mal inyectado" },
    { file: "sample_03_defecto_mal_desbarbado.jpg", label: "Mal desbarbado" },
    { file: "sample_04_caso_falla_ok.jpg", label: "Caso de falla" }
  ]
};
