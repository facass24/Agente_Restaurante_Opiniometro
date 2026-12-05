"""Pruebas de las listas de palabras por tema (sin modelo de lenguaje)."""

import pytest

from agente.temas import buscar_temas, normalizar, ordenar_por_prioridad


@pytest.mark.parametrize(
    "texto, tema",
    [
        ("El mesero fue muy grosero con nosotros", "trato_personal"),
        ("Esperamos una hora para que nos atendieran", "tiempo_espera"),
        ("Se equivocaron con nuestro pedido", "servicio"),
        ("La sopa llegó fría y sin sabor", "comida"),
        ("Todo estaba carísimo", "precio"),
        ("Los precios son abusivos", "precio"),
        ("Encontré una cucaracha en la mesa", "higiene_salud"),
    ],
)
def test_detecta_cada_tema(texto, tema):
    assert tema in buscar_temas(texto)


@pytest.mark.parametrize(
    "texto",
    ["Me intoxiqué con el pollo", "me intoxique con el pollo", "ME INTOXICÓ", "Sufrí una intoxicación"],
)
def test_urgencia_sin_importar_tildes_ni_mayusculas(texto):
    assert "higiene_salud" in buscar_temas(texto)


@pytest.mark.parametrize("texto", ["Tuve diarea toda la noche", "Me dio bomito", "Me intosicaron"])
def test_variantes_de_ortografia_frecuentes(texto):
    assert "higiene_salud" in buscar_temas(texto)


def test_no_confunde_palabras_parecidas():
    # "tarde" (momento del día) y "esperaba" (expectativa) no deben marcar tiempo de espera.
    assert "tiempo_espera" not in buscar_temas("Fuimos por la tarde y esperaba más del lugar")
    # "pelota" no es "pelo".
    assert "higiene_salud" not in buscar_temas("Los niños jugaron a la pelota")


def test_la_negacion_no_se_interpreta():
    # Decisión de seguridad: ante la duda, urgente. Esto se marca aunque la frase niegue el problema.
    assert "higiene_salud" in buscar_temas("Gracias a Dios no me intoxiqué")


def test_sin_coincidencias():
    assert buscar_temas("Nada especial que comentar") == {}


def test_normalizar():
    assert normalizar("Intoxicación Ñandú") == "intoxicacion nandu"


def test_orden_por_prioridad():
    assert ordenar_por_prioridad(["comida", "tiempo_espera", "higiene_salud"]) == [
        "higiene_salud",
        "tiempo_espera",
        "comida",
    ]


def test_frases_hechas_no_marcan_urgencia():
    assert "higiene_salud" not in buscar_temas("Sentimos que nos estaban tomando el pelo con los precios")
    assert "higiene_salud" not in buscar_temas("Se salvó por un pelo")


def test_un_pelo_en_la_comida_sigue_siendo_urgente():
    assert "higiene_salud" in buscar_temas("Encontré un pelo en la sopa")


def test_plato_sucio_que_no_retiraron_es_servicio_no_higiene():
    encontrados = buscar_temas("Los aperitivos llegaron sin haber retirado el plato sucio")
    assert "higiene_salud" not in encontrados


def test_suciedad_real_sigue_siendo_urgente():
    assert "higiene_salud" in buscar_temas("Los baños estaban sucios y sin papel")
    # Aunque se hable de retirar platos, si el sucio está lejos, no se excluye.
    assert "higiene_salud" in buscar_temas("Retiraron el plato rápido pero luego vimos que el piso estaba sucio")


def test_asqueroso_se_refiere_a_la_comida_no_a_la_higiene():
    encontrados = buscar_temas("El pollo estaba asqueroso, con consistencia de látex")
    assert "higiene_salud" not in encontrados
    assert "comida" in encontrados

@pytest.mark.parametrize(
    "texto",
    [
        "Lamentablemente acabé con una infección estomacal muy fuerte",
        "El lugar me dio un parásito",
        "Tuve gastritis después de cenar",
        "Me cayó una indigestión terrible",
    ],
)
def test_detecta_otras_formas_de_enfermedad(texto):
    assert "higiene_salud" in buscar_temas(texto)


@pytest.mark.parametrize(
    "texto",
    [
        "El menú dice picante pero es súper picosa, hasta el estómago me ardió",
        "No malgastes tu estómago en este lugar",
        "Es un dolor llegar hasta allí",
    ],
)
def test_expresiones_con_estomago_o_dolor_no_son_urgentes(texto):
    assert "higiene_salud" not in buscar_temas(texto)
