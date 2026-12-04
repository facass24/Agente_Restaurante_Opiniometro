"""Bitácora del agente: un archivo JSON por ejecución."""

import re
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

from agente.config import AGENTE_DIR

_PATRON_ID = re.compile(r"^[0-9a-f]{12}$")


def _ahora() -> str:
    return datetime.now().isoformat(timespec="seconds")


class Evento(BaseModel):
    """Algo que ocurrió durante una ejecución (ruta, herramienta, error...)."""

    tipo: str
    nombre: str = ""
    argumentos: Dict[str, Any] = Field(default_factory=dict)
    resultado: Any = None
    hora: str = Field(default_factory=_ahora)


class Ejecucion(BaseModel):
    """Una ejecución completa del agente."""

    id: str
    iniciada: str = Field(default_factory=_ahora)
    finalizada: Optional[str] = None
    solicitud: str
    estado: Literal["en_curso", "completada", "error"] = "en_curso"
    eventos: List[Evento] = Field(default_factory=list)


class Bitacora:
    """Guarda y lee ejecuciones del agente como archivos JSON."""

    def __init__(self, carpeta: Optional[Path] = None) -> None:
        self.carpeta = Path(carpeta) if carpeta else AGENTE_DIR / "bitacora"
        self.carpeta.mkdir(parents=True, exist_ok=True)

    def abrir(self, solicitud: str) -> Ejecucion:
        ejecucion = Ejecucion(id=uuid.uuid4().hex[:12], solicitud=solicitud)
        self.guardar(ejecucion)
        return ejecucion

    def registrar(
        self,
        ejecucion: Ejecucion,
        tipo: str,
        nombre: str = "",
        argumentos: Optional[Dict[str, Any]] = None,
        resultado: Any = None,
    ) -> Evento:
        evento = Evento(
            tipo=tipo,
            nombre=nombre,
            argumentos=argumentos or {},
            resultado=resultado,
        )
        ejecucion.eventos.append(evento)
        self.guardar(ejecucion)  # se guarda en cada evento: si algo falla, queda el rastro
        return evento

    def cerrar(
        self,
        ejecucion: Ejecucion,
        estado: Literal["completada", "error"] = "completada",
    ) -> None:
        ejecucion.estado = estado
        ejecucion.finalizada = _ahora()
        self.guardar(ejecucion)

    def guardar(self, ejecucion: Ejecucion) -> Path:
        ruta = self.carpeta / f"{ejecucion.id}.json"
        ruta.write_text(ejecucion.model_dump_json(indent=2), encoding="utf-8")
        return ruta

    def leer(self, id_ejecucion: str) -> Optional[Ejecucion]:
        if not _PATRON_ID.match(id_ejecucion):  # evita rutas raras tipo ../
            return None
        ruta = self.carpeta / f"{id_ejecucion}.json"
        if not ruta.exists():
            return None
        return Ejecucion.model_validate_json(ruta.read_text(encoding="utf-8"))

    def listar(self) -> List[str]:
        return sorted(p.stem for p in self.carpeta.glob("*.json"))