"""Pruebas del router con un cliente simulado: no usan red ni cuota."""

import json

import pytest

from agente.cliente_simulado import ClienteSimulado
from agente.esquemas import ErrorLLM
from agente.router import Router

RESENA = "La comida llegó fría y el mesero fue grosero."


def _json(intencion, confianza=0.95, texto=None, motivo="prueba"):
    return json.dumps(
        {"intencion": intencion, "confianza": confianza, "motivo": motivo, "texto_resena": texto}
    )


def _router(*respuestas):
    cliente = ClienteSimulado(guion=list(respuestas))
    return Router(cliente), cliente


def test_atender_resena_con_texto_valido():
    router, _ = _router(_json("atender_resena", texto=RESENA))
    decision = router.decidir(f'Responde esta reseña: "{RESENA}"')
    assert decision.intencion == "atender_resena"
    assert decision.texto_resena == RESENA


def test_incompleta():
    router, _ = _router(_json("incompleta"))
    assert router.decidir("Necesito responder una reseña").intencion == "incompleta"


def test_fuera_de_alcance():
    router, _ = _router(_json("fuera_de_alcance"))
    assert router.decidir("¿Cómo se prepara un ceviche?").intencion == "fuera_de_alcance"


def test_mensaje_vacio_no_llama_al_modelo():
    router, cliente = _router()
    decision = router.decidir("   ")
    assert decision.intencion == "incompleta"
    assert cliente.total_llamadas == 0


def test_confianza_baja_pide_aclaracion():
    router, _ = _router(_json("fuera_de_alcance", confianza=0.4))
    assert router.decidir("hola").intencion == "incompleta"


def test_json_envuelto_en_bloque_de_codigo():
    envuelto = "```json\n" + _json("fuera_de_alcance") + "\n```"
    router, _ = _router(envuelto)
    assert router.decidir("¿Qué hora es?").intencion == "fuera_de_alcance"


@pytest.mark.parametrize("respuesta", ["no es json", "{}", '{"intencion": "otra", "confianza": 0.9}'])
def test_respuesta_ilegible_pide_aclaracion(respuesta):
    router, _ = _router(respuesta)
    assert router.decidir("algo").intencion == "incompleta"


def test_la_resena_inventada_por_el_modelo_se_descarta():
    router, _ = _router(_json("atender_resena", texto="Una reseña que nadie escribió."))
    decision = router.decidir("Responde la reseña del cliente de ayer")
    assert decision.intencion == "incompleta"


def test_error_del_llm_sube():
    cliente = ClienteSimulado(errores={1: ErrorLLM("caído")})
    with pytest.raises(ErrorLLM):
        Router(cliente).decidir("hola")