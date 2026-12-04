"""Configuración del agente: lee el .env y define rutas y variables del LLM."""

import os

from dotenv import load_dotenv

from src.config import BASE_DIR, ARTIFACTS_DIR

# Si no existe el .env, load_dotenv simplemente no hace nada (no lanza error).
load_dotenv(BASE_DIR / ".env")

# Carpeta de la bitácora y la caché del agente (dentro de artifacts/, que ya se ignora en Git).
AGENTE_DIR = ARTIFACTS_DIR / "agente"
AGENTE_DIR.mkdir(parents=True, exist_ok=True)

# Datos del proveedor del LLM (se llenan en el paso 0.3).
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "")
# Opcional: URL completa del endpoint, si el proveedor no está en la lista de cliente_llm.py.
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "")

# Topes por solicitud (propuestas; se pueden ajustar desde el .env).
MAX_RESENAS_POR_SOLICITUD = int(os.getenv("AGENTE_MAX_RESENAS", "10"))
MAX_LLAMADAS_LLM = int(os.getenv("AGENTE_MAX_LLAMADAS_LLM", "8"))
MAX_LLAMADAS_HERRAMIENTAS = int(os.getenv("AGENTE_MAX_LLAMADAS_HERRAMIENTAS", "6"))
MAX_TOKENS_SALIDA = int(os.getenv("AGENTE_MAX_TOKENS_SALIDA", "500"))

def llm_configurado() -> bool:
    """Indica si hay proveedor, llave y modelo definidos."""
    return bool(LLM_PROVIDER and LLM_API_KEY and LLM_MODEL)
