"""Almacén de borradores: un archivo JSON por borrador."""

import os
import re
import threading
from pathlib import Path
from typing import List, Optional

from agente.config import AGENTE_DIR
from agente.esquemas import BorradorGuardado, EstadoBorrador

_PATRON_ID = re.compile(r"^[0-9a-f]{12}$")


class AlmacenBorradores:
    """Guarda y lee borradores. Las decisiones se hacen dentro de `candado` para no aplicarse dos veces."""

    def __init__(self, carpeta: Optional[Path] = None) -> None:
        self.carpeta = Path(carpeta) if carpeta else AGENTE_DIR / "borradores"
        self.carpeta.mkdir(parents=True, exist_ok=True)
        self.candado = threading.RLock()

    def guardar(self, borrador: BorradorGuardado) -> Path:
        """Escribe primero en un archivo temporal y luego lo renombra: nunca queda un archivo a medias."""
        ruta = self.carpeta / f"{borrador.id}.json"
        temporal = ruta.with_suffix(".tmp")
        temporal.write_text(borrador.model_dump_json(indent=2), encoding="utf-8")
        os.replace(temporal, ruta)
        return ruta

    def leer(self, id_borrador: str) -> Optional[BorradorGuardado]:
        if not _PATRON_ID.match(id_borrador):  # evita rutas raras tipo ../
            return None
        ruta = self.carpeta / f"{id_borrador}.json"
        if not ruta.exists():
            return None
        return BorradorGuardado.model_validate_json(ruta.read_text(encoding="utf-8"))

    def listar(self, estado: Optional[EstadoBorrador] = None) -> List[BorradorGuardado]:
        """Urgentes primero y, dentro de cada grupo, los más antiguos primero."""
        borradores = [
            BorradorGuardado.model_validate_json(ruta.read_text(encoding="utf-8"))
            for ruta in self.carpeta.glob("*.json")
        ]
        if estado is not None:
            borradores = [b for b in borradores if b.estado == estado]
        return sorted(borradores, key=lambda b: (not b.urgente, b.creado, b.id))