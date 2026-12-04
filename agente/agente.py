"""Clase principal del agente."""

from agente.config import llm_configurado
from agente.esquemas import EstadoAgenteResponse
from agente.herramientas import HerramientaPredecir
from api.service import ServicioPrediccion


class AgenteResenas:
    """Gestor de reputación del restaurante."""

    VERSION = "0.2.0"

    def __init__(self, servicio: ServicioPrediccion) -> None:
        self.servicio = servicio
        herramientas = [HerramientaPredecir(servicio)]
        self.herramientas = {h.nombre: h for h in herramientas}

    def estado(self) -> EstadoAgenteResponse:
        return EstadoAgenteResponse(
            disponible=True,
            llm_configurado=llm_configurado(),
            herramientas=list(self.herramientas),
            version=self.VERSION,
        )