import { useState } from "react";
import { ESTILO_ESTADO, ETIQUETAS_ESTADO, formatearFecha } from "../services/agenteUtil.js";

const FILTROS = [
  { id: "pendiente", etiqueta: "Pendientes" },
  { id: "todos", etiqueta: "Todos" },
  { id: "aprobado", etiqueta: "Aprobados" },
  { id: "editado", etiqueta: "Editados" },
  { id: "rechazado", etiqueta: "Rechazados" },
];

/** Lista de borradores. Los urgentes ya llegan primero desde la API. */
export default function BandejaBorradores({
  borradores,
  seleccionadoId,
  onSeleccionar,
  onActualizar,
  cargando,
  error,
}) {
  const [filtro, setFiltro] = useState("pendiente");

  const visibles = filtro === "todos" ? borradores : borradores.filter((b) => b.estado === filtro);
  const cuenta = (id) => (id === "todos" ? borradores.length : borradores.filter((b) => b.estado === id).length);

  return (
    <section className="rounded-2xl border border-stone-200 bg-white p-4 shadow-sm sm:p-5">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h2 className="text-lg font-bold tracking-tight text-stone-900">Borradores</h2>
          <p className="text-sm text-stone-500">Nada se publica hasta que una persona lo apruebe.</p>
        </div>
        <button
          type="button"
          onClick={onActualizar}
          disabled={cargando}
          className="rounded-lg border border-stone-200 bg-stone-50 px-3 py-1.5 text-xs font-medium text-stone-700 transition hover:bg-stone-100 disabled:opacity-50"
        >
          {cargando ? "Actualizando…" : "Actualizar"}
        </button>
      </div>

      <div className="mt-3 flex flex-wrap gap-1.5" role="tablist" aria-label="Filtrar borradores">
        {FILTROS.map((f) => (
          <button
            key={f.id}
            type="button"
            role="tab"
            aria-selected={filtro === f.id}
            onClick={() => setFiltro(f.id)}
            className={`rounded-full border px-3 py-1 text-xs font-medium transition ${
              filtro === f.id
                ? "border-orange-700 bg-orange-700 text-white"
                : "border-stone-200 bg-white text-stone-600 hover:bg-stone-50"
            }`}
          >
            {f.etiqueta} ({cuenta(f.id)})
          </button>
        ))}
      </div>

      {error && <p className="mt-3 rounded-lg bg-rose-50 px-3 py-2 text-sm text-rose-800">{error}</p>}

      {visibles.length === 0 && !error && (
        <p className="mt-4 rounded-lg bg-stone-50 px-3 py-6 text-center text-sm text-stone-400">
          {filtro === "pendiente" ? "No hay borradores pendientes." : "No hay borradores en esta categoría."}
        </p>
      )}

      <ul className="mt-3 max-h-72 space-y-2 overflow-y-auto pr-1">
        {visibles.map((b) => (
          <li key={b.id}>
            <button
              type="button"
              onClick={() => onSeleccionar(b.id)}
              className={`w-full rounded-xl border p-3 text-left transition ${
                seleccionadoId === b.id
                  ? "border-orange-400 bg-orange-50/60"
                  : "border-stone-200 bg-white hover:bg-stone-50"
              }`}
            >
              <div className="flex flex-wrap items-center gap-1.5">
                {b.urgente && (
                  <span className="rounded-full bg-rose-600 px-2 py-0.5 text-[11px] font-bold text-white">
                    URGENTE
                  </span>
                )}
                <span className={`rounded-full border px-2 py-0.5 text-[11px] font-medium ${ESTILO_ESTADO[b.estado]}`}>
                  {ETIQUETAS_ESTADO[b.estado]}
                </span>
                {b.publicado_simulado && (
                  <span className="rounded-full border border-violet-200 bg-violet-50 px-2 py-0.5 text-[11px] font-medium text-violet-800">
                    Publicada (simulada)
                  </span>
                )}
                <span className="text-xs text-stone-500">{b.tema}</span>
              </div>
              <p className="mt-1.5 line-clamp-2 text-sm text-stone-700">{b.texto_resena}</p>
              <p className="mt-1 text-[11px] text-stone-400">{formatearFecha(b.creado)}</p>
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}