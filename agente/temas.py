"""Palabras clave por tema para el triage (revisión por reglas).

Reglas para escribir las listas (todo SIN tildes y en minúsculas):
- "palabra"   -> coincide solo con esa palabra completa.
- "raiz*"     -> coincide con cualquier palabra que EMPIECE con esa raíz (intoxic* -> intoxicado).
- "dos palabras" -> coincide con la frase completa.
Los textos se normalizan antes de comparar (minúsculas y sin tildes), así "Intoxicación" coincide.
"""

import re
import unicodedata
from typing import Dict, List

from agente.esquemas import Tema

# Si una reseña tiene varios temas, el principal es el primero de esta lista que aparezca.
PRIORIDAD_TEMAS: List[Tema] = [
    "higiene_salud",
    "trato_personal",
    "tiempo_espera",
    "servicio",
    "comida",
    "precio",
]

PALABRAS_POR_TEMA: Dict[str, List[str]] = {
    "higiene_salud": [
        "intoxic*", "intoxiq*", "intosic*", "intosiq*", "vomit*", "bomit*", "diarrea", "diarea",
        "nausea*", "enferm*",
        "infeccion*", "estomacal*", "parasito*", "gastritis", "gastroenteritis", "indigestion",
        "me cayo mal", "me cayo pesado", "me hizo mal", "me hizo dano", "me dolio el estomago",
        "me senti mal", "me senti muy mal", "me puse mal", "malestar*", "mareo*", "me dio dolor",
        "dolor de estomago", "dolor de barriga", "dolor de panza", "hospital", "emergencia",
        "cucaracha*", "rata", "ratas", "raton", "ratones", "mosca*", "insecto*", "gusano*",
        "pelo", "pelos", "cabello*", "sucio*", "sucia*", "mugre", "mugroso*", 
        "podrid*", "descompuest*", "vencid*", "caducad*", "crudo*", "cruda*", "mal olor",
        "huele mal", "apestaba", "contamin*", "higiene", "alergi*",
    ],
    "trato_personal": [
        "grosero*", "grosera*", "maleduc*", "mal educad*", "descortes*", "irrespetuos*",
        "antipatic*", "mal trato", "maltrat*", "actitud", "prepotent*", "soberbi*", "burl*",
        "nos ignor*", "ignoraron", "gritaron", "nos grito", "falta de amabilidad", "poco amable",
        "mala cara", "mala actitud", "trato",
    ],
    "tiempo_espera": [
        "espera", "esperas", "esperamos", "esperar", "esperaron", "esperando", "espere",
        "demor*", "tardaron", "tardo", "tardanza", "tardan", "tardamos", "lento", "lenta",
        "lentos", "lentas", "una hora", "media hora", "horas", "fila", "filas", "mucho tiempo",
    ],
    "servicio": [
        "servicio", "atencion", "atendieron", "atendio", "atender", "pedido equivocado",
        "pedido incorrecto", "se equivocaron", "equivocaron", "olvidaron", "se olvidaron",
        "mesero*", "mesera*", "mozo*", "garzon*", "cajero*", "reserva*", "desorden*",
        "desorganiz*",
    ],
    "comida": [
        "comida", "plato*", "sabor", "sazon", "salado", "salada", "desabrid*", "insipid*",
        "frio", "fria", "frios", "frias", "quemad*", "seco", "seca", "duro", "dura", "grasos*",
        "porcion*", "ingrediente*", "bebida*", "jugo*", "cafe", "carne", "pollo", "pescado",
        "asquer*", "asco",
    ],
    "precio": [
        "caro", "cara", "caros", "caras", "carisim*", "precio*", "costo*", "costoso*", "cobraron",
        "cobro", "cobran", "excesiv*", "abusiv*", "sobreprecio", "estafa", "no vale", "bolivianos",
    ],
}

# Frases hechas o contextos que contienen palabras de las listas pero NO hablan del tema.
# Se borran del texto (ya normalizado) antes de buscar palabras. Todo sin tildes y en minúsculas.
FRASES_EXCLUIDAS: List[str] = [
    r"\btom\w+ (?:el|de) pelo\b",  # "tomar el pelo", "tomarte el pelo", "tomadura de pelo"
    r"\bpor un pelo\b",  # "por un pelo" = por muy poco
    r"\b(?:retir|recog|levant|quit)\w* (?:\w+ ){0,2}sucio\w*",  # "no retiraron el plato sucio": es servicio
]
_PATRONES_EXCLUIDOS = [re.compile(frase) for frase in FRASES_EXCLUIDAS]


def normalizar(texto: str) -> str:
    """Minúsculas y sin tildes (la ñ pasa a n). Es lo que comparan las listas de palabras."""
    descompuesto = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in descompuesto if unicodedata.category(c) != "Mn")


def _compilar(patron: str) -> "re.Pattern[str]":
    if patron.endswith("*"):
        return re.compile(r"\b" + re.escape(patron[:-1]) + r"\w*")
    return re.compile(r"\b" + re.escape(patron) + r"\b")


_PATRONES = {
    tema: [(palabra, _compilar(palabra)) for palabra in palabras]
    for tema, palabras in PALABRAS_POR_TEMA.items()
}

def _quitar_frases_excluidas(normalizado: str) -> str:
    for patron in _PATRONES_EXCLUIDOS:
        normalizado = patron.sub(" ", normalizado)
    return normalizado


def buscar_temas(texto: str) -> Dict[str, List[str]]:
    """Devuelve {tema: [palabras que coincidieron]} solo para los temas encontrados."""
    normalizado = _quitar_frases_excluidas(normalizar(texto))
    encontrados: Dict[str, List[str]] = {}
    for tema, patrones in _PATRONES.items():
        coincidencias = [palabra for palabra, patron in patrones if patron.search(normalizado)]
        if coincidencias:
            encontrados[tema] = coincidencias
    return encontrados


def ordenar_por_prioridad(temas) -> List[str]:
    """Ordena los temas según PRIORIDAD_TEMAS (el principal queda primero)."""
    return sorted(temas, key=lambda t: PRIORIDAD_TEMAS.index(t) if t in PRIORIDAD_TEMAS else 99)