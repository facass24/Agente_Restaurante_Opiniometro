"""Pruebas de la bitácora del agente."""

from agente.registro import Bitacora


def test_abrir_registrar_cerrar_y_leer(tmp_path):
    bitacora = Bitacora(carpeta=tmp_path)

    ejecucion = bitacora.abrir("Responde esta reseña: el servicio fue pésimo")
    bitacora.registrar(ejecucion, "ruta", "atender_resena")
    bitacora.registrar(
        ejecucion,
        "herramienta",
        "predecir",
        argumentos={"texto": "pésimo"},
        resultado={"clase": "negativo", "probabilidad": 0.97},
    )
    bitacora.cerrar(ejecucion, "completada")

    leida = bitacora.leer(ejecucion.id)
    assert leida is not None
    assert leida.estado == "completada"
    assert leida.finalizada is not None
    assert [e.tipo for e in leida.eventos] == ["ruta", "herramienta"]
    assert leida.eventos[1].resultado["clase"] == "negativo"


def test_se_guarda_un_archivo_por_ejecucion(tmp_path):
    bitacora = Bitacora(carpeta=tmp_path)
    a = bitacora.abrir("uno")
    b = bitacora.abrir("dos")
    assert sorted(bitacora.listar()) == sorted([a.id, b.id])
    assert len(list(tmp_path.glob("*.json"))) == 2


def test_leer_un_id_inexistente_o_malicioso_devuelve_none(tmp_path):
    bitacora = Bitacora(carpeta=tmp_path)
    assert bitacora.leer("abcdef123456") is None
    assert bitacora.leer("../../secreto") is None


def test_conserva_los_tildes_y_la_ñ(tmp_path):
    bitacora = Bitacora(carpeta=tmp_path)
    ejecucion = bitacora.abrir("La atención fue pésima, ¡qué desilusión!")
    texto = (tmp_path / f"{ejecucion.id}.json").read_text(encoding="utf-8")
    assert "atención" in texto