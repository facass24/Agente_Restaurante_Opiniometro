"""Pruebas de la validación de entradas del agente."""

import pytest

from agente import config
from agente.errores import ErrorValidacion
from agente.validacion import validar_lote, validar_resena


def test_una_resena_valida_pasa():
    assert validar_resena("  La comida estuvo fría y el servicio fue lento.  ") == (
        "La comida estuvo fría y el servicio fue lento."
    )


@pytest.mark.parametrize(
    "texto",
    ["", "   ", "ab", "12345 !!!", "a" * 5001, None, 123],
)
def test_resenas_invalidas_lanzan_error_de_validacion(texto):
    with pytest.raises(ErrorValidacion):
        validar_resena(texto)


def test_el_mensaje_de_error_es_legible():
    with pytest.raises(ErrorValidacion) as error:
        validar_resena("   ")
    assert "Value error" not in error.value.mensaje
    assert "vacía" in error.value.mensaje


def test_un_lote_valido_pasa():
    assert validar_lote(["La comida estuvo fría", "Excelente atención"]) == [
        "La comida estuvo fría",
        "Excelente atención",
    ]


@pytest.mark.parametrize("lote", [[], None, "texto suelto"])
def test_lotes_vacios_o_mal_formados_fallan(lote):
    with pytest.raises(ErrorValidacion):
        validar_lote(lote)


def test_un_lote_que_excede_el_maximo_falla():
    lote = ["La comida estuvo fría"] * (config.MAX_RESENAS_POR_SOLICITUD + 1)
    with pytest.raises(ErrorValidacion) as error:
        validar_lote(lote)
    assert "máximo" in error.value.mensaje


def test_un_lote_con_una_resena_mala_falla():
    with pytest.raises(ErrorValidacion):
        validar_lote(["La comida estuvo fría", "   "])