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
# Opcional: URL completa del endpoint del principal, si el proveedor no está en cliente_llm.py.
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "")
# Modelo ligero (router, triage, verificación). Si está vacío se usa el principal.
LLM_MODEL_LIGERO = os.getenv("LLM_MODEL_LIGERO", "")
# Respaldo: entra si el principal falla (límite alcanzado, proveedor caído...).
LLM_FALLBACK_PROVIDER = os.getenv("LLM_FALLBACK_PROVIDER", "")
LLM_FALLBACK_API_KEY = os.getenv("LLM_FALLBACK_API_KEY", "")
LLM_FALLBACK_MODEL = os.getenv("LLM_FALLBACK_MODEL", "")


# Datos del restaurante que usan los borradores de respuesta.
RESTAURANTE_NOMBRE = os.getenv("RESTAURANTE_NOMBRE", "el restaurante")
# Canal directo (teléfono o correo) que se ofrece en quejas de higiene o salud.
RESTAURANTE_CONTACTO = os.getenv("RESTAURANTE_CONTACTO", "")


# Topes por solicitud (propuestas; se pueden ajustar desde el .env).
MAX_RESENAS_POR_SOLICITUD = int(os.getenv("AGENTE_MAX_RESENAS", "10"))
MAX_LLAMADAS_LLM = int(os.getenv("AGENTE_MAX_LLAMADAS_LLM", "8"))
MAX_LLAMADAS_HERRAMIENTAS = int(os.getenv("AGENTE_MAX_LLAMADAS_HERRAMIENTAS", "6"))
MAX_TOKENS_SALIDA = int(os.getenv("AGENTE_MAX_TOKENS_SALIDA", "1000"))

def llm_configurado() -> bool:
    """Indica si hay proveedor, llave y modelo definidos."""
    return bool(LLM_PROVIDER and LLM_API_KEY and LLM_MODEL)


def respaldo_configurado() -> bool:
    """Indica si hay un proveedor de respaldo completo."""
    return bool(LLM_FALLBACK_PROVIDER and LLM_FALLBACK_API_KEY and LLM_FALLBACK_MODEL)


def contacto_configurado() -> bool:
    """Indica si hay un canal de contacto para las quejas de higiene o salud."""
    return bool(RESTAURANTE_CONTACTO.strip())