"""Pruebas de las políticas de redacción y de la revisión por código del borrador."""

import pytest

from agente import config, politicas
from agente.esquemas import (
    BorradorRespuesta,
    Problema,
    QuejaExtraida,
    ResultadoVerificacion,
)
from agente.politicas import hay_bloqueantes, reglas_como_texto, revisar_borrador

RESENA = (
    "Fui con mi familia el sábado, esperamos 50 minutos por la comida y llegó fría. "
    "El mesero fue grosero cuando reclamamos."
)
BORRADOR_LIMPIO = (
    "Hola, lamentamos que la espera y la temperatura de la comida no hayan estado a la altura "
    "de lo que usted esperaba. Lo que cuenta sobre el trato del mesero nos preocupa. "
    "Agradecemos que nos haya contado su experiencia."
)


def _reglas(problemas):
    return [p.regla for p in problemas]


def test_un_borrador_limpio_no_tiene_problemas():
    assert revisar_borrador(BORRADOR_LIMPIO, RESENA) == []


@pytest.mark.parametrize(
    "frase",
    [
        "Le devolveremos su dinero.",
        "Le daremos un descuento en su próxima visita.",
        "Su postre será de cortesía.",
        "La próxima comida es gratis.",
        "Le ofrecemos un reembolso completo.",
    ],
)
def test_detecta_compensaciones(frase):
    problemas = revisar_borrador(f"{BORRADOR_LIMPIO} {frase}", RESENA)
    assert "No prometer compensaciones" in _reglas(problemas)


@pytest.mark.parametrize(
    "frase",
    [
        "Estamos tomando medidas inmediatas.",
        "Garantizamos que no volverá a ocurrir.",
        "Vamos a capacitar a todo el personal.",
        "Hemos decidido sancionar al mesero.",
    ],
)
def test_detecta_promesas_de_medidas(frase):
    problemas = revisar_borrador(f"{BORRADOR_LIMPIO} {frase}", RESENA)
    assert "No prometer medidas ni plazos no autorizados" in _reglas(problemas)


@pytest.mark.parametrize(
    "frase",
    [
        "Fue nuestra culpa.",
        "No es aceptable lo que pasó.",
        "Somos responsables de lo ocurrido.",
        "Nos equivocamos con su pedido.",
    ],
)
def test_detecta_admision_de_culpa(frase):
    problemas = revisar_borrador(f"{BORRADOR_LIMPIO} {frase}", RESENA)
    assert "No admitir culpa ni responsabilidad" in _reglas(problemas)


@pytest.mark.parametrize(
    "frase",
    [
        "Estimado cliente, gracias por escribirnos.",
        "Estimada cliente, gracias por escribirnos.",
        "Nos gustaría invitarlo a regresar.",
        "Nos gustaría invitarla a regresar.",
        "Lamentamos que se haya sentido decepcionado.",
        "Gracias, señora.",
    ],
)
def test_detecta_genero_asumido(frase):
    problemas = revisar_borrador(f"{BORRADOR_LIMPIO} {frase}", RESENA)
    assert "No asumir el género del cliente" in _reglas(problemas)


def test_el_trato_neutro_no_se_marca():
    texto = f"{BORRADOR_LIMPIO} Nos gustaría que vuelva a visitarnos cuando lo desee."
    assert "No asumir el género del cliente" not in _reglas(revisar_borrador(texto, RESENA))


def test_detecta_cifras_y_dias_inventados():
    texto = f"{BORRADOR_LIMPIO} Revisamos que su mesa esperó 90 minutos el lunes."
    detalles = " ".join(p.detalle for p in revisar_borrador(texto, RESENA))
    assert "90" in detalles
    assert "lunes" in detalles


def test_las_cifras_y_dias_de_la_resena_se_permiten():
    texto = f"{BORRADOR_LIMPIO} Lamentamos los 50 minutos de espera del sábado."
    assert "No inventar datos" not in _reglas(revisar_borrador(texto, RESENA))


