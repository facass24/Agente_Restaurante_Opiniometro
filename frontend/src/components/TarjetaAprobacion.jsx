import { useEffect, useState } from "react";
import { decidirBorrador, verificarTextoBorrador } from "../services/api.js";
import { ESTILO_ESTADO, ETIQUETAS_ESTADO, formatearFecha } from "../services/agenteUtil.js";

const CLAVE_REVISOR = "agente_revisor";

function leerRevisorGuardado() {
  try {
    return window.localStorage.getItem(CLAVE_REVISOR) ?? "";
  } catch {
    return "";
  }
}

function guardarRevisor(nombre) {
  try {
    window.localStorage.setItem(CLAVE_REVISOR, nombre);
  } catch {
    /* si el navegador no deja guardar, no pasa nada */
  }
}

function ListaObservaciones({ problemas, incompleta }) {
  if (!problemas.length && !incompleta) {
    return <p className="text-sm text-emerald-700">Sin observaciones.</p>;
  }
  return (
    <ul className="space-y-1.5">
      {incompleta && (
        <li className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900">
          No se pudo completar la verificación con el modelo: revisa el texto con atención.
        </li>
      )}
      {problemas.map((p, i) => (
        <li
          key={`${p.regla}-${i}`}
          className={`rounded-lg border px-3 py-2 text-sm ${
            p.gravedad === "bloqueante"
              ? "border-rose-200 bg-rose-50 text-rose-900"
              : "border-amber-200 bg-amber-50 text-amber-900"
          }`}
        >
          <span className="font-semibold">{p.regla}</span>
          <span className="ml-2 text-[11px] uppercase tracking-wide opacity-70">
            {p.gravedad} · {p.origen === "llm" ? "modelo" : "código"}
          </span>
          <p className="text-xs opacity-90">{p.detalle}</p>
        </li>
      ))}
    </ul>
  );
}

function Seccion({ titulo, children }) {
  return (
    <div className="mt-4">
      <h3 className="mb-1 text-xs font-semibold uppercase tracking-wider text-stone-400">{titulo}</h3>
      {children}
    </div>
  );
}

