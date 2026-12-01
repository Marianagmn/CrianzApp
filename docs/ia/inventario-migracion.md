# Inventario del Avance 3 para la migración (M0)

- **Dueña:** Mariana · **Semana:** S1
- **Origen:** `Criss190/AsistenteCrianza` @ `avance-3-final` (`e6554b6`)
- **Plan:** [`docs/plan/migracion-chatbot.md`](../plan/migracion-chatbot.md). Este archivo baja ese plan a nivel de archivo: qué entra, a dónde, con qué pruebas y en qué semana.

## 1. Código de la aplicación

| Archivo | Líneas | Pruebas que lo cubren | Destino en CrianzApp | Etapa | Qué cambia al migrar |
|---|---:|---|---|---|---|
| `src/knowledge_base.py` | 840 | `test_knowledge_base.py` (8) | `infrastructure/knowledge/base_local.py` | **M1 · hecho** | Partir en parser, chunking, índice y búsqueda; inyectar la ruta del índice en vez de leer el entorno |
| `src/tools.py` | 253 | `test_tools.py` (10) | `application/assistant/herramientas.py` | **M1 · hecho** | La lista blanca web y los límites pasan a configuración validada; en S7 se agrega `recomendar_modulo` |
| `src/agent.py` | 449 | `test_agent.py` (7) | `application/assistant/agente/agente.py` | **M1 · hecho** | El cliente LLM entra por `AssistantPort`; el log JSONL con la pregunta se elimina (ADR-005) |
| `src/agent_system_prompt.py` | 92 | `test_agent.py` | `application/assistant/agente/prompt_sistema.py` | **M1 · hecho** | Prompts versionados; citas numeradas en S6 |
| `src/agent_few_shot.py` | 71 | `test_agent.py` | `application/assistant/agente/ejemplos.py` | **M1 · hecho** | — |
| `src/safety.py` | 102 | `test_app.py` (5) | `domain/safety/riesgo.py` (la señal en `application/safety/` llega en S9) | **M1 · hecho** | Los patrones quedan en dominio; la señal al facilitador llega en S9 |
| `src/output_formatter.py` | 90 | `test_agent.py`, `test_prompts.py` | `application/assistant/contrato.py` | **M1 · hecho** | — |
| `src/rag_chat.py` | 594 | `test_app.py`, `test_evaluation.py` | `application/assistant/pipeline_fijo/` | M1 · S3 | Solo para evaluación; no se expone en la API |
| `src/prompt_builder.py` | 57 | `test_prompts.py` (5) | `application/assistant/pipeline_fijo/` | M1 · S3 | — |
| `src/system_prompt.py` | 75 | `test_prompts.py` | `application/assistant/pipeline_fijo/` | M1 · S3 | — |
| `src/few_shot_examples.py` | 70 | `test_prompts.py` | `application/assistant/pipeline_fijo/` | M1 · S3 | — |
| `main.py` | 85 | `test_app.py` | — | — | **No se migra.** Lo reemplaza `create_app()` (S2) |
| `templates/`, `static/` | — | — | — | — | **No se migra.** La UI se rehace con el [sistema de diseño](../diseno/sistema-de-diseno.md). Se conservan dos ideas: fuentes desplegables y «Herramientas usadas» |

**Total a migrar:** 2 693 líneas y 39 pruebas.

## 2. Evaluación

| Archivo | Destino | Etapa | Nota |
|---|---|---|---|
| `scripts_ragas/questions/eval_dataset.json` | `evaluation/golden_set/preguntas_avance3.json` | **M0 · hecho** | Copia exacta |
| `tests/test_agent.py` (los 7 casos) | `evaluation/golden_set/casos_comportamiento.json` | **M0 · hecho** | Declarados; se ejecutan en M1 |
| `scripts_ragas/results/*.json` | `evaluation/baseline/avance3/` | **M0 · hecho** | Con SHA-256 |
| `scripts_ragas/eval_ragas.py` (356) | `evaluation/ragas/pipeline_fijo.py` | M1 · S3 | Entorno de evaluación aparte, Python 3.12 |
| `scripts_ragas/eval_agent.py` (234) | `evaluation/ragas/agente.py` | M1 · S3 | — |
| `scripts_ragas/results/agent_log.jsonl` | — | — | **No se migra.** Contiene preguntas en texto plano |

## 3. Contenido y multimodal

| Origen | Destino | Etapa | Bloqueo |
|---|---|---|---|
| `docs/base_conocimiento/*.md` (5 documentos) | `corpus/` con versión, checksum y estado de aprobación | M3 · S6 | Confirmar con la investigadora los derechos de uso de los libros de trabajo TBRI (SUP-20) |
| `docs/fuentes_originales/*.pdf` | — | — | **No se versionan** en el repositorio nuevo; se guarda solo el checksum |
| `taller_multimodal/` (504 líneas) | `infrastructure/llm/vision.py` | S5 | Se reutiliza para proponer alt-text; el audio queda fuera de alcance |

## 4. Lo que no se migra y por qué

| Qué | Por qué |
|---|---|
| Historial enviado por el navegador | Se puede manipular; pasa al servidor con expiración (ADR-010, S6) |
| `vectorstore/` | Se regenera con `flask corpus rebuild` desde el corpus aprobado |
| `.env` | Las claves se rotan en S1 ([servicios externos](servicios-externos.md)) |
| `render.yaml`, `railway.json`, `Dockerfile` | El despliegue lo rehace Julián con `docker compose` (S2) y staging en Railway (S15) |

## 5. Dependencias

| Paquete (Avance 3) | Runtime de CrianzApp | Evaluación |
|---|---|---|
| `groq` | ✅ | ✅ |
| `chromadb`, `sentence-transformers`, `rank-bm25` | ✅ | ✅ |
| `tavily-python` | ✅ | — |
| `ragas<0.3`, `datasets`, `langchain-google-genai` | — | ✅ (versiones fijas, Python 3.12) |
| `posthog` | — | Solo lo arrastra Ragas; se desactiva la telemetría |
