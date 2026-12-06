"""Pruebas de la aprobación humana: aprobar, editar, rechazar, confirmación extra y publicación simulada."""

import threading

import pytest

from agente import config
from agente.aprobacion import ServicioAprobacion
from agente.borradores import AlmacenBorradores
from agente.errores import (
    ErrorBorradorNoEncontrado,
    ErrorBorradorYaDecidido,
    ErrorConfirmacionRequerida,
    ErrorValidacion,
)
from agente.esquemas import BorradorRespuesta, DecisionHumana, Problema, ResultadoVerificacion
from agente.registro import Bitacora

RESENA = "La comida llegó fría y tardaron mucho."
LIMPIO = (
    "Hola, lamentamos que su experiencia no haya sido la esperada. "
    "Le agradecemos que nos haya escrito y valoramos su opinión. "
    "Esperamos que pueda comunicarse con nosotros cuando lo desee."
)
CONTACTO = "contacto@restaurante.test"


@pytest.fixture
def servicio(tmp_path):
    bitacora = Bitacora(tmp_path / "bitacora")
    return ServicioAprobacion(AlmacenBorradores(tmp_path / "borradores"), bitacora)


def _pendiente(servicio, id_="0123456789ab", urgente=False, con_observaciones=False):
    problemas = [Problema(regla="Longitud", detalle="x", origen="codigo", gravedad="aviso")]
    borrador = BorradorRespuesta(
        id=id_,
        texto=LIMPIO,
        estado="con_observaciones" if con_observaciones else "sin_observaciones",
        urgente=urgente,
        verificacion=ResultadoVerificacion(
            aprobado=not con_observaciones, problemas=problemas if con_observaciones else []
        ),
    )
    ejecucion = servicio.bitacora.abrir("solicitud de prueba")
    return servicio.crear_pendiente(borrador, ejecucion, RESENA, "comida")


def _tipos(servicio, guardado):
    return [e.tipo for e in servicio.bitacora.leer(guardado.ejecucion_id).eventos]


# ---------- Crear el pendiente ----------
def test_el_borrador_nace_pendiente_y_sin_publicar(servicio):
    guardado = _pendiente(servicio)
    assert guardado.estado == "pendiente"
    assert not guardado.publicado_simulado and guardado.publicado is None
    assert "borrador_pendiente" in _tipos(servicio, guardado)
    assert "publicacion_simulada" not in _tipos(servicio, guardado)


@pytest.mark.parametrize(
    "urgente, con_observaciones, exige",
    [(False, False, False), (True, False, True), (False, True, True), (True, True, True)],
)
def test_cuando_se_exige_confirmacion(servicio, urgente, con_observaciones, exige):
    assert _pendiente(servicio, urgente=urgente, con_observaciones=con_observaciones).exige_confirmacion == exige


# ---------- Aprobar ----------
def test_aprobar_publica_en_simulado_una_vez(servicio):
    guardado = _pendiente(servicio)
    final = servicio.decidir(guardado.id, DecisionHumana(accion="aprobar", revisor="Faby"))
    assert final.estado == "aprobado" and final.texto_final == LIMPIO
    assert final.publicado_simulado and final.publicado
    assert final.revisor == "Faby" and final.decidido
    tipos = _tipos(servicio, guardado)
    assert tipos.count("decision") == 1 and tipos.count("publicacion_simulada") == 1


def test_el_revisor_y_el_motivo_son_opcionales(servicio):
    final = servicio.decidir(_pendiente(servicio).id, DecisionHumana(accion="aprobar"))
    assert final.revisor is None and final.motivo is None


def test_un_borrador_urgente_no_se_aprueba_sin_confirmar(servicio):
    guardado = _pendiente(servicio, urgente=True)
    with pytest.raises(ErrorConfirmacionRequerida):
        servicio.decidir(guardado.id, DecisionHumana(accion="aprobar"))
    assert servicio.obtener(guardado.id).estado == "pendiente"  # nada cambió
    final = servicio.decidir(guardado.id, DecisionHumana(accion="aprobar", confirmo_observaciones=True))
    assert final.estado == "aprobado" and final.confirmo_observaciones


def test_un_borrador_con_observaciones_no_se_aprueba_sin_confirmar(servicio):
    guardado = _pendiente(servicio, con_observaciones=True)
    with pytest.raises(ErrorConfirmacionRequerida):
        servicio.decidir(guardado.id, DecisionHumana(accion="aprobar"))
    final = servicio.decidir(guardado.id, DecisionHumana(accion="aprobar", confirmo_observaciones=True))
    assert final.observaciones_finales  # quedan guardadas las observaciones que se confirmaron


