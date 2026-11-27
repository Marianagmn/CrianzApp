# Evaluación del asistente

Dueña: Mariana (ver `CODEOWNERS`). Todo cambio del asistente se mide contra lo que hay aquí.

| Carpeta | Qué contiene | ¿Se edita? |
|---|---|---|
| `golden_set/` | 15 preguntas con respuesta de referencia (12 del corpus TBRI y 3 fuera de dominio) y los 7 casos de comportamiento del agente | Solo con un PR que explique por qué. Las pruebas de `tests/conversation/` fallan si cambia la forma |
| `baseline/avance3/` | Resultados reales del Avance 3, copiados sin modificar del repositorio `AsistenteCrianza` en el tag `avance-3-final` | **No.** `MANIFEST.json` guarda el SHA-256 de cada archivo y una prueba lo verifica |
| `results/` | Corridas nuevas (ignorado por Git; se publican resumidas en `docs/ia/`) | Se regenera |

La interpretación de los números está en [`docs/ia/linea-base-avance3.md`](../docs/ia/linea-base-avance3.md).

## Reglas

1. **Nunca se reportan métricas estimadas.** Si una corrida no termina (cuota del LLM, fallo del juez), se publica lo que sí se midió y se dice qué faltó.
2. **Mismo golden set, mismo juez.** Para comparar contra la línea base se usa `gemini-3.5-flash-lite` como juez de Ragas y la configuración de recuperación 900/120/4, salvo que el cambio a evaluar sea justamente ese.
3. **En CI el LLM va simulado.** Las corridas reales se programan, porque el límite diario de Groq es de 200 000 tokens por organización.
4. **El entorno de evaluación va aparte.** Ragas necesita Python 3.12 y versiones fijas de langchain; sus dependencias no entran en las del runtime (ADR-007).
