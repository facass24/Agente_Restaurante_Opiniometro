"""Pruebas de AgenteResenas.atender y del endpoint POST /agente/mensaje (servicio y LLM simulados)."""

import json
from types import SimpleNamespace

import pytest

from agente.agente import AgenteResenas
from agente.cliente_simulado import ClienteSimulado
from agente.esquemas import ErrorLLM
from agente.limites import ClienteConLimites, ControlLimites
from agente.registro import Bitacora

RESENA = "La comida llegó fría y el mesero fue grosero."


class ServicioFalso:
    def predecir(self, texto):
        return SimpleNamespace(
            clase="negativo", probabilidad=0.93, confianza_porcentaje=93.0, modelo_usado="falso"
        )


class ServicioCaido:
    def predecir(self, texto):
        raise RuntimeError("el modelo no cargó")


def _json(intencion, confianza=0.95, texto=None):
    return json.dumps(
        {"intencion": intencion, "confianza": confianza, "motivo": "prueba", "texto_resena": texto}
    )


def _agente(tmp_path, *respuestas, servicio=None, errores=None):
    simulado = ClienteSimulado(guion=list(respuestas), errores=errores)

    def fabrica(rol, limites=None, bitacora=None, ejecucion=None):
        return ClienteConLimites(simulado, limites, bitacora, ejecucion)

    bitacora = Bitacora(carpeta=tmp_path)
    return AgenteResenas(servicio or ServicioFalso(), bitacora, fabrica), bitacora


def _eventos(bitacora, respuesta):
    return bitacora.leer(respuesta.ejecucion_id).eventos


def test_resena_valida_usa_el_clasificador(tmp_path):
    agente, bitacora = _agente(tmp_path, _json("atender_resena", texto=RESENA))
    respuesta = agente.atender(f'Responde esta reseña: "{RESENA}"')
    assert respuesta.exito and respuesta.ruta == "atender_resena"
    assert respuesta.clasificacion["clase"] == "negativo"
    tipos = [e.tipo for e in _eventos(bitacora, respuesta)]
    assert "ruta" in tipos and "herramienta" in tipos
    assert bitacora.leer(respuesta.ejecucion_id).estado == "completada"


def test_solicitud_incompleta_pide_la_resena(tmp_path):
    agente, _ = _agente(tmp_path, _json("incompleta"))
    respuesta = agente.atender("Responde esa reseña")
    assert respuesta.ruta == "incompleta" and respuesta.requiere_informacion
    assert respuesta.clasificacion is None


def test_fuera_de_alcance_no_usa_herramientas(tmp_path):
    agente, bitacora = _agente(tmp_path, _json("fuera_de_alcance"))
    respuesta = agente.atender("¿Cómo se prepara un ceviche?")
    assert respuesta.ruta == "fuera_de_alcance"
    assert "herramienta" not in [e.tipo for e in _eventos(bitacora, respuesta)]


def test_fallo_del_servicio_de_prediccion(tmp_path):
    agente, bitacora = _agente(
        tmp_path, _json("atender_resena", texto=RESENA), servicio=ServicioCaido()
    )
    respuesta = agente.atender(f'Responde esta reseña: "{RESENA}"')
    assert not respuesta.exito
    assert "no está disponible" in respuesta.mensaje
    assert bitacora.leer(respuesta.ejecucion_id).estado == "error"


def test_resena_demasiado_corta_pide_mas_informacion(tmp_path):
    agente, _ = _agente(tmp_path, _json("atender_resena", texto="ok"))
    respuesta = agente.atender('Responde esta reseña: "ok"')
    assert respuesta.ruta == "incompleta" and respuesta.requiere_informacion


def test_falla_el_llm(tmp_path):
    agente, bitacora = _agente(tmp_path, errores={1: ErrorLLM("proveedor caído")})
    respuesta = agente.atender("hola")
    assert not respuesta.exito and respuesta.ruta is None
    assert bitacora.leer(respuesta.ejecucion_id).estado == "error"


def test_tope_de_llamadas_al_modelo(tmp_path, monkeypatch):
    # Un tope de 0 llamadas al modelo: el router ni siquiera puede consultarlo.
    monkeypatch.setattr("agente.agente.ControlLimites", lambda: ControlLimites(max_llamadas_llm=0))
    agente, _ = _agente(tmp_path, _json("incompleta"))
    respuesta = agente.atender("hola")
    assert not respuesta.exito and "máximo" in respuesta.mensaje


def test_endpoint_mensaje(client, tmp_path):
    original = client.app.state.agente
    client.app.state.agente, _ = _agente(tmp_path, _json("fuera_de_alcance"))
    try:
        respuesta = client.post("/api/v1/agente/mensaje", json={"mensaje": "¿Qué hora es?"})
    finally:
        client.app.state.agente = original  # se devuelve el agente real a la aplicación
    assert respuesta.status_code == 200
    assert respuesta.json()["ruta"] == "fuera_de_alcance"


def test_endpoint_sin_mensaje_da_422(client):
    assert client.post("/api/v1/agente/mensaje", json={}).status_code == 422


def test_negativa_incluye_triage_y_queda_en_la_bitacora(tmp_path):
    agente, bitacora = _agente(tmp_path, _json("atender_resena", texto=RESENA))
    respuesta = agente.atender(f'Responde esta reseña: "{RESENA}"')
    assert respuesta.triage is not None
    assert respuesta.triage.tema_principal == "trato_personal"
    assert "Tema principal: trato del personal" in respuesta.mensaje
    assert "triage" in [e.tipo for e in _eventos(bitacora, respuesta)]


def test_queja_de_salud_se_marca_urgente(tmp_path):
    texto = "Pedí pollo, me intoxiqué y pasé la noche con vómitos."
    agente, _ = _agente(tmp_path, _json("atender_resena", texto=texto))
    respuesta = agente.atender(f"Responde esta reseña: {texto}")
    assert respuesta.triage.urgencia == "urgente"
    assert "URGENTE" in respuesta.mensaje


def test_positiva_con_palabra_de_salud_avisa_sin_borrador(tmp_path):
    class ServicioPositivo:
        def predecir(self, texto):
            return SimpleNamespace(
                clase="positivo", probabilidad=0.9, confianza_porcentaje=90.0, modelo_usado="falso"
            )

    texto = "Todo muy rico, pero después me enfermé del estómago."
    simulado = ClienteSimulado(guion=[_json("atender_resena", texto=texto)])

    def fabrica(rol, limites=None, bitacora=None, ejecucion=None):
        return ClienteConLimites(simulado, limites, bitacora, ejecucion)

    agente = AgenteResenas(ServicioPositivo(), Bitacora(carpeta=tmp_path), fabrica)
    respuesta = agente.atender(f"Responde esta reseña: {texto}")
    assert respuesta.triage.urgencia == "urgente"
    assert "No preparé borrador" in respuesta.mensaje