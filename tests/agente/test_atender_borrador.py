"""Pruebas de atender con la cadena de redacción integrada (clientes y servicio simulados)."""

import json
from types import SimpleNamespace

from agente.agente import AgenteResenas
from agente.cliente_simulado import ClienteSimulado
from agente.esquemas import ErrorLLM
from agente.limites import ClienteConLimites
from agente.registro import Bitacora

RESENA = "La comida llegó fría y el mesero fue grosero."
URGENTE = "Me intoxiqué con el pollo y terminé en el hospital."

LIMPIO = (
    "Hola, lamentamos que la comida no haya llegado a la temperatura esperada y que la atención "
    "no haya estado a la altura. Su experiencia nos preocupa y la compartiremos con el equipo para "
    "revisarla. Agradecemos que nos haya escrito."
)
EXTRACCION = json.dumps({"motivo_principal": "Queja de la reseña", "hechos": [], "pide_cliente": ""})
VERIFICACION_OK = json.dumps({"cumple": True, "problemas": []})


class ServicioFalso:
    def __init__(self, clase="negativo"):
        self.clase = clase

    def predecir(self, texto):
        return SimpleNamespace(
            clase=self.clase, probabilidad=0.93, confianza_porcentaje=93.0, modelo_usado="falso"
        )


def _router(texto):
    return json.dumps(
        {"intencion": "atender_resena", "confianza": 0.95, "motivo": "prueba", "texto_resena": texto}
    )


def _agente(tmp_path, principal, ligero, servicio=None):
    def fabrica(rol, limites=None, bitacora=None, ejecucion=None):
        cliente = ligero if rol == "ligero" else principal
        return ClienteConLimites(cliente, limites, bitacora, ejecucion)

    bitacora = Bitacora(carpeta=tmp_path)
    return AgenteResenas(servicio or ServicioFalso(), bitacora, fabrica), bitacora


def test_una_resena_negativa_termina_con_un_borrador_pendiente(tmp_path):
    principal = ClienteSimulado(guion=[EXTRACCION, LIMPIO])
    ligero = ClienteSimulado(guion=[_router(RESENA), VERIFICACION_OK])
    agente, bitacora = _agente(tmp_path, principal, ligero)

    respuesta = agente.atender(f'Responde esta reseña: "{RESENA}"')

    assert respuesta.exito and respuesta.borrador is not None
    assert respuesta.borrador.estado == "sin_observaciones"
    assert respuesta.borrador.texto == LIMPIO
    assert "borrador" in respuesta.mensaje
    tipos = [e.tipo for e in bitacora.leer(respuesta.ejecucion_id).eventos]
    assert {"ruta", "herramienta", "triage", "extraccion", "redaccion", "verificacion"} <= set(tipos)
    assert (principal.total_llamadas, ligero.total_llamadas) == (2, 2)


def test_una_resena_positiva_no_genera_borrador(tmp_path):
    principal = ClienteSimulado()
    ligero = ClienteSimulado(guion=[_router("Todo estuvo delicioso, volveremos.")])
    agente, _ = _agente(tmp_path, principal, ligero, ServicioFalso("positivo"))

    respuesta = agente.atender("Responde esta reseña: Todo estuvo delicioso, volveremos.")

    assert respuesta.exito and respuesta.borrador is None
    assert principal.total_llamadas == 0


def test_una_queja_urgente_sale_marcada_y_con_reglas_estrictas(tmp_path):
    principal = ClienteSimulado(guion=[EXTRACCION, LIMPIO])
    ligero = ClienteSimulado(guion=[_router(URGENTE), VERIFICACION_OK])
    agente, _ = _agente(tmp_path, principal, ligero)

    respuesta = agente.atender(f"Responde esta reseña: {URGENTE}")

    assert respuesta.borrador.urgente is True
    assert "URGENTE" in respuesta.mensaje
    assert "No confirmes ni niegues la causa" in principal.llamadas[1][0].contenido


