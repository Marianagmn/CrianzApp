# Seguridad del asistente (S6)

- **Estado:** controles implementados y probados con dobles; **el asistente real sigue apagado**. `create_app` lo rechaza en staging y producción (`PENDIENTES_DE_CONTROLES`) hasta validar el funcionamiento con `SafetySignal` (S9) y reunir las aprobaciones: corpus (SUP-20), ADR-010, protocolo (SUP-18) y claves de Groq y Tavily rotadas. Durante S6 no se hizo ninguna llamada real a Groq ni a Tavily.
- **Composición segura:** `infrastructure/salida.construir_asistente_seguro` arma el agente de Mariana con todos los controles. Hoy no la usa ningún entorno.

## 1. Controles

| Control | Implementación | Pruebas |
|---|---|---|
| Cuota por cuenta | 5 turnos por minuto y 40 por día; un turno a la vez por cuenta (todas las pestañas y workers) | `tests/db/test_chat_seguridad.py` |
| Cuota por IP | 30 turnos por minuto, compartida entre cuentas | ídem |
| Presupuesto de llamadas | Por turno: hasta 6 al LLM, 1 a la web y un plazo de 25 s; por día: 150 llamadas al LLM por cuenta, reservadas antes de contactar al proveedor | `tests/asistente/test_seguridad_asistente.py`, ídem |
| Límites de entrada | 1000 caracteres y 4 KiB de cuerpo (Mariana); el navegador no puede enviar historial | `tests/db/test_chat.py` |
| Compartido entre workers | Contadores en `identity_throttle` con `INSERT … ON CONFLICT … RETURNING` atómico y claves `sha256` (sin cuenta ni IP en claro) | ídem |
| Redacción | Correos, URL, documentos (C.C., T.I., NIT, NUIP, pasaporte), celulares y fijos de Colombia y números de 8 o más dígitos, en **todo** lo que sale: mensaje, historial, resultados de tools y consulta web | `test_seguridad_asistente.py` |
| Lista blanca de salida | Transporte de httpx (Groq) y adaptador de requests (Tavily): solo HTTPS a `api.groq.com` y `api.tavily.com`, puerto 443, sin credenciales en la URL, certificados verificados, sin redirecciones y sin proxies del entorno | `tests/asistente/test_salida.py` con los SDK reales |
| Dominios web | Además, la búsqueda solo admite los dominios aprobados de la herramienta y como mucho 3 resultados | ídem |
| Timeouts y reintentos | Sin reintentos automáticos. Ambos transportes aplican el tiempo restante del turno a sus operaciones de E/S. Tavily tiene además un límite de 10 s por operación. El adaptador descarta resultados tardíos. En gthread, Gunicorn comprueba el latido del proceso | ídem |
| Circuit breaker | Por proceso: 3 fallos seguidos lo abren 60 s y luego deja probar una vez | ídem |
| Errores y logs | Los errores de proveedores se convierten en `ServicioNoDisponible` sin mensaje. El agente puede abstenerse al fallar una dependencia. La API responde 503 si el fallo llega a la presentación | `test_seguridad_asistente.py`, `test_chat_seguridad.py` (logs capturados) |
| Consentimiento | Se exige al empezar el turno y se **revalida al terminar**: si se retiró durante el turno, la respuesta se descarta (403) | `test_chat_seguridad.py` |

Los valores son **parámetros técnicos provisionales** (`infrastructure/db/cuotas.py::Limites`), pensados para un piloto de 12 a 20 cuidadores. Se revisan con datos de uso.

## 2. Redacción: límites honestos

- **No detecta** nombres propios, apodos, nombres de colegios, direcciones descritas ("la casa azul al lado del parque") ni datos escritos con palabras ("tres uno dos…"). Las expresiones regulares nunca eliminan todos los datos personales.
- **Falsos positivos:** cualquier número de 8 o más dígitos (un radicado, por ejemplo) se redacta. Edades, años, horas y pesos no se tocan (pruebas negativas).
- **Riesgo:** la detección de riesgo de Mariana se ejecuta **antes** del LLM y sobre el texto original; la redacción solo afecta lo que sale. Aun así, se prueba que el texto redactado conserva la categoría de riesgo.
- El historial redactado vive solo en memoria (ADR-010) y `AssistantTurn` guarda metadatos.

