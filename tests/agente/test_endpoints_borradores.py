"""Pruebas de los endpoints de aprobación humana y del flujo completo desde /mensaje."""

import pytest

from agente.agente import AgenteResenas
from agente.cliente_simulado import ClienteSimulado
from agente.esquemas import BorradorRespuesta, ResultadoVerificacion
from agente.registro import Bitacora
from tests.agente.test_atender_borrador import (
    EXTRACCION,
    LIMPIO,
    RESENA,
    VERIFICACION_OK,
    ServicioFalso,
    _agente,
    _router,
)

BASE = "/api/v1/agente"


@pytest.fixture
def instalar(client, tmp_path):
    """Instala un agente de prueba en la aplicación y, al terminar, devuelve el real."""
    original = client.app.state.agente

    def _instalar(agente):
        client.app.state.agente = agente
        return agente

    yield _instalar
    client.app.state.agente = original


def _agente_vacio(tmp_path):
    return AgenteResenas(ServicioFalso(), Bitacora(tmp_path / "bitacora"))


def _pendiente(agente, id_, urgente=False):
    borrador = BorradorRespuesta(
        id=id_,
        texto=LIMPIO,
        estado="sin_observaciones",
        urgente=urgente,
        verificacion=ResultadoVerificacion(aprobado=True),
    )
    ejecucion = agente.bitacora.abrir("prueba")
    return agente.aprobacion.crear_pendiente(borrador, ejecucion, RESENA, "comida")


# ---------- Flujo completo: del mensaje a la decisión ----------
def test_flujo_completo_mensaje_borrador_y_aprobacion(client, tmp_path, instalar):
    principal = ClienteSimulado(guion=[EXTRACCION, LIMPIO])
    ligero = ClienteSimulado(guion=[_router(RESENA), VERIFICACION_OK])
    agente, _ = _agente(tmp_path, principal, ligero)
    instalar(agente)

    respuesta = client.post(f"{BASE}/mensaje", json={"mensaje": f"Responde esta reseña: {RESENA}"}).json()
    borrador_id = respuesta["borrador"]["id"]

    pendientes = client.get(f"{BASE}/borradores", params={"estado": "pendiente"}).json()
    assert [b["id"] for b in pendientes] == [borrador_id]
    assert pendientes[0]["publicado_simulado"] is False

    decision = {"accion": "aprobar", "revisor": "Faby", "confirmo_observaciones": True}
    resultado = client.post(f"{BASE}/borradores/{borrador_id}/decision", json=decision)
    assert resultado.status_code == 200
    cuerpo = resultado.json()
    assert cuerpo["estado"] == "aprobado" and cuerpo["publicado_simulado"] is True

    assert client.get(f"{BASE}/borradores", params={"estado": "pendiente"}).json() == []


# ---------- Consultas ----------
def test_listar_con_las_urgentes_primero(client, tmp_path, instalar):
    agente = instalar(_agente_vacio(tmp_path))
    _pendiente(agente, "000000000001")
    _pendiente(agente, "000000000002", urgente=True)
    ids = [b["id"] for b in client.get(f"{BASE}/borradores").json()]
    assert ids == ["000000000002", "000000000001"]


def test_consultar_un_borrador(client, tmp_path, instalar):
    agente = instalar(_agente_vacio(tmp_path))
    _pendiente(agente, "000000000001")
    cuerpo = client.get(f"{BASE}/borradores/000000000001").json()
    assert cuerpo["estado"] == "pendiente" and cuerpo["tema"] == "comida"


def test_borrador_inexistente_da_404(client, tmp_path, instalar):
    instalar(_agente_vacio(tmp_path))
    assert client.get(f"{BASE}/borradores/ffffffffffff").status_code == 404
    assert client.post(f"{BASE}/borradores/ffffffffffff/decision", json={"accion": "aprobar"}).status_code == 404


# ---------- Decisiones y códigos HTTP ----------
def test_una_segunda_decision_da_409(client, tmp_path, instalar):
    agente = instalar(_agente_vacio(tmp_path))
    _pendiente(agente, "000000000001")
    ruta = f"{BASE}/borradores/000000000001/decision"
    assert client.post(ruta, json={"accion": "rechazar"}).status_code == 200
    assert client.post(ruta, json={"accion": "aprobar"}).status_code == 409


def test_un_urgente_sin_confirmar_da_422_y_no_cambia_nada(client, tmp_path, instalar):
    agente = instalar(_agente_vacio(tmp_path))
    _pendiente(agente, "000000000001", urgente=True)
    ruta = f"{BASE}/borradores/000000000001"
    assert client.post(f"{ruta}/decision", json={"accion": "aprobar"}).status_code == 422
    assert client.get(ruta).json()["estado"] == "pendiente"
    assert client.post(f"{ruta}/decision", json={"accion": "aprobar", "confirmo_observaciones": True}).status_code == 200


@pytest.mark.parametrize(
    "cuerpo",
    [
        {"accion": "borrar"},  # acción que no existe
        {"accion": "editar"},  # editar sin texto
        {"accion": "editar", "texto_editado": "x" * 2001},  # demasiado largo
        {},
    ],
)
def test_entradas_invalidas_dan_422(client, tmp_path, instalar, cuerpo):
    agente = instalar(_agente_vacio(tmp_path))
    _pendiente(agente, "000000000001")
    assert client.post(f"{BASE}/borradores/000000000001/decision", json=cuerpo).status_code == 422


def test_verificar_un_texto_editado_no_guarda_nada(client, tmp_path, instalar):
    agente = instalar(_agente_vacio(tmp_path))
    _pendiente(agente, "000000000001")
    ruta = f"{BASE}/borradores/000000000001"
    cuerpo = client.post(f"{ruta}/verificar", json={"texto": LIMPIO + " Le devolveremos su dinero."}).json()
    assert cuerpo["problemas"] and cuerpo["exige_confirmacion"] is True
    assert client.get(ruta).json()["estado"] == "pendiente"