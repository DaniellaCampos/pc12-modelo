"""Configuración del servicio, leída de variables de entorno (ver .env.example)."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    usuario: str
    password: str
    backend: str
    modelo_nombre: str
    modelo_version: str
    cors_origins: list[str]
    max_mb: int


def cargar_config() -> Config:
    password = os.getenv("API_PASSWORD", "")
    if not password:
        raise RuntimeError("Falta API_PASSWORD. Copia .env.example a .env y define una contraseña.")

    backend = os.getenv("MODELO_BACKEND", "prueba")
    if backend not in ("prueba", "real"):
        raise RuntimeError("MODELO_BACKEND debe ser 'prueba' o 'real'.")

    es_prueba = backend == "prueba"
    return Config(
        usuario=os.getenv("API_USER", "imacasa"),
        password=password,
        backend=backend,
        # El modelo de prueba nunca se anuncia con el nombre del modelo real.
        modelo_nombre="modelo-de-prueba" if es_prueba else os.getenv("MODELO_NOMBRE", "PatchCore"),
        modelo_version="0.0.0" if es_prueba else os.getenv("MODELO_VERSION", "sin-version"),
        cors_origins=[o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()],
        max_mb=int(os.getenv("MAX_MB", "15")),
    )