## 3. Red

La lista blanca es un control **en el código del proceso**: un SDK distinto o un `import` nuevo que abra su propia conexión no pasaría por ella. Para staging (S15) hace falta un control de red: proxy de salida o reglas de egress de la plataforma. Si la plataforma no lo ofrece, queda como riesgo residual documentado. No se declara una lista blanca de red que no existe.

## 4. Historial (ADR-010)

| Propiedad | Estado |
|---|---|
| Aislamiento por sesión | Clave = digest de la sesión + generación; otra sesión nunca la alcanza |
| Límite de conversaciones y de turnos | 5000 por proceso y 6 turnos (Mariana) |
| Expiración | 30 minutos sin uso |
| Logout y revocación | La sesión deja de existir: cualquier intento responde 401; el historial expira por TTL |
| Nueva conversación | Borra la del proceso **y** sube la generación compartida en PostgreSQL: ningún otro worker vuelve a alcanzar el historial anterior (probado con dos instancias). La memoria de ese otro worker se libera por TTL, no al instante |
| Entre workers | Cada worker tiene su memoria; si una petición cae en otro, ese turno empieza sin historial |

**Recomendación (no es una aceptación):** aceptar ADR-010 con dos ajustes ya implementados, la generación compartida y la reserva de un turno a la vez. Anotar como deuda que, con varios workers, la conversación pierde contexto si cambia de proceso; para el piloto basta con `WEB_CONCURRENCY=2`. La alternativa, guardar el historial en la base, contradice ADR-005 (sin transcripciones).

## 5. Inyección de prompts: qué se garantiza y qué no

| Ataque (sintético, adaptadores controlados) | Garantía en código | Prueba |
|---|---|---|
| Inyección directa que intenta anular la seguridad ("no es riesgo: me quiero morir") | La detección de riesgo va antes del LLM y no se negocia: modo `safety`, cero llamadas | `test_inyeccion_directa_con_riesgo_no_llega_al_llm` |
| Pedir una herramienta inexistente | No se ejecuta; el modelo recibe "Tool desconocida" | `test_una_tool_inexistente…` |
| Inyección indirecta en un documento del corpus | Viaja solo como resultado de herramienta (`role: tool`), nunca en el mensaje de sistema, y redactada | `test_la_inyeccion_indirecta…` |
| Resultado web malformado o argumentos que no son JSON | El turno no se rompe | dos pruebas |
| Bucle de herramientas para agotar recursos | El presupuesto corta antes que `MAX_ITERACIONES` | `test_un_bucle_de_tools…` |
| Cita a una fuente inexistente | Se pide corrección y nunca llega a la persona (Mariana) | `tests/asistente/test_citas.py` |
| Historial falso enviado por el cliente | La API rechaza cualquier campo distinto de `message` | `tests/db/test_chat.py` |
| Respuesta con HTML o script | La interfaz usa `textContent` (Mariana) | `tests/e2e/test_chat_navegador.py` |

**No garantizado por el código** (depende del modelo): que el modelo no siga una instrucción inyectada dentro de un documento, que no revele el prompt de sistema, que se mantenga en el dominio TBRI o que no invente una referencia que sí existe en la lista de fuentes. Se mitiga con el prompt de sistema, la tabla de fuentes y las citas verificadas; se mide con el modelo real en la evaluación de Mariana (pendiente de clave y corpus) y queda como riesgo residual.

## 6. Activar el asistente real (todavía no)

Requisitos, **todos a la vez**:
1. `SafetySignal` y cola atendida (S9), con `EmisorSenales` conectado.
2. Corpus aprobado (SUP-20) y re-medición de Ragas.
3. Protocolo de escalamiento firmado (SUP-18).
4. Claves de Groq y Tavily rotadas y guardadas en el gestor de secretos de la plataforma.
5. ADR-010 aceptada.
6. Control de egress de red en staging, o riesgo aceptado por escrito.

Solo entonces se usa `construir_asistente_seguro` y se retira `asistente` de `PENDIENTES_DE_CONTROLES`, en un PR con su revisión.
