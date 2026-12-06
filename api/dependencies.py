"""Inyección de dependencias para los routers de FastAPI."""

from fastapi import Request
from agente.agente import AgenteResenas
from api.service import ServicioPrediccion
from agente.aprobacion import ServicioAprobacion


def obtener_servicio_prediccion(request: Request) -> ServicioPrediccion:
    """Extrae la instancia compartida de ServicioPrediccion del estado de la aplicación."""
    return request.app.state.servicio


def obtener_agente(request: Request) -> AgenteResenas:
    """Extrae la instancia compartida del agente del estado de la aplicación."""
    return request.app.state.agente


def obtener_aprobacion(request: Request) -> ServicioAprobacion:
    """El servicio de aprobación humana que usa el agente."""
    return request.app.state.agente.aprobacion