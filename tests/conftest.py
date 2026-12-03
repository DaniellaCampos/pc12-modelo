import os

# Se definen antes de importar la app, que lee la configuración al cargar.
os.environ["API_USER"] = "usuario-pruebas"
os.environ["API_PASSWORD"] = "solo-para-pytest"
os.environ["MODELO_BACKEND"] = "prueba"
os.environ["CORS_ORIGINS"] = "http://localhost:5500"
os.environ["MAX_MB"] = "15"
