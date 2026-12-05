"""Modelos Pydantic y contrato común de los clientes LLM del agente."""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Literal, Optional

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


Intencion = Literal["atender_resena", "incompleta", "fuera_de_alcance"]


class DecisionRouter(BaseModel):
    """Lo que decide el router sobre una solicitud."""

    intencion: Intencion
    confianza: float = Field(..., ge=0.0, le=1.0)
    motivo: str = ""
    texto_resena: Optional[str] = None  # solo si la intención es atender_resena


class SolicitudAgente(BaseModel):
    """Lo que el usuario le manda al agente."""

    mensaje: str = Field(..., max_length=6000, description="Mensaje libre del usuario.")


Tema = Literal[
    "servicio", "trato_personal", "comida", "precio", "tiempo_espera", "higiene_salud", "otros"
]
Urgencia = Literal["urgente", "normal"]
MetodoTriage = Literal["reglas", "llm", "degradado"]


class ResultadoTriage(BaseModel):
    """Tema(s) y urgencia de una reseña."""

    temas: List[Tema]
    tema_principal: Tema
    urgencia: Urgencia
    metodo: MetodoTriage
    palabras_detectadas: Dict[str, List[str]] = Field(default_factory=dict)
    triage_incompleto: bool = False  # True si el modelo falló y el tema es un valor por defecto
    motivo: str = ""

class RespuestaAgente(BaseModel):
    """Lo que el agente le devuelve al usuario."""

    ejecucion_id: str
    exito: bool = True
    ruta: Optional[Intencion] = None  # None si falló antes de decidir la ruta
    mensaje: str
    requiere_informacion: bool = False
    clasificacion: Optional[Dict[str, Any]] = None

    triage: Optional[ResultadoTriage] = None