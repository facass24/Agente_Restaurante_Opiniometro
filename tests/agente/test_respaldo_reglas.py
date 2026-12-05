"""Pruebas de las reglas de cambio al respaldo, el registro de proveedor y los topes compartidos."""

import httpx
import pytest

from agente import config, fabrica
from agente.cliente_llm import ClienteLLM
from agente.cliente_simulado import ClienteSimulado
from agente.errores import ErrorLimite
from agente.esquemas import ErrorLLM, Mensaje
from agente.fabrica import ClienteConRespaldo, crear_cliente, debe_usar_respaldo
from agente.limites import ClienteConLimites, ControlLimites
from agente.registro import Bitacora

MENSAJES = [Mensaje(rol="user", contenido="hola")]


def _principal_http(tmp_path, estado, cabeceras=None, **extra):
    """Un ClienteLLM real cuyo proveedor falso siempre responde con `estado`."""
    esperas = []
    transporte = httpx.MockTransport(
        lambda peticion: httpx.Response(estado, json={}, headers=cabeceras or {})
    )
    cliente = ClienteLLM(
        proveedor="groq", api_key="k", modelo="m", cache_dir=tmp_path,
        transporte=transporte, dormir=esperas.append, **extra,
    )
    return cliente, esperas


# ---------- Cuándo se cambia de proveedor ----------
@pytest.mark.parametrize("estado", [401, 403, 404])
def test_cambia_de_proveedor_si_la_llave_o_el_modelo_fallan(tmp_path, estado):
    principal, _ = _principal_http(tmp_path, estado)
    respaldo = ClienteSimulado(guion=["respaldo"])
    assert ClienteConRespaldo(principal, respaldo).completar(MENSAJES).texto == "respaldo"


@pytest.mark.parametrize("estado", [400, 413, 422])
def test_no_cambia_de_proveedor_si_el_error_es_de_la_solicitud(tmp_path, estado):
    principal, _ = _principal_http(tmp_path, estado)
    respaldo = ClienteSimulado(guion=["respaldo"])
    with pytest.raises(ErrorLLM):
        ClienteConRespaldo(principal, respaldo).completar(MENSAJES)
    assert respaldo.total_llamadas == 0


def test_cambia_de_proveedor_si_se_agotan_los_reintentos_por_limite(tmp_path):
    principal, _ = _principal_http(tmp_path, 429, max_intentos=2)
    respaldo = ClienteSimulado(guion=["respaldo"])
    assert ClienteConRespaldo(principal, respaldo).completar(MENSAJES).texto == "respaldo"


def test_si_el_proveedor_pide_esperar_mucho_se_cede_al_respaldo_sin_dormir(tmp_path):
    principal, esperas = _principal_http(
        tmp_path, 429, cabeceras={"retry-after": "40"}, espera_aceptable=5.0
    )
    respaldo = ClienteSimulado(guion=["respaldo"])
    assert ClienteConRespaldo(principal, respaldo).completar(MENSAJES).texto == "respaldo"
    assert esperas == []  # la demo no se queda bloqueada esperando


def test_reglas_de_debe_usar_respaldo():
    assert debe_usar_respaldo(ErrorLLM("límite", reintentable=True))
    assert debe_usar_respaldo(ErrorLLM("sin llave"))  # sin código HTTP: configuración
    assert debe_usar_respaldo(ErrorLLM("llave mala", codigo_http=401))
    assert not debe_usar_respaldo(ErrorLLM("solicitud mala", codigo_http=400))


# ---------- Registro de proveedor y modelo ----------
def test_la_bitacora_anota_proveedor_y_modelo_de_cada_llamada(tmp_path):
    bitacora = Bitacora(carpeta=tmp_path)
    ejecucion = bitacora.abrir("prueba")
    cliente = ClienteConLimites(
        ClienteSimulado(guion=["ok"], modelo="modelo-x"), ControlLimites(), bitacora, ejecucion
    )
    cliente.completar(MENSAJES)
    resultado = bitacora.leer(ejecucion.id).eventos[0].resultado
    assert resultado["proveedor"] == "simulado"
    assert resultado["modelo"] == "modelo-x"


def test_el_evento_de_respaldo_dice_de_que_modelo_a_cual(tmp_path):
    bitacora = Bitacora(carpeta=tmp_path)
    ejecucion = bitacora.abrir("prueba")
    principal = ClienteSimulado(errores={1: ErrorLLM("límite", reintentable=True)}, modelo="grande")
    respaldo = ClienteSimulado(guion=["ok"], modelo="de-respaldo")
    ClienteConRespaldo(principal, respaldo, bitacora, ejecucion).completar(MENSAJES)
    argumentos = bitacora.leer(ejecucion.id).eventos[0].argumentos
    assert argumentos["de"] == "grande"
    assert argumentos["a"] == "de-respaldo"


# ---------- Topes compartidos entre roles ----------
def test_los_dos_roles_comparten_el_mismo_tope_de_llamadas(monkeypatch):
    monkeypatch.setattr(
        fabrica, "construir_cliente",
        lambda proveedor, api_key, modelo, **extra: ClienteSimulado(guion=["a"] * 5, modelo=modelo),
    )
    monkeypatch.setattr(config, "LLM_FALLBACK_PROVIDER", "")
    limites = ControlLimites(max_llamadas_llm=2)

    grande = crear_cliente("principal", limites=limites)
    ligero = crear_cliente("ligero", limites=limites)
    grande.completar(MENSAJES)
    ligero.completar(MENSAJES)
    with pytest.raises(ErrorLimite):
        grande.completar(MENSAJES)
    assert limites.llamadas_llm == 2