def test_si_el_modelo_principal_cae_igual_se_entrega_la_clasificacion(tmp_path):
    principal = ClienteSimulado(errores={1: ErrorLLM("caído"), 2: ErrorLLM("caído")})
    ligero = ClienteSimulado(guion=[_router(RESENA)])
    agente, bitacora = _agente(tmp_path, principal, ligero)

    respuesta = agente.atender(f'Responde esta reseña: "{RESENA}"')

    assert respuesta.exito and respuesta.borrador is None
    assert respuesta.clasificacion["clase"] == "negativo"
    assert "no pude preparar el borrador" in respuesta.mensaje.lower()
    tipos = [e.tipo for e in bitacora.leer(respuesta.ejecucion_id).eventos]
    assert "error" in tipos


def test_un_borrador_con_problemas_avisa_que_tiene_observaciones(tmp_path):
    con_promesa = LIMPIO + " Le devolveremos su dinero."
    otra = LIMPIO + " Le daremos un descuento."
    principal = ClienteSimulado(guion=[EXTRACCION, con_promesa, otra])
    ligero = ClienteSimulado(guion=[_router(RESENA)])
    agente, _ = _agente(tmp_path, principal, ligero)

    respuesta = agente.atender(f'Responde esta reseña: "{RESENA}"')

    assert respuesta.borrador.estado == "con_observaciones"
    assert "observaciones" in respuesta.mensaje


def test_el_peor_caso_de_toda_la_solicitud_usa_siete_llamadas(tmp_path):
    """Router, triage, extraer, redactar, verificar, reescribir y verificar de nuevo."""
    from agente import config

    texto = "No volveré jamás a este lugar, una decepción total."
    triage_llm = json.dumps({"temas": ["otros"], "urgente": False, "motivo": "prueba"})
    no_cumple = json.dumps(
        {"cumple": False, "problemas": [{"regla": "Tono", "detalle": "suena defensivo"}]}
    )
    principal = ClienteSimulado(guion=[EXTRACCION, LIMPIO, LIMPIO])
    ligero = ClienteSimulado(guion=[_router(texto), triage_llm, no_cumple, VERIFICACION_OK])
    agente, _ = _agente(tmp_path, principal, ligero)

    respuesta = agente.atender(f"Responde esta reseña: {texto}")

    total = principal.total_llamadas + ligero.total_llamadas
    assert total == 7
    assert total <= config.MAX_LLAMADAS_LLM
    assert respuesta.exito and respuesta.borrador.intentos == 2


def test_la_resena_negativa_deja_un_borrador_pendiente(tmp_path):
    principal = ClienteSimulado(guion=[EXTRACCION, LIMPIO])
    ligero = ClienteSimulado(guion=[_router(RESENA), VERIFICACION_OK])
    agente, bitacora = _agente(tmp_path, principal, ligero)

    respuesta = agente.atender(f"Responde esta reseña: {RESENA}")

    pendientes = agente.aprobacion.listar("pendiente")
    assert [b.id for b in pendientes] == [respuesta.borrador.id]
    assert not pendientes[0].publicado_simulado  # mientras esté pendiente no se publica nada
    assert "borrador_pendiente" in [e.tipo for e in bitacora.leer(respuesta.ejecucion_id).eventos]


def test_una_resena_positiva_no_crea_borrador(tmp_path):
    principal = ClienteSimulado()
    ligero = ClienteSimulado(guion=[_router("Todo delicioso, gracias.")])
    agente, _ = _agente(tmp_path, principal, ligero, servicio=ServicioFalso(clase="positivo"))
    agente.atender("Responde esta reseña: Todo delicioso, gracias.")
    assert agente.aprobacion.listar() == []


def test_una_positiva_con_palabra_de_salud_si_genera_borrador_urgente(tmp_path, monkeypatch):
    """El clasificador se equivoca con 1 de cada 5 negativas; el barrido de urgencia (código) lo cubre."""
    from agente import config

    monkeypatch.setattr(config, "RESTAURANTE_CONTACTO", "")
    texto = "Todo muy rico, pero después me intoxiqué y pasé la noche con vómitos."
    principal = ClienteSimulado(guion=[EXTRACCION, LIMPIO])
    ligero = ClienteSimulado(guion=[_router(texto), VERIFICACION_OK])
    agente, _ = _agente(tmp_path, principal, ligero, ServicioFalso("positivo"))

    respuesta = agente.atender(f"Responde esta reseña: {texto}")

    assert respuesta.clasificacion["clase"] == "positivo"
    assert respuesta.triage.urgencia == "urgente"
    assert respuesta.borrador is not None and respuesta.borrador.urgente is True
    assert "Aunque el clasificador la marcó como positiva" in respuesta.mensaje
    pendientes = agente.aprobacion.listar("pendiente")
    assert [b.id for b in pendientes] == [respuesta.borrador.id]
    assert pendientes[0].urgente and pendientes[0].exige_confirmacion


