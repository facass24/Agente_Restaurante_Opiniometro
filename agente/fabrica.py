"""Construye los clientes LLM por rol y el envoltorio de respaldo automático."""

from typing import List, Optional

from agente import config
from agente.cliente_gemini import ClienteGemini
from agente.cliente_llm import ClienteLLM
from agente.esquemas import ClienteBase, ErrorLLM, Mensaje, RespuestaLLM
from agente.registro import Bitacora, Ejecucion

ROLES = ("principal", "ligero")


class ClienteConRespaldo(ClienteBase):
    """Usa el cliente principal; si falla con ErrorLLM, pasa al respaldo."""

    def __init__(
        self,
        principal: ClienteBase,
        respaldo: Optional[ClienteBase] = None,
        bitacora: Optional[Bitacora] = None,
        ejecucion: Optional[Ejecucion] = None,
    ) -> None:
        self.principal = principal
        self.respaldo = respaldo
        self.bitacora = bitacora
        self.ejecucion = ejecucion
        self.usos_respaldo = 0

    def completar(
        self,
        mensajes: List[Mensaje],
        max_tokens: int = 500,
        temperatura: float = 0.2,
    ) -> RespuestaLLM:
        try:
            return self.principal.completar(mensajes, max_tokens, temperatura)
        except ErrorLLM as error:
            if self.respaldo is None:
                raise
            self.usos_respaldo += 1
            if self.bitacora is not None and self.ejecucion is not None:
                self.bitacora.registrar(
                    self.ejecucion,
                    "respaldo",
                    "completar",
                    argumentos={"motivo": error.mensaje},
                )
            return self.respaldo.completar(mensajes, max_tokens, temperatura)


def construir_cliente(proveedor: str, api_key: str, modelo: str, **extra) -> ClienteLLM:
    """Elige la clase según el proveedor. Crearlo nunca falla por falta de llave."""
    clase = ClienteGemini if proveedor.lower() == "gemini" else ClienteLLM
    return clase(proveedor=proveedor, api_key=api_key, modelo=modelo, **extra)


def crear_cliente(
    rol: str = "principal",
    bitacora: Optional[Bitacora] = None,
    ejecucion: Optional[Ejecucion] = None,
) -> ClienteBase:
    """Cliente listo para usar según el rol ('principal' o 'ligero'), con respaldo si hay."""
    if rol not in ROLES:
        raise ValueError(f"Rol desconocido: {rol!r}. Usa uno de {ROLES}.")

    hay_respaldo = config.respaldo_configurado()
    modelo = config.LLM_MODEL
    if rol == "ligero" and config.LLM_MODEL_LIGERO:
        modelo = config.LLM_MODEL_LIGERO

    # Con respaldo disponible conviene rendirse antes: menos espera antes de cambiar.
    intentos = 2 if hay_respaldo else 4
    principal = construir_cliente(
        config.LLM_PROVIDER,
        config.LLM_API_KEY,
        modelo,
        url=config.LLM_BASE_URL,
        max_intentos=intentos,
    )
    if not hay_respaldo:
        return principal

    respaldo = construir_cliente(
        config.LLM_FALLBACK_PROVIDER, config.LLM_FALLBACK_API_KEY, config.LLM_FALLBACK_MODEL
    )
    return ClienteConRespaldo(principal, respaldo, bitacora, ejecucion)