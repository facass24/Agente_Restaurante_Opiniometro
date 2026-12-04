"""Pruebas del control de topes y del cliente con límites."""

import pytest

from agente.cliente_simulado import ClienteSimulado
from agente.errores import ErrorLimite
from agente.esquemas import ErrorLLM, Mensaje
from agente.limites import ClienteConLimites, ControlLimites
from agente.registro import Bitacora

MENSAJES = [Mensaje(rol="user", contenido="hola")]


def test_cada_contador_falla_justo_al_pasarse_del_tope():
    limites = ControlLimites(max_resenas=2, max_llamadas_llm=2, max_llamadas_herramientas=2)
    for consumir in (limites.consumir_resena, limites.consumir_llm, limites.consumir_herramienta):
        consumir()
        consumir()
        with pytest.raises(ErrorLimite):
            consumir()


def test_dos_ejecuciones_no_comparten_contadores():
    a = ControlLimites(max_llamadas_llm=1)
    b = ControlLimites(max_llamadas_llm=1)
    a.consumir_llm()
    b.consumir_llm()  # no falla: b tiene sus propios contadores


def test_resumen_muestra_el_uso():
    limites = ControlLimites(max_resenas=5)
    limites.consumir_resena()
    assert limites.resumen()["resenas"] == "1/5"


def test_el_cliente_con_limites_corta_al_pasarse_de_llamadas():
    cliente = ClienteConLimites(
        ClienteSimulado(guion=["uno", "dos", "tres"]), ControlLimites(max_llamadas_llm=2)
    )
    cliente.completar(MENSAJES)
    cliente.completar(MENSAJES)
    with pytest.raises(ErrorLimite):
        cliente.completar(MENSAJES)


def test_el_cliente_con_limites_recorta_los_tokens_de_salida():
    class ClienteEspia(ClienteSimulado):
        def completar(self, mensajes, max_tokens=500, temperatura=0.2):
            self.max_tokens_recibido = max_tokens
            return super().completar(mensajes, max_tokens, temperatura)

    espia = ClienteEspia(guion=["ok"])
    cliente = ClienteConLimites(espia, ControlLimites(max_tokens_salida=100))
    cliente.completar(MENSAJES, max_tokens=5000)
    assert espia.max_tokens_recibido == 100


def test_registra_las_llamadas_y_los_errores_en_la_bitacora(tmp_path):
    bitacora = Bitacora(carpeta=tmp_path)
    ejecucion = bitacora.abrir("prueba")
    cliente = ClienteConLimites(
        ClienteSimulado(guion=["ok"], errores={2: ErrorLLM("proveedor caído")}),
        ControlLimites(),
        bitacora,
        ejecucion,
    )
    cliente.completar(MENSAJES)
    with pytest.raises(ErrorLLM):
        cliente.completar(MENSAJES)
    tipos = [e.tipo for e in bitacora.leer(ejecucion.id).eventos]
    assert tipos == ["llm", "error"]