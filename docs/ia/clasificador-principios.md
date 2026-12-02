# Clasificador de principio TBRI por turno (S7, RC-22.1)

- **Dueña:** Mariana
- **Código:** `infrastructure/knowledge/clasificador_principios.py`
- **Datos:** `src/crianzapp/recursos/clasificador/preguntas_principios.json`
- **Evaluación:** `evaluation/clasificador/evaluar.py`

## 1. Para qué

RC-22.1 cuenta las consultas por principio. Cada turno del chat guarda solo la **etiqueta** en `assistant_turn.principle`, nunca el texto. El principio se obtiene así:
1. de las fuentes citadas (`principio_de`), si las hay;
2. si no, del clasificador. Esto pasa en saludos, abstenciones y respuestas sin cita.

## 2. Criterio de etiquetado

Se elige el principio de lo que la persona **pide resolver**, no el de las palabras que usa.

| Principio | Se etiqueta así cuando la pregunta trata de… | Ejemplo |
|---|---|---|
| Conexión | Vínculo, atención, juego, afecto, confianza, reparar la relación | «¿Cómo le pido perdón a mi niño cuando me equivoqué?» |
| Empoderamiento | Necesidades del cuerpo (hambre, sed, sueño, estímulos), entorno, rutinas y transiciones | «Se pone de mal genio cuando tiene hambre, ¿cada cuánto le doy de comer?» |
| Corrección | Responder a un comportamiento difícil: límites, opciones, volver a intentarlo, consecuencias | «Le pega a su hermano cuando se enoja, ¿cómo respondo?» |

**Casos difíciles, a propósito:**
- «Pataleta al salir del parque» se etiqueta Empoderamiento, porque pide preparar la transición.
- «Pataleta en público cuando no le compro algo» se etiqueta Corrección, porque pide cómo responder.

**Datos:**
- 60 preguntas **sintéticas**, 20 por principio, redactadas y etiquetadas por el equipo con este criterio.
- **Pendiente:** que la investigadora revise las etiquetas y aporte un conjunto nuevo para la prueba final (ver §5).

## 3. Modelos comparados

| Modelo | Cómo funciona | Red |
|---|---|---|
| **Centroides TF-IDF** (el que usa la app) | Raíces en español (el mismo tokenizador del índice BM25), un centroide por principio y similitud coseno. Lleva términos semilla sacados del criterio, con peso 3. Si la similitud es menor a 0,05, queda sin etiqueta | No |
| Zero-shot con LLM | El prompt `PROMPT_ZERO_SHOT` pide una sola palabra de salida | Groq |

Se usó TF-IDF en lugar de embeddings neuronales por tres razones:
- el modelo de embeddings por defecto es inglés;
- corre sin red y es determinista en la CI;
- la interfaz (`clasificar(texto)`) permite cambiarlo después sin tocar el chat.

## 4. Resultados

Validación cruzada estratificada de 5 pliegues, semilla 7:

| Modelo | Macro-F1 | Exactitud | F1 Conexión | F1 Empoderamiento | F1 Corrección |
|---|---:|---:|---:|---:|---:|
| Centroides sin semillas | 0,615 | 0,567 | — | — | — |
| **Centroides con semillas** | **0,781** | **0,750** | 0,789 | 0,850 | 0,703 |
| Zero-shot con LLM | **pendiente** (necesita `GROQ_API_KEY`) | | | | |

**Matriz de confusión** de los centroides con semillas (filas: etiqueta real; columnas: predicción):

| Real \ Predicho | Conexión | Empoderamiento | Corrección | Sin etiqueta |
|---|---:|---:|---:|---:|
| Conexión | 15 | 2 | 2 | 1 |
| Empoderamiento | 0 | 17 | 2 | 1 |
| Corrección | 3 | 1 | 13 | 3 |

**Lectura:**
- La meta del plan es macro-F1 ≥ 0,80 (ajustable). Queda a 0,02.
- El error más común es Corrección confundida con Conexión, o sin etiqueta. Corresponde a preguntas que piden responder a una conducta sin usar sus palabras típicas, como «¿cómo felicito a mi hijo cuando corrige…?».

**Limitaciones:**
- Las semillas y las preguntas las escribió el mismo equipo, así que la cifra puede ser optimista.
- La prueba válida es con un conjunto nuevo, etiquetado por la investigadora y que no se haya usado para ajustar.

Para reproducir:

```bash
python evaluation/clasificador/evaluar.py
GROQ_API_KEY=... python evaluation/clasificador/evaluar.py --llm
```

## 5. Próximos pasos

1. La investigadora revisa las 60 etiquetas en la demo 2 y aporta 30 preguntas nuevas para la prueba final.
2. Se corre el zero-shot con LLM. Si supera a los centroides por más de 0,05 de macro-F1, se evalúa su costo en tokens antes de cambiar.
3. `tests/asistente/test_clasificador_principios.py` falla si la macro-F1 baja de 0,78.
