# Prueba de usabilidad (S15)

- **Lidera:** Mariana. Julián prepara staging y los dos corrigen los hallazgos por partes iguales.
- **Estado:** guion, consentimiento, tareas, hoja de observación y análisis **listos**. **La prueba no se ha aplicado:** la sección 6 está vacía y se llena con los datos reales.
- **Análisis:** `python evaluation/usabilidad/analizar.py data/usabilidad.csv`. Los datos no se versionan.

## 1. Objetivo y alcance

Medir si un cuidador puede recorrer los flujos esenciales sin ayuda y con qué percepción de usabilidad (SUS). **No** es la evaluación del estudio con cuidadores reales: es una prueba formativa del equipo.

- **Participantes:** 5 a 8 compañeros o compañeras de la universidad que no conocen el proyecto. Con 5 personas se encuentran la mayoría de los problemas graves (Nielsen y Landauer, 1993).
- **Datos:** solo sintéticos (SUP-19). Cada persona usa una cuenta `demo-N@example.com` y responde **como un personaje ficticio**: «Eres Carolina, mamá de Sami, de 4 años».
- **Entorno:** staging de Julián (o `scripts/demo/servir_demo.py`) en un computador portátil y un celular.
- **Duración:** 30 minutos por persona.

## 2. Consentimiento de la prueba (se lee y se firma antes de empezar)

> Gracias por ayudarnos. Vamos a observar cómo usas una plataforma web de crianza; **evaluamos la plataforma, no a ti**. Responderás como un personaje ficticio, así que no compartirás datos tuyos. Tomaremos notas de lo que haces y del tiempo, sin audio ni video, a menos que nos autorices a grabar solo la pantalla. Puedes detenerte cuando quieras, sin dar explicaciones. Tus respuestas se guardan con un código (U01, U02…), sin tu nombre, y solo las ve el equipo del trabajo de grado.
>
> ☐ Acepto participar. ☐ Autorizo grabar solo la pantalla.
> Firma: ____________ Fecha: ______

## 3. Tareas

Son tareas con escenario y sin instrucciones de dónde hacer clic. Se lee la tarea, la persona la hace pensando en voz alta y se anota:
- tiempo;
- éxito: 1 sin ayuda, 0,5 con una pista, 0 no completó;
- comentarios.

| # | Escenario | Éxito |
|---|---|---|
| T1 | «Recibiste una invitación de tu facilitador. Crea tu cuenta y entra.» | Llega a «Mi cuenta» |
| T2 | «Antes de empezar, decide qué usos de tus datos aceptas: acepta el servicio, pero no WhatsApp.» | Consentimientos guardados correctamente |
| T3 | «Cuéntale a la plataforma sobre tu familia (como Carolina).» | Caracterización guardada |
| T4 | «Tu hijo hace pataletas cuando tiene hambre. Busca algo que te ayude y márcalo como completado.» | Módulo de Empoderamiento completado |
| T5 | «Pregúntale al asistente qué hacer cuando Sami le pega a su hermano, y encuentra de dónde sale la respuesta.» | Identifica la tabla de fuentes |
| T6 | «Practica una situación difícil en el simulador hasta que el personaje se calme.» | Llega a «¡Lo lograste!» o a 6 turnos |
| T7 | «Revisa cuántas insignias te faltan.» | Lee «Bloqueada · N de M» |

T5 y T6 dependen de que el asistente y el simulador estén habilitados en el entorno. Si no lo están, se omiten y se anota.

## 4. Al final

1. **SUS** (10 ítems, `recursos/instrumentos/sus.yaml`): la persona responde en papel o en el cuestionario de la app.
2. **Preguntas abiertas:**
   - ¿Qué fue lo más difícil?
   - ¿Qué cambiarías primero?
   - ¿Usarías algo así? ¿Por qué?

## 5. Hoja de observación (una por persona)

| Tarea | Inicio | Fin | Éxito (1 / 0,5 / 0) | Dónde dudó | Cita textual |
|---|---|---|---|---|---|
| T1 | | | | | |
| … | | | | | |

Los datos se pasan al CSV con el formato de `tests/instrumentos/fixtures/usabilidad_ejemplo.csv`. **Ese archivo es inventado:** solo sirve para probar el script, y su cálculo a mano está en el README de esa carpeta.

## 6. Resultados

*(Vacío hasta aplicar la prueba.)*

| Medida | Valor |
|---|---|
| Participantes | |
| SUS promedio (IC 95 %) y adjetivo (Bangor et al., 2009) | |
| Éxito sin ayuda por tarea | |
| Mediana de tiempo por tarea | |

### Hallazgos y correcciones

| # | Hallazgo | Severidad (0–4, Nielsen) | Personas | Corrección | Responsable | PR |
|---|---|---|---|---|---|---|
| | | | | | | |

**Criterio de cierre:**
- toda severidad 3–4 se corrige antes de la v1.0;
- las de severidad 1–2 se priorizan en el backlog.
