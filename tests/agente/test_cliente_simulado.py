"""Pruebas del cliente LLM simulado."""

import pytest

from agente.cliente_simulado import ClienteSimulado
from agente.esquemas import ErrorLLM, Mensaje


def _msg(texto: str = "hola"):
    return [Mensaje(rol="user", contenido=texto)]


def test_devuelve_el_guion_en_orden():
    cliente = ClienteSimulado(guion=["uno", "dos"])
    assert cliente.completar(_msg()).texto == "uno"
    assert cliente.completar(_msg()).texto == "dos"


def test_guarda_las_llamadas_recibidas():
    cliente = ClienteSimulado(guion=["ok"])
    cliente.completar(_msg("¿qué tal?"))
    assert cliente.total_llamadas == 1
    assert cliente.llamadas[0][0].contenido == "¿qué tal?"


def test_error_forzado_en_la_llamada_indicada():
    cliente = ClienteSimulado(guion=["ok"], errores={1: ErrorLLM("proveedor caído")})
    with pytest.raises(ErrorLLM):
        cliente.completar(_msg())
    # el error no consumió el guion
    assert cliente.completar(_msg()).texto == "ok"


def test_guion_agotado_lanza_error():
    cliente = ClienteSimulado(guion=[])
    with pytest.raises(ErrorLLM):
        cliente.completar(_msg())