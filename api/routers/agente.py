"""Router del agente gestor de reputación del restaurante."""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException

from agente.agente import AgenteResenas
from agente.aprobacion import ServicioAprobacion
from agente.errores import (
    ErrorAgente,
    ErrorBorradorNoEncontrado,
    ErrorBorradorYaDecidido,
    ErrorConfirmacionRequerida,
    ErrorValidacion,
)
from agente.esquemas import (
    BorradorGuardado,
    DecisionHumana,
    EstadoAgenteResponse,
    EstadoBorrador,
    RespuestaAgente,
    ResultadoVerificacionEdicion,
    SolicitudAgente,
    VerificarTextoRequest,
)
from agente.registro import Ejecucion
from api.dependencies import obtener_agente, obtener_aprobacion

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


def _http(error: ErrorAgente) -> HTTPException:
    """Traduce un error del agente al código HTTP que corresponde."""
    if isinstance(error, ErrorBorradorNoEncontrado):
        return HTTPException(status_code=404, detail=error.mensaje)
    if isinstance(error, ErrorBorradorYaDecidido):
        return HTTPException(status_code=409, detail=error.mensaje)
    if isinstance(error, (ErrorValidacion, ErrorConfirmacionRequerida)):
        return HTTPException(status_code=422, detail=error.mensaje)
    return HTTPException(status_code=400, detail=error.mensaje)


@router.get(
    "/borradores",
    response_model=List[BorradorGuardado],
    summary="Listar borradores",
    description="Los urgentes primero y, dentro de cada grupo, los más antiguos primero.",
)
def listar_borradores(
    estado: Optional[EstadoBorrador] = None,
    aprobacion: ServicioAprobacion = Depends(obtener_aprobacion),
) -> List[BorradorGuardado]:
    return aprobacion.listar(estado)


@router.get(
    "/borradores/{borrador_id}",
    response_model=BorradorGuardado,
    summary="Consultar un borrador",
)
def consultar_borrador(
    borrador_id: str, aprobacion: ServicioAprobacion = Depends(obtener_aprobacion)
) -> BorradorGuardado:
    try:
        return aprobacion.obtener(borrador_id)
    except ErrorAgente as error:
        raise _http(error)


@router.post(
    "/borradores/{borrador_id}/verificar",
    response_model=ResultadoVerificacionEdicion,
    summary="Revisar un texto editado",
    description="Observaciones de un texto editado, sin guardarlo y sin usar el modelo de lenguaje.",
)
def verificar_texto(
    borrador_id: str,
    cuerpo: VerificarTextoRequest,
    aprobacion: ServicioAprobacion = Depends(obtener_aprobacion),
) -> ResultadoVerificacionEdicion:
    try:
        return aprobacion.verificar_texto(borrador_id, cuerpo.texto)
    except ErrorAgente as error:
        raise _http(error)


@router.post(
    "/borradores/{borrador_id}/decision",
    response_model=BorradorGuardado,
    summary="Aprobar, editar o rechazar un borrador",
    description=(
        "Human in the loop. Al aprobar o editar se hace una publicación SIMULADA (no se envía nada). "
        "Los borradores urgentes o con observaciones exigen confirmo_observaciones = true."
    ),
)
def decidir_borrador(
    borrador_id: str,
    decision: DecisionHumana,
    aprobacion: ServicioAprobacion = Depends(obtener_aprobacion),
) -> BorradorGuardado:
    try:
        return aprobacion.decidir(borrador_id, decision)
    except ErrorAgente as error:
        raise _http(error)

@router.get(
    "/ejecuciones/{ejecucion_id}",
    response_model=Ejecucion,
    summary="Consultar la traza de una ejecución",
    description="La bitácora completa de una ejecución: ruta, herramientas, cadena, decisión humana...",
)
def consultar_ejecucion(
    ejecucion_id: str, agente: AgenteResenas = Depends(obtener_agente)
) -> Ejecucion:
    ejecucion = agente.bitacora.leer(ejecucion_id)
    if ejecucion is None:
        raise HTTPException(status_code=404, detail="No existe una ejecución con ese identificador.")
    return ejecucion