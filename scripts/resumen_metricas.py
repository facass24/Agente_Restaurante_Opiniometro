"""Resume las métricas de las bitácoras del agente (Fase 8.7).

Lee los archivos JSON de una carpeta de bitácoras (por defecto docs/evidencias/) y muestra,
por ejecución y en total: llamadas al modelo de lenguaje, tokens, tiempo y porcentaje que
vino de la caché. Solo usa la biblioteca estándar: no necesita red, llaves ni el modelo.

Uso (desde la raíz del repositorio, en Git Bash):

    python -m scripts.resumen_metricas
    python -m scripts.resumen_metricas --carpeta artifacts/agente/bitacora
    python -m scripts.resumen_metricas --salida docs/evidencias/metricas.md
"""

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

RAIZ = Path(__file__).resolve().parent.parent
CARPETA_EVIDENCIAS = RAIZ / "docs" / "evidencias"


def leer_ejecuciones(carpeta: Path) -> List[Dict[str, Any]]:
    """Carga cada JSON que sea una ejecución (tiene 'eventos'). Ignora resumen_ejecucion.json y similares."""
    ejecuciones = []
    for ruta in sorted(Path(carpeta).glob("*.json")):
        try:
            datos = json.loads(ruta.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        if isinstance(datos, dict) and "eventos" in datos:
            datos["_archivo"] = ruta.name
            ejecuciones.append(datos)
    return ejecuciones


def _segundos(inicio: Optional[str], fin: Optional[str]) -> Optional[int]:
    if not inicio or not fin:
        return None
    return int((datetime.fromisoformat(fin) - datetime.fromisoformat(inicio)).total_seconds())


def resumir(ejecucion: Dict[str, Any]) -> Dict[str, Any]:
    """Cuenta llamadas, tokens, caché y tiempo de una sola ejecución."""
    llamadas = [e for e in ejecucion["eventos"] if e.get("tipo") == "llm"]
    resultados = [e.get("resultado") or {} for e in llamadas]
    return {
        "archivo": ejecucion.get("_archivo", ""),
        "id": ejecucion.get("id", ""),
        "estado": ejecucion.get("estado", ""),
        "llamadas": len(llamadas),
        "desde_cache": sum(1 for r in resultados if r.get("desde_cache")),
        "tokens_entrada": sum(r.get("tokens_entrada") or 0 for r in resultados),
        "tokens_salida": sum(r.get("tokens_salida") or 0 for r in resultados),
        "segundos": _segundos(ejecucion.get("iniciada"), ejecucion.get("finalizada")),
        "cambios_a_respaldo": sum(1 for e in ejecucion["eventos"] if e.get("tipo") == "respaldo"),
        "modelos": sorted({r["modelo"] for r in resultados if r.get("modelo")}),
    }


def totales(filas: List[Dict[str, Any]]) -> Dict[str, Any]:
    llamadas = sum(f["llamadas"] for f in filas)
    cache = sum(f["desde_cache"] for f in filas)
    tiempos = [f["segundos"] for f in filas if f["segundos"] is not None]
    con_modelo = [f for f in filas if f["llamadas"] > 0]
    return {
        "ejecuciones": len(filas),
        "llamadas": llamadas,
        "llamadas_por_solicitud": round(llamadas / len(con_modelo), 1) if con_modelo else 0,
        "desde_cache": cache,
        "porcentaje_cache": round(100 * cache / llamadas, 1) if llamadas else 0.0,
        "tokens_entrada": sum(f["tokens_entrada"] for f in filas),
        "tokens_salida": sum(f["tokens_salida"] for f in filas),
        "segundos_promedio": round(sum(tiempos) / len(tiempos), 1) if tiempos else 0.0,
        "segundos_maximo": max(tiempos) if tiempos else 0,
        "cambios_a_respaldo": sum(f["cambios_a_respaldo"] for f in filas),
    }


def formatear(filas: List[Dict[str, Any]], resumen: Dict[str, Any]) -> str:
    lineas = [
        "| Archivo | Estado | Llamadas | De caché | Tokens ent. | Tokens sal. | Segundos |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for f in filas:
        seg = "-" if f["segundos"] is None else f["segundos"]
        lineas.append(
            f"| {f['archivo']} | {f['estado']} | {f['llamadas']} | {f['desde_cache']} | "
            f"{f['tokens_entrada']} | {f['tokens_salida']} | {seg} |"
        )
    lineas += [
        "",
        f"- Ejecuciones: {resumen['ejecuciones']}",
        f"- Llamadas al modelo: {resumen['llamadas']} "
        f"({resumen['llamadas_por_solicitud']} por solicitud que usó el modelo)",
        f"- Tokens: {resumen['tokens_entrada']} de entrada y {resumen['tokens_salida']} de salida",
        f"- Servidas desde la caché: {resumen['desde_cache']} de {resumen['llamadas']} "
        f"({resumen['porcentaje_cache']} %)",
        f"- Tiempo por solicitud: {resumen['segundos_promedio']} s en promedio, "
        f"{resumen['segundos_maximo']} s como máximo",
        f"- Cambios al proveedor de respaldo: {resumen['cambios_a_respaldo']}",
    ]
    if resumen["llamadas"] and resumen["porcentaje_cache"] == 100.0:
        lineas.append(
            "- Aviso: todas las llamadas vinieron de la caché, así que los tiempos NO representan "
            "la latencia real del proveedor. Los tokens sí son los de la llamada original."
        )
    return "\n".join(lineas)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Resumen de métricas de las bitácoras del agente.")
    parser.add_argument("--carpeta", type=Path, default=CARPETA_EVIDENCIAS,
                        help="carpeta con las bitácoras (por defecto docs/evidencias)")
    parser.add_argument("--salida", type=Path, help="si se da, guarda el resumen en este archivo .md")
    args = parser.parse_args(argv)

    ejecuciones = leer_ejecuciones(args.carpeta)
    if not ejecuciones:
        print(f"No encontré bitácoras en {args.carpeta}.")
        return 1

    filas = [resumir(e) for e in ejecuciones]
    texto = formatear(filas, totales(filas))
    print(texto)
    if args.salida:
        args.salida.write_text(texto + "\n", encoding="utf-8")
        print(f"\nGuardado en {args.salida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())