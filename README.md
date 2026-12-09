# Gestor de reputación del restaurante (agente de IA)

Agente de IA que atiende las reseñas negativas de un restaurante: **decide qué hacer con cada
mensaje, consulta el modelo de sentimiento del Opiniómetro como herramienta, detecta el tema y la
urgencia, redacta una respuesta y la deja pendiente de aprobación humana**. Nada se publica solo.

> **Este es un proyecto individual aparte.** Se construyó *sobre* el Opiniómetro de Restaurantes
> (el proyecto grupal del primer parcial, que clasifica reseñas como positivas o negativas). El
> Opiniómetro es la base y la herramienta que usa el agente; todo lo nuevo está en `agente/`,
> en las rutas `/api/v1/agente/*`, en los componentes del agente del frontend y en las pruebas de
> `tests/agente/`. Ver`CONTRIBUCIONES.md`.

## Qué hace el agente

Una persona (el dueño o encargado del restaurante) pega una reseña y el agente:

1. **Decide la ruta** con un LLM ligero: ¿es una reseña para atender, una solicitud incompleta
   ("responde esa reseña" sin texto) o algo fuera de alcance (una receta)?
2. **Clasifica la reseña** llamando a la herramienta `predecir`, que usa el modelo entrenado del
   primer parcial. Si la reseña es positiva, avisa que no requiere atención.
3. **Hace el triage**: detecta el tema (servicio, comida, precio, tiempo de espera, higiene/salud)
   y la urgencia. Cualquier queja de higiene o salud es **urgente**.
4. **Redacta la respuesta** con una cadena de tres pasos: extraer la queja, redactar y verificar
   el tono y las políticas. Si la verificación falla, reescribe una vez; si vuelve a fallar, pasa a
   la persona marcada "con observaciones".
5. **Espera la decisión humana**: aprobar, editar o rechazar. Solo entonces se "publica" (la
   publicación es simulada: no se conecta a ninguna plataforma real).

Cada ejecución queda registrada en una bitácora con la ruta, las herramientas, las llamadas al
modelo (proveedor, modelo, caché, tokens), los errores y la decisión humana.

## Flujo

```
Mensaje ─► VALIDACIÓN ─► ROUTER (LLM ligero)
                           ├─ incompleta ───► pide la reseña
                           ├─ fuera de alcance ─► rechazo cortés
                           └─ atender reseña
                                  │
                         TOOL USE: predecir (modelo del parcial)
                                  ├─ positiva ──► "no requiere atención"
                                  └─ negativa
                                        │
                                     TRIAGE (reglas + LLM de apoyo): tema y urgencia
                                        │
                              PROMPT CHAINING: extraer queja ─► redactar ─► verificar
                                        │              (autocrítica: reescribe 1 vez)
                                        ▼
                              HUMAN IN THE LOOP: pendiente ─► aprobada / editada / rechazada
                                        │
                              BITÁCORA (un JSON por ejecución)
```

## Patrones agénticos

| Patrón | Dónde se usa | Archivo |
|---|---|---|
| Router y especialistas | El LLM ligero elige la ruta: atender reseña, incompleta o fuera de alcance | `agente/router.py` |
| Tool use | El LLM nunca toca el modelo directamente: pide la herramienta `predecir` y el código la ejecuta con controles (¿existe?, validar, consumir tope, ejecutar, registrar) | `agente/herramientas.py` |
| Prompt chaining | Extraer queja → redactar → verificar, con compuertas de código entre los pasos | `agente/cadena.py` |
| Autocrítica | La verificación en dos capas (código + LLM ligero) detecta promesas y tono; reescribe una vez | `agente/cadena.py`, `agente/politicas.py` |
| Human in the loop | La política vive en código: ningún borrador se publica sin decisión de una persona | `agente/aprobacion.py`, `agente/borradores.py` |

## Modelos de lenguaje (planes gratuitos)

| Rol | Proveedor y modelo | Para qué |
|---|---|---|
| Principal | Groq `openai/gpt-oss-120b` | Extraer la queja y redactar el borrador |
| Ligero | Groq `openai/gpt-oss-20b` | Router, apoyo del triage y verificación de tono |
| Respaldo | Google `gemini-3.5-flash-lite` | Entra solo si el principal falla por motivos del proveedor |

El cliente tiene caché en disco, reintentos con espera creciente (429, 5xx, red) y cambio
automático al respaldo ante límite de uso, caída, falta de llave o respuesta ilegible. No cambia de
proveedor ante errores de la solicitud (400, 413, 422). Los nombres y límites de los planes gratuitos
pueden cambiar: confírmalos en las consolas de Groq y Google antes de usar el proyecto.

## Controles de seguridad