def test_una_positiva_urgente_si_el_modelo_cae_se_avisa_sin_borrador(tmp_path):
    texto = "Todo muy rico, pero después me intoxiqué y pasé la noche con vómitos."
    principal = ClienteSimulado(errores={1: ErrorLLM("caído"), 2: ErrorLLM("caído")})
    ligero = ClienteSimulado(guion=[_router(texto)])
    agente, _ = _agente(tmp_path, principal, ligero, ServicioFalso("positivo"))

    respuesta = agente.atender(f"Responde esta reseña: {texto}")

    assert respuesta.exito and respuesta.borrador is None
    assert respuesta.triage.urgencia == "urgente"  # la marca de urgencia se entrega igual
    assert "no pude preparar el borrador" in respuesta.mensaje.lower()


def test_si_no_se_puede_guardar_el_pendiente_igual_se_devuelve_el_borrador(tmp_path, monkeypatch):
    principal = ClienteSimulado(guion=[EXTRACCION, LIMPIO])
    ligero = ClienteSimulado(guion=[_router(RESENA), VERIFICACION_OK])
    agente, bitacora = _agente(tmp_path, principal, ligero)

    def fallar(borrador):
        raise OSError("disco lleno (simulado)")

    monkeypatch.setattr(agente.aprobacion.almacen, "guardar", fallar)

    respuesta = agente.atender(f'Responde esta reseña: "{RESENA}"')

    assert respuesta.exito and respuesta.borrador is not None
    assert "no pude guardarlo como pendiente" in respuesta.mensaje
    assert "pendiente de aprobación" not in respuesta.mensaje  # no se promete lo que no ocurrió
    ejecucion = bitacora.leer(respuesta.ejecucion_id)
    assert ejecucion.estado == "completada"  # la ejecución no queda abierta
    assert "error" in [e.tipo for e in ejecucion.eventos]


def test_si_ademas_falla_anotar_el_error_el_borrador_tampoco_se_pierde(tmp_path, monkeypatch):
    principal = ClienteSimulado(guion=[EXTRACCION, LIMPIO])
    ligero = ClienteSimulado(guion=[_router(RESENA), VERIFICACION_OK])
    agente, _ = _agente(tmp_path, principal, ligero)

    def fallar(borrador):
        raise OSError("disco lleno (simulado)")

    registrar_original = agente.bitacora.registrar

    def registrar_con_fallo(ejecucion, tipo, *args, **kwargs):
        if tipo == "error":
            raise OSError("no se puede escribir la bitácora (simulado)")
        return registrar_original(ejecucion, tipo, *args, **kwargs)

    monkeypatch.setattr(agente.aprobacion.almacen, "guardar", fallar)
    monkeypatch.setattr(agente.bitacora, "registrar", registrar_con_fallo)

    respuesta = agente.atender(f'Responde esta reseña: "{RESENA}"')

    assert respuesta.exito and respuesta.borrador is not None
    assert "no pude guardarlo como pendiente" in respuesta.mensaje


def test_el_borrador_se_guarda_y_el_mensaje_normal_no_cambia(tmp_path):
    principal = ClienteSimulado(guion=[EXTRACCION, LIMPIO])
    ligero = ClienteSimulado(guion=[_router(RESENA), VERIFICACION_OK])
    agente, _ = _agente(tmp_path, principal, ligero)
    respuesta = agente.atender(f'Responde esta reseña: "{RESENA}"')
    assert "pendiente de aprobación" in respuesta.mensaje
    assert "no pude guardarlo" not in respuesta.mensaje