"""Publicación SIMULADA de una respuesta aprobada.

No llama a ninguna plataforma real: solo devuelve la hora en que "se publicó". Es una simulación
deliberada, para mostrar una acción que queda pausada hasta que una persona la aprueba.
"""

from datetime import datetime

AVISO_SIMULACION = "Publicación simulada: no se envió nada a ninguna plataforma."


def publicar_respuesta(texto: str) -> str:
    """Simula la publicación del texto y devuelve la hora."""
    return datetime.now().isoformat(timespec="seconds")