# ---------- Editar ----------
def test_editar_un_texto_limpio(servicio):
    guardado = _pendiente(servicio)
    nuevo = (
        "Hola, lamentamos que su experiencia no haya sido la esperada. "
        "Valoramos mucho que nos haya escrito. "
        "Quedamos atentos a cualquier comentario adicional."
    )
    final = servicio.decidir(guardado.id, DecisionHumana(accion="editar", texto_editado=nuevo))
    assert final.estado == "editado" and final.texto_final == nuevo and final.texto == LIMPIO
    assert final.publicado_simulado


def test_editar_con_palabra_de_riesgo_no_bloquea_pero_pide_confirmar(servicio):
    guardado = _pendiente(servicio)
    texto = LIMPIO + " Le devolveremos su dinero."
    with pytest.raises(ErrorConfirmacionRequerida):
        servicio.decidir(guardado.id, DecisionHumana(accion="editar", texto_editado=texto))
    final = servicio.decidir(
        guardado.id, DecisionHumana(accion="editar", texto_editado=texto, confirmo_observaciones=True)
    )
    assert final.estado == "editado"  # la persona decide: no se bloquea
    assert any(p.regla.startswith("No prometer") for p in final.observaciones_finales)


def test_editar_sin_texto_es_invalido(servicio):
    guardado = _pendiente(servicio)
    for vacio in (None, "", "   "):
        with pytest.raises(ErrorValidacion):
            servicio.decidir(guardado.id, DecisionHumana(accion="editar", texto_editado=vacio))


def test_editar_un_urgente_revisa_que_siga_el_contacto(servicio, monkeypatch):
    monkeypatch.setattr(config, "RESTAURANTE_CONTACTO", CONTACTO)
    guardado = _pendiente(servicio, urgente=True)
    sin_contacto = servicio.verificar_texto(guardado.id, LIMPIO)
    assert any(p.regla == "Canal directo" for p in sin_contacto.problemas)
    con_contacto = servicio.verificar_texto(guardado.id, f"{LIMPIO} Escríbanos a {CONTACTO}.")
    assert not any(p.regla == "Canal directo" for p in con_contacto.problemas)


def test_verificar_texto_no_guarda_nada(servicio):
    guardado = _pendiente(servicio)
    resultado = servicio.verificar_texto(guardado.id, LIMPIO + " Le devolveremos su dinero.")
    assert resultado.problemas and resultado.exige_confirmacion
    assert servicio.obtener(guardado.id).estado == "pendiente"


# ---------- Rechazar ----------
def test_rechazar_no_publica_ni_pide_confirmacion(servicio):
    guardado = _pendiente(servicio, urgente=True, con_observaciones=True)
    final = servicio.decidir(guardado.id, DecisionHumana(accion="rechazar", motivo="Tono inadecuado"))
    assert final.estado == "rechazado" and final.motivo == "Tono inadecuado"
    assert not final.publicado_simulado and final.publicado is None and final.texto_final is None
    tipos = _tipos(servicio, guardado)
    assert "decision" in tipos and "publicacion_simulada" not in tipos


def test_rechazar_sin_motivo_funciona(servicio):
    final = servicio.decidir(_pendiente(servicio).id, DecisionHumana(accion="rechazar"))
    assert final.estado == "rechazado" and final.motivo is None


# ---------- Errores y decisiones definitivas ----------
def test_una_decision_es_definitiva(servicio):
    guardado = _pendiente(servicio)
    servicio.decidir(guardado.id, DecisionHumana(accion="rechazar"))
    for accion in ("aprobar", "rechazar"):
        with pytest.raises(ErrorBorradorYaDecidido):
            servicio.decidir(guardado.id, DecisionHumana(accion=accion))


def test_un_borrador_inexistente(servicio):
    with pytest.raises(ErrorBorradorNoEncontrado):
        servicio.decidir("ffffffffffff", DecisionHumana(accion="aprobar"))
    with pytest.raises(ErrorBorradorNoEncontrado):
        servicio.obtener("../../secreto")


def test_dos_decisiones_a_la_vez_solo_se_aplica_una(servicio):
    guardado = _pendiente(servicio)
    resultados, barrera = [], threading.Barrier(2)

    def decidir():
        barrera.wait()
        try:
            servicio.decidir(guardado.id, DecisionHumana(accion="aprobar"))
            resultados.append("ok")
        except ErrorBorradorYaDecidido:
            resultados.append("ya_decidido")

    hilos = [threading.Thread(target=decidir) for _ in range(2)]
    for hilo in hilos:
        hilo.start()
    for hilo in hilos:
        hilo.join()

    assert sorted(resultados) == ["ok", "ya_decidido"]
    assert _tipos(servicio, guardado).count("publicacion_simulada") == 1


def test_la_bandeja_pone_primero_las_urgentes(servicio):
    normal = _pendiente(servicio, id_="000000000001")
    urgente = _pendiente(servicio, id_="000000000002", urgente=True)
    assert [b.id for b in servicio.listar("pendiente")] == [urgente.id, normal.id]