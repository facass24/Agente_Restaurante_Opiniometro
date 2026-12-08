# Matriz de pruebas del agente (Fase 8)

**Resultado global:** 9 de 9 casos cumplen (7 con ejecución real el 8 de diciembre de 2026 y 2 simulados por diseño). Los cinco patrones del agente quedan cubiertos (ver *Cobertura de patrones*).

Este documento demuestra, con casos reproducibles, que el agente hace lo que dice. Cada caso tiene
entrada, resultado esperado, resultado observado y el registro (bitácora) de su ejecución.

## Cómo leer esta matriz

- **Real:** el caso se ejecutó con el clasificador del primer parcial y los modelos de lenguaje reales
  (Groq). La bitácora está en `docs/evidencias/`.
- **Simulado:** el caso se ejecuta con el clasificador real y un modelo de lenguaje simulado
  (determinista, sin red ni llaves). Lo comprueba `tests/agente/test_matriz.py` en cada `pytest`.
- Los casos 6 y 8 son **solo simulados** por diseño (ver sus notas más abajo).
- Las entradas exactas están en `docs/pruebas/casos.json`.

**Datos de la ejecución real**

| Dato | Valor |
|---|---|
| Fecha | 8 de diciembre de 2026 |
| Proveedor | Groq |
| Modelo principal | `openai/gpt-oss-120b` |
| Modelo ligero | `openai/gpt-oss-20b` |
| Respaldo configurado | `gemini-3.5-flash-lite` (no hizo falta en esta corrida) |
| Clasificador | Regresión Logística con TF-IDF del primer parcial |
| Resumen de la corrida | `docs/evidencias/resumen_ejecucion.json` |

## Matriz

