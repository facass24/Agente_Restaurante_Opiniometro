"""Clase principal del agente."""

from typing import Callable, Optional

from agente.config import contacto_configurado, llm_configurado
from agente.cadena import CadenaRedaccion
from agente.errores import ErrorAgente, ErrorHerramienta, ErrorLimite, ErrorValidacion
from agente.aprobacion import ServicioAprobacion
from agente.borradores import AlmacenBorradores

from agente.esquemas import (
    ClienteBase,
    DecisionRouter,
    BorradorRespuesta,
    ErrorLLM,
    EstadoAgenteResponse,
    RespuestaAgente,
    ResultadoTriage,
)

from agente.fabrica import crear_cliente
from agente.herramientas import EjecutorHerramientas, HerramientaPredecir
from agente.limites import ControlLimites
from agente.registro import Bitacora, Ejecucion
from agente.router import Router
from agente.triage import Triage
from api.service import ServicioPrediccion

MENSAJE_INCOMPLETA = (
    "Necesito el texto de la reseña que quieres atender. Pégalo en tu mensaje, por ejemplo: "
    'Responde esta reseña: "La comida llegó fría y el mesero fue grosero."'
)
MENSAJE_FUERA_DE_ALCANCE = (
    "Solo puedo ayudarte con reseñas de tu restaurante: clasificar si son positivas o negativas "
    "y preparar un borrador de respuesta para las negativas. Pásame el texto de una reseña."
)

ETIQUETAS_TEMA = {
    "servicio": "servicio",
    "trato_personal": "trato del personal",
    "comida": "comida",
    "precio": "precio",
    "tiempo_espera": "tiempo de espera",
    "higiene_salud": "higiene o salud",
    "otros": "otros",
}

MENSAJE_LLM_NO_DISPONIBLE = (
    "No pude consultar el modelo de lenguaje en este momento. Inténtalo de nuevo en unos minutos."
)


