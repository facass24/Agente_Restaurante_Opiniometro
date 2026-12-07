"""Aprobación humana (patrón Human in the loop): nada se publica sin que una persona lo decida."""

from datetime import datetime
from typing import List, Optional

from agente import config
from agente.borradores import AlmacenBorradores
from agente.errores import (
    ErrorBorradorNoEncontrado,
    ErrorBorradorYaDecidido,
    ErrorConfirmacionRequerida,
    ErrorValidacion,
)
from agente.esquemas import (
    BorradorGuardado,
    BorradorRespuesta,
    DecisionHumana,
    EstadoBorrador,
    Problema,
    ResultadoVerificacionEdicion,
)
from agente.politicas import revisar_borrador
from agente.publicacion import AVISO_SIMULACION, publicar_respuesta
from agente.registro import Bitacora, Ejecucion


def _ahora() -> str:
    return datetime.now().isoformat(timespec="seconds")


class ServicioAprobacion:
    """Crea los borradores pendientes y aplica las decisiones de la persona."""

    def __init__(self, almacen: AlmacenBorradores, bitacora: Bitacora) -> None:
        self.almacen = almacen
        self.bitacora = bitacora

    # ---------- crear ----------
    def crear_pendiente(
        self, borrador: BorradorRespuesta, ejecucion: Ejecucion, texto_resena: str, tema: str
    ) -> BorradorGuardado:
        """Guarda el borrador como PENDIENTE. Recibe la ejecución abierta (no su id) para anotar el
        evento en el mismo objeto que el agente sigue usando: así sus escrituras no lo pisan."""
        guardado = BorradorGuardado(
            id=borrador.id,
            ejecucion_id=ejecucion.id,
            creado=_ahora(),
            texto_resena=texto_resena,
            tema=tema,
            urgente=borrador.urgente,
            texto=borrador.texto,
            verificacion=borrador.verificacion,
            intentos=borrador.intentos,
            queja=borrador.queja,            
            exige_confirmacion=borrador.urgente or borrador.estado == "con_observaciones",
        )
        with self.almacen.candado:
            self.almacen.guardar(guardado)
        self.bitacora.registrar(
            ejecucion, "borrador_pendiente", "aprobacion", resultado={"borrador_id": guardado.id}
        )
        return guardado

    # ---------- consultar ----------
    def obtener(self, id_borrador: str) -> BorradorGuardado:
        borrador = self.almacen.leer(id_borrador)
        if borrador is None:
            raise ErrorBorradorNoEncontrado("No existe un borrador con ese identificador.")
        return borrador

    def listar(self, estado: Optional[EstadoBorrador] = None) -> List[BorradorGuardado]:
        return self.almacen.listar(estado)

    def verificar_texto(self, id_borrador: str, texto: str) -> ResultadoVerificacionEdicion:
        """Observaciones de un texto editado. Solo código: no usa el modelo ni gasta cuota."""
        borrador = self.obtener(id_borrador)
        problemas = self._revisar(borrador, texto)
        return ResultadoVerificacionEdicion(
            problemas=problemas, exige_confirmacion=borrador.urgente or bool(problemas)
        )

    # ---------- decidir ----------
    def decidir(self, id_borrador: str, decision: DecisionHumana) -> BorradorGuardado:
        with self.almacen.candado:  # una decisión a la vez: dos clics seguidos no se aplican dos veces
            borrador = self.obtener(id_borrador)
            if borrador.estado != "pendiente":
                raise ErrorBorradorYaDecidido(
                    f"Este borrador ya fue decidido ({borrador.estado}). La decisión es definitiva."
                )

            if decision.accion == "rechazar":
                borrador.estado = "rechazado"
                borrador.motivo = (decision.motivo or "").strip() or None
            else:
                self._aprobar_o_editar(borrador, decision)

            borrador.decidido = _ahora()
            borrador.revisor = (decision.revisor or "").strip() or None
            self.almacen.guardar(borrador)

        self._registrar_decision(borrador, decision)
        return borrador

    # ---------- internos ----------
    def _aprobar_o_editar(self, borrador: BorradorGuardado, decision: DecisionHumana) -> None:
        if decision.accion == "editar":
            texto = (decision.texto_editado or "").strip()
            if not texto:
                raise ErrorValidacion("Para editar hay que enviar el texto nuevo (no puede estar vacío).")
            problemas = self._revisar(borrador, texto)
            exige = borrador.urgente or bool(problemas)
            estado, texto_final = "editado", texto
        else:
            problemas = list(borrador.verificacion.problemas)
            exige = borrador.exige_confirmacion
            estado, texto_final = "aprobado", borrador.texto

        if exige and not decision.confirmo_observaciones:
            raise ErrorConfirmacionRequerida(
                "Este borrador es urgente o tiene observaciones: confirma que las revisaste "
                "(confirmo_observaciones = true) antes de aprobarlo."
            )

        borrador.estado = estado
        borrador.texto_final = texto_final
        borrador.motivo = (decision.motivo or "").strip() or None
        borrador.confirmo_observaciones = decision.confirmo_observaciones
        borrador.observaciones_finales = problemas
        # Publicación SIMULADA: se hace una sola vez, y nunca al rechazar.
        borrador.publicado = publicar_respuesta(texto_final)
        borrador.publicado_simulado = True

    def _revisar(self, borrador: BorradorGuardado, texto: str) -> List[Problema]:
        return revisar_borrador(
            texto, borrador.texto_resena, borrador.urgente, config.RESTAURANTE_CONTACTO
        )

    def _registrar(self, ejecucion_id: str, tipo: str, nombre: str = "", **datos) -> None:
        ejecucion = self.bitacora.leer(ejecucion_id)
        if ejecucion is not None:
            self.bitacora.registrar(ejecucion, tipo, nombre, **datos)

    def _registrar_decision(self, borrador: BorradorGuardado, decision: DecisionHumana) -> None:
        self._registrar(
            borrador.ejecucion_id,
            "decision",
            "humano",
            argumentos={
                "accion": decision.accion,
                "revisor": borrador.revisor,
                "confirmo_observaciones": decision.confirmo_observaciones,
            },
            resultado={"borrador_id": borrador.id, "estado": borrador.estado, "motivo": borrador.motivo},
        )
        if borrador.publicado_simulado:
            self._registrar(
                borrador.ejecucion_id,
                "publicacion_simulada",
                "publicar_respuesta",
                resultado={
                    "borrador_id": borrador.id,
                    "texto": borrador.texto_final,
                    "hora": borrador.publicado,
                    "aviso": AVISO_SIMULACION,
                },
            )