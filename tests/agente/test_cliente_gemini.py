"""Pruebas del cliente de Gemini. No usan red ni llave: el proveedor es falso."""

import json

import httpx
import pytest

from agente.cliente_gemini import ClienteGemini
from agente.esquemas import ErrorLLM, Mensaje

MENSAJES = [
    Mensaje(rol="system", contenido="Eres un asistente amable."),
    Mensaje(rol="user", contenido="Hola"),
    Mensaje(rol="assistant", contenido="¡Hola!"),
    Mensaje(rol="user", contenido="Di algo breve"),
]

CUERPO_OK = {
    "candidates": [{"content": {"role": "model", "parts": [{"text": "Claro, "}, {"text": "aquí estoy."}]}}],
    "usageMetadata": {"promptTokenCount": 11, "candidatesTokenCount": 4},
}


def _cliente(tmp_path, respuestas):
    peticiones = []

    def manejador(peticion):
        peticiones.append(peticion)
        estado, cuerpo = respuestas.pop(0)
        return httpx.Response(estado, json=cuerpo)

    esperas = []
    cliente = ClienteGemini(
        proveedor="gemini",
        api_key="llave-de-prueba",
        modelo="gemini-3.5-flash-lite",
        cache_dir=tmp_path,
        transporte=httpx.MockTransport(manejador),
        dormir=esperas.append,
    )
    return cliente, peticiones, esperas


def test_arma_la_peticion_con_el_formato_de_gemini(tmp_path):
    cliente, peticiones, _ = _cliente(tmp_path, [(200, CUERPO_OK)])
    cliente.completar(MENSAJES, max_tokens=300, temperatura=0.1)

    peticion = peticiones[0]
    assert str(peticion.url).endswith("/models/gemini-3.5-flash-lite:generateContent")
    assert peticion.headers["x-goog-api-key"] == "llave-de-prueba"
    assert "authorization" not in peticion.headers

    cuerpo = json.loads(peticion.content)
    assert cuerpo["systemInstruction"]["parts"][0]["text"] == "Eres un asistente amable."
    assert [c["role"] for c in cuerpo["contents"]] == ["user", "model", "user"]
    assert cuerpo["generationConfig"] == {"maxOutputTokens": 300, "temperature": 0.1}


def test_une_las_partes_de_la_respuesta_y_cuenta_tokens(tmp_path):
    cliente, _, _ = _cliente(tmp_path, [(200, CUERPO_OK)])
    respuesta = cliente.completar(MENSAJES)
    assert respuesta.texto == "Claro, aquí estoy."
    assert respuesta.modelo == "gemini-3.5-flash-lite"
    assert respuesta.tokens_entrada == 11
    assert respuesta.tokens_salida == 4


def test_reutiliza_cache_y_reintento(tmp_path):
    cliente, peticiones, esperas = _cliente(tmp_path, [(429, {}), (200, CUERPO_OK)])
    cliente.completar(MENSAJES)
    assert esperas == [1.0]
    segunda = cliente.completar(MENSAJES)
    assert segunda.desde_cache is True
    assert len(peticiones) == 2


def test_respuesta_sin_texto_lanza_error(tmp_path):
    # Pasa cuando el modelo agota los tokens antes de escribir: no trae "parts".
    sin_texto = {"candidates": [{"content": {"role": "model"}, "finishReason": "MAX_TOKENS"}]}
    cliente, _, _ = _cliente(tmp_path, [(200, sin_texto)])
    with pytest.raises(ErrorLLM):
        cliente.completar(MENSAJES)