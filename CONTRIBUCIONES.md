# Contribuciones

|        Integrante           |      Rol    |   Que hizo  |
|-----------------------------|-------------|-------------|
| Sanchez Cuellar Melissa | Datos y NLP | Script de descarga y documentación del dataset Rest-Mex (`data/descargar_datos.py`, `data/README.md`). Análisis exploratorio (`notebooks/01_eda.ipynb`). Preparación del dataset limpio con `preparar_datos()` (`src/data/preparar_datos.py`). Normalización completa a partir de la versión inicial de Kelly (`src/nlp/normalizer.py`): conservar la ñ, reducir letras repetidas, quitar URLs, emojis y puntuación, y tildes por defecto. Tokenización con casos del dominio a partir de la versión inicial de Kelly (`src/nlp/tokenizer.py`): "10/10" y `$precio`. Ejemplos antes/después y justificación (`notebooks/02_normalizacion_tokenizacion.ipynb`). Pruebas del normalizador y el tokenizador (`tests/test_normalizer.py`, `tests/test_tokenizer.py`). |
| Fabiola Marioma Quispe Lero | Modelado | Estructura inicial del repositorio (`params.yaml`, `.gitignore`). Modelado: carga, limpieza y división estratificada (semilla 42), línea base, Naive Bayes y Regresión Logística con TF-IDF, validación cruzada con búsqueda de hiperparámetros, tratamiento del desbalance (submuestreo y `class_weight`), comparación de stemming contra lematización y de unigramas contra bigramas, evaluación final en la prueba (F1 macro 0,928), análisis de errores, exportación de `metrics.json` para la API, entrenamiento reproducible con un comando (`python -m src.models.train`) y pruebas del modelado. Material de estudio en `docs/material_estudio`. |
| Duran Marcelo Kelly Allison | Backend | Arquitectura de la API en FastAPI, contratos Pydantic (CU1 a CU7), procesamiento por lotes CSV, suite de pruebas con pytest, y FiltroStopWords preservando negaciones ('no', 'nunca', 'pero'). |
| Wendy | Frontend | (pendiente) |


## Agente de reputación (trabajo individual)

Fabiola Marioma Quispe Lero. Desarrollado a partir de la versión base del proyecto grupal.

| Fase | Qué se hizo |
|---|---|
| 0 a 1B | Estructura del agente, cliente de lenguaje aislado con caché y reintentos, cliente de respaldo y fábrica de clientes por rol |
| 2 y 3 | Herramienta de predicción, validación y topes de llamadas; router y endpoint `POST /agente/mensaje` |
| 4 | Triage de tema y urgencia (`temas.py`, `triage.py`) |
| 5 | Cadena de redacción con verificación en dos capas (`cadena.py`, `politicas.py`) |