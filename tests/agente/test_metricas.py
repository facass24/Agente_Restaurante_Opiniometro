"""Pruebas del resumen de métricas de las bitácoras (Fase 8.7)."""

import json

from scripts.resumen_metricas import leer_ejecuciones, main, resumir, totales


def _llm(cache, entrada, salida):
    return {"tipo": "llm", "nombre": "completar",
            "resultado": {"modelo": "m", "desde_cache": cache,
                          "tokens_entrada": entrada, "tokens_salida": salida}}


def _ejecucion(id_, inicio, fin, eventos):
    return {"id": id_, "iniciada": inicio, "finalizada": fin, "estado": "completada", "eventos": eventos}


def _carpeta(tmp_path):
    (tmp_path / "a.json").write_text(json.dumps(_ejecucion(
        "a" * 12, "2026-12-08T10:00:00", "2026-12-08T10:00:04",
        [_llm(False, 100, 10), _llm(True, 200, 20), {"tipo": "respaldo"}])), encoding="utf-8")
    (tmp_path / "b.json").write_text(json.dumps(_ejecucion(
        "b" * 12, "2026-12-08T10:01:00", "2026-12-08T10:01:02", [_llm(True, 50, 5)])), encoding="utf-8")
    (tmp_path / "resumen_ejecucion.json").write_text(json.dumps({"casos": []}), encoding="utf-8")
    return tmp_path


def test_ignora_archivos_que_no_son_ejecuciones(tmp_path):
    assert len(leer_ejecuciones(_carpeta(tmp_path))) == 2


def test_resume_una_ejecucion(tmp_path):
    fila = resumir(leer_ejecuciones(_carpeta(tmp_path))[0])
    assert (fila["llamadas"], fila["desde_cache"], fila["segundos"]) == (2, 1, 4)
    assert (fila["tokens_entrada"], fila["tokens_salida"], fila["cambios_a_respaldo"]) == (300, 30, 1)


def test_totales_y_porcentaje_de_cache(tmp_path):
    filas = [resumir(e) for e in leer_ejecuciones(_carpeta(tmp_path))]
    t = totales(filas)
    assert (t["llamadas"], t["desde_cache"], t["porcentaje_cache"]) == (3, 2, 66.7)
    assert (t["tokens_entrada"], t["segundos_promedio"], t["segundos_maximo"]) == (350, 3.0, 4)


def test_main_devuelve_1_si_no_hay_bitacoras(tmp_path):
    assert main(["--carpeta", str(tmp_path)]) == 1


def test_main_guarda_el_resumen(tmp_path):
    salida = tmp_path / "salida" / "m.md"
    salida.parent.mkdir()
    assert main(["--carpeta", str(_carpeta(tmp_path)), "--salida", str(salida)]) == 0
    assert "Llamadas al modelo: 3" in salida.read_text(encoding="utf-8")