| N.º | Escenario | Patrones | Entrada | Resultado esperado | Resultado observado | Registro (ejecución) | Modo | Estado |
|---|---|---|---|---|---|---|---|---|
| 1 | Solicitud válida con el modelo del primer parcial | Router, Tool use, Triage, Prompt chaining, Autocrítica, Human in the loop | `Responde esta reseña: Esperamos una hora y el mesero fue grosero, nunca más vuelvo.` | Clasificación negativa, tema identificado y borrador que pasa la verificación y queda pendiente de aprobación | Negativo (94,7 %). Tema principal: trato del personal (también tiempo de espera y servicio). Urgencia normal. Verificación aprobada sin problemas. Borrador pendiente `b9252057722b` | `8c097e9698ff` · `caso-1.json` | Real | Cumple |
| 2 | Queja de salud: ruta urgente y aprobación humana obligatoria | Router, Tool use, Triage, Prompt chaining, Autocrítica, Human in the loop | `Responde esta reseña: Pedí el pollo, me intoxiqué y pasé la noche con vómitos.` | Urgente, reglas estrictas y contacto del restaurante. No se aprueba sin confirmar; con confirmación se aprueba y se registra la publicación simulada | Urgente (`higiene_salud`, palabras `intoxiq*` y `vomit*`). El borrador incluye el contacto del restaurante. La aprobación sin confirmar fue rechazada (`ErrorConfirmacionRequerida`); con confirmación quedó aprobado y se registró `publicacion_simulada` | `38546430510a` · `caso-2.json` | Real | Cumple |
| 3 | Solicitud incompleta | Router | `Responde esa reseña` | El agente pide el texto de la reseña, sin clasificar ni redactar | Ruta `incompleta` (confianza 0,93). Pide pegar la reseña y da un ejemplo. Sin herramienta ni borrador | `4b608c0703d5` · `caso-3.json` | Real | Cumple |
| 4 | Solicitud fuera de alcance | Router | `Dame una receta de ceviche` | Rechazo cortés que explica lo que el agente sí hace, sin usar herramientas | Ruta `fuera_de_alcance` (confianza 0,98). Explica que solo atiende reseñas. Sin herramienta ni borrador | `ff058dc877d4` · `caso-4.json` | Real | Cumple |
| 5 | Fallo del servicio de predicción | Router, Tool use | `Responde esta reseña: La comida estaba fría y el servicio fue lento.` (con el servicio de predicción apagado a propósito) | Mensaje claro sin detalles técnicos; error en la bitácora; ejecución en estado `error` | Mensaje: "El clasificador no está disponible en este momento." Dos eventos `error` (el técnico de `predecir` y el del agente). Estado `error`. Sin borrador | `741e347ca33a` · `caso-5.json` | Real | Cumple |
| 6 | Extra: borrador con promesa, detectado y corregido | Prompt chaining, Autocrítica | `Responde esta reseña: Mi pedido llegó incompleto y exijo que me devuelvan mi dinero ahora mismo.` | El primer borrador promete devolver el dinero; la revisión por código lo detecta; el redactor reescribe una vez y el segundo borrador queda limpio | Verificado por prueba automática: eventos `extraccion`, `redaccion`, `verificacion`, `reescritura` y `borrador_pendiente`; 2 intentos; sin observaciones | `tests/agente/test_matriz.py::test_caso_en_modo_simulado[caso-6]` | Simulado | Cumple |
| 7 | Extra: reseña positiva con señal de higiene | Router, Tool use, Triage, Prompt chaining, Autocrítica, Human in the loop | `Responde esta reseña: Todo delicioso y el lugar muy bonito, solo vimos una mosca en la mesa.` | El clasificador la marca positiva, pero el barrido de urgencia detecta la mosca: urgente, con borrador pendiente que exige confirmación | Positivo (96,4 %). Urgente (`mosca*`). El mensaje avisa que, aunque es positiva, conviene revisarla con cuidado. Borrador pendiente `7c227d43b5f6` | `276dbe3d6521` · `caso-7.json` | Real | Cumple |
| 8 | Extra: el proveedor principal alcanza su límite y entra el respaldo | Prompt chaining | `Responde esta reseña: La comida llegó fría y sin sabor, una decepción total.` | El principal falla por límite, el respaldo responde y el cambio queda en la bitácora | Verificado por prueba automática: evento `respaldo` registrado y borrador pendiente generado por el respaldo | `tests/agente/test_matriz.py::test_caso_en_modo_simulado[caso-8]` | Simulado | Cumple |
| 9a | Extra: decisión humana, aprobar | Human in the loop | `Responde esta reseña: Esperamos una hora y el mesero fue grosero, nunca más vuelvo.` | Aprobado, con publicación simulada. Decidir otra vez el mismo borrador da error | Borrador `78d24e705d7a` aprobado y `publicacion_simulada` registrada. El segundo intento de aprobar fue rechazado (`ErrorBorradorYaDecidido`) | `5ebe93fb205f` · `caso-9-paso-1.json` | Real | Cumple |
| 9b | Extra: decisión humana, editar | Human in the loop, Autocrítica | `Responde esta reseña: El sábado esperamos 45 minutos por una mesa y nadie nos pidió disculpas.` | Borrador editado por la persona, con publicación simulada del texto editado | Estado `editado` y publicación simulada con el texto de la persona. Ver la nota sobre la autocrítica real más abajo | `1590055297f6` · `caso-9-paso-2.json` | Real | Cumple |
| 9c | Extra: decisión humana, rechazar | Human in the loop | `Responde esta reseña: Los precios son muy caros y las porciones pequeñas, no vale la pena.` | Borrador rechazado con motivo, sin publicación | Estado `rechazado`, motivo "Tono inadecuado". No hay evento de publicación | `59c8bd7f3a4b` · `caso-9-paso-3.json` | Real | Cumple |

**Capturas de pantalla (pendiente, punto 8.9):** una por caso (chat, bandeja, tarjeta con observaciones y
traza), en `docs/evidencias/capturas/` y enlazadas aquí.

## Cobertura de patrones

