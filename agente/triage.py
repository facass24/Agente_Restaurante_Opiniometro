"""Triage de una reseña: tema(s) y urgencia. Reglas primero; el modelo ligero solo si hace falta."""

import json
from typing import List, Optional

from pydantic import BaseModel, Field, ValidationError

from agente.errores import ErrorAgente
from agente.esquemas import ClienteBase, ErrorLLM, Mensaje, ResultadoTriage
from agente.prompts import PROMPT_TRIAGE
from agente.temas import buscar_temas, ordenar_por_prioridad

MAX_TOKENS_TRIAGE = 400
TEMAS_VALIDOS = {"servicio", "trato_personal", "comida", "precio", "tiempo_espera", "higiene_salud", "otros"}


class _RespuestaTriageLLM(BaseModel):
    temas: List[str] = Field(..., min_length=1)
    urgente: bool = False
    motivo: str = ""


def _extraer_json(texto: str) -> Optional[dict]:
    inicio, fin = texto.find("{"), texto.rfind("}")
    if inicio == -1 or fin <= inicio:
        return None
    try:
        datos = json.loads(texto[inicio : fin + 1])
    except ValueError:
        return None
    return datos if isinstance(datos, dict) else None


class Triage:
    """Decide tema(s) y urgencia.

    - El barrido de urgencia (palabras de higiene o salud) se hace SIEMPRE, con código y sin cuota,
      también en reseñas que el clasificador marcó como positivas.
    - Ante la duda, urgente: las negaciones no se interpretan.
    - El modelo ligero solo se consulta si las reglas no encontraron ningún tema, y solo puede SUBIR la urgencia.
    - Si el modelo falla, el triage no bloquea: queda en "otros" y marcado como incompleto.
    """

    def __init__(self, cliente_ligero: Optional[ClienteBase] = None) -> None:
        self.cliente = cliente_ligero

    def evaluar(self, texto: str, negativa: bool) -> Optional[ResultadoTriage]:
        """Devuelve None si no hace falta triage (reseña positiva sin señales de urgencia)."""
        encontrados = buscar_temas(texto)
        urgente = "higiene_salud" in encontrados

        if not negativa:
            if not urgente:
                return None
            return ResultadoTriage(
                temas=["higiene_salud"],
                tema_principal="higiene_salud",
                urgencia="urgente",
                metodo="reglas",
                palabras_detectadas={"higiene_salud": encontrados["higiene_salud"]},
                motivo="Reseña positiva con palabras de higiene o salud: conviene revisarla.",
            )

        if encontrados:
            temas = ordenar_por_prioridad(encontrados)
            return ResultadoTriage(
                temas=temas,
                tema_principal=temas[0],
                urgencia="urgente" if urgente else "normal",
                metodo="reglas",
                palabras_detectadas=encontrados,
            )

        return self._consultar_modelo(texto)

    def _consultar_modelo(self, texto: str) -> ResultadoTriage:
        if self.cliente is None:
            return self._degradar("No hay modelo disponible para el triage.")
        try:
            respuesta = self.cliente.completar(
                [Mensaje(rol="system", contenido=PROMPT_TRIAGE), Mensaje(rol="user", contenido=texto)],
                max_tokens=MAX_TOKENS_TRIAGE,
                temperatura=0.0,
            )
        except (ErrorLLM, ErrorAgente) as error:  # fallo del proveedor o tope alcanzado
            return self._degradar(f"Falló la consulta al modelo: {error}")

        datos = _extraer_json(respuesta.texto)
        try:
            leido = _RespuestaTriageLLM.model_validate(datos or {})
        except ValidationError:
            return self._degradar("La respuesta del modelo no se pudo leer.")

        temas_modelo = [t for t in leido.temas if t in TEMAS_VALIDOS]
        if not temas_modelo:
            return self._degradar("El modelo no devolvió temas válidos.")

        urgente = leido.urgente or "higiene_salud" in temas_modelo
        if urgente and "higiene_salud" not in temas_modelo:
            temas_modelo.append("higiene_salud")
        temas = ordenar_por_prioridad(dict.fromkeys(temas_modelo))
        return ResultadoTriage(
            temas=temas,
            tema_principal=temas[0],
            urgencia="urgente" if urgente else "normal",
            metodo="llm",
            motivo=leido.motivo,
        )

    @staticmethod
    def _degradar(motivo: str) -> ResultadoTriage:
        return ResultadoTriage(
            temas=["otros"],
            tema_principal="otros",
            urgencia="normal",
            metodo="degradado",
            triage_incompleto=True,
            motivo=motivo,
        )