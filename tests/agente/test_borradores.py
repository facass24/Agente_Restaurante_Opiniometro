"""Pruebas del almacén de borradores (archivos JSON en una carpeta temporal)."""

from agente.borradores import AlmacenBorradores
from agente.esquemas import BorradorGuardado, ResultadoVerificacion


def _borrador(id_, urgente=False, creado="2026-12-05T10:00:00", estado="pendiente"):
    return BorradorGuardado(
        id=id_,
        ejecucion_id="aaaaaaaaaaaa",
        creado=creado,
        texto_resena="La comida llegó fría.",
        tema="comida",
        urgente=urgente,
        texto="Hola, lamentamos lo ocurrido. Gracias por escribirnos. Valoramos su opinión.",
        verificacion=ResultadoVerificacion(aprobado=True),
        estado=estado,
    )


def test_guardar_y_leer(tmp_path):
    almacen = AlmacenBorradores(tmp_path)
    almacen.guardar(_borrador("0123456789ab"))
    leido = almacen.leer("0123456789ab")
    assert leido is not None and leido.tema == "comida" and leido.estado == "pendiente"


def test_sobrevive_a_un_reinicio(tmp_path):
    AlmacenBorradores(tmp_path).guardar(_borrador("0123456789ab"))
    assert AlmacenBorradores(tmp_path).leer("0123456789ab") is not None  # almacén nuevo, mismos archivos


def test_no_deja_archivos_temporales(tmp_path):
    AlmacenBorradores(tmp_path).guardar(_borrador("0123456789ab"))
    assert [p.suffix for p in tmp_path.iterdir()] == [".json"]


def test_un_id_inexistente_o_raro_da_none(tmp_path):
    almacen = AlmacenBorradores(tmp_path)
    assert almacen.leer("ffffffffffff") is None
    assert almacen.leer("../../secreto") is None


def test_las_urgentes_salen_primero_y_luego_las_mas_antiguas(tmp_path):
    almacen = AlmacenBorradores(tmp_path)
    almacen.guardar(_borrador("000000000001", creado="2026-12-05T09:00:00"))
    almacen.guardar(_borrador("000000000002", creado="2026-12-05T11:00:00", urgente=True))
    almacen.guardar(_borrador("000000000003", creado="2026-12-05T08:00:00"))
    almacen.guardar(_borrador("000000000004", creado="2026-12-05T10:00:00", urgente=True))
    assert [b.id for b in almacen.listar()] == [
        "000000000004",
        "000000000002",
        "000000000003",
        "000000000001",
    ]


def test_filtra_por_estado(tmp_path):
    almacen = AlmacenBorradores(tmp_path)
    almacen.guardar(_borrador("000000000001"))
    almacen.guardar(_borrador("000000000002", estado="rechazado"))
    assert [b.id for b in almacen.listar("pendiente")] == ["000000000001"]
    assert [b.id for b in almacen.listar("rechazado")] == ["000000000002"]