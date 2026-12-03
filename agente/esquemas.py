"""Modelos Pydantic de entrada y salida del agente."""

from typing import List

from pydantic import BaseModel, Field


class EstadoAgenteResponse(BaseModel):
    """Estado de disponibilidad del agente."""

    disponible: bool = Field(..., description="El agente fue creado y está listo.")
    llm_configurado: bool = Field(..., description="Hay proveedor, llave y modelo definidos.")
    herramientas: List[str] = Field(..., description="Herramientas registradas en el agente.")
    version: str = Field(..., description="Versión del agente.")
