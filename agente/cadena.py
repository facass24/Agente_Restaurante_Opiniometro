"""Cadena de redacción (patrones Prompt chaining y Autocrítica).

Tres eslabones: extraer la queja, redactar la respuesta y verificarla. Si la
verificación encuentra problemas bloqueantes, el redactor reescribe UNA sola vez.
Nunca se pierde un borrador ya escrito: si algo falla después, se entrega
marcado "con_observaciones" para que la persona lo revise.
"""

import uuid
from typing import List, Optional

from pydantic import BaseModel, Field, ValidationError

from agente import config
from agente.errores import ErrorLimite
from agente.esquemas import (
    BorradorRespuesta,
    ClienteBase,
    ErrorLLM,
    Mensaje,
    Problema,
    QuejaExtraida,
    ResultadoVerificacion,
)
from agente.politicas import hay_bloqueantes, reglas_como_texto, revisar_borrador
from agente.prompts import PLANTILLA_REDACTAR, PLANTILLA_VERIFICAR, PROMPT_EXTRAER
from agente.registro import Bitacora, Ejecucion
from agente.router import _extraer_json

# Los modelos gpt-oss razonan antes de responder: con pocos tokens la respuesta puede quedar cortada.
MAX_TOKENS_EXTRAER = 500
MAX_TOKENS_REDACTAR = 600
MAX_TOKENS_VERIFICAR = 500


class _ItemProblema(BaseModel):
    regla: str
    detalle: str = ""


class _RespuestaVerificacion(BaseModel):
    cumple: bool
    problemas: List[_ItemProblema] = Field(default_factory=list)


def _delimitar(resena: str) -> str:
    """Encierra la reseña entre etiquetas. Quita las etiquetas del propio texto para que
    nadie pueda 'cerrar' la etiqueta y colar instrucciones."""
    limpia = resena.replace("</resena>", "").replace("<resena>", "")
    return f"<resena>\n{limpia}\n</resena>"


def _limpiar_borrador(texto: str) -> str:
    """Quita comillas, bloques de código o etiquetas que el modelo a veces agrega."""
    limpio = texto.strip().strip("`").strip()
    if limpio.lower().startswith("borrador:"):
        limpio = limpio[len("borrador:"):].strip()
    if len(limpio) >= 2 and limpio[0] == limpio[-1] and limpio[0] in "\"'“":
        limpio = limpio[1:-1].strip()
    if limpio.startswith("“") and limpio.endswith("”"):
        limpio = limpio[1:-1].strip()
    return limpio


