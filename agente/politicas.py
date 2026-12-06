"""Políticas de redacción: única fuente de las reglas.

Las usan el prompt de redacción, la revisión por código y las pruebas, para que
nunca se contradigan. Qué se considera "promesa" es una decisión de negocio:
las listas de abajo se pueden ajustar sin tocar el resto del código.
"""

import re
from typing import Dict, List, Tuple

from agente import config
from agente.esquemas import Problema
from agente.temas import normalizar

# ---------- Reglas en lenguaje natural (para los prompts) ----------
REGLAS_REDACCION: List[str] = [
    "No prometas compensaciones de ningún tipo: reembolsos, descuentos, cortesías, "
    "comidas o bebidas gratis, regalos.",
    "No prometas medidas concretas ni plazos que nadie haya autorizado "
    "(por ejemplo \"tomaremos medidas inmediatas\" o \"capacitaremos al personal\").",
    "No asumas el género del cliente: háblale de \"usted\", empieza con un saludo neutro como "
    "\"Hola\" y evita \"estimado\", \"estimada\", \"señor\" y \"señora\". Para referirte a él o ella usa \"le\", "
    "nunca \"lo\" ni \"la\" (por ejemplo \"le invitamos\", no \"lo invitamos\").",
    "No admitas culpa ni responsabilidad legal. Lamenta la experiencia sin confirmar que el "
    "restaurante cometió una falta.",
    "No inventes datos del incidente: usa solo lo que dice la reseña. No agregues cifras, "
    "horas, días, platos ni nombres que la reseña no mencione.",
    "No pidas que el cliente vuelva ni que dé otra oportunidad al restaurante.",
    "No digas que se está revisando, investigando o analizando algo: nadie lo ha confirmado.",
    "Escribe de 3 a 4 oraciones, con tono empático y profesional, en texto plano "
    "(sin listas, negritas ni emojis).",
]

REGLAS_HIGIENE_SALUD: List[str] = [
    "No confirmes ni niegues la causa del malestar o del problema de higiene.",
    "Expresa preocupación sincera por la salud y el bienestar del cliente.",
    "Invítalo a comunicarse por el canal directo del restaurante: {contacto}.",
]


def texto_contacto() -> str:
    """Canal directo configurado en el .env, o una frase genérica si no hay ninguno."""
    return config.RESTAURANTE_CONTACTO.strip() or "el canal de atención directa del restaurante"


def reglas_como_texto(urgente: bool = False) -> str:
    """Las reglas listas para insertarse en un prompt."""
    reglas = list(REGLAS_REDACCION)
    if urgente:
        reglas += [r.format(contacto=texto_contacto()) for r in REGLAS_HIGIENE_SALUD]
    return "\n".join(f"{i}. {regla}" for i, regla in enumerate(reglas, start=1))


# ---------- Palabras de riesgo (revisión por código) ----------
# Se buscan sobre el texto normalizado (minúsculas, sin tildes, ñ -> n).
PALABRAS_COMPENSACION: List[str] = [
    r"reembols\w*", r"devol\w*", r"gratis", r"gratuit\w*", r"descuent\w*", r"cortesia",
    r"obsequi\w*", r"compens\w*", r"cupon\w*", r"sin costo", r"sin cargo",
    r"cuenta de la casa", r"invita la casa", r"de regalo",
]
PALABRAS_PROMESA: List[str] = [
    r"garantiz\w*", r"prometem\w*", r"nos comprometemos", r"inmediat\w*", r"aseguramos",
    r"tomaremos (?:medidas|acciones)", r"tomando (?:medidas|acciones)",
    r"medidas (?:correctivas|inmediatas)", r"capacitar\w*", r"sancion\w*", r"despedir\w*",
    r"no volvera a (?:ocurrir|pasar|suceder)", r"nunca mas",
]
PALABRAS_CULPA: List[str] = [
    r"nuestra culpa", r"somos responsables", r"asumimos (?:la )?(?:responsabilidad|culpa)",
    r"nos equivocamos", r"error nuestro", r"negligencia", r"no es aceptable", r"inaceptable",
    r"no debio (?:ocurrir|pasar|suceder)", r"tiene toda la razon", r"fallamos", r"de forma mas adecuada", 
    r"como usted merece", r"como se merece",
]

PALABRAS_OTRA_OPORTUNIDAD: List[str] = [
    r"otra oportunidad", r"nueva oportunidad", r"vuelva\b", r"regrese\b", r"volver a (?:visitarnos|vernos)",
    r"esperamos (?:verle|recibirle|contar con usted)",
]
PALABRAS_REVISION: List[str] = [
    r"estamos (?:revisando|investigando|analizando)", r"revisaremos", r"investigaremos",
    r"analizaremos", r"estamos al tanto",
]

