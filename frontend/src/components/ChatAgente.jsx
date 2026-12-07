import { useEffect, useRef, useState } from "react";
import TrazaAgente from "./TrazaAgente.jsx";
import { ETIQUETAS_RUTA, ETIQUETAS_TEMA } from "../services/agenteUtil.js";

const MAX_CARACTERES = 6000;

const EJEMPLOS = [
  {
    etiqueta: "Reseña negativa",
    punto: "bg-rose-500",
    texto: "Responde esta reseña: Esperamos una hora y el mesero fue grosero, nunca más vuelvo.",
  },
  {
    etiqueta: "Mensaje incompleto",
    punto: "bg-amber-500",
    texto: "Necesito responder una reseña negativa",
  },
  {
    etiqueta: "Fuera de alcance",
    punto: "bg-stone-400",
    texto: "¿Cómo se prepara un ceviche?",
  },
];

function Insignia({ children, estilo }) {
  return (
    <span className={`inline-flex items-center rounded-full border px-2 py-0.5 text-xs font-medium ${estilo}`}>
      {children}
    </span>
  );
}

function MensajeAgente({ respuesta, onVerBorrador }) {
  const { clasificacion, triage, borrador } = respuesta;
  const urgente = triage?.urgencia === "urgente";

  return (
    <div className="max-w-[92%] rounded-2xl rounded-bl-sm border border-stone-200 bg-white p-3 shadow-sm">
      <div className="mb-2 flex flex-wrap items-center gap-1.5">
        {respuesta.ruta && (
          <Insignia estilo="border-orange-200 bg-orange-50 text-orange-800">
            {ETIQUETAS_RUTA[respuesta.ruta] ?? respuesta.ruta}
          </Insignia>
        )}
        {clasificacion && (
          <Insignia
            estilo={
              clasificacion.clase === "negativo"
                ? "border-rose-200 bg-rose-50 text-rose-800"
                : "border-emerald-200 bg-emerald-50 text-emerald-800"
            }
          >
            {clasificacion.clase} · {clasificacion.confianza_porcentaje} %
          </Insignia>
        )}
        {triage && (
          <Insignia estilo="border-stone-200 bg-stone-50 text-stone-700">
            Tema: {ETIQUETAS_TEMA[triage.tema_principal] ?? triage.tema_principal}
          </Insignia>
        )}
        {urgente && <Insignia estilo="border-rose-300 bg-rose-600 text-white">URGENTE</Insignia>}
        {respuesta.exito === false && (
          <Insignia estilo="border-rose-200 bg-rose-50 text-rose-800">No se pudo completar</Insignia>
        )}
      </div>

      <p className="text-sm leading-relaxed text-stone-800">{respuesta.mensaje}</p>

      {borrador && (
        <button
          type="button"
          onClick={() => onVerBorrador(borrador.id)}
          className="mt-3 inline-flex items-center rounded-lg bg-orange-700 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-orange-800"
        >
          Ver el borrador para aprobar →
        </button>
      )}

      <TrazaAgente ejecucionId={respuesta.ejecucion_id} />
    </div>
  );
}

export default function ChatAgente({ historial, enviando, onEnviar, onVerBorrador }) {
  const [texto, setTexto] = useState("");
  const contenedorRef = useRef(null);

  const longitud = texto.trim().length;
  const valido = longitud > 0 && texto.length <= MAX_CARACTERES;

  // Baja el desplazamiento del chat (no de la página) cuando llega un mensaje nuevo.
  useEffect(() => {
    const contenedor = contenedorRef.current;
    if (contenedor) contenedor.scrollTop = contenedor.scrollHeight;
  }, [historial, enviando]);

  const enviar = (evento) => {
    evento?.preventDefault();
    if (!valido || enviando) return;
    onEnviar(texto.trim());
    setTexto("");
  };

  const alPulsarTecla = (evento) => {
    if ((evento.ctrlKey || evento.metaKey) && evento.key === "Enter") enviar(evento);
  };

  return (
    <section className="flex h-full flex-col rounded-2xl border border-stone-200 bg-white p-4 shadow-sm sm:p-5">
      <div className="border-b border-stone-100 pb-3">
        <h2 className="text-lg font-bold tracking-tight text-stone-900">Conversación con el agente</h2>
        <p className="text-sm text-stone-500">
          Pega una reseña con una instrucción como “Responde esta reseña: …”.
        </p>
      </div>

      <div className="mt-3 flex flex-wrap items-center gap-2">
        <span className="text-xs font-semibold uppercase tracking-wider text-stone-400">Ejemplos:</span>
        {EJEMPLOS.map((ejemplo) => (
          <button
            key={ejemplo.etiqueta}
            type="button"
            onClick={() => setTexto(ejemplo.texto)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-stone-200 bg-stone-50 px-3 py-1 text-xs font-medium text-stone-700 transition hover:border-stone-300 hover:bg-stone-100"
          >
            <span className={`h-1.5 w-1.5 rounded-full ${ejemplo.punto}`} />
            {ejemplo.etiqueta}
          </button>
        ))}
      </div>

      <div
        ref={contenedorRef}
        className="mt-3 h-[26rem] space-y-3 overflow-y-auto rounded-xl bg-stone-50/60 p-3"
        aria-live="polite"
      >
        {historial.length === 0 && (
          <p className="pt-10 text-center text-sm text-stone-400">
            Todavía no hay mensajes. Prueba con uno de los ejemplos.
          </p>
        )}

        {historial.map((item) => {
          if (item.rol === "usuario") {
            return (
              <div key={item.id} className="flex justify-end">
                <p className="max-w-[88%] whitespace-pre-wrap rounded-2xl rounded-br-sm bg-stone-800 px-3 py-2 text-sm text-white">
                  {item.texto}
                </p>
              </div>
            );
          }
          if (item.rol === "error") {
            return (
              <p key={item.id} className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-800">
                {item.texto}
              </p>
            );
          }
          return (
            <div key={item.id} className="flex justify-start">
              <MensajeAgente respuesta={item.respuesta} onVerBorrador={onVerBorrador} />
            </div>
          );
        })}

        {enviando && (
          <p className="animate-pulse text-sm text-stone-500">
            El agente está trabajando… (puede tardar varios segundos)
          </p>
        )}
      </div>

      <form onSubmit={enviar} className="mt-3 space-y-2">
        <label htmlFor="mensaje-agente" className="sr-only">
          Mensaje para el agente
        </label>
        <textarea
          id="mensaje-agente"
          rows={3}
          value={texto}
          onChange={(e) => setTexto(e.target.value)}
          onKeyDown={alPulsarTecla}
          placeholder="Escribe tu mensaje (Ctrl + Enter para enviar)"
          className="w-full resize-none rounded-xl border border-stone-200 bg-white p-3 text-sm text-stone-800 outline-none transition focus:border-orange-400 focus:ring-2 focus:ring-orange-100"
        />
        <div className="flex items-center justify-between">
          <span className={`text-xs ${texto.length > MAX_CARACTERES ? "text-rose-600" : "text-stone-400"}`}>
            {texto.length} / {MAX_CARACTERES}
          </span>
          <button
            type="submit"
            disabled={!valido || enviando}
            className="rounded-lg bg-orange-700 px-4 py-2 text-sm font-semibold text-white transition hover:bg-orange-800 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {enviando ? "Enviando…" : "Enviar"}
          </button>
        </div>
      </form>
    </section>
  );
}