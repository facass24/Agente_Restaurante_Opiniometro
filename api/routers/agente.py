"""Router del agente gestor de reputación del restaurante."""

from fastapi import APIRouter, Depends

from agente.agente import AgenteResenas
from agente.esquemas import EstadoAgenteResponse, RespuestaAgente, SolicitudAgente
from api.dependencies import obtener_agente

router = APIRouter(prefix="/agente", tags=["Agente de reseñas"])


@router.get(
    "/estado",
    response_model=EstadoAgenteResponse,
    summary="Consultar estado del agente",
    description="Verifica que el agente fue creado y si el proveedor del LLM está configurado.",
)
def consultar_estado(
    agente: AgenteResenas = Depends(obtener_agente),
) -> EstadoAgenteResponse:
    return agente.estado()


@router.post(
    "/mensaje",
    response_model=RespuestaAgente,
    summary="Enviar un mensaje al agente",
    description=(
        "El agente decide la ruta: atender una reseña, pedir información adicional "
        "o rechazar una solicitud fuera de su alcance."
    ),
)
def enviar_mensaje(
    solicitud: SolicitudAgente,
    agente: AgenteResenas = Depends(obtener_agente),
) -> RespuestaAgente:
    return agente.atender(solicitud.mensaje)