class AgenteResenas:
    """Gestor de reputación del restaurante."""

    VERSION = "0.6.0"

    def __init__(
        self,
        servicio: ServicioPrediccion,
        bitacora: Optional[Bitacora] = None,
        fabrica_clientes: Callable = crear_cliente,
        almacen: Optional[AlmacenBorradores] = None,
    ) -> None:
        self.servicio = servicio
        self.bitacora = bitacora or Bitacora()
        if almacen is None:
            # Con la bitácora por defecto, los borradores van a su carpeta normal; con una bitácora
            # propia (las pruebas) van dentro de ella, para no mezclar ni ensuciar artifacts/.
            almacen = AlmacenBorradores() if bitacora is None else AlmacenBorradores(bitacora.carpeta / "borradores")
        self.aprobacion = ServicioAprobacion(almacen, self.bitacora)
        self._fabrica_clientes = fabrica_clientes  # en las pruebas se cambia por un cliente simulado
        herramientas = [HerramientaPredecir(servicio)]
        self.herramientas = {h.nombre: h for h in herramientas}

    def estado(self) -> EstadoAgenteResponse:
        return EstadoAgenteResponse(
            disponible=True,
            llm_configurado=llm_configurado(),
            herramientas=list(self.herramientas),
            version=self.VERSION,
            contacto_configurado=contacto_configurado(),
        )

    def atender(self, mensaje: str) -> RespuestaAgente:
        """Atiende un mensaje del usuario: enruta, ejecuta la ruta y deja todo en la bitácora."""
        ejecucion = self.bitacora.abrir(mensaje[:500])
        limites = ControlLimites()  # topes nuevos por cada solicitud
        # El mismo ControlLimites se comparte entre roles para que el tope cuente el total.
        cliente_ligero = self._fabrica_clientes(
            "ligero", limites=limites, bitacora=self.bitacora, ejecucion=ejecucion
        )
        cliente_principal = self._fabrica_clientes(
            "principal", limites=limites, bitacora=self.bitacora, ejecucion=ejecucion
        )
        ejecutor = EjecutorHerramientas(
            self.herramientas.values(), limites, self.bitacora, ejecucion
        )

        try:
            decision = Router(cliente_ligero).decidir(mensaje)
            self.bitacora.registrar(ejecucion, "ruta", "router", resultado=decision.model_dump())
            respuesta = self._seguir_ruta(
            decision, ejecutor, ejecucion, cliente_ligero, cliente_principal
            )                        
        except ErrorLLM as error:
            respuesta = self._fallo(ejecucion, MENSAJE_LLM_NO_DISPONIBLE, error.mensaje)
        except ErrorAgente as error:  # topes alcanzados u otro fallo controlado
            respuesta = self._fallo(ejecucion, error.mensaje, error.mensaje)

        self.bitacora.registrar(ejecucion, "respuesta", resultado=respuesta.model_dump())
        self.bitacora.cerrar(ejecucion, "completada" if respuesta.exito else "error")
        return respuesta

    def _seguir_ruta(
        self,
        decision: DecisionRouter,
        ejecutor: EjecutorHerramientas,
        ejecucion: Ejecucion,
        cliente_ligero: ClienteBase,
        cliente_principal: ClienteBase,
    ) -> RespuestaAgente:
        if decision.intencion == "incompleta":
            return RespuestaAgente(
                ejecucion_id=ejecucion.id,
                ruta="incompleta",
                mensaje=MENSAJE_INCOMPLETA,
                requiere_informacion=True,
            )
        if decision.intencion == "fuera_de_alcance":
            return RespuestaAgente(
                ejecucion_id=ejecucion.id, ruta="fuera_de_alcance", mensaje=MENSAJE_FUERA_DE_ALCANCE
            )

        # atender_resena: clasifica, hace el triage y, si es negativa, prepara el borrador.
        try:
            clasificacion = ejecutor.ejecutar("predecir", {"texto": decision.texto_resena})
        except ErrorValidacion as error:  # por ejemplo, reseña demasiado corta
            return RespuestaAgente(
                ejecucion_id=ejecucion.id,
                ruta="incompleta",
                mensaje=f"{error.mensaje} Pásame el texto completo de la reseña.",
                requiere_informacion=True,
            )
        except ErrorHerramienta as error:  # el servicio de predicción falló
            return self._fallo(ejecucion, error.mensaje, error.mensaje, ruta="atender_resena")

        negativa = clasificacion["clase"] == "negativo"
        # Barrido de urgencia siempre; el modelo ligero solo entra si las reglas no hallan tema.
        triage = Triage(cliente_ligero).evaluar(decision.texto_resena, negativa)
        if triage is not None:
            self.bitacora.registrar(ejecucion, "triage", "triage", resultado=triage.model_dump())

        borrador: Optional[BorradorRespuesta] = None
        guardado = True  # False si el borrador se escribió pero no se pudo dejar como pendiente
        aviso = ""
        urgente = triage is not None and triage.urgencia == "urgente"
        # El clasificador deja pasar alrededor de 1 de cada 5 reseñas negativas, pero el barrido de
        # urgencia es por código y confiable: si marca urgencia, hay borrador aunque salga "positiva".
        if negativa or urgente:
            tema = ETIQUETAS_TEMA[triage.tema_principal] if triage else ETIQUETAS_TEMA["otros"]        
            cadena = CadenaRedaccion(cliente_principal, cliente_ligero, self.bitacora, ejecucion)
            try:
                borrador = cadena.redactar(decision.texto_resena, tema, urgente)
                # Human in the loop: el borrador queda PENDIENTE hasta que una persona lo decida.
                try:
                    self.aprobacion.crear_pendiente(borrador, ejecucion, decision.texto_resena, tema)
                except OSError as error:  # el borrador ya está escrito: no se pierde por un fallo del disco
                    guardado = False
                    self._anotar_error(ejecucion, f"No se pudo guardar el borrador pendiente: {error}")               
            except ErrorLLM as error:
                self.bitacora.registrar(ejecucion, "error", "cadena", resultado=error.mensaje)
                aviso = "No pude preparar el borrador porque el modelo de lenguaje no está disponible."
            except ErrorLimite as error:
                self.bitacora.registrar(ejecucion, "error", "cadena", resultado=error.mensaje)
                aviso = f"No pude preparar el borrador: {error.mensaje}"

        return RespuestaAgente(
            ejecucion_id=ejecucion.id,
            ruta="atender_resena",
            mensaje=self._mensaje_clasificacion(clasificacion, triage, borrador, aviso, guardado),
            clasificacion=clasificacion,
            triage=triage,
            borrador=borrador,
        )


    @staticmethod
    def _mensaje_clasificacion(
        clasificacion: dict,
        triage: Optional[ResultadoTriage],
        borrador: Optional[BorradorRespuesta] = None,
        aviso: str = "",
        guardado: bool = True,
    ) -> str:
        partes = [
            f"El clasificador marcó la reseña como {clasificacion['clase']} "
            f"({clasificacion['confianza_porcentaje']:.1f}% de confianza)."
        ]
        if triage is not None:
            if clasificacion["clase"] == "negativo":
                tema = ETIQUETAS_TEMA[triage.tema_principal]
                partes.append(f"Tema principal: {tema}.")
                if triage.triage_incompleto:
                    partes.append("No pude determinar el tema con certeza: revísalo.")
            if triage.urgencia == "urgente":
                partes.append("URGENTE: menciona posibles problemas de higiene o salud.")
            if clasificacion["clase"] == "positivo":
                partes.append(
                    "Aunque el clasificador la marcó como positiva, por la urgencia conviene revisarla con cuidado."
                )
        if borrador is not None and guardado:
            partes.append("Preparé un borrador de respuesta, pendiente de aprobación.")
        elif borrador is not None:
            partes.append(
                "Preparé un borrador de respuesta, pero no pude guardarlo como pendiente: "
                "no aparecerá en la bandeja. Cópialo desde esta respuesta."
            )
        if borrador is not None and borrador.estado == "con_observaciones":
            partes.append("Tiene observaciones: revísalo con cuidado antes de aprobarlo.")
        if aviso:
            partes.append(aviso)
        return " ".join(partes)


    def _anotar_error(self, ejecucion: Ejecucion, detalle: str) -> None:
        """Anota un error en la bitácora sin dejar que un fallo de escritura rompa la respuesta."""
        try:
            self.bitacora.registrar(ejecucion, "error", "aprobacion", resultado=detalle)
        except OSError:
            pass  # si tampoco se puede escribir la bitácora, igual se devuelve el borrador


    def _fallo(
        self, ejecucion: Ejecucion, mensaje_usuario: str, detalle: str, ruta: Optional[str] = None
    ) -> RespuestaAgente:
        self.bitacora.registrar(ejecucion, "error", "agente", resultado=detalle)
        return RespuestaAgente(
            ejecucion_id=ejecucion.id, exito=False, ruta=ruta, mensaje=mensaje_usuario
        )