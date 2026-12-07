import { useState } from "react";
import { obtenerEjecucion } from "../services/api.js";
import { describirEvento, formatearFecha } from "../services/agenteUtil.js";

const COLOR_TONO = {
  patron: "border-orange-400",
  humano: "border-sky-400",
  modelo: "border-stone-300",
  aviso: "border-amber-400",
  error: "border-rose-500",
  neutro: "border-stone-300",
};

/**
 * Traza de una ejecución: muestra, en orden, qué hizo el agente y qué patrón interviene en cada paso.
 * Va plegada; solo consulta la bitácora cuando se abre.
 */
export default function TrazaAgente({ ejecucionId }) {
  const [ejecucion, setEjecucion] = useState(null);
  const [cargando, setCargando] = useState(false);
  const [error, setError] = useState(null);

  const cargar = async () => {
    setCargando(true);
    setError(null);
    try {
      setEjecucion(await obtenerEjecucion(ejecucionId));
    } catch (err) {
      setError(err.message);
    } finally {
      setCargando(false);
    }
  };

  const alAbrir = (evento) => {
    if (evento.target.open && !ejecucion && !cargando) cargar();
  };

  return (
    <details onToggle={alAbrir} className="mt-3 rounded-lg border border-stone-200 bg-stone-50/70 text-sm">
      <summary className="cursor-pointer select-none px-3 py-2 font-medium text-stone-600 hover:text-stone-900">
        Ver la ruta que siguió el agente
      </summary>

      <div className="border-t border-stone-200 px-3 py-3">
        {cargando && <p className="text-stone-500">Cargando la traza…</p>}
        {error && <p className="text-rose-700">{error}</p>}

        {ejecucion && (
          <>
            <ol className="space-y-2">
              {ejecucion.eventos.map((evento, indice) => {
                const d = describirEvento(evento);
                return (
                  <li
                    key={`${evento.hora}-${indice}`}
                    className={`border-l-4 bg-white py-1.5 pl-3 pr-2 ${COLOR_TONO[d.tono] ?? COLOR_TONO.neutro}`}
                  >
                    {d.patron && (
                      <span className="mr-2 text-[11px] font-semibold uppercase tracking-wide text-stone-500">
                        {d.patron}
                      </span>
                    )}
                    <span className="font-medium text-stone-800">{d.titulo}</span>
                    {d.detalle && <p className="text-xs text-stone-500">{d.detalle}</p>}
                  </li>
                );
              })}
            </ol>
            <div className="mt-3 flex items-center justify-between text-xs text-stone-400">
              <span>
                Ejecución {ejecucion.id} · {formatearFecha(ejecucion.iniciada)} · {ejecucion.estado}
              </span>
              <button
                type="button"
                onClick={cargar}
                disabled={cargando}
                className="rounded border border-stone-200 bg-white px-2 py-1 text-stone-600 hover:bg-stone-100 disabled:opacity-50"
              >
                Actualizar traza
              </button>
            </div>
          </>
        )}
      </div>
    </details>
  );
}