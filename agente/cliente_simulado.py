"""Cliente LLM simulado: respuestas guionizadas para probar sin red ni cuota."""

from typing import Dict, List, Optional

from agente.esquemas import ClienteBase, ErrorLLM, Mensaje, RespuestaLLM


class ClienteSimulado(ClienteBase):
    """Devuelve las respuestas de un guion, en orden.

    - guion: textos que devolverá, uno por llamada exitosa.
    - errores: {número de llamada (desde 1): ErrorLLM} para forzar fallos.
      Una llamada que falla no consume una respuesta del guion.
    """

    def __init__(
        self,
        guion: Optional[List[str]] = None,
        errores: Optional[Dict[int, ErrorLLM]] = None,
        modelo: str = "simulado",
    ) -> None:
        self.guion: List[str] = list(guion or [])
        self.errores: Dict[int, ErrorLLM] = dict(errores or {})
        self.modelo = modelo
        self.llamadas: List[List[Mensaje]] = []
        self.total_llamadas = 0

    def completar(
        self,
        mensajes: List[Mensaje],
        max_tokens: int = 500,
        temperatura: float = 0.2,
    ) -> RespuestaLLM:
        self.total_llamadas += 1
        self.llamadas.append(list(mensajes))

        if self.total_llamadas in self.errores:
            raise self.errores[self.total_llamadas]
        if not self.guion:
            raise ErrorLLM("El guion del cliente simulado se agotó.")

        return RespuestaLLM(texto=self.guion.pop(0), modelo=self.modelo, proveedor="simulado")