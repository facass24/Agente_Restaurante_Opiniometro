"""Cliente para la API nativa de Gemini (generateContent).

Reutiliza la caché, el reintento con espera y los contadores de ClienteLLM;
solo cambia lo que depende del proveedor: la URL, la petición y la respuesta.
"""

from typing import List

import httpx

from agente.cliente_llm import ClienteLLM
from agente.esquemas import ErrorLLM, Mensaje, RespuestaLLM

URL_BASE_GEMINI = "https://generativelanguage.googleapis.com/v1beta/models"


class ClienteGemini(ClienteLLM):
    def _resolver_url(self) -> str:
        return self.url or f"{URL_BASE_GEMINI}/{self.modelo}:generateContent"

    def _enviar(
        self, mensajes: List[Mensaje], max_tokens: int, temperatura: float
    ) -> httpx.Response:
        # Los mensajes "system" van aparte; "assistant" se llama "model" en Gemini.
        sistema = "\n\n".join(m.contenido for m in mensajes if m.rol == "system")
        contenido = [
            {"role": "model" if m.rol == "assistant" else "user", "parts": [{"text": m.contenido}]}
            for m in mensajes
            if m.rol != "system"
        ]
        cuerpo = {
            "contents": contenido,
            "generationConfig": {"maxOutputTokens": max_tokens, "temperature": temperatura},
        }
        if sistema:
            cuerpo["systemInstruction"] = {"parts": [{"text": sistema}]}
        cabeceras = {"x-goog-api-key": self.api_key}
        with httpx.Client(transport=self.transporte, timeout=self.timeout) as cliente:
            return cliente.post(self._resolver_url(), json=cuerpo, headers=cabeceras)

    def _interpretar(self, respuesta_http: httpx.Response) -> RespuestaLLM:
        try:
            datos = respuesta_http.json()
            partes = datos["candidates"][0]["content"]["parts"]
            texto = "".join(parte.get("text", "") for parte in partes)
            uso = datos.get("usageMetadata", {})
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            raise ErrorLLM("La respuesta del proveedor no tiene el formato esperado.")
        return RespuestaLLM(
            texto=texto,
            modelo=self.modelo,
            proveedor=self.proveedor,
            tokens_entrada=int(uso.get("promptTokenCount", 0)),
            tokens_salida=int(uso.get("candidatesTokenCount", 0)),
        )