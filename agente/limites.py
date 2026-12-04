"""Control de topes por ejecución y cliente LLM que los hace cumplir."""

from typing import List, Optional

from agente import config
from agente.errores import ErrorLimite
from agente.esquemas import ClienteBase, Mensaje, RespuestaLLM
from agente.registro import Bitacora, Ejecucion


class ControlLimites:
    """Contadores de una sola ejecución. Se crea uno nuevo por cada solicitud."""

    def __init__(
        self,
        max_resenas: int = config.MAX_RESENAS_POR_SOLICITUD,
        max_llamadas_llm: int = config.MAX_LLAMADAS_LLM,
        max_llamadas_herramientas: int = config.MAX_LLAMADAS_HERRAMIENTAS,
        max_tokens_salida: int = config.MAX_TOKENS_SALIDA,
    ) -> None:
        self.max_resenas = max_resenas
        self.max_llamadas_llm = max_llamadas_llm
        self.max_llamadas_herramientas = max_llamadas_herramientas
        self.max_tokens_salida = max_tokens_salida
        self.resenas = 0
        self.llamadas_llm = 0
        self.llamadas_herramientas = 0

    def consumir_resena(self) -> None:
        if self.resenas >= self.max_resenas:
            raise ErrorLimite(f"Se alcanzó el máximo de {self.max_resenas} reseñas por solicitud.")
        self.resenas += 1

    def consumir_llm(self) -> None:
        if self.llamadas_llm >= self.max_llamadas_llm:
            raise ErrorLimite(
                f"Se alcanzó el máximo de {self.max_llamadas_llm} llamadas al modelo de lenguaje."
            )
        self.llamadas_llm += 1

    def consumir_herramienta(self) -> None:
        if self.llamadas_herramientas >= self.max_llamadas_herramientas:
            raise ErrorLimite(
                f"Se alcanzó el máximo de {self.max_llamadas_herramientas} llamadas a herramientas."
            )
        self.llamadas_herramientas += 1

    def resumen(self) -> dict:
        return {
            "resenas": f"{self.resenas}/{self.max_resenas}",
            "llamadas_llm": f"{self.llamadas_llm}/{self.max_llamadas_llm}",
            "llamadas_herramientas": f"{self.llamadas_herramientas}/{self.max_llamadas_herramientas}",
        }


class ClienteConLimites(ClienteBase):
    """Envuelve a cualquier cliente LLM: cuenta llamadas, recorta tokens y registra."""

    def __init__(
        self,
        cliente: ClienteBase,
        limites: ControlLimites,
        bitacora: Optional[Bitacora] = None,
        ejecucion: Optional[Ejecucion] = None,
    ) -> None:
        self.cliente = cliente
        self.limites = limites
        self.bitacora = bitacora
        self.ejecucion = ejecucion

    def completar(
        self,
        mensajes: List[Mensaje],
        max_tokens: int = 500,
        temperatura: float = 0.2,
    ) -> RespuestaLLM:
        self.limites.consumir_llm()
        max_tokens = min(max_tokens, self.limites.max_tokens_salida)
        try:
            respuesta = self.cliente.completar(mensajes, max_tokens, temperatura)
        except Exception as error:
            self._registrar(
                "error", {"mensajes": len(mensajes), "max_tokens": max_tokens}, str(error)
            )
            raise
        self._registrar(
            "llm",
            {"mensajes": len(mensajes), "max_tokens": max_tokens},
            {
                "proveedor": respuesta.proveedor,
                "modelo": respuesta.modelo,
                "desde_cache": respuesta.desde_cache,
                "tokens_entrada": respuesta.tokens_entrada,
                "tokens_salida": respuesta.tokens_salida,
            },
        )
        return respuesta

    def _registrar(self, tipo: str, argumentos: dict, resultado) -> None:
        if self.bitacora is not None and self.ejecucion is not None:
            self.bitacora.registrar(
                self.ejecucion, tipo, "completar", argumentos=argumentos, resultado=resultado
            )