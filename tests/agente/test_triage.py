"""Pruebas del triage con cliente simulado: no usan red ni cuota."""

import json

from agente.cliente_simulado import ClienteSimulado
from agente.esquemas import ErrorLLM
from agente.triage import Triage


def _llm(temas, urgente=False, motivo="prueba"):
    return json.dumps({"temas": temas, "urgente": urgente, "motivo": motivo})


def test_varios_temas_con_principal_por_prioridad():
    cliente = ClienteSimulado()
    triage = Triage(cliente).evaluar("Esperamos una hora y la comida llegó fría", negativa=True)
    assert triage.temas == ["tiempo_espera", "comida"]
    assert triage.tema_principal == "tiempo_espera"
    assert triage.urgencia == "normal" and triage.metodo == "reglas"
    assert cliente.total_llamadas == 0  # con tema por reglas no se gasta ninguna llamada


def test_higiene_o_salud_es_urgente_y_principal():
    triage = Triage(ClienteSimulado()).evaluar(
        "El mesero fue grosero y encontré un pelo en el plato", negativa=True
    )
    assert triage.urgencia == "urgente"
    assert triage.tema_principal == "higiene_salud"
    assert "pelo" in triage.palabras_detectadas["higiene_salud"]


def test_positiva_sin_urgencia_no_hace_triage():
    cliente = ClienteSimulado()
    assert Triage(cliente).evaluar("Todo estuvo delicioso", negativa=False) is None
    assert cliente.total_llamadas == 0


def test_positiva_con_palabra_de_salud_se_avisa():
    triage = Triage(ClienteSimulado()).evaluar("Rico todo, pero después me enfermé", negativa=False)
    assert triage is not None and triage.urgencia == "urgente"


def test_sin_temas_por_reglas_consulta_al_modelo_ligero():
    cliente = ClienteSimulado(guion=[_llm(["otros"])])
    triage = Triage(cliente).evaluar("No volveré jamás a este lugar", negativa=True)
    assert triage.metodo == "llm" and triage.tema_principal == "otros"
    assert cliente.total_llamadas == 1


def test_el_modelo_puede_subir_la_urgencia():
    cliente = ClienteSimulado(guion=[_llm(["comida"], urgente=True)])
    triage = Triage(cliente).evaluar("Algo raro tenía mi pedido", negativa=True)
    assert triage.urgencia == "urgente"
    assert "higiene_salud" in triage.temas


def test_el_modelo_no_puede_bajar_una_urgencia_de_las_reglas():
    # Las reglas ya hallaron un tema (y la urgencia), así que el modelo ni siquiera se consulta.
    cliente = ClienteSimulado(guion=[_llm(["comida"], urgente=False)])
    triage = Triage(cliente).evaluar("Me intoxiqué", negativa=True)
    assert triage.urgencia == "urgente"
    assert cliente.total_llamadas == 0


def test_json_invalido_degrada_a_otros_y_marca_incompleto():
    triage = Triage(ClienteSimulado(guion=["no es json"])).evaluar("No volveré jamás", negativa=True)
    assert triage.tema_principal == "otros" and triage.urgencia == "normal"
    assert triage.triage_incompleto and triage.metodo == "degradado"


def test_error_del_modelo_degrada_sin_bloquear():
    cliente = ClienteSimulado(errores={1: ErrorLLM("caído")})
    triage = Triage(cliente).evaluar("No volveré jamás", negativa=True)
    assert triage.triage_incompleto and triage.tema_principal == "otros"


def test_temas_inventados_por_el_modelo_se_descartan():
    cliente = ClienteSimulado(guion=[_llm(["astrologia"])])
    triage = Triage(cliente).evaluar("No volveré jamás", negativa=True)
    assert triage.triage_incompleto


def test_sin_cliente_degrada():
    triage = Triage(None).evaluar("No volveré jamás", negativa=True)
    assert triage.triage_incompleto