"""Ejecuta los casos de prueba de la Fase 8 y comprueba sus resultados.

Los casos están definidos en docs/pruebas/casos.json (entrada, resultado esperado y
verificaciones). Este módulo los ejecuta en dos modos:

- "simulado": clasificador REAL del primer parcial + modelo de lenguaje simulado. Es
  determinista, no usa red ni llaves y es lo que corren las pruebas automáticas.
- "real": clasificador real + modelos reales (Groq, con respaldo en Gemini).

Lo usan tests/agente/test_matriz.py y scripts/ejecutar_casos.py.
"""

import json
from contextlib import contextmanager
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

from agente import config
from agente.agente import AgenteResenas
from agente.cliente_simulado import ClienteSimulado
from agente.errores import ErrorAgente
from agente.esquemas import BorradorGuardado, DecisionHumana, ErrorLLM, RespuestaAgente
from agente.fabrica import ClienteConRespaldo
from agente.limites import ClienteConLimites
from agente.registro import Bitacora, Ejecucion
from api.service import ServicioPrediccion

RAIZ = Path(__file__).resolve().parent.parent
RUTA_CASOS = RAIZ / "docs" / "pruebas" / "casos.json"
CONTACTO_DEMO = "contacto@restaurante-demo.test"
MODOS = ("simulado", "real")


class ServicioCaido:
    """Imita un servicio de predicción apagado: lanza un error al clasificar (caso 5)."""

    def predecir(self, texto):
        raise RuntimeError("el modelo no cargó (fallo provocado para la prueba)")


@lru_cache(maxsize=1)
def _servicio_real() -> ServicioPrediccion:
    return ServicioPrediccion()


def cargar_casos() -> List[Dict[str, Any]]:
    with RUTA_CASOS.open(encoding="utf-8") as archivo:
        return json.load(archivo)


def admite_modo(caso: Dict[str, Any], modo: str) -> bool:
    return modo in caso.get("modos", list(MODOS))


# ---------- Resultados ----------
@dataclass
class Verificacion:
    descripcion: str
    cumplida: bool
    observado: str = ""


@dataclass
class ResultadoPaso:
    mensaje: str
    respuesta: RespuestaAgente
    ejecucion: Ejecucion
    guardado: Optional[BorradorGuardado]
    notas_decisiones: List[str] = field(default_factory=list)
    verificaciones: List[Verificacion] = field(default_factory=list)

    @property
    def cumplido(self) -> bool:
        return all(v.cumplida for v in self.verificaciones)


@dataclass
class ResultadoCaso:
    caso: Dict[str, Any]
    modo: str
    pasos: List[ResultadoPaso]
    carpeta: Path

    @property
    def cumplido(self) -> bool:
        return all(p.cumplido for p in self.pasos)


# ---------- Escenario simulado ----------
def _json(objeto: Any) -> str:
    return json.dumps(objeto, ensure_ascii=False)


def _texto_de_la_resena(mensaje: str) -> str:
    return mensaje.split(":", 1)[1].strip() if ":" in mensaje else mensaje.strip()


def _agente_simulado(paso: Dict[str, Any], servicio: Any, bitacora: Bitacora) -> AgenteResenas:
    sim = paso.get("simulado", {})
    router = dict(sim.get("router", {}))
    router.setdefault("motivo", "caso de prueba")
    router["texto_resena"] = (
        _texto_de_la_resena(paso["mensaje"]) if router.get("intencion") == "atender_resena" else None
    )

    guion_ligero = [_json(router)]
    if sim.get("triage"):
        guion_ligero.append(_json(sim["triage"]))
    guion_ligero += [_json(v) for v in sim.get("verificaciones", [])]

    guion_principal: List[str] = []
    if sim.get("extraccion"):
        guion_principal.append(_json(sim["extraccion"]))
    guion_principal += sim.get("borradores", [])

    ligero = ClienteSimulado(guion_ligero, modelo="simulado-ligero")
    fallas = int(sim.get("principal_falla_veces", 0))
    if fallas:
        principal = ClienteSimulado(
            errores={i: ErrorLLM("Límite alcanzado (simulado)", reintentable=True) for i in range(1, fallas + 1)},
            modelo="simulado-principal",
        )
        respaldo: Optional[ClienteSimulado] = ClienteSimulado(guion_principal, modelo="simulado-respaldo")
    else:
        principal = ClienteSimulado(guion_principal, modelo="simulado-principal")
        respaldo = None

    def fabrica(rol, limites=None, bitacora=None, ejecucion=None):
        if rol == "ligero":
            cliente = ligero
        elif respaldo is not None:
            cliente = ClienteConRespaldo(principal, respaldo, bitacora, ejecucion)
        else:
            cliente = principal
        return ClienteConLimites(cliente, limites, bitacora, ejecucion)

    return AgenteResenas(servicio, bitacora, fabrica)


@contextmanager
def _contacto_demo(modo: str):
    """En modo simulado el contacto del restaurante es fijo, para que el resultado no dependa del .env."""
    anterior = config.RESTAURANTE_CONTACTO
    if modo == "simulado":
        config.RESTAURANTE_CONTACTO = CONTACTO_DEMO
    try:
        yield
    finally:
        config.RESTAURANTE_CONTACTO = anterior


