"""Construye los clientes LLM por rol y el envoltorio de respaldo automático."""

from typing import List, Optional

from agente import config
from agente.cliente_gemini import ClienteGemini
from agente.cliente_llm import ClienteLLM
from agente.esquemas import ClienteBase, ErrorLLM, Mensaje, RespuestaLLM
from agente.limites import ClienteConLimites, ControlLimites
from agente.registro import Bitacora, Ejecucion

ROLES = ("principal", "ligero")

# Errores HTTP que indican un problema del proveedor o de su configuración
# (llave inválida, sin permiso, modelo inexistente): el respaldo sí puede ayudar.
CODIGOS_DE_PROVEEDOR = {401, 403, 404}

# Si el principal pide esperar más que esto, se cede al respaldo (segundos).
ESPERA_ACEPTABLE_CON_RESPALDO = 5.0


def debe_usar_respaldo(error: ErrorLLM) -> bool:
    """Decide si un fallo justifica cambiar de proveedor.

    Sí: límite alcanzado, proveedor caído o lento, falta de llave, llave o modelo
    rechazados, respuesta ilegible. No: errores de la propia solicitud (por ejemplo
    HTTP 400 o 413), porque el respaldo fallaría igual y gastaría cuota.
    """
    if error.reintentable:
        return True
    if error.codigo_http is None:
        return True
    return error.codigo_http in CODIGOS_DE_PROVEEDOR


class ClienteConRespaldo(ClienteBase):
    """Usa el cliente principal; si falla por motivos del proveedor, pasa al respaldo."""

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
            if self.respaldo is None or not debe_usar_respaldo(error):
                raise
            self.usos_respaldo += 1
            if self.bitacora is not None and self.ejecucion is not None:
                self.bitacora.registrar(
                    self.ejecucion,
                    "respaldo",
                    "completar",
                    argumentos={
                        "motivo": error.mensaje,
                        "de": getattr(self.principal, "modelo", "?"),
                        "a": getattr(self.respaldo, "modelo", "?"),
                    },
                )
            return self.respaldo.completar(mensajes, max_tokens, temperatura)


def construir_cliente(proveedor: str, api_key: str, modelo: str, **extra) -> ClienteLLM:
    """Elige la clase según el proveedor. Crearlo nunca falla por falta de llave."""
    clase = ClienteGemini if proveedor.lower() == "gemini" else ClienteLLM
    return clase(proveedor=proveedor, api_key=api_key, modelo=modelo, **extra)


def crear_cliente(
    rol: str = "principal",
    limites: Optional[ControlLimites] = None,
    bitacora: Optional[Bitacora] = None,
    ejecucion: Optional[Ejecucion] = None,
) -> ClienteBase:
    """Cliente listo para usar según el rol ('principal' o 'ligero').

    - Con respaldo configurado, cambia solo si el fallo es del proveedor.
    - Con `limites`, cuenta las llamadas y recorta los tokens. Pasa el MISMO
      ControlLimites a los dos roles para que el tope cuente el total.
    """
    if rol not in ROLES:
        raise ValueError(f"Rol desconocido: {rol!r}. Usa uno de {ROLES}.")

    hay_respaldo = config.respaldo_configurado()
    modelo = config.LLM_MODEL
    if rol == "ligero" and config.LLM_MODEL_LIGERO:
        modelo = config.LLM_MODEL_LIGERO

    # Con respaldo disponible conviene rendirse antes: menos espera antes de cambiar.
    principal = construir_cliente(
        config.LLM_PROVIDER,
        config.LLM_API_KEY,
        modelo,
        url=config.LLM_BASE_URL,
        max_intentos=2 if hay_respaldo else 4,
        espera_aceptable=ESPERA_ACEPTABLE_CON_RESPALDO if hay_respaldo else None,
    )

    cliente: ClienteBase = principal
    if hay_respaldo:
        respaldo = construir_cliente(
            config.LLM_FALLBACK_PROVIDER, config.LLM_FALLBACK_API_KEY, config.LLM_FALLBACK_MODEL
        )
        cliente = ClienteConRespaldo(principal, respaldo, bitacora, ejecucion)

    if limites is not None:
        cliente = ClienteConLimites(cliente, limites, bitacora, ejecucion)
    return cliente