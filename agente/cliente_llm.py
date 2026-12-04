"""Cliente LLM real: único punto del proyecto que conoce al proveedor.

Incluye caché en disco, reintento con espera creciente y contadores.
Crear el cliente nunca falla: los problemas de configuración se reportan
como ErrorLLM recién al llamar a completar().
"""

import hashlib
import json
import time
from pathlib import Path
from typing import Callable, Dict, List, Optional

import httpx

from agente import config
from agente.esquemas import ClienteBase, ErrorLLM, Mensaje, RespuestaLLM

# Endpoints compatibles con el formato "chat completions". Se pueden ampliar
# o saltar con la variable LLM_BASE_URL del .env.
URLS_PROVEEDORES: Dict[str, str] = {
    "groq": "https://api.groq.com/openai/v1/chat/completions",
}

CODIGOS_REINTENTABLES = {429, 500, 502, 503, 504}


class ClienteLLM(ClienteBase):
    def __init__(
        self,
        proveedor: Optional[str] = None,
        api_key: Optional[str] = None,
        modelo: Optional[str] = None,
        url: Optional[str] = None,
        cache_dir: Optional[Path] = None,
        max_intentos: int = 4,
        espera_base: float = 1.0,
        espera_maxima: float = 30.0,
        espera_aceptable: Optional[float] = None,
        timeout: float = 30.0,
        transporte: Optional[httpx.BaseTransport] = None,
        dormir: Callable[[float], None] = time.sleep,
    ) -> None:
        self.proveedor = (proveedor if proveedor is not None else config.LLM_PROVIDER).lower()
        self.api_key = api_key if api_key is not None else config.LLM_API_KEY
        self.modelo = modelo if modelo is not None else config.LLM_MODEL
        # LLM_BASE_URL del .env aplica solo al cliente que lee su configuración del principal.
        usa_config_principal = proveedor is None
        self.url = (
            url
            or (config.LLM_BASE_URL if usa_config_principal else "")
            or URLS_PROVEEDORES.get(self.proveedor, "")
        )
        self.cache_dir = Path(cache_dir) if cache_dir else config.AGENTE_DIR / "cache"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.max_intentos = max_intentos
        self.espera_base = espera_base
        self.espera_maxima = espera_maxima
        self.espera_aceptable = espera_aceptable
        self.timeout = timeout
        self.transporte = transporte
        self.dormir = dormir
        # Contadores
        self.llamadas_reales = 0  # peticiones HTTP enviadas (cada reintento cuenta)
        self.aciertos_cache = 0

    # ---------- API pública ----------
    def completar(
        self,
        mensajes: List[Mensaje],
        max_tokens: int = 500,
        temperatura: float = 0.2,
    ) -> RespuestaLLM:
        clave = self._clave_cache(mensajes, max_tokens, temperatura)
        en_cache = self._leer_cache(clave)
        if en_cache is not None:
            self.aciertos_cache += 1
            return en_cache

        self._validar_configuracion()
        respuesta = self._llamar_con_reintento(mensajes, max_tokens, temperatura)
        self._guardar_cache(clave, respuesta)
        return respuesta

    # ---------- Caché ----------
    def _clave_cache(self, mensajes: List[Mensaje], max_tokens: int, temperatura: float) -> str:
        carga = {
            "modelo": self.modelo,
            "mensajes": [m.model_dump() for m in mensajes],
            "max_tokens": max_tokens,
            "temperatura": temperatura,
        }
        texto = json.dumps(carga, sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(texto.encode("utf-8")).hexdigest()

    def _leer_cache(self, clave: str) -> Optional[RespuestaLLM]:
        ruta = self.cache_dir / f"{clave}.json"
        if not ruta.exists():
            return None
        try:
            respuesta = RespuestaLLM.model_validate_json(ruta.read_text(encoding="utf-8"))
        except ValueError:
            return None  # archivo dañado: se ignora y se vuelve a pedir
        return respuesta.model_copy(update={"desde_cache": True})

    def _guardar_cache(self, clave: str, respuesta: RespuestaLLM) -> None:
        ruta = self.cache_dir / f"{clave}.json"
        ruta.write_text(respuesta.model_dump_json(), encoding="utf-8")

    # ---------- Validación ----------
    def _validar_configuracion(self) -> None:
        if not self.api_key:
            raise ErrorLLM("Falta la llave del LLM (LLM_API_KEY en el archivo .env).")
        if not self.modelo:
            raise ErrorLLM("Falta el modelo del LLM (LLM_MODEL en el archivo .env).")
        if not self._resolver_url():
            raise ErrorLLM(
                f"No se conoce la URL del proveedor '{self.proveedor}'. "
                "Define LLM_PROVIDER o LLM_BASE_URL en el archivo .env."
            )

    # ---------- Reintento con espera ----------
    def _llamar_con_reintento(
        self, mensajes: List[Mensaje], max_tokens: int, temperatura: float
    ) -> RespuestaLLM:
        ultimo_motivo = ""
        for intento in range(1, self.max_intentos + 1):
            espera = min(self.espera_base * (2 ** (intento - 1)), self.espera_maxima)
            try:
                self.llamadas_reales += 1
                respuesta_http = self._enviar(mensajes, max_tokens, temperatura)
            except httpx.TransportError as error:  # incluye tiempos agotados y fallos de red
                ultimo_motivo = f"error de red ({type(error).__name__})"
            else:
                if respuesta_http.status_code == 200:
                    return self._interpretar(respuesta_http)
                if respuesta_http.status_code not in CODIGOS_REINTENTABLES:
                    raise ErrorLLM(
                        f"El proveedor rechazó la petición (HTTP {respuesta_http.status_code}).",
                        codigo_http=respuesta_http.status_code,
                    )
                ultimo_motivo = f"HTTP {respuesta_http.status_code}"
                espera = self._espera_indicada(respuesta_http, espera)

            if intento < self.max_intentos:
                if self.espera_aceptable is not None and espera > self.espera_aceptable:
                    # Esperar tanto bloquearía la demo: mejor ceder la solicitud al respaldo.
                    raise ErrorLLM(
                        f"El proveedor pide esperar {espera:.0f} s ({ultimo_motivo}).",
                        reintentable=True,
                    )
                self.dormir(espera)

        raise ErrorLLM(
            f"El proveedor no respondió tras {self.max_intentos} intentos ({ultimo_motivo}).",
            reintentable=True,
        )

    def _espera_indicada(self, respuesta_http: httpx.Response, por_defecto: float) -> float:
        """Respeta la cabecera retry-after si el proveedor la manda."""
        valor = respuesta_http.headers.get("retry-after")
        if valor:
            try:
                return min(float(valor), self.espera_maxima)
            except ValueError:
                pass
        return por_defecto

    # ---------- Todo lo que depende del proveedor está en estos tres métodos ----------
    def _resolver_url(self) -> str:
        return self.url

    def _enviar(
        self, mensajes: List[Mensaje], max_tokens: int, temperatura: float
    ) -> httpx.Response:
        cuerpo = {
            "model": self.modelo,
            "messages": [{"role": m.rol, "content": m.contenido} for m in mensajes],
            "max_completion_tokens": max_tokens,
            "temperature": temperatura,
        }
        if "gpt-oss" in self.modelo:
            # Modelos de razonamiento de Groq: poco razonamiento = menos tokens gastados
            # (el razonamiento cuenta contra el tope) y respuestas más rápidas.
            cuerpo["reasoning_effort"] = "low"
            cuerpo["include_reasoning"] = False
        cabeceras = {"Authorization": f"Bearer {self.api_key}"}
        with httpx.Client(transport=self.transporte, timeout=self.timeout) as cliente:
            return cliente.post(self._resolver_url(), json=cuerpo, headers=cabeceras)

    def _interpretar(self, respuesta_http: httpx.Response) -> RespuestaLLM:
        try:
            datos = respuesta_http.json()
            texto = datos["choices"][0]["message"]["content"]
            uso = datos.get("usage", {})
        except (ValueError, KeyError, IndexError, TypeError):
            raise ErrorLLM("La respuesta del proveedor no tiene el formato esperado.")
        return RespuestaLLM(
            texto=texto or "",
            modelo=self.modelo,
            proveedor=self.proveedor,
            tokens_entrada=int(uso.get("prompt_tokens", 0)),
            tokens_salida=int(uso.get("completion_tokens", 0)),
        )