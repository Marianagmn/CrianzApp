# El asistente en CrianzApp (después de M1)

- **Dueña:** Mariana · **Etapa:** M1 del [plan de migración](../plan/migracion-chatbot.md) (S3)
- **Origen:** agente del Avance 3, tag `avance-3-final` (`e6554b6`), con su comportamiento medido en la [línea base](linea-base-avance3.md)

## 1. Dónde quedó cada pieza

| Pieza | Módulo | Depende de |
|---|---|---|
| Puertos | `application/assistant/puertos.py` | Nada |
| Agente (loop de tool calling) | `application/assistant/agente/agente.py` | Puertos, herramientas, contrato y riesgo |
| Prompt del sistema y ejemplos | `application/assistant/agente/prompt_sistema.py`, `ejemplos.py` | Nada |
| Herramientas (`buscar_en_base`, `generar_referencia_apa`, `buscar_en_web`) | `application/assistant/herramientas.py` | Puertos |
| Contrato de salida | `application/assistant/contrato.py` | Nada |
| Clasificación de riesgo | `domain/safety/riesgo.py` | Nada |
| Índice BM25 + vectores (Chroma opcional) | `infrastructure/knowledge/base_local.py` | nltk, pypdf, python-docx; chromadb solo si se pide |
| Adaptador de Groq (`ClienteLLM`) | `infrastructure/llm/groq.py` | `groq`, importado al crear el cliente |
| Adaptador de Tavily (`BuscadorWeb`) | `infrastructure/web/tavily.py` | `tavily-python`, importado al crear el cliente |

`application/` no importa nada de `infrastructure/`: el agente recibe todo por su constructor.

```python
base, manifiesto = reconstruir(ruta_corpus, ruta_indice)  # solo lo aprobado en registro.json (M3)
agente = AgenteCrianza(
    base_conocimiento=base,
    llm=ClienteGroq(clave_groq),  # None → el agente responde «sin LLM» sin romperse
    buscador_web=BuscadorTavily(clave_tavily),  # None → buscar_en_web devuelve un error controlado
    registrar_evento=...,  # por defecto, al log (metadatos sin texto)
)
app = create_app(asistente=agente)  # sin asistente, /asistente responde 503
```

Desde S6 (M2), `create_app(asistente=...)` recibe el agente ya armado. El chat lo envuelve con el historial en el servidor y `AssistantTurn` ([ADR-010](../arquitectura/adr/ADR-010-historial-servidor-ttl.md)). En producción, el agente se inyecta cuando estén los controles de Julián: rate limit, cuota, redacción y lista blanca. Ningún módulo del asistente lee el entorno.

## 2. Qué cambió respecto del Avance 3

| Antes | Ahora | Por qué |
|---|---|---|
| El agente leía `GROQ_API_KEY`, `GROQ_MODEL` y `RAG_*` del entorno | Todo se inyecta | Se prueba sin red y la configuración se valida en un solo lugar (S2) |
| `buscar_en_web` creaba su propio `TavilyClient` | Recibe un `BuscadorWeb` | Los dominios permitidos siguen fijos en la herramienta, no en el adaptador |
| Cada turno escribía la **pregunta** y los argumentos de las tools en `agent_log.jsonl` | Se emite un `EventoTurno` solo con modo, nombres de tools, llamadas, tokens y latencia | ADR-005: ni la pregunta ni sus paráfrasis salen del turno. Lo verifica una prueba |
| El flujo de seguridad no dejaba rastro | También emite un evento (`modo=safety`), sin el mensaje | Se podrá contar para RC-22.2 (tasa de escalamiento) |
| Sin ruta, el índice vectorial se guardaba junto al repo | Sin `directorio_vectorstore` la búsqueda es solo BM25 | La ruta la decide la composición (M3) |

En M1 el comportamiento del agente no cambió. En S6 cambiaron las citas, que ahora son `[Fuente N]` numeradas y verificadas ([evaluación](evaluacion.md)), y el resultado trae principio, abstención y escalado para `AssistantTurn`.

## 3. Pruebas

| Qué | Dónde | Red | Corpus TBRI |
|---|---|---|---|
| Los 7 casos de comportamiento, con la entrada de `casos_comportamiento.json` | `tests/asistente/test_agente.py` | No (LLM simulado) | No |
| Registro sin texto, seguridad antes del LLM, sin LLM, fallo de métricas | `test_agente.py` | No | No |
| Tools invocadas directamente; límites; web con buscador falso | `test_herramientas.py` | No | Corpus sintético |
| Clasificación de riesgo | `test_riesgo.py` | No | No |
| Lectores (txt, md, html, docx, pdf), fragmentos, índice sin vectores | `test_base_local.py` | No | Sintético |
| **Recuperación del Avance 3** (12 preguntas con página esperada y 4 paráfrasis de sueño) | `test_base_local.py` | No | **Sí**: se omiten sin `CRIANZAPP_CORPUS_DIR` |
| Adaptadores: parámetros de la línea base y clave nunca en `repr` | `test_adaptadores.py` | No | No |

El corpus TBRI **no se versiona** en este repositorio, que es público, mientras SUP-20 (derechos de uso) esté pendiente. Para correr las pruebas de recuperación con la copia local del Avance 3:

```bash
CRIANZAPP_CORPUS_DIR=../../IA/AsistenteCrianza/docs/base_conocimiento python -m pytest tests/asistente
```

En la CI esas 16 pruebas se omiten con el motivo a la vista. Con el corpus local pasan las 61 pruebas del asistente.

## 4. Dependencias

`nltk`, `pypdf` y `python-docx` entran al runtime, con hashes. Tres versiones quedan fijadas por debajo de lanzamientos de menos de dos semanas (`pypdf`, `regex` y `lxml`), con la razón escrita en `requirements.in`. `groq==1.7.0` y `tavily-python==0.8.5` entraron en S6, con sus transitivas fijadas por la misma política. `chromadb` sigue fuera del runtime: sin él la búsqueda es solo BM25, y entra cuando se decida dónde vive el corpus (SUP-20).

## 5. Lo que queda de M1

- El generador de respuestas del agente para Ragas ya está en `evaluation/agente/`. Falta trasladar el pipeline fijo del Avance 2 (`rag_chat.py`) y el script de puntaje de Ragas, con su propio entorno, para la comparación real de S6 y la de S14.
- Decidir con Julián y la investigadora dónde vive el corpus (SUP-20): un repositorio privado, un volumen o un artefacto cifrado.
