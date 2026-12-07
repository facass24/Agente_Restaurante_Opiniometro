import { useCallback, useEffect, useRef, useState } from "react";
import { enviarMensajeAgente, listarBorradores, obtenerEstadoAgente } from "../services/api.js";
import BandejaBorradores from "./BandejaBorradores.jsx";
import ChatAgente from "./ChatAgente.jsx";
import TarjetaAprobacion from "./TarjetaAprobacion.jsx";

export default function AgenteResenas({ onPendientes }) {
  const [estado, setEstado] = useState(null);
  const [historial, setHistorial] = useState([]);
  const [enviando, setEnviando] = useState(false);
  const [borradores, setBorradores] = useState([]);
  const [cargandoBandeja, setCargandoBandeja] = useState(false);
  const [errorBandeja, setErrorBandeja] = useState(null);
  const [seleccionadoId, setSeleccionadoId] = useState(null);
  const contador = useRef(0);

  const recargarBandeja = useCallback(async () => {
    setCargandoBandeja(true);
    setErrorBandeja(null);
    try {
      setBorradores(await listarBorradores());
    } catch (err) {
      setErrorBandeja(err.message);
    } finally {
      setCargandoBandeja(false);
    }
  }, []);

  useEffect(() => {
    obtenerEstadoAgente()
      .then(setEstado)
      .catch((err) => setEstado({ error: err.message }));
    recargarBandeja();
  }, [recargarBandeja]);

  // El contador de pendientes de la pestaña sale de la lista de borradores.
  useEffect(() => {
    onPendientes?.(borradores.filter((b) => b.estado === "pendiente").length);
  }, [borradores, onPendientes]);

  const enviar = async (texto) => {
    contador.current += 1;
    const id = contador.current;
    setHistorial((h) => [...h, { id: `u${id}`, rol: "usuario", texto }]);
    setEnviando(true);
    try {
      const respuesta = await enviarMensajeAgente(texto);
      setHistorial((h) => [...h, { id: `a${id}`, rol: "agente", respuesta }]);
      await recargarBandeja();
      if (respuesta.borrador?.id) setSeleccionadoId(respuesta.borrador.id);
    } catch (err) {
      setHistorial((h) => [...h, { id: `e${id}`, rol: "error", texto: err.message }]);
    } finally {
      setEnviando(false);
    }
  };

  const alDecidir = async (borradorActualizado) => {
    setBorradores((lista) => lista.map((b) => (b.id === borradorActualizado.id ? borradorActualizado : b)));
    await recargarBandeja();
  };

  const seleccionado = borradores.find((b) => b.id === seleccionadoId) ?? null;

  return (
    <div className="space-y-4">
      {estado?.error && (
        <p className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          {estado.error}
        </p>
      )}
      {estado && !estado.error && !estado.llm_configurado && (
        <p className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
          El modelo de lenguaje no está configurado: revisa las llaves del archivo .env.
        </p>
      )}
      {estado && !estado.error && estado.contacto_configurado === false && (
        <p className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
          Falta <code className="font-mono">RESTAURANTE_CONTACTO</code> en el .env: las quejas urgentes saldrán con una
          observación porque no hay un canal directo para indicar al cliente.
        </p>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <ChatAgente
          historial={historial}
          enviando={enviando}
          onEnviar={enviar}
          onVerBorrador={setSeleccionadoId}
        />

        <div className="space-y-6">
          <BandejaBorradores
            borradores={borradores}
            seleccionadoId={seleccionadoId}
            onSeleccionar={setSeleccionadoId}
            onActualizar={recargarBandeja}
            cargando={cargandoBandeja}
            error={errorBandeja}
          />
          {seleccionado ? (
            <TarjetaAprobacion
              key={`${seleccionado.id}-${seleccionado.estado}`}
              borrador={seleccionado}
              onDecidido={alDecidir}
              onRecargar={recargarBandeja}
            />
          ) : (
            <p className="rounded-2xl border border-dashed border-stone-300 bg-white/60 p-8 text-center text-sm text-stone-400">
              Selecciona un borrador de la lista para revisarlo.
            </p>
          )}
        </div>
      </div>
    </div>
  );
}