| Control | Valor por defecto | Variable |
|---|---|---|
| Reseñas por solicitud | 10 | `AGENTE_MAX_RESENAS` |
| Llamadas al LLM por solicitud | 8 | `AGENTE_MAX_LLAMADAS_LLM` |
| Llamadas a herramientas por solicitud | 6 | `AGENTE_MAX_LLAMADAS_HERRAMIENTAS` |
| Tokens de salida por llamada | 1.000 | `AGENTE_MAX_TOKENS_SALIDA` |

- **Validación de entradas** (la misma de la API del parcial): no vacío, entre mínimo y 5.000
  caracteres, al menos una letra; en lotes, reseña por reseña.
- **Errores claros**: si el servicio de predicción falla, el usuario recibe un mensaje claro y el
  detalle técnico queda solo en la bitácora.
- **Políticas de redacción** (un único archivo, `agente/politicas.py`, usado por el prompt, la
  verificación y las pruebas): no prometer compensaciones ni medidas no autorizadas, no asumir
  género, no admitir culpa, no inventar datos del incidente, tono empático y profesional de 3 a 4
  oraciones y, en higiene o salud, no confirmar ni negar la causa y ofrecer un canal directo.

## Requisitos

- Python 3.10 a 3.12
- Node.js (para el frontend)
- Llaves gratuitas de Groq y de Google AI Studio (solo para la ejecución real; las pruebas no las
  necesitan)
- Conexión a internet la primera vez (dataset, NLTK y spaCy)

## Instalación desde cero

```bash
git clone <URL-de-este-repositorio>
cd Agente_Restaurante_Opiniometro

python -m venv .venv
source .venv/bin/activate          # En Windows: .venv\Scripts\activate

pip install -r requirements.txt
python -m nltk.downloader stopwords
python -m spacy download es_core_news_sm
```

### 1. Entrenar el modelo del primer parcial (herramienta `predecir`)

El modelo y los datos no se suben a Git. Se generan con un solo comando:

```bash
python -m src.models.train
```

Tarda unos minutos la primera vez. Guarda el pipeline en `artifacts/model.joblib`. Si no existe,
la API usa un modelo heurístico de respaldo y `GET /api/v1/health` lo indica (`tipo_modelo`).

### 2. Configurar el agente

1. Copia `.env.example` a `.env` y completa las llaves (`LLM_API_KEY` de Groq y
   `LLM_FALLBACK_API_KEY` de Gemini).
2. Define `RESTAURANTE_NOMBRE` y `RESTAURANTE_CONTACTO` (el canal directo que aparece en las
   respuestas a quejas de higiene o salud).
3. El `.env` no se sube a Git.

### 3. Levantar el backend y el frontend

```bash
python -m uvicorn api.main:app --reload        # API: http://127.0.0.1:8000/docs
```

En otra terminal:

```bash
cd frontend
npm install
npm run dev                                    # Interfaz: http://localhost:5173
```

Abre la pestaña **Agente**. Verás el chat, la bandeja de borradores (los urgentes primero), la
tarjeta de aprobación con las observaciones de la verificación y la traza de la ruta seguida.

## API del agente

Documentación interactiva en `/docs`. Todas las rutas cuelgan de `/api/v1/agente`.

| Endpoint | Para qué sirve |
|---|---|
| `GET /estado` | Versión del agente y si el proveedor del LLM está configurado |
| `POST /mensaje` | Punto de entrada: el agente decide la ruta y responde |
| `GET /borradores` | Lista de borradores (urgentes primero, luego los más antiguos) |
| `GET /borradores/{id}` | Un borrador con sus observaciones |
| `POST /borradores/{id}/verificar` | Revisa un texto editado, sin guardarlo y sin usar el LLM |
| `POST /borradores/{id}/decision` | Aprobar, editar o rechazar un borrador |
| `GET /ejecuciones/{id}` | Bitácora completa de una ejecución |

Las rutas del Opiniómetro (`/api/v1/predict`, `/metrics`, `/health`, lotes) siguen disponibles.

## Estructura de lo que se agregó para el agente

