# Demo 4 con la investigadora (S13)

- **Cuándo:** semana del 15 al 19 de marzo de 2027.
- **Acta:** [borrador](../actas/2027-03-demo-4.md).
- **Datos:** sintéticos. El servidor de demo trae activados el simulador y el muro.
- **Objetivo del plan:** mostrar el simulador, el gimnasio, el muro y el booster, y pedir la firma de SUP-11 y SUP-12.

| # | Qué se muestra | Ruta | Qué decir | Requisito |
|---|---|---|---|---|
| 1 | Simulador: una práctica buena y una que no ayuda | `/practicar` | Personaje guionizado (ADR-011); retroalimentación con criterios TBRI; un riesgo real detiene la práctica | RC-16, SUP-12 |
| 2 | Gimnasio: reto de 1 minuto e insignias | Reto y progreso | Sin ranking; el servidor corrige | RC-17, SUP-14 |
| 3 | Muro: feed, pregunta de la semana, publicar | `/muro` | Nada aparece sin aprobación; anonimato con dibujo al azar | RC-18, SUP-11 |
| 4 | Booster | `/b/<token>` | El enlace no tiene datos personales; si vence, lo dice; el clic aparece en el tablero | RC-13, RC-19.4 |
| 5 | Tablero: «Respuesta a recordatorios» | `/equipo/tablero` | RC-19.4 con supresión | RC-19.4 |

## Qué le pedimos

1. **Firma de SUP-12:** los 6 escenarios ([documento](../contenido/escenarios-simulador.md)) con sus observaciones.
2. **Firma de SUP-11:** las [reglas del muro](../funcionalidades/muro.md).
3. **SUP-09:** confirmar el envío por click-to-chat desde el teléfono del facilitador.
4. **SUP-14:** aprobar los criterios de las insignias y el banco del gimnasio.
