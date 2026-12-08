"""Matriz de pruebas de la Fase 8: los casos de docs/pruebas/casos.json en modo simulado.

Usa el clasificador REAL del primer parcial y un modelo de lenguaje simulado, así que es
determinista y no necesita red ni llaves. Cada caso comprueba su ruta, el mensaje, el estado
de la bitácora y los eventos esperados.
"""

import pytest

from scripts.casos import admite_modo, cargar_casos, ejecutar_caso

CASOS = cargar_casos()
CASOS_SIMULADOS = [c for c in CASOS if admite_modo(c, "simulado")]
PATRONES_DEL_PROYECTO = {"Router", "Tool use", "Prompt chaining", "Autocrítica", "Human in the loop"}


@pytest.mark.parametrize("caso", CASOS_SIMULADOS, ids=[c["id"] for c in CASOS_SIMULADOS])
def test_caso_en_modo_simulado(caso, tmp_path):
    resultado = ejecutar_caso(caso, "simulado", tmp_path)
    fallidas = [
        f"[paso {numero}] {v.descripcion} ({v.observado})"
        for numero, paso in enumerate(resultado.pasos, start=1)
        for v in paso.verificaciones
        if not v.cumplida
    ]
    assert not fallidas, f"{caso['id']} ({caso['titulo']}) no cumple:\n" + "\n".join(fallidas)


def test_estan_los_cinco_casos_obligatorios():
    obligatorios = [c["id"] for c in CASOS if c.get("obligatorio")]
    assert obligatorios == ["caso-1", "caso-2", "caso-3", "caso-4", "caso-5"]


def test_los_identificadores_no_se_repiten():
    ids = [c["id"] for c in CASOS]
    assert len(ids) == len(set(ids))


def test_cada_patron_aparece_en_al_menos_un_caso():
    usados = {patron for caso in CASOS for patron in caso["patrones"]}
    assert PATRONES_DEL_PROYECTO <= usados


def test_cada_caso_tiene_lo_que_pide_el_enunciado():
    for caso in CASOS:
        assert caso["titulo"] and caso["esperado"] and caso["pasos"], caso["id"]
        for paso in caso["pasos"]:
            assert paso["mensaje"].strip() and paso["verificaciones"], caso["id"]
