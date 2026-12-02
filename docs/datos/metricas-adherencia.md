# Métricas de adherencia (RC-19, RC-20, RC-22)

- **Dueños:** Mariana (definición y consultas del dashboard, S8) y Julián (eventos en el servidor y API de check-in, S7).
- **Reglas:**
  - Cada métrica se calcula **solo con eventos que genera el servidor**. El cliente no puede declarar actividad pasiva.
  - Ningún evento lleva texto libre ni datos personales.
  - En el dashboard, los grupos con menos de 5 personas se ocultan (supresión, S8).

## 1. Definiciones

| Variable | Numerador | Denominador | Ventana | Fuente del evento | Estado |
|---|---|---|---|---|---|
| **RC-19.1** Tasa de respuesta a check-ins | Check-ins respondidos (no omitidos) | Check-ins ofrecidos: como máximo 1 al iniciar sesión por día y 1 por cada módulo completado (SUP-02) | Semana del programa (lunes a domingo, hora de Colombia) | `checkin` (Julián, S7) | Interfaz lista; falta la API |
| **RC-19.2a** Días activos | Días con al menos un evento activo (inicio de sesión, módulo abierto, check-in, turno de chat) | — | Semana | `sesion_iniciada`, `modulo_abierto`, `checkin`, `assistant_turn` | `assistant_turn` existe; los demás eventos son de Julián |
| **RC-19.2b** Inicios de sesión | Sesiones creadas | — | Mes calendario | `identity_session.created_at` (ya existe) | Calculable |
| **RC-19.3** Completitud de la ruta | Módulos publicados con `content_completion` | Módulos publicados asignados a la ruta de la cohorte (hoy, todos los publicados) | Acumulado hasta la fecha | `content_completion` (S5) | **Calculable** |
| **RC-19.4** Interacción con boosters | Clics en enlaces firmados del booster | Boosters enviados | Semana | Fase 4 (WhatsApp, ADR-008) | Fase 4 |
| **RC-20.1** Asistencia sincrónica | Sesiones con asistencia marcada | Sesiones programadas de la cohorte hasta la fecha | Acumulado | Registro del facilitador (SUP-07, Julián, S8) | Catálogo listo (0005) |
| **RC-20.2** Retención longitudinal | Semanas seguidas con al menos un día activo, desde la semana 1 | — | Hasta el postest | Derivada de RC-19.2a | Pendiente de RC-19.2a |
| **RC-22.1** Consultas por principio | Turnos con `principle` = P | Turnos con principio | Semana | `assistant_turn` (S6–S7) | **Calculable** |
| **RC-22.2** Tasa de escalamiento | Turnos con `escalated` + check-ins que disparan alerta (SUP-03) | Turnos + check-ins | Semana | `assistant_turn`, `SafetySignal` (S9) | Calculable para el chat (tablero); los check-ins se suman con la señal de Julián |
| **RC-22.3** Autonomía de la IA | Turnos `mode = agent` sin abstención ni escalado | Turnos con mode ≠ `no_llm` | Semana | `assistant_turn` | **Calculable** |

## 2. Casos borde

- Un check-in omitido no cuenta en el numerador de RC-19.1, pero sí en el denominador: fue ofrecido.
- Reabrir un módulo ya completado no suma completitud. `content_completion` es una marca por cuenta y módulo.
- Retirar un módulo no borra las completitudes ya hechas, pero el módulo sale del denominador desde ese momento.
- Las semanas sin sesiones programadas (por festivos) no cuentan en RC-20.1.

## 3. Datos sintéticos

`python -m crianzapp.sinteticos` genera:
- perfiles comprometido, irregular y abandono;
- eventos (`inicio_sesion`, `checkin_*`, `modulo_completado`, `practica_hogar`, `booster_*`) y asistencia.

Con eso, cada métrica tiene casos que la mueven: por ejemplo, quien abandona deja de tener días activos entre la semana 3 y la 6.

## 4. Contrato propuesto a Julián: API de check-in (S7)

La interfaz (`templates/checkin/_componentes.html` y `static/js/checkin.js`) aparece sola cuando existe el endpoint `checkins_api.crear`.

```
POST /api/v1/checkins
Cabeceras: X-CSRFToken, Idempotency-Key (UUID; el mismo en los reintentos)
Cuerpo:
  {"tipo": "estres" | "modulo" | "practica",
   "momento": "inicio_sesion" | "fin_modulo" | "semana",
   "valor": 1..5 (estrés) | 1..3 (módulo) | 0..4 (práctica),
   "modulo": "<slug>"   (obligatorio para modulo y practica),
   "comentario": "<= 280 caracteres" (solo para modulo; para RC-21.5, nunca se muestra individualmente),
   "omitido": true      (en lugar de valor)}
Respuestas:
  201 creado · 200 la misma Idempotency-Key ya se procesó (no se duplica)
  409 fuera de la ventana de SUP-02 (ya respondido hoy) · 400 inválido · 401 · 403 sin consentimiento de servicio
```

- **Prueba esperada (T-ACTIVITY):** dos envíos con la misma clave producen un solo evento. La interfaz ya reintenta con la misma clave (`tests/e2e/test_checkin.py`).

## 5. Persistencia de S7

- Una oferta se genera al mostrar el formulario al participante activo con consentimiento de servicio. El estrés se ofrece el día local del último inicio de sesión. El micro-feedback se ofrece una vez durante los siete días posteriores a completar el módulo. La práctica se ofrece una vez por módulo completado, de lunes a domingo en `America/Bogota`. Las ventanas de micro-feedback y práctica son decisiones técnicas provisionales.
- La migración 0010 incorpora `checkin_offer`, `checkin_response` y `study_activity`. La oferta se registra aunque se omita o quede sin responder. La respuesta y su clave UUID están ligadas al participante. La misma clave con otro cuerpo devuelve 409. Requiere sesión, titularidad, consentimiento y oferta vigente.
- El comentario de micro-feedback requiere consentimiento de investigación. Se clasifica en memoria con el léxico existente. Se conservan la categoría y la huella autenticada del cuerpo para verificar reintentos. Una rotación de la clave de aplicación puede convertir un reintento anterior en 409 y la respuesta original queda guardada.
- El servidor registra cada inicio de sesión y la primera apertura diaria por versión publicada cuando el consentimiento de investigación está vigente. La primera completitud registra el intervalo desde esa apertura, acotado por la duración nominal y por veinte minutos. Es una estimación, susceptible a dejar la pestaña abierta. Las fechas del evento y el par estudio/cohorte quedan fijados al ocurrir, de modo que el traslado posterior no altera la atribución.
- En desarrollo y pruebas se conserva el alcance sintético. Los informes, la supresión, las exportaciones y la alerta humana pertenecen a S8 y S9.
