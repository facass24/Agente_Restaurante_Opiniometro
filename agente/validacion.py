"""Validación de las entradas del usuario antes de que lleguen a una herramienta."""

from typing import List

from pydantic import ValidationError

from agente import config
from agente.errores import ErrorValidacion
from api.schemas import ReseñaRequest


def validar_resena(texto: object) -> str:
    """Valida una reseña con las mismas reglas que la API (vacía, corta, larga, sin letras)."""
    if not isinstance(texto, str):
        raise ErrorValidacion("La reseña debe ser un texto.")
    try:
        return ReseñaRequest(texto=texto).texto
    except ValidationError as error:
        mensaje = error.errors()[0]["msg"].replace("Value error, ", "")
        raise ErrorValidacion(mensaje) from None


def validar_lote(textos: object) -> List[str]:
    """Valida una lista de reseñas: no vacía, dentro del tope y cada una válida."""
    if not isinstance(textos, list) or not textos:
        raise ErrorValidacion("Necesito al menos una reseña para trabajar.")
    if len(textos) > config.MAX_RESENAS_POR_SOLICITUD:
        raise ErrorValidacion(
            f"Son demasiadas reseñas: el máximo por solicitud es {config.MAX_RESENAS_POR_SOLICITUD}."
        )
    return [validar_resena(texto) for texto in textos]