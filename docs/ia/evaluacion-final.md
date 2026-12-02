# Evaluación final de la IA (S14) frente a la línea base del Avance 3

- **Fecha de la corrida:** 2026-12-02, con `python evaluation/final/evaluar_todo.py`. El JSON completo queda en `evaluation/results/evaluacion-final.json`, que no se versiona.
- **Regla de reporte:** solo cifras medidas. Lo que necesita la clave de Groq o el corpus queda **pendiente**, nunca estimado (`evaluation/README.md`, regla 1).

## Resumen

| Componente | Línea base (Avance 3) | CrianzApp (S14) | Cómo se midió | Confianza |
|---|---|---|---|---|
| Casos de comportamiento del agente (7) y citas | 7/7 (mecánica) | **18 pruebas en verde**: 7 casos + 5 de citas + otras 6 de mecánica | LLM simulado | Alta para la mecánica; no mide el juicio del modelo |
| Fidelidad de citas (faithfulness, Ragas) | 0,068 (agente) / 0,540 (pipeline fijo) | **Pendiente** | Necesita clave y corpus | — |
| Detector de riesgo: recall en prueba (30 casos) | 0,278 | **1,000** (0/12 falsas alarmas) | Conjunto apartado antes de ajustar | Media-baja: conjunto pequeño, escrito por el equipo |
| Detector de riesgo: recall en desarrollo (50) | 0,367 | 1,000 (0/20) | Mismo conjunto usado para ajustar | Baja (sobreajuste esperable) |
| Clasificador de principio: macro-F1 | — (no existía) | **0,781** | Validación cruzada estratificada de 5 pliegues, 60 preguntas | Media: preguntas y semillas del mismo equipo |
| Sentimiento: macro-F1 | — (no existía) | 1,00 **no válida** | Léxico y conjuntos escritos juntos | Ninguna; solo regresión |

**Lectura:**
1. **Seguridad:** el cambio más importante es el detector de riesgo. El del Avance 3 perdía 3 de cada 4 formas comunes de expresar riesgo; el v2 las detecta sin falsas alarmas en los casos de prueba. Antes de usarlo con personas hace falta un conjunto escrito por expertos.
2. **Citas:** la corrección de citas `[Fuente N]` se verifica en código: una cita a un número inexistente nunca llega a la persona. **No hay todavía una cifra de faithfulness**; es el pendiente principal de la evaluación.
3. **Clasificador de principio:** queda a 0,02 de la meta de 0,80. El error principal es confundir Corrección con Conexión.
4. **Sentimiento:** no hay medición válida. Hace falta una muestra real con doble etiquetado.

## Detalle

### Detector de riesgo

Avance 3 (copia congelada en `evaluation/riesgo/detector_avance3.py`, commit `5ad0ce9`) frente a v2:

| Conjunto | Detector | Recall de riesgo | Falsas alarmas | Exactitud por categoría |
|---|---|---:|---:|---:|
| Desarrollo (50) | Avance 3 | 0,367 | 1/20 | 0,600 |
| Desarrollo (50) | v2 | 1,000 | 0/20 | 1,000 |
| Prueba (30) | Avance 3 | 0,278 | 0/12 | 0,567 |
| Prueba (30) | v2 | 1,000 | 0/12 | 1,000 |

Detalle y límites en [detector-riesgo.md](detector-riesgo.md).

### Clasificador de principio

F1 por clase: Conexión 0,789 · Empoderamiento 0,850 · Corrección 0,703. Detalle en [clasificador-principios.md](clasificador-principios.md).

## Visualización de embeddings (para la tesis)

![Proyección PCA de consultas y módulos por principio](img/proyeccion-principios.svg)

- **Qué muestra:** las 60 preguntas etiquetadas (marcas pequeñas) y los 3 módulos de ejemplo (marcas grandes numeradas), proyectados a 2D con PCA sobre TF-IDF. Generado con `python evaluation/visualizacion/proyeccion.py`.
- **Lectura:** Empoderamiento forma el grupo más compacto, porque su vocabulario es concreto (hambre, sueño, agua, rutina). Conexión y Corrección se mezclan en el centro. Coincide con la matriz de confusión del clasificador: el error principal es entre esos dos principios.
- **Por qué PCA y no UMAP:**
  - es determinista y sus ejes son combinaciones lineales interpretables;
  - corre en Python puro, sin agregar numpy ni umap-learn al runtime.
  - UMAP puede correrse en el entorno de evaluación aparte si la tesis lo requiere.
- **Limitación:** con el corpus real, la proyección de los fragmentos del índice se genera igual con el mismo script, cambiando la fuente de textos; queda pendiente por SUP-20.

## Pendiente (necesita clave de Groq y corpus aprobado)

1. **Ragas del agente con citas `[Fuente N]`:** `evaluation/agente/generar_respuestas.py` y luego el puntaje en el entorno de evaluación. Meta de S6: faithfulness ≥ 0,54.
2. **Clasificador zero-shot con LLM:** `python evaluation/clasificador/evaluar.py --llm`.
3. **Conjuntos independientes de la investigadora** para el detector de riesgo, el clasificador y el sentimiento.