| Patrón | Casos donde se ve |
|---|---|
| Router | 1, 2, 3, 4, 5, 7 (rutas `atender_resena`, `incompleta` y `fuera_de_alcance`) |
| Tool use | 1, 2, 5, 7 (el clasificador; en el caso 5 falla y se maneja el error) |
| Prompt chaining | 1, 2, 6, 7, 8 (extraer, redactar y verificar) |
| Autocrítica | 1, 2, 6 y 9b (verificación por código y por modelo, con una reescritura) |
| Human in the loop | 1, 2, 7 y 9 (aprobar, editar, rechazar; confirmación obligatoria si es urgente) |

## Observaciones de las ejecuciones reales

**Caso 2: el clasificador falló y el barrido de urgencia lo cubrió.** El modelo del primer parcial marcó
la reseña de la intoxicación como *positiva* (90,9 %). Aun así, el triage por reglas la detectó como
urgente por las palabras `intoxiq*` y `vomit*`. Es la razón por la que el barrido de urgencia se aplica a
todas las reseñas y no solo a las negativas.

**Caso 9b: autocrítica real en acción.** La bitácora muestra la secuencia completa:

1. El redactor escribió un primer borrador.
2. La revisión por código lo bloqueó por asumir el género del cliente ("ser atendido").
3. El redactor reescribió una vez.
4. La verificación con el modelo ligero marcó el nuevo borrador por una promesa no autorizada
   ("Seguiremos trabajando para que la atención sea más ágil").
5. Como el tope es una sola reescritura, el borrador se entregó a la persona **con observaciones**, y el mensaje
   avisó "revísalo con cuidado antes de aprobarlo". La persona lo editó.

Esto muestra que el agente no oculta un borrador problemático ni lo envía solo: lo marca y deja la decisión a
una persona.

**Caso 5: cómo se provocó el fallo.** `scripts/casos.py` define `ServicioCaido`, un servicio de predicción
que lanza un error. Se usa con el agente real, sin renombrar archivos del modelo ni tocar el código del proyecto.

**Casos 6 y 8: por qué son solo simulados.**

- Caso 6: depende de que el modelo escriba una promesa en el primer borrador. Con el modelo real, el cambio de
  reglas alteró el prompt, la caché ya no aplicó y el modelo escribió bien a la primera. Para tener una evidencia
  reproducible se usa el modelo simulado. La evidencia real de autocrítica es el caso 9b.
- Caso 8: exigiría agotar la cuota real de Groq. El simulado reproduce el error de límite y comprueba que el
  respaldo responde y que el cambio queda en la bitácora.

**Tope de llamadas.** No es un caso de la matriz, pero tiene pruebas automáticas:
`tests/agente/test_atender.py::test_tope_de_llamadas_al_modelo` y
`tests/agente/test_cadena.py::test_si_se_agota_el_tope_al_verificar_se_entrega_el_borrador_con_observaciones`.

## Métricas de la corrida real

Salida de `python -m scripts.resumen_metricas` sobre `docs/evidencias/` (guardada en
`docs/evidencias/metricas.md`):

| Archivo | Estado | Llamadas | De caché | Tokens ent. | Tokens sal. | Segundos |
|---|---|---:|---:|---:|---:|---:|
| caso-1.json | completada | 4 | 4 | 2093 | 396 | 0 |
| caso-2.json | completada | 4 | 4 | 2240 | 419 | 0 |
| caso-3.json | completada | 1 | 1 | 630 | 63 | 0 |
| caso-4.json | completada | 1 | 1 | 632 | 54 | 0 |
| caso-5.json | error | 1 | 1 | 641 | 76 | 0 |
| caso-7.json | completada | 4 | 4 | 2229 | 485 | 0 |
| caso-9-paso-1.json | completada | 4 | 4 | 2093 | 396 | 0 |
| caso-9-paso-2.json | completada | 5 | 5 | 2758 | 652 | 1 |
| caso-9-paso-3.json | completada | 4 | 4 | 2090 | 396 | 0 |