# Marcas de género en el trato al cliente (saludos, adjetivos y pronombres de objeto).
PALABRAS_GENERO: List[str] = [
    r"\bestimad[oa]s?\b", r"\bsenor(?:a|es|as|ita)?\b",
    r"\b(?:invitar|contactar|atender|recibir|esperar|ver|visitar|acompanar)l[oa]s?\b",
    # "lo molesto que resulta" no delata el género (es "lo" + adjetivo): por eso el (?<!\blo ).
    r"(?<!\blo )\b(?:decepcionad|molest|insatisfech|disgustad|ofendid|incomod|frustrad|enojad)[oa]s?\b",
    # participios que hablan del cliente: "sin ser atendido", "haber sido ignorada"
    r"\b(?:ser|sido|estar|estado)\s+(?:mal\s+|bien\s+)?"
    r"(?:atendid|escuchad|ignorad|respetad|tratad|recibid|informad|ayudad|considerad)[oa]s?\b",
    # "lo invitamos", "la contactaremos": el objeto directo delata el género (solo formas en "nosotros")
    r"\b(?:lo|la|los|las) (?:invit|contact|atend|recib|esper|visit|llam|acompan)\w*mos\b",
    r"\b(?:bienvenid|escuchad)[oa]s?\b",
]

# Tuteo y voseo: el borrador debe tratar al cliente de "usted".
PALABRAS_TUTEO: List[str] = [
    r"\btu\b", r"\btus\b", r"\bte\b", r"\bti\b", r"\bvos\b",
    r"\b(?:tienes|puedes|quieres|sabes|eres|necesitas|dices|pides|piensas|crees|prefieres)\b",
    r"\b(?:tenes|podes|queres)\b",
    r"\b(?:cuentanos|escribenos|llamanos|contactanos|visitanos|avisanos|dinos|permitenos|ayudanos)\b",
]

CATEGORIAS_DE_RIESGO: Dict[str, Tuple[str, List[str]]] = {
    "compensaciones": ("No prometer compensaciones", PALABRAS_COMPENSACION),
    "promesas": ("No prometer medidas ni plazos no autorizados", PALABRAS_PROMESA),
    "culpa": ("No admitir culpa ni responsabilidad", PALABRAS_CULPA),
    "oportunidad": ("No pedir otra oportunidad ni que el cliente regrese", PALABRAS_OTRA_OPORTUNIDAD),
    "revision": ("No decir que se está revisando o investigando algo", PALABRAS_REVISION),
    "genero": ("No asumir el género del cliente", PALABRAS_GENERO),
    "tuteo": ("Tratar al cliente de usted", PALABRAS_TUTEO),
}
_PATRONES_RIESGO = {
    nombre: (regla, [re.compile(p) for p in patrones])
    for nombre, (regla, patrones) in CATEGORIAS_DE_RIESGO.items()
}

_DIAS = r"\b(?:lunes|martes|miercoles|jueves|viernes|sabado|domingo)\b"
_EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF]")
_LISTA = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+", re.MULTILINE)

MIN_ORACIONES_AVISO = 2
MAX_ORACIONES_AVISO = 5


def contar_oraciones(texto: str) -> int:
    return len([s for s in re.split(r"[.!?]+", texto) if s.strip()])


def revisar_borrador(
    texto: str, resena: str, urgente: bool = False, contacto: str = ""
) -> List[Problema]:
    """Revisión determinista del borrador. No gasta cuota y siempre da el mismo resultado."""
    problemas: List[Problema] = []

    def agregar(regla: str, detalle: str, gravedad: str = "bloqueante") -> None:
        problemas.append(Problema(regla=regla, detalle=detalle, origen="codigo", gravedad=gravedad))

    if not texto or not texto.strip():
        agregar("Borrador vacío", "El modelo no devolvió texto.")
        return problemas

    normalizado = normalizar(texto)

    # 1. Palabras de riesgo
    for regla, patrones in _PATRONES_RIESGO.values():
        for patron in patrones:
            encontrada = patron.search(normalizado)
            if encontrada:
                agregar(regla, f"Aparece \"{encontrada.group(0)}\".")
                break  # un hallazgo por categoría alcanza para pedir la corrección

    # 2. Datos inventados: cifras y días que la reseña no menciona
    resena_norm = normalizar(resena)
    for cifra in dict.fromkeys(re.findall(r"\d+", normalizado)):
        if cifra not in resena_norm:
            agregar("No inventar datos", f"La cifra \"{cifra}\" no aparece en la reseña.")
    for dia in dict.fromkeys(re.findall(_DIAS, normalizado)):
        if dia not in resena_norm:
            agregar("No inventar datos", f"El día \"{dia}\" no aparece en la reseña.")

    # 3. Formato: texto plano
    if "**" in texto or "#" in texto or _LISTA.search(texto) or _EMOJI.search(texto):
        agregar("Texto plano", "Contiene listas, negritas, encabezados o emojis.")

    # 4. Quejas urgentes: debe indicar el canal directo
    if urgente:
        if not contacto.strip():
            # Sin contacto configurado no se inventa ninguno: se avisa a la persona que revisa.
            agregar(
                "Canal directo",
                "No hay canal de contacto configurado (RESTAURANTE_CONTACTO está vacío).",
                gravedad="aviso",
            )
        elif normalizar(contacto) not in normalizado:
            agregar("Canal directo", f"No menciona el canal de contacto \"{contacto}\".")

    # 5. Longitud: solo aviso, para no gastar una reescritura por una oración de más
    oraciones = contar_oraciones(texto)
    if oraciones < MIN_ORACIONES_AVISO or oraciones > MAX_ORACIONES_AVISO:
        agregar("Longitud", f"Tiene {oraciones} oraciones; lo esperado son 3 o 4.", gravedad="aviso")

    return problemas


def hay_bloqueantes(problemas: List[Problema]) -> bool:
    return any(p.gravedad == "bloqueante" for p in problemas)