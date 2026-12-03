"""Pruebas del endpoint de estado del agente."""


def test_estado_agente_responde(client):
    respuesta = client.get("/api/v1/agente/estado")
    assert respuesta.status_code == 200
    datos = respuesta.json()
    assert datos["disponible"] is True
    assert isinstance(datos["herramientas"], list)
    assert isinstance(datos["llm_configurado"], bool)