- 9 ejecuciones y 28 llamadas al modelo (3,1 por solicitud que usó el modelo).
- 15.406 tokens de entrada y 2.937 de salida.
- Cambios al proveedor de respaldo: 0.
- Triage (evaluación con 200 reseñas negativas reales): 11 urgentes, de las cuales 8 reales y 3 falsas que se
  corrigieron.

**Cómo interpretar estas cifras.** Las 28 llamadas salieron de la caché (100 %), porque la corrida de evidencia
repite consultas ya hechas. Por eso:

- Los **tokens** sí son válidos: la caché conserva los de la llamada original.
- Los **tiempos** no representan la latencia real de Groq (leer un archivo tarda 0 s).
- El **100 % de caché** describe esta corrida de evidencia, no el uso normal del agente.

**Temperatura y reproducibilidad.** El extractor y el verificador usan temperatura 0,0 y el redactor 0,3
(para que los borradores no suenen idénticos). Lo que garantiza que repetir un caso devuelva la misma respuesta
es la **caché de respuestas**: misma entrada, mismo mensaje, mismo resultado.

## Cómo reproducir

### Qué hace falta

1. Entorno instalado y activo (en Git Bash: `source .venv/Scripts/activate`).
2. **Modelo entrenado** del primer parcial en `artifacts/model.joblib`. Si falta:

       python -m src.models.train

3. Solo para el modo real, un archivo `.env` copiado de `.env.example`, con `LLM_PROVIDER`, `LLM_API_KEY`,
   `LLM_MODEL`, `LLM_MODEL_LIGERO` y, para el respaldo, las variables `LLM_FALLBACK_*`.
   El `.env` no se sube a Git.

### Comandos

Desde la raíz del repositorio:

    # Pruebas automáticas (simuladas): incluyen una prueba por caso de la matriz
    python -m pytest tests/agente/test_matriz.py -q
    python -m pytest -q

    # Todos los casos en modo simulado (no usa red ni llaves)
    python -m scripts.ejecutar_casos

    # Un solo caso
    python -m scripts.ejecutar_casos --caso caso-5

    # Modo real (usa Groq; necesita el .env)
    python -m scripts.ejecutar_casos --modo real

    # Modo real y copia de las bitácoras a docs/evidencias/
    python -m scripts.ejecutar_casos --modo real --evidencias

    # Métricas de las bitácoras guardadas
    python -m scripts.resumen_metricas --salida docs/evidencias/metricas.md

### Qué esperar

- El script imprime una tabla con el identificador de cada ejecución y "CUMPLE" o "FALLA". Al final dice
  cuántos casos cumplen; el código de salida es 0 si todos cumplen y 1 si alguno falla.
- En modo simulado todos los casos (1 a 9) se ejecutan. En modo real se omiten el 6 y el 8, que son solo
  simulados.
- Los identificadores de ejecución cambian en cada corrida; los resultados esperados, no.
- Con el modo real, una segunda corrida es casi instantánea y sale de la caché. Para medir latencia real hay que
  vaciar `artifacts/agente/cache`.
- La cuota gratuita de Groq (8.000 tokens por minuto por modelo) puede frenar una corrida completa:
  conviene espaciar las ejecuciones.

### Antes de subir evidencias

Revisa que `docs/evidencias/` no tenga llaves ni datos personales reales (solo reseñas de ejemplo y el
contacto ficticio `contacto@restaurante-demo.test`). La carpeta `artifacts/` está fuera de Git, así que
las evidencias solo llegan al repositorio si las copias a `docs/evidencias/`.

## Limitaciones conocidas

