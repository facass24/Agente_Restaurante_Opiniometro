"""Corre los casos de la Fase 8 en orden e imprime la tabla de resultados.

Los casos viven en docs/pruebas/casos.json y la lógica de ejecución en scripts/casos.py.
Este script solo es la "cara" de línea de comandos: elige los casos, los ejecuta, imprime
una tabla con el identificador de cada ejecución y, si se pide, guarda las evidencias.

Uso (desde la raíz del repositorio):

    python -m scripts.ejecutar_casos                        # modo simulado, todos los casos
    python -m scripts.ejecutar_casos --caso caso-5          # un solo caso
    python -m scripts.ejecutar_casos --modo real            # modelos reales (necesita .env)
    python -m scripts.ejecutar_casos --modo real --evidencias   # y copia las bitácoras a docs/evidencias/

Código de salida: 0 si todos los casos cumplen lo esperado, 1 si alguno falla.
"""

import argparse
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from agente import config
from scripts.casos import MODOS, RAIZ, ResultadoCaso, admite_modo, cargar_casos, ejecutar_caso

CARPETA_EVIDENCIAS = RAIZ / "docs" / "evidencias"
CARPETA_TRABAJO = config.AGENTE_DIR / "pruebas"


def _leer_argumentos(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Ejecuta los casos de prueba del agente (Fase 8).")
    parser.add_argument("--modo", choices=MODOS, default="simulado",
                        help="simulado: sin red ni llaves (por defecto). real: Groq con respaldo en Gemini.")
    parser.add_argument("--caso", action="append", metavar="ID",
                        help="id de un caso (se puede repetir). Sin esta opción corre todos los que admite el modo.")
    parser.add_argument("--evidencias", action="store_true",
                        help="copia las bitácoras a docs/evidencias/ (solo en modo real).")
    return parser.parse_args(argv)


def _elegir_casos(modo: str, ids: Optional[List[str]]):
    casos = cargar_casos()
    if ids:
        existentes = {c["id"] for c in casos}
        desconocidos = [i for i in ids if i not in existentes]
        if desconocidos:
            raise SystemExit(f"No existe el caso {desconocidos}. Casos disponibles: {sorted(existentes)}")
        casos = [c for c in casos if c["id"] in ids]
    admitidos = [c for c in casos if admite_modo(c, modo)]
    omitidos = [c["id"] for c in casos if not admite_modo(c, modo)]
    return admitidos, omitidos


def _comprobar_modo_real() -> None:
    """El modo real necesita proveedor, llave y modelo; si faltan, se avisa antes de gastar nada."""
    if not config.llm_configurado():
        raise SystemExit(
            "El modo real necesita LLM_PROVIDER, LLM_API_KEY y LLM_MODEL en el archivo .env. "
            "Usa el modo simulado (sin --modo real) si solo quieres comprobar la lógica."
        )


def _ancho(texto: str, largo: int) -> str:
    texto = str(texto)
    return texto if len(texto) <= largo else texto[: largo - 1] + "…"


def _imprimir_tabla(resultados: List[ResultadoCaso]) -> None:
    columnas = f"{'Caso':<8} {'Escenario':<46} {'Paso':<5} {'Ejecución':<13} {'Estado':<11} {'Resultado'}"
    print(columnas)
    print("-" * len(columnas))
    for resultado in resultados:
        for numero, paso in enumerate(resultado.pasos, start=1):
            veredicto = "CUMPLE" if paso.cumplido else "FALLA"
            print(
                f"{resultado.caso['id']:<8} {_ancho(resultado.caso['titulo'], 46):<46} {numero:<5} "
                f"{paso.respuesta.ejecucion_id:<13} {paso.ejecucion.estado:<11} {veredicto}"
            )


def _imprimir_fallos(resultados: List[ResultadoCaso]) -> None:
    hubo = False
    for resultado in resultados:
        for numero, paso in enumerate(resultado.pasos, start=1):
            for v in paso.verificaciones:
                if not v.cumplida:
                    if not hubo:
                        print("\nVerificaciones que fallaron:")
                        hubo = True
                    print(f"  {resultado.caso['id']} paso {numero}: {v.descripcion} -> {v.observado}")


def _guardar_evidencias(resultados: List[ResultadoCaso], modo: str) -> None:
    """Copia cada bitácora a docs/evidencias/ con un nombre claro y deja un resumen de la corrida."""
    CARPETA_EVIDENCIAS.mkdir(parents=True, exist_ok=True)
    resumen = {
        "fecha": datetime.now().isoformat(timespec="seconds"),
        "modo": modo,
        "proveedor": config.LLM_PROVIDER,
        "modelo_principal": config.LLM_MODEL,
        "modelo_ligero": config.LLM_MODEL_LIGERO or config.LLM_MODEL,
        "respaldo": config.LLM_FALLBACK_MODEL if config.respaldo_configurado() else None,
        "casos": [],
    }
    for resultado in resultados:
        for numero, paso in enumerate(resultado.pasos, start=1):
            sufijo = "" if len(resultado.pasos) == 1 else f"-paso-{numero}"
            nombre = f"{resultado.caso['id']}{sufijo}.json"
            origen = resultado.carpeta / f"{paso.respuesta.ejecucion_id}.json"
            shutil.copyfile(origen, CARPETA_EVIDENCIAS / nombre)
            resumen["casos"].append({
                "caso": resultado.caso["id"],
                "paso": numero,
                "archivo": nombre,
                "ejecucion": paso.respuesta.ejecucion_id,
                "estado": paso.ejecucion.estado,
                "cumple": paso.cumplido,
            })
    destino = CARPETA_EVIDENCIAS / "resumen_ejecucion.json"
    destino.write_text(json.dumps(resumen, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nEvidencias guardadas en {CARPETA_EVIDENCIAS.relative_to(RAIZ)}/ ({len(resumen['casos'])} bitácoras + resumen).")
    print("Revisa que no contengan llaves ni datos personales reales antes de hacer commit.")


def main(argv: Optional[List[str]] = None) -> int:
    args = _leer_argumentos(argv)
    if args.evidencias and args.modo != "real":
        raise SystemExit("--evidencias solo se usa con --modo real: la evidencia del repositorio es la ejecución real.")
    if args.modo == "real":
        _comprobar_modo_real()

    casos, omitidos = _elegir_casos(args.modo, args.caso)
    print(f"Modo: {args.modo} · fecha: {datetime.now():%Y-%m-%d %H:%M} · casos: {len(casos)}")
    if args.modo == "real":
        print(f"Proveedor: {config.LLM_PROVIDER} · modelo: {config.LLM_MODEL}")
    if omitidos:
        print(f"Se omiten (solo funcionan en otro modo): {', '.join(omitidos)}")
    print()

    resultados: List[ResultadoCaso] = []
    for caso in casos:
        carpeta_caso = CARPETA_TRABAJO / args.modo / caso["id"]
        shutil.rmtree(carpeta_caso, ignore_errors=True)  # cada corrida parte limpia
        resultados.append(ejecutar_caso(caso, args.modo, CARPETA_TRABAJO / args.modo))

    _imprimir_tabla(resultados)
    _imprimir_fallos(resultados)

    cumplen = sum(1 for r in resultados if r.cumplido)
    print(f"\n{cumplen} de {len(resultados)} casos cumplen lo esperado.")

    if args.evidencias:
        _guardar_evidencias(resultados, args.modo)
    return 0 if cumplen == len(resultados) else 1


if __name__ == "__main__":
    sys.exit(main())
