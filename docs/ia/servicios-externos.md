# Servicios externos y secretos del asistente

- **Dueña del inventario:** Mariana · **Rotación y custodia:** Julián (S1)
- **Para qué sirve:** que Julián sepa qué claves existen, dónde viven y qué se rompe al rotarlas. **Aquí nunca va el valor de una clave.**

## 1. Servicios

| Servicio | Variable | Para qué | Dónde se usa | Si falta |
|---|---|---|---|---|
| Groq | `GROQ_API_KEY` | LLM del agente (`openai/gpt-oss-120b`), visión y audio del taller multimodal | Runtime y evaluación | El chat cae a modo local (extractivo, sin LLM) |
| Tavily | `TAVILY_API_KEY` | Tool `buscar_en_web`, limitada a 6 dominios | Runtime | El agente responde solo con la base |
| Google AI (Gemini) | `GOOGLE_API_KEY` | Juez de Ragas y embeddings del juez | **Solo evaluación** | No se puede correr Ragas |

Variables sin secreto que acompañan a las anteriores: `GROQ_MODEL`, `RAGAS_LLM_MODEL`, `RAGAS_EMBEDDING_MODEL`, `RAG_CHUNK_SIZE`, `RAG_CHUNK_OVERLAP`, `RAG_TOP_K` y `RAG_VECTORSTORE_DIR`.

## 2. Dónde hay copias de las claves del Avance 3

| Lugar | Claves | Acción en S1 |
|---|---|---|
| `.env` local de Mariana (`AsistenteCrianza/.env`, ignorado por Git) | Groq, Google, Tavily | Reemplazar por las nuevas |
| Transcripciones de las sesiones de trabajo del Avance 3 | Groq (dos claves), Google, Tavily en texto plano | **Revocar.** Se consideran expuestas |
| Panel de Render (servicio del Avance 2/3) | Groq, Tavily | Actualizar o apagar el servicio |
| Panel de Railway | Las que se hayan cargado (revisar: `railway.json` no las declara) | Actualizar o apagar el servicio |

## 3. Lo que hay que saber antes de rotar

- **El límite de Groq es por organización**, no por clave: una clave nueva no da más cuota (200 000 tokens/día y 8 000 tokens/minuto). Para la evaluación final (S14) hace falta presupuesto o una segunda organización.
- **Gemini `gemini-3.8-flash` está limitado a 5 solicitudes por minuto**; por eso el juez es `gemini-3.5-flash-lite`. Cambiar el juez invalida la comparación con la línea base.
- Tavily se llama solo después de `buscar_en_base` y con lista blanca de dominios en código, así que su consumo es bajo (máx. 3 resultados por llamada).
- Ninguna clave debe llegar al navegador: todas las llamadas salen del servidor.

## 4. Lo que necesito de Julián

- [ ] Claves nuevas cargadas en el gestor de secretos que elija (y en el `.env` local de cada uno).
- [ ] Claves viejas revocadas en las consolas de Groq, Google AI Studio y Tavily.
- [ ] Confirmación de que gitleaks no encuentra ninguna clave en el historial de `AsistenteCrianza` ni de `CrianzApp`.
