"""Pruebas de las herramientas y del ejecutor. El servicio es falso salvo en la última."""

from types import SimpleNamespace

import pytest

from agente.errores import ErrorHerramienta, ErrorLimite, ErrorValidacion
from agente.herramientas import EjecutorHerramientas, HerramientaPredecir
from agente.limites import ControlLimites
from agente.registro import Bitacora


class ServicioFalso:
    """Imita a ServicioPrediccion.predecir sin cargar el modelo."""

    def __init__(self):
        self.llamadas = []

    def predecir(self, texto):
        self.llamadas.append(texto)
        return SimpleNamespace(
            clase="negativo",
            probabilidad=0.93456789,
            confianza_porcentaje=93.5,
            modelo_usado="falso",
            preprocesamiento="pesado, no debe llegar al LLM",
        )


class ServicioCaido:
    def predecir(self, texto):
        raise RuntimeError("el modelo no cargó")


def _ejecutor(tmp_path, servicio, **limites):
    bitacora = Bitacora(carpeta=tmp_path)
    ejecucion = bitacora.abrir("prueba")
    ejecutor = EjecutorHerramientas(
        [HerramientaPredecir(servicio)], ControlLimites(**limites), bitacora, ejecucion
    )
    return ejecutor, bitacora, ejecucion


def test_predecir_devuelve_el_resumen_y_deja_rastro(tmp_path):
    ejecutor, bitacora, ejecucion = _ejecutor(tmp_path, ServicioFalso())
    resultado = ejecutor.ejecutar("predecir", {"texto": "El servicio fue pésimo"})

    assert resultado == {
        "clase": "negativo",
        "probabilidad": 0.9346,
        "confianza_porcentaje": 93.5,
        "modelo_usado": "falso",
    }
    evento = bitacora.leer(ejecucion.id).eventos[0]
    assert evento.tipo == "herramienta"
    assert evento.nombre == "predecir"
    assert evento.resultado["clase"] == "negativo"


def test_una_herramienta_inexistente_falla_con_mensaje_claro(tmp_path):
    ejecutor, bitacora, ejecucion = _ejecutor(tmp_path, ServicioFalso())
    with pytest.raises(ErrorHerramienta) as error:
        ejecutor.ejecutar("borrar_todo", {})
    assert "no existe" in error.value.mensaje
    assert bitacora.leer(ejecucion.id).eventos[0].tipo == "error"


def test_argumentos_invalidos_no_llegan_al_servicio(tmp_path):
    servicio = ServicioFalso()
    ejecutor, _, _ = _ejecutor(tmp_path, servicio)
    with pytest.raises(ErrorValidacion):
        ejecutor.ejecutar("predecir", {"texto": "   "})
    with pytest.raises(ErrorValidacion):
        ejecutor.ejecutar("predecir", {})
    assert servicio.llamadas == []


def test_al_pasarse_del_tope_de_herramientas_lanza_error_de_limite(tmp_path):
    ejecutor, _, _ = _ejecutor(tmp_path, ServicioFalso(), max_llamadas_herramientas=1)
    ejecutor.ejecutar("predecir", {"texto": "La comida estuvo fría"})
    with pytest.raises(ErrorLimite):
        ejecutor.ejecutar("predecir", {"texto": "La comida estuvo fría"})


def test_servicio_caido_da_mensaje_amable_y_detalle_en_la_bitacora(tmp_path):
    """Caso de prueba n.º 5 del enunciado: fallo del servicio de predicción."""
    ejecutor, bitacora, ejecucion = _ejecutor(tmp_path, ServicioCaido())
    with pytest.raises(ErrorHerramienta) as error:
        ejecutor.ejecutar("predecir", {"texto": "La comida estuvo fría"})

    assert "no está disponible" in error.value.mensaje
    assert "RuntimeError" not in error.value.mensaje  # el usuario no ve el detalle técnico
    evento = bitacora.leer(ejecucion.id).eventos[-1]
    assert evento.tipo == "error"
    assert "RuntimeError" in evento.resultado  # pero la bitácora sí lo guarda


def test_integracion_con_el_clasificador_real(tmp_path):
    from api.service import ServicioPrediccion

    ejecutor, _, _ = _ejecutor(tmp_path, ServicioPrediccion())
    resultado = ejecutor.ejecutar(
        "predecir", {"texto": "El servicio fue pésimo y la comida llegó fría"}
    )
    assert resultado["clase"] == "negativo"