"""Herramientas del agente (Tool use) y el ejecutor que las rodea de controles.

El LLM nunca toca el servicio de predicción directamente: toda llamada pasa por
EjecutorHerramientas, que valida, cuenta contra los topes, ejecuta y registra.
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, Iterable, Optional

from agente.errores import ErrorAgente, ErrorHerramienta, ErrorValidacion
from agente.limites import ControlLimites
from agente.registro import Bitacora, Ejecucion
from agente.validacion import validar_resena


class Herramienta(ABC):
    """Contrato de una herramienta: nombre, descripción, validación y ejecución."""

    nombre: str = ""
    descripcion: str = ""

    @abstractmethod
    def validar(self, argumentos: Dict[str, Any]) -> Dict[str, Any]:
        """Devuelve los argumentos limpios o lanza ErrorValidacion."""

    @abstractmethod
    def ejecutar(self, argumentos: Dict[str, Any]) -> Dict[str, Any]:
        """Ejecuta la herramienta y devuelve un diccionario simple (apto para JSON)."""


class HerramientaPredecir(Herramienta):
    """Envuelve ServicioPrediccion.predecir: clasifica una reseña como positiva o negativa."""

    nombre = "predecir"
    descripcion = (
        "Clasifica una reseña de restaurante como positiva o negativa con el modelo "
        "del Opiniómetro. Argumento: texto (la reseña)."
    )

    def __init__(self, servicio: Any) -> None:
        self.servicio = servicio

    def validar(self, argumentos: Dict[str, Any]) -> Dict[str, Any]:
        if "texto" not in argumentos:
            raise ErrorValidacion("Falta el argumento 'texto' con la reseña.")
        return {"texto": validar_resena(argumentos["texto"])}

    def ejecutar(self, argumentos: Dict[str, Any]) -> Dict[str, Any]:
        resultado = self.servicio.predecir(argumentos["texto"])
        # Solo lo esencial: el preprocesamiento y las palabras clave son pesados
        # y el LLM no los necesita.
        return {
            "clase": resultado.clase,
            "probabilidad": round(float(resultado.probabilidad), 4),
            "confianza_porcentaje": float(resultado.confianza_porcentaje),
            "modelo_usado": resultado.modelo_usado,
        }


class EjecutorHerramientas:
    """Ejecuta herramientas con validación, topes y registro en la bitácora."""

    def __init__(
        self,
        herramientas: Iterable[Herramienta],
        limites: ControlLimites,
        bitacora: Optional[Bitacora] = None,
        ejecucion: Optional[Ejecucion] = None,
    ) -> None:
        self.herramientas = {h.nombre: h for h in herramientas}
        self.limites = limites
        self.bitacora = bitacora
        self.ejecucion = ejecucion

    def ejecutar(self, nombre: str, argumentos: Dict[str, Any]) -> Dict[str, Any]:
        herramienta = self.herramientas.get(nombre)
        if herramienta is None:
            raise self._fallo(nombre, argumentos, ErrorHerramienta(f"La herramienta '{nombre}' no existe."))

        try:
            limpios = herramienta.validar(argumentos)
            self.limites.consumir_herramienta()
        except ErrorAgente as error:
            raise self._fallo(nombre, argumentos, error)

        try:
            resultado = herramienta.ejecutar(limpios)
        except ErrorAgente as error:
            raise self._fallo(nombre, limpios, error)
        except Exception as error:  # fallo del servicio: mensaje amable, detalle a la bitácora
            raise self._fallo(
                nombre,
                limpios,
                ErrorHerramienta("El clasificador no está disponible en este momento."),
                detalle=f"{type(error).__name__}: {error}",
            )

        self._registrar("herramienta", nombre, limpios, resultado)
        return resultado

    def _fallo(self, nombre: str, argumentos: dict, error: ErrorAgente, detalle: str = "") -> ErrorAgente:
        self._registrar("error", nombre, argumentos, detalle or error.mensaje)
        return error

    def _registrar(self, tipo: str, nombre: str, argumentos: dict, resultado: Any) -> None:
        if self.bitacora is not None and self.ejecucion is not None:
            self.bitacora.registrar(
                self.ejecucion, tipo, nombre, argumentos=argumentos, resultado=resultado
            )