class CadenaRedaccion:
    def __init__(
        self,
        cliente_principal: ClienteBase,
        cliente_ligero: ClienteBase,
        bitacora: Optional[Bitacora] = None,
        ejecucion: Optional[Ejecucion] = None,
    ) -> None:
        self.principal = cliente_principal
        self.ligero = cliente_ligero
        self.bitacora = bitacora
        self.ejecucion = ejecucion

    # ---------- API pública ----------
    def redactar(self, resena: str, tema: str, urgente: bool) -> BorradorRespuesta:
        """Devuelve siempre un borrador, salvo que falle el modelo ANTES de escribir uno.

        En ese caso se deja subir ErrorLLM o ErrorLimite para que el agente lo explique.
        """
        queja = self._extraer(resena)
        texto = self._redactar(resena, queja, tema, urgente)
        verificacion = self._verificar(texto, resena, urgente)
        intentos = 1

        if hay_bloqueantes(verificacion.problemas):
            try:
                nuevo = self._redactar(
                    resena, queja, tema, urgente, previo=texto, problemas=verificacion.problemas
                )
                nueva_verificacion = self._verificar(nuevo, resena, urgente)
                texto, verificacion, intentos = nuevo, nueva_verificacion, 2
            except (ErrorLLM, ErrorLimite) as error:
                # Sin margen para reescribir: se entrega el primer borrador con sus problemas.
                self._registrar("error", "reescribir", {}, getattr(error, "mensaje", str(error)))

        limpio = verificacion.aprobado and not verificacion.problemas and not verificacion.incompleta
        return BorradorRespuesta(
            id=uuid.uuid4().hex[:12],
            texto=texto,
            estado="sin_observaciones" if limpio else "con_observaciones",
            urgente=urgente,
            verificacion=verificacion,
            intentos=intentos,
            queja=queja,
        )

    # ---------- Eslabón 1: extraer la queja ----------
    def _extraer(self, resena: str) -> QuejaExtraida:
        try:
            respuesta = self.principal.completar(
                [
                    Mensaje(rol="system", contenido=PROMPT_EXTRAER),
                    Mensaje(rol="user", contenido=_delimitar(resena)),
                ],
                max_tokens=MAX_TOKENS_EXTRAER,
                temperatura=0.0,
            )
            datos = _extraer_json(respuesta.texto)
            queja = QuejaExtraida.model_validate(datos) if datos else None
            if queja is not None and not queja.motivo_principal.strip():
                queja = None
        except ErrorLLM:
            queja = None
        except ValidationError:
            queja = None

        if queja is None:
            # La compuerta no bloquea: se sigue con la reseña tal cual.
            queja = QuejaExtraida(motivo_principal=resena[:300], degradada=True)
        self._registrar("extraccion", "extraer", {}, queja.model_dump())
        return queja

    # ---------- Eslabón 2: redactar (y reescribir) ----------
    def _redactar(
        self,
        resena: str,
        queja: QuejaExtraida,
        tema: str,
        urgente: bool,
        previo: Optional[str] = None,
        problemas: Optional[List[Problema]] = None,
    ) -> str:
        sistema = (
            PLANTILLA_REDACTAR.replace("<<RESTAURANTE>>", config.RESTAURANTE_NOMBRE)
            .replace("<<TEMA>>", tema)
            .replace("<<REGLAS>>", reglas_como_texto(urgente))
        )
        partes = [_delimitar(resena), f"Queja identificada: {queja.motivo_principal}"]
        if queja.hechos:
            partes.append("Hechos que la reseña menciona: " + "; ".join(queja.hechos))
        if queja.pide_cliente:
            partes.append(f"Lo que pide el cliente: {queja.pide_cliente}")
        if previo is not None and problemas:
            lista = "\n".join(f"- {p.regla}: {p.detalle}" for p in problemas)
            partes.append(
                f"Tu borrador anterior fue rechazado:\n<borrador>\n{previo}\n</borrador>\n"
                f"Problemas a corregir:\n{lista}\nEscribe un borrador nuevo que los corrija."
            )
        partes.append("Redacta ahora el mensaje para el cliente.")

        respuesta = self.principal.completar(
            [Mensaje(rol="system", contenido=sistema), Mensaje(rol="user", contenido="\n\n".join(partes))],
            max_tokens=MAX_TOKENS_REDACTAR,
            temperatura=0.3,
        )
        texto = _limpiar_borrador(respuesta.texto)
        es_reescritura = previo is not None
        self._registrar(
            "reescritura" if es_reescritura else "redaccion",
            "reescribir" if es_reescritura else "redactar",
            {"urgente": urgente, "tema": tema},
            texto,
        )
        return texto

    # ---------- Eslabón 3: verificar (autocrítica en dos capas) ----------
    def _verificar(self, texto: str, resena: str, urgente: bool) -> ResultadoVerificacion:
        problemas = revisar_borrador(texto, resena, urgente, config.RESTAURANTE_CONTACTO)

        if hay_bloqueantes(problemas):
            # El código ya encontró algo que obliga a reescribir: no se gasta una llamada del modelo.
            resultado = ResultadoVerificacion(aprobado=False, problemas=problemas)
        else:
            del_modelo = self._revisar_con_modelo(texto, resena, urgente)
            if del_modelo is None:  # el modelo ligero no pudo revisar
                resultado = ResultadoVerificacion(aprobado=False, problemas=problemas, incompleta=True)
            else:
                problemas = problemas + del_modelo
                resultado = ResultadoVerificacion(
                    aprobado=not hay_bloqueantes(problemas), problemas=problemas
                )
        self._registrar("verificacion", "verificar", {}, resultado.model_dump())
        return resultado

    def _revisar_con_modelo(self, texto: str, resena: str, urgente: bool) -> Optional[List[Problema]]:
        """Capa 2. Devuelve None si el modelo no pudo revisar (error, tope o respuesta ilegible)."""
        sistema = PLANTILLA_VERIFICAR.replace("<<REGLAS>>", reglas_como_texto(urgente))
        usuario = f"{_delimitar(resena)}\n\n<borrador>\n{texto}\n</borrador>"
        try:
            respuesta = self.ligero.completar(
                [Mensaje(rol="system", contenido=sistema), Mensaje(rol="user", contenido=usuario)],
                max_tokens=MAX_TOKENS_VERIFICAR,
                temperatura=0.0,
            )
        except (ErrorLLM, ErrorLimite):
            return None

        datos = _extraer_json(respuesta.texto)
        try:
            evaluacion = _RespuestaVerificacion.model_validate(datos) if datos else None
        except ValidationError:
            evaluacion = None
        if evaluacion is None:
            return None
        if evaluacion.cumple:
            return []
        if not evaluacion.problemas:
            return [Problema(regla="Revisión del modelo", detalle="El revisor indicó que no cumple.", origen="llm")]
        return [
            Problema(regla=p.regla, detalle=p.detalle or "Sin detalle.", origen="llm")
            for p in evaluacion.problemas
        ]

    # ---------- Bitácora ----------
    def _registrar(self, tipo: str, nombre: str, argumentos: dict, resultado) -> None:
        if self.bitacora is not None and self.ejecucion is not None:
            self.bitacora.registrar(
                self.ejecucion, tipo, nombre, argumentos=argumentos, resultado=resultado
            )