| Ruta | Contenido |
|---|---|
| `agente/agente.py` | Clase principal que orquesta todo el flujo |
| `agente/router.py`, `prompts.py` | Router y prompts, en un solo lugar para poder ajustarlos y probarlos |
| `agente/herramientas.py`, `validacion.py`, `limites.py` | Tool use, validación de entradas y topes por ejecución |
| `agente/temas.py`, `triage.py` | Triage: palabras clave por tema (reglas primero, LLM ligero solo si hace falta) |
| `agente/cadena.py`, `politicas.py` | Cadena de redacción y reglas de las políticas |
| `agente/aprobacion.py`, `borradores.py`, `publicacion.py` | Human in the loop, almacén de borradores y publicación simulada |
| `agente/cliente_llm.py`, `cliente_gemini.py`, `fabrica.py`, `cliente_simulado.py` | Clientes de LLM aislados, respaldo automático y cliente simulado para pruebas |
| `agente/registro.py`, `config.py`, `esquemas.py`, `errores.py` | Bitácora, configuración, contratos y errores propios |
| `api/routers/agente.py` | Rutas HTTP del agente |
| `frontend/src/components/` | `AgenteResenas`, `ChatAgente`, `TarjetaAprobacion`, `BandejaBorradores`, `TrazaAgente`, `AlertasSucursal` |
| `tests/agente/` | Pruebas del agente (incluye la matriz de la fase 8) |
| `docs/pruebas/casos.json` | Entradas exactas de los 9 casos de prueba |
| `docs/evidencias/` | Bitácoras de la ejecución real de los casos |
| `docs/pruebas/matriz_pruebas.md` | Matriz de pruebas: entrada, esperado, observado y registro |
| `scripts/` | `casos.py`, `ejecutar_casos.py` y `resumen_metricas.py` |

## Pruebas y evidencias

La matriz tiene **9 casos**: los 5 obligatorios y 4 extra. Los patrones Router, Tool use, Prompt
chaining, Autocrítica y Human in the loop aparecen en al menos un caso.

| Caso | Escenario |
|---|---|
| 1 | Reseña negativa válida: el flujo completo termina en un borrador que espera aprobación |
| 2 | Queja de salud: urgente, redacción estricta y aprobación obligatoria |
| 3 | "Responde esa reseña" sin texto: el agente pide la reseña |
| 4 | Pregunta ajena al restaurante: rechazo cortés |
| 5 | Falla el servicio de predicción: mensaje claro y ejecución en estado error |
| 6 | Extra: borrador con promesa, detectado y corregido por la autocrítica (solo simulado) |
| 7 | Extra: reseña positiva con una señal de higiene: se avisa y no se genera borrador |
| 8 | Extra: el proveedor principal llega a su límite y entra el respaldo (solo simulado) |
| 9 | Extra: decisión humana (aprobar, editar y rechazar) |

### Cómo reproducir las pruebas

```bash
# 1. Pruebas automáticas (sin red ni llaves: usan un cliente simulado)
python -m pytest -q

# 2. Los 9 casos en modo simulado, con tabla de resultados
python -m scripts.ejecutar_casos

# 3. Un solo caso
python -m scripts.ejecutar_casos --caso caso-5

# 4. Los casos con el modelo real (necesita el .env y el modelo entrenado)
python -m scripts.ejecutar_casos --modo real

# 5. Lo mismo, guardando las bitácoras en docs/evidencias/
python -m scripts.ejecutar_casos --modo real --evidencias

# 6. Resumen de llamadas, tokens, tiempos y porcentaje de caché
python -m scripts.resumen_metricas
python -m scripts.resumen_metricas --markdown    # tabla lista para el informe
```

Los casos 6 y 8 solo se pueden provocar con el cliente simulado, por eso el modo real ejecuta los
otros 7. Antes de subir evidencias a Git, revisa que no contengan llaves ni datos personales reales.

## Limitaciones conocidas

- Las **negaciones** no se interpretan en el triage por reglas: el agente puede marcar urgente de
  más ("no me intoxiqué").
- Las **faltas de ortografía** fuera de las variantes agregadas a las listas no se detectan.
- Una **queja ambigua** puede quedar sin urgencia si una palabra común activa un tema ("algo raro
  tenía mi plato").
- El clasificador del primer parcial deja pasar alrededor de 1 de cada 5 reseñas negativas.
- Los modelos gratuitos tienen límites de uso (por ejemplo, tokens por minuto en Groq): en lotes
  grandes ayudan la caché y el respaldo.
- La publicación de la respuesta aprobada es **simulada**.

## Mejoras futuras

- Un agente ReAct "detective de sucursales" que investigue patrones entre reseñas.
- Carga de archivos con lotes de reseñas.
- Un modelo local (por ejemplo con Ollama) como tercera opción.

## Proyecto base

Este repositorio parte del proyecto grupal del primer parcial, el **Opiniómetro de Restaurantes**
(clasificación de sentimiento de reseñas con Naive Bayes y Regresión Logística sobre TF-IDF, con
F1 macro 0,93 en la prueba frente a 0,48 de la línea base):
https://github.com/facass24/Restaurantes_Opiniometro. El detalle de ese modelo está en `docs/resultados_experimentos.md`.
Todo lo del agente es trabajo individual posterior a esa versión.