@pytest.mark.parametrize(
    "texto",
    [
        "**Hola**, lamentamos lo ocurrido.",
        "Hola.\n- Lamentamos la espera.\n- Gracias por escribir.",
        "Hola, lamentamos lo ocurrido 😊",
    ],
)
def test_detecta_formato_que_no_es_texto_plano(texto):
    assert "Texto plano" in _reglas(revisar_borrador(texto, RESENA))


def test_el_borrador_vacio_es_un_problema_bloqueante():
    problemas = revisar_borrador("   ", RESENA)
    assert hay_bloqueantes(problemas)


def test_la_longitud_es_solo_un_aviso():
    problemas = revisar_borrador("Hola, lamentamos lo ocurrido.", RESENA)
    longitud = [p for p in problemas if p.regla == "Longitud"]
    assert longitud and longitud[0].gravedad == "aviso"
    assert not hay_bloqueantes(problemas)


def test_una_queja_urgente_debe_mencionar_el_canal_directo():
    sin_canal = revisar_borrador(BORRADOR_LIMPIO, RESENA, urgente=True, contacto="+591 700 00000")
    assert "Canal directo" in _reglas(sin_canal)

    con_canal = revisar_borrador(
        f"{BORRADOR_LIMPIO} Escríbanos al +591 700 00000.", RESENA, urgente=True, contacto="+591 700 00000"
    )
    assert "Canal directo" not in _reglas(con_canal)


def test_sin_canal_configurado_no_se_exige_ninguno():
    problemas = revisar_borrador(BORRADOR_LIMPIO, RESENA, urgente=True, contacto="")
    assert "Canal directo" not in _reglas(problemas)


def test_el_borrador_malo_de_la_prueba_real_se_detecta():
    """Es el borrador que escribió el modelo grande en la calibración inicial."""
    malo = (
        "Lamentamos mucho la experiencia que tuvo usted y su familia el pasado sábado. "
        "No es aceptable que la comida haya llegado fría ni que el servicio haya sido grosero. "
        "Estamos tomando medidas inmediatas para mejorar. Nos gustaría invitarlo a regresar."
    )
    reglas = set(_reglas(revisar_borrador(malo, RESENA)))
    assert {
        "No prometer medidas ni plazos no autorizados",
        "No admitir culpa ni responsabilidad",
        "No asumir el género del cliente",
    } <= reglas


# ---------- Reglas como texto ----------
def test_las_reglas_normales_no_incluyen_las_de_salud():
    texto = reglas_como_texto(urgente=False)
    assert "género" in texto
    assert "causa" not in texto


def test_las_reglas_urgentes_incluyen_el_canal_configurado(monkeypatch):
    monkeypatch.setattr(config, "RESTAURANTE_CONTACTO", "contacto@restaurante.test")
    texto = reglas_como_texto(urgente=True)
    assert "No confirmes ni niegues la causa" in texto
    assert "contacto@restaurante.test" in texto


def test_sin_contacto_configurado_se_usa_una_frase_generica(monkeypatch):
    monkeypatch.setattr(config, "RESTAURANTE_CONTACTO", "")
    assert "canal de atención directa" in politicas.texto_contacto()


# ---------- Esquemas ----------
def test_el_borrador_se_puede_guardar_y_leer_como_json():
    borrador = BorradorRespuesta(
        id="abc123def456",
        texto=BORRADOR_LIMPIO,
        estado="con_observaciones",
        urgente=True,
        verificacion=ResultadoVerificacion(
            aprobado=False,
            problemas=[Problema(regla="Longitud", detalle="Tiene 1 oración", origen="codigo", gravedad="aviso")],
            incompleta=True,
        ),
        intentos=2,
    )
    leido = BorradorRespuesta.model_validate_json(borrador.model_dump_json())
    assert leido == borrador


def test_la_queja_extraida_se_marca_degradada_si_se_uso_la_resena():
    queja = QuejaExtraida(motivo_principal=RESENA, degradada=True)
    assert queja.degradada and queja.hechos == []