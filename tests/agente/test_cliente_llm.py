"""Pruebas del cliente LLM real. No usan red ni llave: el proveedor es falso."""

import httpx
import pytest

from agente.cliente_llm import ClienteLLM
from agente.esquemas import ErrorLLM, Mensaje

MENSAJES = [Mensaje(rol="user", contenido="Di hola")]

CUERPO_OK = {
    "choices": [{"message": {"content": "Hola"}}],
    "usage": {"prompt_tokens": 5, "completion_tokens": 2},
}


def _proveedor_falso(respuestas):
    """Devuelve (transporte, peticiones). Cada petición consume una respuesta de la lista."""
    peticiones = []

    def manejador(peticion):
        peticiones.append(peticion)
        estado, cuerpo, cabeceras = respuestas.pop(0)
        return httpx.Response(estado, json=cuerpo, headers=cabeceras)

    return httpx.MockTransport(manejador), peticiones


def _cliente(tmp_path, respuestas, **extra):
    transporte, peticiones = _proveedor_falso(respuestas)
    esperas = []
    cliente = ClienteLLM(
        proveedor="groq",
        api_key="llave-de-prueba",
        modelo="modelo-de-prueba",
        cache_dir=tmp_path,
        transporte=transporte,
        dormir=esperas.append,  # no espera de verdad: solo anota cuánto habría esperado
        **extra,
    )
    return cliente, peticiones, esperas


def test_respuesta_exitosa(tmp_path):
    cliente, peticiones, _ = _cliente(tmp_path, [(200, CUERPO_OK, {})])
    respuesta = cliente.completar(MENSAJES)
    assert respuesta.texto == "Hola"
    assert respuesta.tokens_entrada == 5
    assert respuesta.desde_cache is False
    assert peticiones[0].headers["authorization"] == "Bearer llave-de-prueba"


def test_la_segunda_llamada_identica_sale_de_la_cache(tmp_path):
    cliente, peticiones, _ = _cliente(tmp_path, [(200, CUERPO_OK, {})])
    cliente.completar(MENSAJES)
    segunda = cliente.completar(MENSAJES)
    assert segunda.desde_cache is True
    assert segunda.texto == "Hola"
    assert len(peticiones) == 1
    assert cliente.llamadas_reales == 1
    assert cliente.aciertos_cache == 1


def test_un_429_se_reintenta_y_luego_funciona(tmp_path):
    cliente, peticiones, esperas = _cliente(
        tmp_path, [(429, {}, {}), (200, CUERPO_OK, {})], espera_base=1.0
    )
    respuesta = cliente.completar(MENSAJES)
    assert respuesta.texto == "Hola"
    assert len(peticiones) == 2
    assert cliente.llamadas_reales == 2
    assert esperas == [1.0]


def test_respeta_retry_after(tmp_path):
    cliente, _, esperas = _cliente(
        tmp_path, [(429, {}, {"retry-after": "7"}), (200, CUERPO_OK, {})]
    )
    cliente.completar(MENSAJES)
    assert esperas == [7.0]


def test_la_espera_crece_en_cada_reintento(tmp_path):
    cliente, _, esperas = _cliente(
        tmp_path,
        [(503, {}, {}), (503, {}, {}), (200, CUERPO_OK, {})],
        espera_base=1.0,
    )
    cliente.completar(MENSAJES)
    assert esperas == [1.0, 2.0]


def test_se_rinde_tras_los_intentos_maximos(tmp_path):
    cliente, peticiones, esperas = _cliente(
        tmp_path, [(429, {}, {})] * 3, max_intentos=3
    )
    with pytest.raises(ErrorLLM) as error:
        cliente.completar(MENSAJES)
    assert error.value.reintentable is True
    assert len(peticiones) == 3
    assert len(esperas) == 2  # no espera después del último intento


def test_un_error_de_llave_no_se_reintenta(tmp_path):
    cliente, peticiones, esperas = _cliente(tmp_path, [(401, {}, {})])
    with pytest.raises(ErrorLLM):
        cliente.completar(MENSAJES)
    assert len(peticiones) == 1
    assert esperas == []


def test_sin_llave_lanza_error_claro_y_no_llama_al_proveedor(tmp_path):
    transporte, peticiones = _proveedor_falso([])
    cliente = ClienteLLM(
        proveedor="groq", api_key="", modelo="m", cache_dir=tmp_path, transporte=transporte
    )
    with pytest.raises(ErrorLLM) as error:
        cliente.completar(MENSAJES)
    assert "LLM_API_KEY" in error.value.mensaje
    assert peticiones == []


def test_crear_el_cliente_sin_configuracion_no_falla(tmp_path):
    ClienteLLM(proveedor="", api_key="", modelo="", cache_dir=tmp_path)


def test_respuesta_con_formato_inesperado(tmp_path):
    cliente, _, _ = _cliente(tmp_path, [(200, {"otra_cosa": 1}, {})])
    with pytest.raises(ErrorLLM):
        cliente.completar(MENSAJES)


def test_con_un_modelo_de_razonamiento_pide_poco_razonamiento(tmp_path):
    import json

    cliente, peticiones, _ = _cliente(tmp_path, [(200, CUERPO_OK, {})])
    cliente.modelo = "openai/gpt-oss-120b"
    cliente.completar(MENSAJES)
    cuerpo = json.loads(peticiones[0].content)
    assert cuerpo["reasoning_effort"] == "low"
    assert cuerpo["max_completion_tokens"] == 500