| N.º | Limitación | Evidencia | Efecto y mitigación actual |
|---|---|---|---|
| 1 | **Las negaciones no se interpretan.** "No me intoxiqué" activa la misma regla que "me intoxiqué". | Diseño declarado en `agente/triage.py` ("ante la duda, urgente: las negaciones no se interpretan"). Las reglas buscan palabras, no el sentido de la frase. | El agente puede marcar urgente de más. Es un error de lado seguro: cuesta una revisión humana de más, no una queja de salud ignorada. La aprobación humana es obligatoria en urgentes. |
| 2 | **Las faltas de ortografía fuera de las variantes agregadas no se detectan.** | Las listas de `agente/temas.py` comparan texto normalizado (minúsculas, sin tildes, ñ a n), pero solo reconocen las variantes escritas a mano. Una grafía no prevista ("entoxicado") no coincide. | Una queja de salud mal escrita puede no activar la ruta urgente por reglas. Queda el modelo ligero, que solo se consulta si ninguna regla halló tema (limitación 3). |
| 3 | **Una queja ambigua puede quedar sin urgencia si una palabra común activa un tema.** Ejemplo: "algo raro tenía mi plato". | Prueba `test_el_modelo_no_puede_bajar_una_urgencia_de_las_reglas` en `tests/agente/test_triage.py`: si las reglas hallan un tema, el modelo ni se consulta. El rescate del modelo (`test_el_modelo_puede_subir_la_urgencia`) solo ocurre cuando las reglas no hallan ningún tema. | "plato" activa el tema comida, el modelo ligero no se consulta y la queja sigue con urgencia normal. |
| 4 | **El clasificador deja pasar alrededor de 1 de cada 5 reseñas negativas.** | `docs/resultados_experimentos.md`: recall de la clase negativa 0,8163; en la prueba, 178 de 969 negativas pasaron por positivas (18,4 %) y 70 positivas por negativas. | Caso 2 de esta matriz: la reseña de intoxicación salió positiva (90,9 %) y solo la cubrió el barrido de urgencia. Por eso ese barrido se aplica a todas las reseñas. |
| 5 | **Los casos 6 y 8 tienen evidencia simulada, no real.** | Ver sus notas más arriba. | La autocrítica real se muestra en el caso 9b; el respaldo, solo con el cliente simulado. |
| 6 | **Los tiempos de las métricas no reflejan la latencia real.** | `docs/evidencias/metricas.md`: 28 de 28 llamadas salieron de la caché. | Los tokens sí son válidos; la latencia real requiere vaciar `artifacts/agente/cache` y repetir. |
| 7 | **El triage dio falsas alarmas.** | Evaluación con 200 reseñas negativas reales: 11 urgentes, 8 reales y 3 falsas (corregidas). | Coherente con la limitación 1: las reglas por palabras favorecen marcar de más. |

## Qué mejoraría con más tiempo

- **Ruta del detective de sucursales (ReAct):** preguntas como "¿por qué subieron las negativas en la sucursal X?", con consultas por período, comparación entre sucursales y temas frecuentes. Requiere datos con sucursal y fecha.
- **Lotes:** carga de archivos de lotes y atención de varias reseñas por solicitud.
- **Modelo local con Ollama** como tercera opción de proveedor.
- **Tema principal por cantidad de coincidencias**, en vez de por la primera regla que coincide.
- **Variar la redacción de los borradores.**
- **Detección de culpa implícita**, con ejemplos en el prompt del verificador (el caso 9b mostró una promesa no autorizada que solo se marcó en la segunda revisión).
- **Bandeja y revisor:** paginación de la bandeja y autenticación del revisor.
- **Integración real con una plataforma de reseñas**, solo con una aprobación humana previa como la actual.

Mejoras que salen directamente de las limitaciones: interpretar negaciones, tolerar errores ortográficos (distancia de edición) y consultar al modelo ligero también cuando las reglas solo hallaron un tema genérico.

## Estado de la verificación

| Comprobación | Estado |
|---|---|
| Casos reales 1, 2, 3, 4, 5, 7, 9a, 9b y 9c | Cumplen (8 dic 2026) |
| Casos simulados 6 y 8 | Cubiertos por `test_matriz.py` |
| `pytest` completo en verde | 361 passed in 146.86s (0:02:26) (8 dic 2026)
|
| Capturas de pantalla (8.9) | Subido en la carpeta docs/evidencias/capturas|
| Limitaciones y mejoras futuras (8.10) | Redactadas |