# ---------- Ejecución ----------
def _aplicar_decision(agente: AgenteResenas, borrador_id: str, decision: Dict[str, Any]):
    """Devuelve (se comportó como se esperaba, nota legible)."""
    esperado = decision.get("esperar_error")
    datos = {k: v for k, v in decision.items() if k != "esperar_error"}
    accion = datos["accion"]
    try:
        agente.aprobacion.decidir(borrador_id, DecisionHumana(**datos))
    except ErrorAgente as error:
        nombre = type(error).__name__
        if esperado == nombre:
            return True, f"{accion}: rechazada como se esperaba ({nombre})"
        return False, f"{accion}: error inesperado ({nombre}: {error.mensaje})"
    if esperado:
        return False, f"{accion}: debía fallar con {esperado} y se aplicó"
    return True, f"{accion}: aplicada"


def ejecutar_caso(caso: Dict[str, Any], modo: str, carpeta: Path) -> ResultadoCaso:
    """Ejecuta todos los pasos de un caso. `carpeta` guarda la bitácora y los borradores de este caso."""
    if modo not in MODOS:
        raise ValueError(f"Modo desconocido: {modo!r}. Usa uno de {MODOS}.")
    carpeta_caso = Path(carpeta) / caso["id"]
    bitacora = Bitacora(carpeta_caso)
    servicio = ServicioCaido() if caso.get("servicio") == "caido" else _servicio_real()

    pasos: List[ResultadoPaso] = []
    with _contacto_demo(modo):
        for paso in caso["pasos"]:
            agente = _agente_simulado(paso, servicio, bitacora) if modo == "simulado" else AgenteResenas(servicio, bitacora)
            respuesta = agente.atender(paso["mensaje"])

            notas: List[str] = []
            decisiones_ok: List[bool] = []
            if respuesta.borrador is not None:
                for decision in paso.get("decisiones", []):
                    ok, nota = _aplicar_decision(agente, respuesta.borrador.id, decision)
                    decisiones_ok.append(ok)
                    notas.append(nota)

            guardado = agente.aprobacion.obtener(respuesta.borrador.id) if respuesta.borrador else None
            ejecucion = bitacora.leer(respuesta.ejecucion_id)
            verificaciones = evaluar(paso, modo, respuesta, ejecucion, guardado)
            for numero, ok in enumerate(decisiones_ok, start=1):
                verificaciones.append(
                    Verificacion(f"la decisión {numero} se comportó como se esperaba", ok, notas[numero - 1])
                )
            pasos.append(ResultadoPaso(paso["mensaje"], respuesta, ejecucion, guardado, notas, verificaciones))
    return ResultadoCaso(caso, modo, pasos, carpeta_caso)


# ---------- Verificaciones ----------
def evaluar(
    paso: Dict[str, Any],
    modo: str,
    respuesta: RespuestaAgente,
    ejecucion: Ejecucion,
    guardado: Optional[BorradorGuardado],
) -> List[Verificacion]:
    """Compara lo observado con lo que declara el caso en 'verificaciones' (y 'solo_simulado')."""
    esperadas = dict(paso.get("verificaciones", {}))
    if modo == "simulado":
        esperadas.update(paso.get("solo_simulado", {}))

    tipos = [e.tipo for e in ejecucion.eventos]
    errores = " ".join(str(e.resultado) for e in ejecucion.eventos if e.tipo == "error")
    urgente = respuesta.triage is not None and respuesta.triage.urgencia == "urgente"
    observado: Dict[str, Any] = {
        "ruta": respuesta.ruta,
        "exito": respuesta.exito,
        "requiere_informacion": respuesta.requiere_informacion,
        "clase": (respuesta.clasificacion or {}).get("clase"),
        "urgente": urgente,
        "borrador": respuesta.borrador is not None,
        "estado_borrador": respuesta.borrador.estado if respuesta.borrador else None,
        "intentos": respuesta.borrador.intentos if respuesta.borrador else None,
        "exige_confirmacion": guardado.exige_confirmacion if guardado else None,
        "estado_final": guardado.estado if guardado else None,
        "publicado_simulado": guardado.publicado_simulado if guardado else None,
        "estado_ejecucion": ejecucion.estado,
    }

    resultado: List[Verificacion] = []
    for clave, esperado in esperadas.items():
        if clave == "eventos_incluyen":
            faltan = [t for t in esperado if t not in tipos]
            resultado.append(Verificacion(f"la bitácora incluye los eventos {esperado}", not faltan,
                                          f"faltan {faltan}" if faltan else "todos presentes"))
        elif clave == "eventos_excluyen":
            sobran = [t for t in esperado if t in tipos]
            resultado.append(Verificacion(f"la bitácora no incluye los eventos {esperado}", not sobran,
                                          f"sobran {sobran}" if sobran else "ninguno presente"))
        elif clave == "mensaje_contiene":
            faltan = [t for t in esperado if t.lower() not in respuesta.mensaje.lower()]
            resultado.append(Verificacion(f"el mensaje contiene {esperado}", not faltan,
                                          f"faltan {faltan}" if faltan else "todos presentes"))
        elif clave == "evento_error_contiene":
            resultado.append(Verificacion(f"un evento de error contiene '{esperado}'", esperado in errores,
                                          errores[:120] or "sin eventos de error"))
        elif clave in observado:
            valor = observado[clave]
            valor_texto = valor.value if hasattr(valor, "value") else valor
            resultado.append(Verificacion(f"{clave} = {esperado}", valor_texto == esperado, f"observado: {valor_texto}"))
        else:
            resultado.append(Verificacion(f"verificación desconocida: {clave}", False, "revisa casos.json"))
    return resultado
