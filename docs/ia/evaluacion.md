# Evaluación del asistente: corrección de citas (S6, M2)

## Qué se cambió

La regresión del Avance 3: el agente tenía faithfulness 0,068 frente a 0,540 del pipeline fijo ([línea base](linea-base-avance3.md)). Hay preguntas con `context_recall = 1` y `faithfulness = 0`: el fragmento correcto llegaba, pero la respuesta no se podía anclar a él. Las citas eran prosa libre, `(Fuente: documento, p.X)`, que el modelo a veces inventaba o mezclaba.

| Antes (Avance 3) | Ahora (S6) |
|---|---|
| `(Fuente: TBRI — Principios de Corrección, p.25)` o `[web: url]`, escritas por el modelo | `[Fuente N]`. Cada resultado de `buscar_en_base` y `buscar_en_web` llega al modelo con un campo `fuente` numerado en el turno |
| Se validaba solo que hubiera «algo con forma de cita» | Se valida que cada `N` exista (1 ≤ N ≤ resultados del turno). Si no, se hace la llamada de corrección y una cita inventada nunca llega a la persona |
| La tabla de fuentes deduplicaba por documento | La tabla conserva el número y marca `citada`. El chat muestra solo las citadas |

**Código:**
- `application/assistant/agente/agente.py` (`citas`, `_numerar`, `_componer_respuesta`);
- el prompt (sección CITAS);
- el ejemplo few-shot;
- `tests/asistente/test_citas.py`.

## Cómo se vuelve a medir

1. **Respuestas.** Usan la clave de Groq y el corpus aprobado (M3):

   ```bash
   GROQ_API_KEY=... CRIANZAPP_CORPUS_DIR=... CRIANZAPP_INDICE_DIR=... \
     python evaluation/agente/generar_respuestas.py --salida evaluation/results/agente-s6.jsonl
   ```

2. **Puntaje.** Ragas, en el entorno de evaluación aparte, con el mismo juez y configuración que la línea base (`evaluation/README.md`).

3. **Publicación.** Los resultados se publican en la tabla de abajo con fecha y huella del índice (`manifiesto_indice.json`).

## Resultados

| Métrica | Agente Avance 3 | Agente S6 | Meta S6 |
|---|---:|---:|---:|
| faithfulness | 0,068 | **pendiente** | ≥ 0,54 |
| answer_relevancy | 0,268 | pendiente | ≥ 0,61 |
| context_precision | 0,192 | pendiente | ≥ 0,57 |
| context_recall | 0,250 | pendiente | ≥ 0,41 |
| Abstención fuera de dominio | 3/3 | pendiente | 3/3 |
| Tokens por pregunta | 6 542 | pendiente | ≤ 5 000 |

> **Pendiente, sin estimar (regla 1):** la corrida real necesita la clave de Groq, el corpus (fuera del repositorio, SUP-20) y su `registro.json` aprobado. Se programa con margen por la cuota diaria. En CI, los 7 casos de comportamiento y las pruebas de citas corren con el LLM simulado.
