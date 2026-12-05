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
    contacto_configurado: bool = Field(
        ..., description="Hay un canal de contacto (RESTAURANTE_CONTACTO) para las quejas urgentes."
    )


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
    borrador: Optional["BorradorRespuesta"] = None


# ---------- Cadena de redacción (Fase 5) ----------
class QuejaExtraida(BaseModel):
    """Lo que el primer eslabón entiende de la reseña."""

    motivo_principal: str
    hechos: List[str] = Field(default_factory=list)  # solo hechos que la reseña menciona
    pide_cliente: str = ""  # lo que el cliente pide o espera, si lo dice
    degradada: bool = False  # True si falló la extracción y se usó la reseña tal cual


class Problema(BaseModel):
    """Una regla de redacción que el borrador incumple."""

    regla: str
    detalle: str
    origen: Literal["codigo", "llm"]
    # Los bloqueantes provocan la reescritura; los avisos solo se muestran a la persona.
    gravedad: Literal["bloqueante", "aviso"] = "bloqueante"


class ResultadoVerificacion(BaseModel):
    aprobado: bool
    problemas: List[Problema] = Field(default_factory=list)
    incompleta: bool = False  # el modelo ligero no pudo revisar: solo hubo revisión por código


class BorradorRespuesta(BaseModel):
    """Borrador de respuesta al cliente. Se guarda tal cual para la aprobación humana (Fase 6)."""

    id: str
    texto: str
    estado: Literal["sin_observaciones", "con_observaciones"]
    urgente: bool = False
    verificacion: ResultadoVerificacion
    intentos: int = 1  # 1 = salió a la primera; 2 = hubo una reescritura


RespuestaAgente.model_rebuild()
