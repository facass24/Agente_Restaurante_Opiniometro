"""Modelos Pydantic y contrato común de los clientes LLM del agente."""

from abc import ABC, abstractmethod
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class EstadoAgenteResponse(BaseModel):
    """Estado de disponibilidad del agente."""

    disponible: bool = Field(..., description="El agente fue creado y está listo.")
    llm_configurado: bool = Field(..., description="Hay proveedor, llave y modelo definidos.")
    herramientas: List[str] = Field(..., description="Herramientas registradas en el agente.")
    version: str = Field(..., description="Versión del agente.")


class Mensaje(BaseModel):
    """Un mensaje de la conversación con el LLM."""

    rol: Literal["system", "user", "assistant"]
    contenido: str


class RespuestaLLM(BaseModel):
    """Respuesta de un cliente LLM (real o simulado)."""

    texto: str
    modelo: str
    proveedor: str = ""
    desde_cache: bool = False
    tokens_entrada: int = 0
    tokens_salida: int = 0


class ErrorLLM(Exception):
    """Único tipo de fallo que el agente debe atrapar al hablar con un LLM."""

    def __init__(
        self,
        mensaje: str,
        reintentable: bool = False,
        codigo_http: Optional[int] = None,
    ) -> None:
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.reintentable = reintentable
        self.codigo_http = codigo_http  # código HTTP del proveedor, si lo hubo


class ClienteBase(ABC):
    """Contrato que cumplen el cliente real y el simulado."""

    @abstractmethod
    def completar(
        self,
        mensajes: List[Mensaje],
        max_tokens: int = 500,
        temperatura: float = 0.2,
    ) -> RespuestaLLM:
        """Envía los mensajes al LLM y devuelve su respuesta."""