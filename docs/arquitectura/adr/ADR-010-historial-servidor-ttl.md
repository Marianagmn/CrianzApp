# ADR-010 — Historial del chat en el servidor, en memoria y con expiración

- **Estado:** Propuesta (la acepta Julián al revisar S6)
- **Fecha:** 2026-12-02
- **Decisores:** Mariana (propone), Julián (revisión de seguridad)
- **Requisitos/ADR relacionadas:** RC-07, RC-22, ADR-005 (sin transcripciones por defecto), plan de migración M2

## Contexto y problema

En el Avance 3 el navegador enviaba el historial en cada pregunta. Eso tenía dos problemas:
- cualquiera podía inyectar turnos falsos del «asistente» y manipular el contexto;
- el historial viajaba completo en cada petición.

Dentro de la app autenticada el historial tiene que vivir en el servidor. Al mismo tiempo, ADR-005 prohíbe guardar transcripciones por defecto.

## Opciones consideradas

1. **Tabla en PostgreSQL con borrado programado.**
   - Sobrevive a reinicios y funciona con varios workers.
   - Pero el texto queda en disco, en las copias de seguridad y en los WAL. Contradice ADR-005 y obliga a un proceso de borrado verificable.
2. **Cookie de sesión firmada con el historial.**
   - No usa estado en el servidor.
   - Pero el texto vuelve a ir y venir con el navegador, la cookie crece hasta su límite de 4 KB y el historial queda en el dispositivo.
3. **Memoria del proceso con TTL (elegida).**
   - El texto nunca toca el disco.
   - Con varios workers, cada uno tiene su propio historial.
4. **Redis con TTL.**
   - Se comparte entre workers.
   - Agrega un servicio que operar y asegurar, y el texto pasa por red y memoria de otro proceso. Queda como evolución si la opción 3 se queda corta.

## Decisión

`HistorialTTL` (`application/assistant/chat.py`) guarda el historial en memoria del proceso, con esta configuración:
- **Clave:** el digest de la sesión web y una generación compartida en PostgreSQL. Cerrar sesión deja el historial inalcanzable.
- **Expiración:** 30 minutos sin uso.
- **Tamaño:** como máximo 6 pares pregunta-respuesta por conversación y 5 000 conversaciones por proceso; al pasar el tope se descarta la más antigua.

Además:
- El navegador solo envía `{"message": ...}`. Cualquier otra clave se rechaza con 400.
- «Nueva conversación» (`DELETE /api/v1/assistant/conversation`) elimina el historial local y cambia la generación para todos los procesos. La memoria de otro proceso se libera al purgar entradas vencidas. Un turno de la generación anterior se descarta si finaliza después del cambio.
- Se reserva un turno a la vez por cuenta en PostgreSQL. La respuesta requiere que la sesión y el consentimiento de servicio sigan vigentes.
- Un mensaje con señal de riesgo no se reinyecta en el contexto.
- Lo único que persiste es `AssistantTurn` (tabla `assistant_turn`, migración 0007): modo, tools, principio, abstención, escalado, llamadas, tokens y latencia. **No guarda texto.**

## Consecuencias

- **Beneficios:**
  - No hay transcripciones en la BD ni en los logs (una prueba vuelca todas las tablas y los logs y busca la pregunta y la respuesta).
  - El cliente no puede falsificar el historial.
- **Costes y deuda aceptada:**
  - Con varios workers de Gunicorn, un turno que cae en otro worker empieza sin historial. La experiencia de uso requiere validación antes del piloto.
  - Reiniciar el proceso borra todos los historiales.
- **Seguridad, privacidad e investigación:**
  - La memoria del proceso puede aparecer en un volcado de memoria.
  - Los datos personales se redactan antes de llegar al historial y al LLM (control de Julián, S6).
  - Para la investigación solo se analiza `AssistantTurn`.
- **Migración y compatibilidad:**
  - El agente ya recibía `historial` como parámetro y no cambia.
  - Pasar a Redis solo requiere otra implementación de `obtener`, `agregar` y `olvidar`.

## Evidencia / supuestos

- `tests/chat/test_chat.py`: TTL, tope, aislamiento por sesión y riesgo no reinyectado.
- `tests/db/test_chat.py`: ni la BD ni los logs contienen el texto; el rol de la app solo puede hacer `INSERT` en `assistant_turn`.

## Despliegue

Desde 2026-12-02 Gunicorn arranca con **1 proceso y 4 hilos** (`gunicorn.conf.py`; `WEB_CONCURRENCY` y `GUNICORN_THREADS`). Los hilos comparten el historial, que está protegido con un candado. Subir el número de procesos exige antes un historial compartido (auditoría, A2).

## Revisión

Se reabre si:
- la usabilidad (S15) muestra que se pierde contexto con frecuencia;
- se despliega con más de dos workers;
- la investigadora pide analizar conversaciones, lo que exigiría consentimiento explícito y un ADR nuevo.


En el ensayo, el historial está protegido por candado dentro de un proceso.
La invalidación, la reserva de concurrencia y las cuotas se comparten mediante
PostgreSQL. La política de salida limita tiempos de conexión y lectura por
operación, y el turno descarta resultados posteriores al presupuesto monotónico.
Con `gthread`, `timeout=30` mide silencio del proceso. La lectura por fragmentos
puede alargar el tiempo de una solicitud aunque cada lectura se mantenga
dentro del límite. La validación de cancelación real y carga con proveedores
aprobados queda pendiente antes de habilitar el asistente en el piloto.
[Gunicorn](https://docs.gunicorn.org/en/stable/settings.html#timeout) · [HTTPX](https://www.python-httpx.org/advanced/timeouts/).
