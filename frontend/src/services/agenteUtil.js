// Etiquetas y funciones de apoyo para la pestaña del agente.

export const ETIQUETAS_RUTA = {
  atender_resena: "Reseña atendida",
  incompleta: "Falta información",
  fuera_de_alcance: "Fuera de alcance",
};

export const ETIQUETAS_TEMA = {
  servicio: "servicio",
  trato_personal: "trato del personal",
  comida: "comida",
  precio: "precio",
  tiempo_espera: "tiempo de espera",
  higiene_salud: "higiene o salud",
  otros: "otros",
};

export const ETIQUETAS_ESTADO = {
  pendiente: "Pendiente",
  aprobado: "Aprobado",
  editado: "Editado",
  rechazado: "Rechazado",
};

export const ESTILO_ESTADO = {
  pendiente: "border-amber-200 bg-amber-100 text-amber-800",
  aprobado: "border-emerald-200 bg-emerald-100 text-emerald-800",
  editado: "border-sky-200 bg-sky-100 text-sky-800",
  rechazado: "border-stone-300 bg-stone-200 text-stone-700",
};

export function formatearFecha(iso) {
  if (!iso) return "";
  const fecha = new Date(iso);
  if (Number.isNaN(fecha.getTime())) return iso;
  return fecha.toLocaleString("es", { dateStyle: "short", timeStyle: "short" });
}

function porcentaje(valor) {
  return typeof valor === "number" ? `${Math.round(valor * 100)} %` : "?";
}

function texto(valor) {
  if (valor === null || valor === undefined) return "";
  const t = typeof valor === "string" ? valor : JSON.stringify(valor);
  return t.length > 220 ? `${t.slice(0, 220)}…` : t;
}

/**
 * Convierte un evento de la bitácora en algo legible: a qué patrón corresponde,
 * qué pasó y un detalle. Sirve para explicar el flujo en la defensa.
 */
export function describirEvento(ev) {
  const r = ev.resultado;
  const a = ev.argumentos || {};

  switch (ev.tipo) {
    case "llm":
      return {
        patron: "Modelo de lenguaje",
        tono: "modelo",
        titulo: `Llamada a ${r?.modelo ?? "un modelo"}`,
        detalle: [
          r?.proveedor,
          r?.desde_cache ? "desde caché" : null,
          `${r?.tokens_entrada ?? "?"} → ${r?.tokens_salida ?? "?"} tokens`,
        ]
          .filter(Boolean)
          .join(" · "),
      };
    case "respaldo":
      return {
        patron: "Respaldo",
        tono: "aviso",
        titulo: "Se usó el proveedor de respaldo",
        detalle: `${a.de ?? "?"} → ${a.a ?? "?"}. Motivo: ${a.motivo ?? "?"}`,
      };
    case "ruta":
      return {
        patron: "Router",
        tono: "patron",
        titulo: `Ruta: ${ETIQUETAS_RUTA[r?.intencion] ?? r?.intencion ?? "?"}`,
        detalle: `Confianza ${porcentaje(r?.confianza)}. ${r?.motivo ?? ""}`.trim(),
      };
    case "herramienta":
      return {
        patron: "Tool use",
        tono: "patron",
        titulo: `Herramienta: ${ev.nombre || "?"}`,
        detalle: r?.clase
          ? `${r.clase} (${r.confianza_porcentaje ?? "?"} % de confianza)`
          : texto(r),
      };
    case "triage":
      return {
        patron: "Triage",
        tono: "patron",
        titulo: `Tema: ${ETIQUETAS_TEMA[r?.tema_principal] ?? r?.tema_principal ?? "?"} · ${r?.urgencia ?? "?"}`,
        detalle: `Método: ${r?.metodo ?? "?"}${r?.triage_incompleto ? " (incompleto)" : ""}`,
      };
    case "extraccion":
      return {
        patron: "Prompt chaining · 1",
        tono: "patron",
        titulo: "Extraer la queja",
        detalle: r?.motivo_principal ?? texto(r),
      };
    case "redaccion":
      return {
        patron: "Prompt chaining · 2",
        tono: "patron",
        titulo: "Redactar el borrador",
        detalle: texto(r),
      };
    case "reescritura":
      return {
        patron: "Autocrítica",
        tono: "patron",
        titulo: "Reescribir con las observaciones",
        detalle: texto(r),
      };
    case "verificacion": {
      const problemas = r?.problemas ?? [];
      return {
        patron: "Autocrítica",
        tono: "patron",
        titulo: "Verificar el borrador",
        detalle: r?.incompleta
          ? "Verificación incompleta."
          : problemas.length
            ? problemas.map((p) => p.regla).join("; ")
            : "Sin problemas.",
      };
    }
    case "borrador_pendiente":
      return {
        patron: "Human in the loop",
        tono: "humano",
        titulo: "Borrador pendiente de aprobación",
        detalle: "Nada se publica hasta que una persona decida.",
      };
    case "decision":
      return {
        patron: "Human in the loop",
        tono: "humano",
        titulo: `Decisión humana: ${a.accion ?? "?"}`,
        detalle: [a.revisor ? `Revisor: ${a.revisor}` : null, a.confirmo_observaciones ? "confirmó las observaciones" : null]
          .filter(Boolean)
          .join(" · "),
      };
    case "publicacion_simulada":
      return {
        patron: "Human in the loop",
        tono: "humano",
        titulo: "Publicación simulada",
        detalle: "No se envió nada a ninguna plataforma.",
      };
    case "respuesta":
      return { patron: "Respuesta", tono: "neutro", titulo: "Respuesta al usuario", detalle: r?.mensaje ?? "" };
    case "error":
      return { patron: "Error", tono: "error", titulo: `Error en ${ev.nombre || "el agente"}`, detalle: texto(r) };
    default:
      return { patron: "", tono: "neutro", titulo: ev.tipo, detalle: texto(r) };
  }
}