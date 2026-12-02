# Demo 2 con la investigadora (S7)

- **Cuándo:** semana del 1 al 5 de febrero de 2027. Fecha por confirmar.
- **Duración:** 45 minutos.
- **Acta:** [borrador](../actas/2027-02-demo-2.md).
- **Datos:** solo sintéticos. El servidor es el mismo de la [demo 1](demo-1.md#1-preparación-el-día-anterior): `scripts/demo/servir_demo.py`.
- **Objetivo del plan:** mostrar el recorrido completo de una cuidadora sintética y confirmar SUP-02, SUP-03 y SUP-06.

## Guion

| # | Qué se muestra | Ruta | Qué decir | Requisito |
|---|---|---|---|---|
| 1 | Registro, verificación y consentimientos (repaso de 2 minutos) | `/registro`, `/consentimientos` | Qué cambió desde la demo 1 según el acta | RC-03 |
| 2 | Caracterización paso a paso | `/caracterizacion` | 4 preguntas por rangos, con «Prefiero no decirlo»; se pueden cambiar después. La cuenta debe estar vinculada a un grupo | RC-02, SUP-05 |
| 3 | Biblioteca por principio | `/biblioteca` | Solo se ve lo publicado; cada módulo dura de 10 a 15 minutos | RC-05, RC-06 |
| 4 | Un módulo con infografía y «Marcar como completado» | `/biblioteca/modulo/reconectar-en-dos-minutos` | El alt-text lo propone la IA y lo aprueba una persona | RC-06, RF-07 |
| 5 | Check-in de 1 clic y micro-consulta | Final del módulo y «Mi cuenta» | Escala 1–5 (SUP-03), omitible, como máximo una vez al día (SUP-02). **Solo si la API de Julián ya está** | RC-10..12 |
| 6 | Chat con citas y recomendación | `/asistente` | Cita `[Fuente N]` con la tabla de fuentes; recomienda módulos publicados que aún no completó; no guarda la conversación | RC-07..09 |
| 7 | Pregunta fuera de tema y una de riesgo | `/asistente` | Se abstiene; deriva sin diagnosticar | RC-07, RC-15 |

Los pasos 6 y 7 necesitan el asistente habilitado, es decir, los controles de seguridad de Julián (S6). Si no están, se muestran con capturas y se dice así en el acta.

## Qué le pedimos

1. Confirmar **SUP-02** (frecuencia de check-ins), **SUP-03** (umbral de estrés) y **SUP-06** (población de 0 a 6 años).
2. Revisar las **60 etiquetas** del clasificador de principios y aportar 30 preguntas nuevas para la prueba final ([clasificador](../ia/clasificador-principios.md)).
3. Si no llegaron, los **micro-módulos reales**. Si siguen sin llegar, aceptar o rechazar los de ejemplo para el piloto.
4. Las definiciones de las [métricas de adherencia](../datos/metricas-adherencia.md): numerador, denominador y ventana.
