# Contribuciones

Este repositorio reúne dos trabajos distintos:

1. **Opiniómetro de Restaurantes** (primer parcial): trabajo **grupal**, que sirve de base.
2. **Gestor de reputación del restaurante, el agente de IA** (proyecto final): trabajo **individual**,
   construido sobre el anterior.

## 1. Opiniómetro de Restaurantes (proyecto grupal, base)

Proyecto integrador del primer parcial, desarrollado en grupo. Repositorio original:
https://github.com/facass24/Restaurantes_Opiniometro

Integrantes:

- Sanchez Cuellar Melissa
- Fabiola Marioma Quispe Lero
- Duran Marcelo Kelly Allison
- Wendy

El detalle de la contribución de cada integrante está en el repositorio original. En este
repositorio ese trabajo se tomó como punto de partida y **no se modificó** su funcionamiento: el
agente lo usa como herramienta.

## 2. Agente de reputación (trabajo individual)

**Autora:** Fabiola Marioma Quispe Lero. Todo lo que está en `agente/`, en las rutas
`/api/v1/agente/*`, en los componentes del agente del frontend, en `tests/agente/`, en `scripts/` y
en `docs/pruebas/`, `docs/evidencias/` y `docs/pruebas/matriz_pruebas.md` es trabajo individual posterior a
la versión base.

### Qué se construyó

Un agente de IA que atiende reseñas negativas de un restaurante: decide la ruta con un LLM, usa el
modelo del primer parcial como herramienta, hace el triage de tema y urgencia, redacta una
respuesta con una cadena de pasos y la deja pendiente de aprobación humana. Aplica cinco patrones
agénticos: Router, Tool use, Prompt chaining, Autocrítica y Human in the loop.

### Detalle por fase

| Fase | Qué se hizo | Archivos principales |
|---|---|---|
| 0. Estructura | Paquete `agente/` junto a `api/` y `src/`; configuración desde `.env`; errores propios y contratos Pydantic comunes | `agente/config.py`, `errores.py`, `esquemas.py` |
| 1. Cliente de lenguaje | Cliente LLM aislado (único punto que conoce al proveedor) con caché en disco, reintentos con espera creciente que respetan `retry-after` y contadores de uso; cliente simulado para probar sin red ni cuota | `agente/cliente_llm.py`, `cliente_simulado.py` |
| 1B. Modelos por rol y respaldo | Tres modelos por rol (principal, ligero y respaldo en Gemini); cliente para la API nativa de Gemini; fábrica de clientes; cambio automático al respaldo según el tipo de error (sí ante límite, caída, falta de llave, 401/403/404 y respuesta ilegible; no ante 400/413/422); creación del cliente que nunca falla por falta de llave | `agente/cliente_gemini.py`, `fabrica.py` |
| 2. Herramienta y controles | Herramienta `predecir` sobre el servicio del primer parcial; ejecutor que valida, consume el tope, ejecuta y registra; validación de entradas reutilizando la de la API; topes por solicitud (reseñas, llamadas al LLM, llamadas a herramientas y tokens de salida) compartidos por los dos roles; bitácora con un JSON por ejecución | `agente/herramientas.py`, `validacion.py`, `limites.py`, `registro.py` |
| 3. Router | Router con LLM ligero (atender reseña, incompleta o fuera de alcance); atajo sin consultar al modelo si el mensaje está vacío; manejo de respuestas ilegibles; endpoint `POST /agente/mensaje` y `GET /agente/estado` | `agente/router.py`, `prompts.py`, `agente/agente.py`, `api/routers/agente.py` |
| 4. Triage | Detección de tema (servicio, comida, precio, tiempo de espera, higiene/salud) y urgencia: reglas por palabras clave primero y modelo ligero de apoyo solo si hace falta; higiene y salud siempre urgentes | `agente/temas.py`, `triage.py` |
| 5. Cadena de redacción | Prompt chaining en tres eslabones (extraer la queja, redactar, verificar) con compuertas de código; verificación en dos capas (palabras de riesgo en código y LLM ligero); autocrítica: reescribe una vez y, si vuelve a fallar, pasa a la persona "con observaciones"; políticas de redacción en un único archivo | `agente/cadena.py`, `politicas.py` |
| 6. Aprobación humana | Human in the loop: estados pendiente, aprobada, editada y rechazada; almacén de borradores (un JSON por borrador); orden de la bandeja (urgentes primero); revisión de un texto editado sin usar el LLM; publicación simulada; endpoints de borradores, verificación, decisión y traza | `agente/aprobacion.py`, `borradores.py`, `publicacion.py` |
| 7. Frontend | Pestaña **Agente** en la interfaz: chat, bandeja de borradores, tarjeta de aprobación con observaciones y decisión, marca de urgencia, traza de la ruta seguida y alertas de sucursal | `frontend/src/components/AgenteResenas.jsx`, `ChatAgente.jsx`, `BandejaBorradores.jsx`, `TarjetaAprobacion.jsx`, `TrazaAgente.jsx`, `AlertasSucursal.jsx`, `frontend/src/services/agenteUtil.js` |
| 8. Pruebas y evidencias | Matriz de 9 casos (5 obligatorios y 4 extra) con las entradas en un solo archivo; ejecución en dos modos (simulado y real); script de línea de comandos que imprime la tabla con el identificador de cada ejecución; una prueba automática por caso; ejecución real con Groq y bitácoras guardadas como evidencia; fallo del servicio de predicción provocado con un servicio que lanza error, sin tocar el código del proyecto; script de métricas (llamadas, tokens, tiempo y porcentaje de caché); documento de la matriz y revisión crítica de limitaciones | `docs/pruebas/casos.json`, `scripts/casos.py`, `scripts/ejecutar_casos.py`, `scripts/resumen_metricas.py`, `tests/agente/test_matriz.py`, `docs/evidencias/`, `docs/pruebas/matriz_pruebas.md` |
| 9. Entrega | README centrado en el agente, este archivo, informe con la declaración de uso de IA y ensayo de la defensa | `README.md`, `CONTRIBUCIONES.md` |

### Decisiones propias

- **Dos modelos por rol más un respaldo de otro proveedor**, para no depender de un solo servicio
  gratuito con límites de uso.
- **Reglas primero, LLM después** en el triage y en la verificación: es más barato, más rápido y se
  puede probar sin red.
- **Una sola fuente de políticas** (`politicas.py`) usada por el prompt, la verificación y las
  pruebas, para que no se contradigan.
- **La aprobación humana vive en código**, no como una sugerencia en el prompt, y la publicación es
  simulada.
- **El detalle técnico de los errores queda en la bitácora**; el usuario solo ve mensajes claros.
- **Se descartó el patrón ReAct** ("detective de sucursales") por tiempo; queda como mejora futura.

### Pruebas

Más de 340 pruebas automáticas en verde (`python -m pytest -q`), que usan un cliente simulado y no
necesitan red ni llaves. Incluyen una prueba por cada caso de la matriz. Cómo reproducirlas: ver el
README.

### Uso de asistentes de IA

Declarado en el informe del proyecto. Se usó un asistente de IA (Claude) como guía durante el
desarrollo; el código fue revisado, probado y puede ser explicado y modificado por la autora.
