"""Clase principal del agente. Por ahora solo expone su estado."""

from agente.config import llm_configurado
from agente.esquemas import EstadoAgenteResponse
from api.service import ServicioPrediccion


class AgenteResenas:
    """Gestor de reputación del restaurante (esqueleto inicial)."""

    VERSION = "0.1.0"

    def __init__(self, servicio: ServicioPrediccion) -> None:
        self.servicio = servicio

    def estado(self) -> EstadoAgenteResponse:
        return EstadoAgenteResponse(
            disponible=True,
            llm_configurado=llm_configurado(),
            herramientas=[],
            version=self.VERSION,
        )