export default function TarjetaAprobacion({ borrador, onDecidido, onRecargar }) {
  const [modo, setModo] = useState("ver"); // "ver" | "editar"
  const [texto, setTexto] = useState(borrador.texto);
  const [problemasEdicion, setProblemasEdicion] = useState([]);
  const [exigeEdicion, setExigeEdicion] = useState(borrador.urgente);
  const [verificando, setVerificando] = useState(false);
  const [confirmo, setConfirmo] = useState(false);
  const [rechazando, setRechazando] = useState(false);
  const [motivo, setMotivo] = useState("");
  const [revisor, setRevisor] = useState(leerRevisorGuardado);
  const [enviando, setEnviando] = useState(false);
  const [error, setError] = useState(null);
  const [copiado, setCopiado] = useState(false);

  const pendiente = borrador.estado === "pendiente";
  const editando = modo === "editar";

  // Verificación en vivo del texto editado: solo código, no gasta cuota y no bloquea.
  useEffect(() => {
    if (!editando || !texto.trim()) return undefined;
    let cancelado = false;
    setVerificando(true);
    const temporizador = setTimeout(async () => {
      try {
        const resultado = await verificarTextoBorrador(borrador.id, texto);
        if (!cancelado) {
          setProblemasEdicion(resultado.problemas);
          setExigeEdicion(resultado.exige_confirmacion);
        }
      } catch (err) {
        if (!cancelado) setError(err.message);
      } finally {
        if (!cancelado) setVerificando(false);
      }
    }, 600);
    return () => {
      cancelado = true;
      clearTimeout(temporizador);
    };
  }, [editando, texto, borrador.id]);

  const exigeConfirmacion = editando ? exigeEdicion : borrador.exige_confirmacion;
  const hayObservaciones = editando ? problemasEdicion.length > 0 : borrador.verificacion.problemas.length > 0;
  const puedeAprobar =
    !enviando && (!editando || (texto.trim().length > 0 && !verificando)) && (!exigeConfirmacion || confirmo);

  const decidir = async (decision) => {
    setEnviando(true);
    setError(null);
    try {
      if (revisor.trim()) guardarRevisor(revisor.trim());
      const resultado = await decidirBorrador(borrador.id, {
        ...decision,
        ...(revisor.trim() ? { revisor: revisor.trim() } : {}),
      });
      onDecidido(resultado);
    } catch (err) {
      setError(err.message);
      if (err.status === 409) onRecargar?.(); // ya lo había decidido otra pestaña o persona
    } finally {
      setEnviando(false);
    }
  };

  const aprobar = () =>
    editando
      ? decidir({ accion: "editar", texto_editado: texto.trim(), confirmo_observaciones: confirmo })
      : decidir({ accion: "aprobar", confirmo_observaciones: confirmo });

  const rechazar = () =>
    decidir({ accion: "rechazar", ...(motivo.trim() ? { motivo: motivo.trim() } : {}) });

  const copiar = async () => {
    try {
      await navigator.clipboard.writeText(borrador.texto_final ?? "");
      setCopiado(true);
      setTimeout(() => setCopiado(false), 2000);
    } catch {
      setError("No se pudo copiar. Selecciona el texto y cópialo a mano.");
    }
  };

  return (
    <section className="rounded-2xl border border-stone-200 bg-white p-4 shadow-sm sm:p-5">
      <div className="flex flex-wrap items-center gap-2">
        <h2 className="text-lg font-bold tracking-tight text-stone-900">Aprobación del borrador</h2>
        {borrador.urgente && (
          <span className="rounded-full bg-rose-600 px-2.5 py-0.5 text-xs font-bold text-white">URGENTE</span>
        )}
        <span className={`rounded-full border px-2.5 py-0.5 text-xs font-medium ${ESTILO_ESTADO[borrador.estado]}`}>
          {ETIQUETAS_ESTADO[borrador.estado]}
        </span>
        {borrador.publicado_simulado && (
          <span className="rounded-full border border-violet-200 bg-violet-50 px-2.5 py-0.5 text-xs font-medium text-violet-800">
            Publicada (simulada)
          </span>
        )}
      </div>
      <p className="text-xs text-stone-400">
        Tema: {borrador.tema} · creado {formatearFecha(borrador.creado)}
      </p>

      <Seccion titulo="Reseña del cliente">
        <p className="rounded-lg bg-stone-50 p-3 text-sm text-stone-700">{borrador.texto_resena}</p>
      </Seccion>

      {borrador.queja && (
        <Seccion titulo="Qué entendió el agente">
          <p className="text-sm text-stone-700">{borrador.queja.motivo_principal}</p>
          {borrador.queja.pide_cliente && (
            <p className="mt-1 rounded-lg border border-sky-200 bg-sky-50 px-3 py-2 text-sm text-sky-900">
              <span className="font-semibold">El cliente pide:</span> {borrador.queja.pide_cliente}
            </p>
          )}
          {borrador.queja.hechos?.length > 0 && (
            <ul className="mt-1 list-inside list-disc text-xs text-stone-500">
              {borrador.queja.hechos.map((h) => (
                <li key={h}>{h}</li>
              ))}
            </ul>
          )}
        </Seccion>
      )}

      {pendiente ? (
        <>
          <Seccion titulo={editando ? "Texto editado" : "Borrador de respuesta"}>
            {editando ? (
              <textarea
                rows={7}
                value={texto}
                onChange={(e) => {
                  setTexto(e.target.value);
                  setConfirmo(false);
                }}
                aria-label="Texto del borrador"
                className="w-full resize-y rounded-xl border border-stone-300 bg-white p-3 text-sm text-stone-800 outline-none focus:border-orange-400 focus:ring-2 focus:ring-orange-100"
              />
            ) : (
              <p className="whitespace-pre-wrap rounded-xl border border-stone-200 bg-stone-50 p-3 text-sm leading-relaxed text-stone-800">
                {borrador.texto}
              </p>
            )}
          </Seccion>

          <Seccion titulo={editando ? "Observaciones del texto editado" : "Observaciones de la verificación"}>
            {editando && verificando && <p className="text-sm text-stone-400">Revisando el texto…</p>}
            {(!editando || !verificando) && (
              <ListaObservaciones
                problemas={editando ? problemasEdicion : borrador.verificacion.problemas}
                incompleta={!editando && borrador.verificacion.incompleta}
              />
            )}
            {editando && (
              <p className="mt-1 text-xs text-stone-400">
                Las observaciones no bloquean la edición: la decisión final es tuya.
              </p>
            )}
          </Seccion>

          <Seccion titulo="Revisor (opcional)">
            <input
              type="text"
              value={revisor}
              onChange={(e) => setRevisor(e.target.value)}
              maxLength={80}
              placeholder="Tu nombre"
              aria-label="Nombre del revisor"
              className="w-full rounded-lg border border-stone-200 px-3 py-2 text-sm outline-none focus:border-orange-400 sm:w-64"
            />
          </Seccion>

          {exigeConfirmacion && (
            <label className="mt-4 flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
              <input
                type="checkbox"
                checked={confirmo}
                onChange={(e) => setConfirmo(e.target.checked)}
                className="mt-0.5 h-4 w-4 accent-orange-700"
              />
              <span>
                {hayObservaciones
                  ? "Revisé las observaciones y confirmo que quiero continuar."
                  : "Es una queja urgente: revisé el borrador y confirmo que quiero continuar."}
              </span>
            </label>
          )}

          {rechazando && (
            <div className="mt-4 rounded-lg border border-stone-200 bg-stone-50 p-3">
              <label htmlFor="motivo-rechazo" className="text-sm font-medium text-stone-700">
                Motivo del rechazo (opcional)
              </label>
              <input
                id="motivo-rechazo"
                type="text"
                value={motivo}
                onChange={(e) => setMotivo(e.target.value)}
                maxLength={500}
                className="mt-1 w-full rounded-lg border border-stone-200 bg-white px-3 py-2 text-sm outline-none focus:border-orange-400"
              />
              <div className="mt-2 flex gap-2">
                <button
                  type="button"
                  onClick={rechazar}
                  disabled={enviando}
                  className="rounded-lg bg-rose-700 px-3 py-1.5 text-sm font-semibold text-white hover:bg-rose-800 disabled:opacity-50"
                >
                  Confirmar rechazo
                </button>
                <button
                  type="button"
                  onClick={() => setRechazando(false)}
                  className="rounded-lg border border-stone-200 bg-white px-3 py-1.5 text-sm text-stone-700 hover:bg-stone-100"
                >
                  Cancelar
                </button>
              </div>
            </div>
          )}

          {error && <p className="mt-3 rounded-lg bg-rose-50 px-3 py-2 text-sm text-rose-800">{error}</p>}

          {!rechazando && (
            <div className="mt-5 flex flex-wrap gap-2">
              <button
                type="button"
                onClick={aprobar}
                disabled={!puedeAprobar}
                className="rounded-lg bg-emerald-700 px-4 py-2 text-sm font-semibold text-white transition hover:bg-emerald-800 disabled:cursor-not-allowed disabled:opacity-40"
              >
                {enviando ? "Enviando…" : editando ? "Guardar edición y aprobar" : "Aprobar"}
              </button>
              {editando ? (
                <button
                  type="button"
                  onClick={() => {
                    setModo("ver");
                    setTexto(borrador.texto);
                    setProblemasEdicion([]);
                    setExigeEdicion(borrador.urgente);
                    setConfirmo(false);
                  }}
                  className="rounded-lg border border-stone-200 bg-white px-4 py-2 text-sm text-stone-700 hover:bg-stone-100"
                >
                  Cancelar edición
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => {
                    setModo("editar");
                    setConfirmo(false);
                  }}
                  className="rounded-lg border border-stone-300 bg-white px-4 py-2 text-sm font-medium text-stone-800 hover:bg-stone-50"
                >
                  Editar
                </button>
              )}
              <button
                type="button"
                onClick={() => setRechazando(true)}
                className="rounded-lg border border-rose-200 bg-white px-4 py-2 text-sm font-medium text-rose-700 hover:bg-rose-50"
              >
                Rechazar
              </button>
            </div>
          )}
          <p className="mt-2 text-xs text-stone-400">
            Al aprobar, la publicación es <strong>simulada</strong>: no se envía nada a ninguna plataforma.
          </p>
        </>
      ) : (
        <>
          {borrador.estado !== "rechazado" && (
            <Seccion titulo="Texto final">
              <p className="whitespace-pre-wrap rounded-xl border border-emerald-200 bg-emerald-50/50 p-3 text-sm leading-relaxed text-stone-800">
                {borrador.texto_final}
              </p>
              <button
                type="button"
                onClick={copiar}
                className="mt-2 rounded-lg border border-stone-200 bg-white px-3 py-1.5 text-xs font-medium text-stone-700 hover:bg-stone-100"
              >
                {copiado ? "¡Copiado!" : "Copiar texto final"}
              </button>
              {borrador.publicado_simulado && (
                <p className="mt-2 text-xs text-violet-700">
                  Publicación simulada el {formatearFecha(borrador.publicado)}: no se envió nada a ninguna plataforma.
                </p>
              )}
            </Seccion>
          )}

          {borrador.estado === "rechazado" && (
            <Seccion titulo="Rechazado">
              <p className="text-sm text-stone-700">
                {borrador.motivo ? `Motivo: ${borrador.motivo}` : "Sin motivo indicado."} No se publicó nada.
              </p>
            </Seccion>
          )}

          {borrador.estado === "editado" && (
            <Seccion titulo="Borrador original del agente">
              <p className="whitespace-pre-wrap rounded-xl border border-stone-200 bg-stone-50 p-3 text-sm text-stone-600">
                {borrador.texto}
              </p>
            </Seccion>
          )}

          {borrador.observaciones_finales.length > 0 && (
            <Seccion titulo="Observaciones con las que se decidió">
              <ListaObservaciones problemas={borrador.observaciones_finales} incompleta={false} />
            </Seccion>
          )}

          <p className="mt-4 text-xs text-stone-400">
            Decidido el {formatearFecha(borrador.decidido)}
            {borrador.revisor ? ` por ${borrador.revisor}` : ""}
            {borrador.confirmo_observaciones ? " · con confirmación de observaciones" : ""}
          </p>
          {error && <p className="mt-3 rounded-lg bg-rose-50 px-3 py-2 text-sm text-rose-800">{error}</p>}
        </>
      )}
    </section>
  );
}