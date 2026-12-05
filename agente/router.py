"""Router del agente (patrón Router): el LLM decide qué ruta seguir según la solicitud."""

import json
from typing import Optional

from pydantic import ValidationError

from agente.esquemas import ClienteBase, DecisionRouter, Mensaje
from agente.prompts import PROMPT_ROUTER

UMBRAL_CONFIANZA = 0.6
# Los modelos gpt-oss razonan antes de responder: con pocos tokens la respuesta puede quedar cortada.
MAX_TOKENS_ROUTER = 400


def _normalizar(texto: str) -> str:
    """Minúsculas y espacios simples, para comparar sin importar saltos de línea ni mayúsculas."""
    return " ".join(texto.split()).casefold()


def _extraer_json(texto: str) -> Optional[dict]:
    """Saca el primer objeto JSON del texto, aunque venga envuelto en ```json ... ```."""
    inicio, fin = texto.find("{"), texto.rfind("}")
    if inicio == -1 or fin <= inicio:
        return None
    try:
        datos = json.loads(texto[inicio : fin + 1])
    except ValueError:
        return None
    return datos if isinstance(datos, dict) else None


class Router:
    """Decide la intención de un mensaje. Los errores del LLM (ErrorLLM) se dejan subir."""

    def __init__(self, cliente: ClienteBase, umbral: float = UMBRAL_CONFIANZA) -> None:
        self.cliente = cliente
        self.umbral = umbral

    def decidir(self, mensaje: str) -> DecisionRouter:
        # Regla previa sin LLM: un mensaje vacío no gasta ninguna llamada.
        if not mensaje or not mensaje.strip():
            return DecisionRouter(
                intencion="incompleta", confianza=1.0, motivo="Mensaje vacío (sin consultar al modelo)."
            )

        respuesta = self.cliente.completar(
            [Mensaje(rol="system", contenido=PROMPT_ROUTER), Mensaje(rol="user", contenido=mensaje)],
            max_tokens=MAX_TOKENS_ROUTER,
            temperatura=0.0,
        )

        decision = self._interpretar(respuesta.texto)
        if decision is None:
            return DecisionRouter(
                intencion="incompleta", confianza=0.0, motivo="La respuesta del modelo no se pudo leer."
            )
        return self._aplicar_reglas(decision, mensaje)

    def _interpretar(self, texto: str) -> Optional[DecisionRouter]:
        datos = _extraer_json(texto)
        if datos is None:
            return None
        try:
            return DecisionRouter.model_validate(datos)
        except ValidationError:
            return None

    def _aplicar_reglas(self, decision: DecisionRouter, mensaje: str) -> DecisionRouter:
        # 1. Confianza baja: mejor pedir una aclaración que arriesgarse.
        if decision.confianza < self.umbral:
            return DecisionRouter(
                intencion="incompleta",
                confianza=decision.confianza,
                motivo=f"Confianza baja ({decision.confianza:.2f}): {decision.motivo}",
            )

        # 2. La reseña extraída debe aparecer tal cual en el mensaje: el LLM no puede inventarla.
        if decision.intencion == "atender_resena":
            resena = (decision.texto_resena or "").strip()
            if not resena or _normalizar(resena) not in _normalizar(mensaje):
                return DecisionRouter(
                    intencion="incompleta",
                    confianza=decision.confianza,
                    motivo="No se encontró el texto de la reseña dentro del mensaje.",
                )
            return decision.model_copy(update={"texto_resena": resena})

        return decision.model_copy(update={"texto_resena": None})