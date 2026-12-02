# Demo 3 con la investigadora (S10)

- **Cuándo:** semana del 22 al 26 de febrero de 2027. Fecha por confirmar.
- **Acta:** [borrador](../actas/2027-02-demo-3.md).
- **Datos:** solo sintéticos, con el mismo servidor de demo; el tablero usa `TableroSintetico`.
- **Objetivo del plan:** mostrar el tablero, el escalamiento y las encuestas, y confirmar SUP-01 y SUP-10.

## Guion

| # | Qué se muestra | Ruta | Qué decir | Requisito |
|---|---|---|---|---|
| 1 | Tablero de una cohorte | `/equipo/tablero` | Adherencia semanal, embudo de la ruta, asistencia; cada gráfica con su tabla | RC-14, RC-19, RC-20 |
| 2 | Privacidad del tablero | `/equipo/tablero` | Los grupos de menos de 5 personas se ocultan; solo seudónimos; la vista individual es solo del facilitador asignado (Julián) | RF-14, RF-15 |
| 3 | Asistente de IA en cifras | Sección RC-22 | Consultas por principio, escalamiento y autonomía, sin guardar textos | RC-22 |
| 4 | Detector de riesgo | `/asistente` (o capturas) | Recall de 0,28 a 1,00 en casos de prueba; mensaje con las líneas 123, 106 y 141; la señal llega sin el texto | RC-15 |
| 5 | Encuestas | SUS y NPS | Una pregunta por bloque; todas obligatorias; el puntaje lo calcula el servidor | RC-21 |
| 6 | Escalas con licencia | UES-SF, WAI-SR y chatbot | La estructura y la puntuación están listas; **faltan los textos que ella elija** | RC-21, SUP-01, SUP-10 |

## Qué le pedimos

1. **SUP-10:** ¿la escala del chatbot es BUS-11 o uMARS? ¿Qué versión validada en español de SUS usa?
2. **SUP-01:** escalas de prácticas, estrés y relación, con su licencia.
3. Textos de **UES-SF** y **WAI-SR**, y confirmar la asignación de ítems a subescalas.
4. **SUP-18:** firma del protocolo de escalamiento (lo presenta Julián).
5. Casos de riesgo y comentarios escritos por ella o por un profesional, para la evaluación independiente del detector y del sentimiento.
