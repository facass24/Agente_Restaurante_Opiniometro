"""Pruebas de la fábrica de clientes y del respaldo automático."""

import pytest

from agente import config
from agente.cliente_gemini import ClienteGemini
from agente.cliente_llm import ClienteLLM
from agente.cliente_simulado import ClienteSimulado
from agente.esquemas import ErrorLLM, Mensaje
from agente.fabrica import ClienteConRespaldo, crear_cliente
from agente.registro import Bitacora

MENSAJES = [Mensaje(rol="user", contenido="hola")]


def _configurar(monkeypatch, **valores):
    base = {
        "LLM_PROVIDER": "groq",
        "LLM_API_KEY": "k1",
        "LLM_MODEL": "openai/gpt-oss-120b",
        "LLM_MODEL_LIGERO": "openai/gpt-oss-20b",
        "LLM_BASE_URL": "",
        "LLM_FALLBACK_PROVIDER": "gemini",
        "LLM_FALLBACK_API_KEY": "k2",
        "LLM_FALLBACK_MODEL": "gemini-3.5-flash-lite",
    }
    base.update(valores)
    for nombre, valor in base.items():
        monkeypatch.setattr(config, nombre, valor)


# ---------- ClienteConRespaldo ----------
def test_si_el_principal_responde_no_se_toca_el_respaldo():
    principal, respaldo = ClienteSimulado(guion=["principal"]), ClienteSimulado(guion=["respaldo"])
    cliente = ClienteConRespaldo(principal, respaldo)
    assert cliente.completar(MENSAJES).texto == "principal"
    assert respaldo.total_llamadas == 0


def test_si_el_principal_falla_responde_el_respaldo_y_queda_en_la_bitacora(tmp_path):
    bitacora = Bitacora(carpeta=tmp_path)
    ejecucion = bitacora.abrir("prueba")
    principal = ClienteSimulado(errores={1: ErrorLLM("límite alcanzado", reintentable=True)})
    cliente = ClienteConRespaldo(principal, ClienteSimulado(guion=["respaldo"]), bitacora, ejecucion)

    assert cliente.completar(MENSAJES).texto == "respaldo"
    assert cliente.usos_respaldo == 1
    evento = bitacora.leer(ejecucion.id).eventos[0]
    assert evento.tipo == "respaldo"
    assert "límite" in evento.argumentos["motivo"]


def test_si_fallan_los_dos_se_lanza_el_error_del_respaldo():
    principal = ClienteSimulado(errores={1: ErrorLLM("falla uno")})
    respaldo = ClienteSimulado(errores={1: ErrorLLM("falla dos")})
    with pytest.raises(ErrorLLM) as error:
        ClienteConRespaldo(principal, respaldo).completar(MENSAJES)
    assert error.value.mensaje == "falla dos"


def test_sin_respaldo_se_relanza_el_error_del_principal():
    principal = ClienteSimulado(errores={1: ErrorLLM("falla uno")})
    with pytest.raises(ErrorLLM) as error:
        ClienteConRespaldo(principal, None).completar(MENSAJES)
    assert error.value.mensaje == "falla uno"


# ---------- crear_cliente ----------
def test_el_rol_principal_usa_el_modelo_grande(monkeypatch, tmp_path):
    _configurar(monkeypatch)
    cliente = crear_cliente("principal")
    assert isinstance(cliente, ClienteConRespaldo)
    assert cliente.principal.modelo == "openai/gpt-oss-120b"
    assert isinstance(cliente.respaldo, ClienteGemini)
    assert cliente.respaldo.modelo == "gemini-3.5-flash-lite"


def test_el_rol_ligero_usa_el_modelo_pequeno(monkeypatch):
    _configurar(monkeypatch)
    assert crear_cliente("ligero").principal.modelo == "openai/gpt-oss-20b"


def test_sin_modelo_ligero_se_usa_el_principal(monkeypatch):
    _configurar(monkeypatch, LLM_MODEL_LIGERO="")
    assert crear_cliente("ligero").principal.modelo == "openai/gpt-oss-120b"


def test_con_respaldo_el_principal_se_rinde_antes(monkeypatch):
    _configurar(monkeypatch)
    assert crear_cliente().principal.max_intentos == 2


def test_sin_respaldo_devuelve_solo_el_principal(monkeypatch):
    _configurar(monkeypatch, LLM_FALLBACK_PROVIDER="", LLM_FALLBACK_API_KEY="", LLM_FALLBACK_MODEL="")
    cliente = crear_cliente()
    assert isinstance(cliente, ClienteLLM)
    assert cliente.max_intentos == 4


def test_la_url_base_del_principal_no_contamina_al_respaldo(monkeypatch):
    _configurar(monkeypatch, LLM_BASE_URL="https://otro-proveedor.example/v1/chat")
    cliente = crear_cliente()
    assert cliente.principal.url == "https://otro-proveedor.example/v1/chat"
    assert "generativelanguage" in cliente.respaldo._resolver_url()


def test_crear_clientes_sin_ninguna_configuracion_no_falla(monkeypatch):
    _configurar(
        monkeypatch,
        LLM_PROVIDER="", LLM_API_KEY="", LLM_MODEL="", LLM_MODEL_LIGERO="",
        LLM_FALLBACK_PROVIDER="", LLM_FALLBACK_API_KEY="", LLM_FALLBACK_MODEL="",
    )
    cliente = crear_cliente()
    with pytest.raises(ErrorLLM):  # el error aparece recién al usarlo
        cliente.completar(MENSAJES)


def test_rol_desconocido(monkeypatch):
    with pytest.raises(ValueError):
        crear_cliente("inexistente")
