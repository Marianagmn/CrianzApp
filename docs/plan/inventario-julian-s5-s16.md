# Inventario de las responsabilidades de Julián, S5 a S16

**Actualización del 2 de diciembre de 2026.** El [estado del plan](estado.md#evidencia-de-la-revisión) recoge el avance de #55–#58 y #64, con una sola cabeza de Alembic `0017` en revisión. Las secciones siguientes conservan la línea base desde la que se retomó el trabajo. Las guardas requieren los controles, las dependencias y las aprobaciones de cada pieza. La validación con datos reales y las decisiones de activación siguen abiertas.

- **Corte:** 2026-12-02, sobre `main` `123398e` (#53 fusionado: pila de Mariana hasta `402a99d` + correcciones de integración). Ver [integración S4–S16](integracion-s4-s16.md).
- **Línea base:** 880 pytest + 129 e2e = 1009 aprobadas, 0 fallidas, 16 omitidas (corpus, SUP-20), cobertura 90 %, cabeza de Alembic `0007`.
- **Para qué:** saber, semana por semana, qué dejó Mariana, qué existe a medias y qué falta realmente, antes de implementar. **No es un plan aprobado**: las decisiones pendientes se toman con Mariana en cada PR.
- **Regla común:** cada semana que termine sus controles retira su entrada de `PENDIENTES_DE_CONTROLES` en [`aplicacion.py`](../../src/crianzapp/aplicacion.py) en el mismo PR, con pruebas. Hasta entonces la pieza no arranca en staging ni en producción.
- **Cabeza de Alembic hoy:** `0007`. Las migraciones nuevas parten de ahí, en orden de fusión; `tests/db/test_migraciones.py::PRIVILEGIOS_APP` obliga a declarar los permisos de cada tabla nueva.

## Orden de ejecución propuesto

0. **Inscripción de participantes** — ✅ implementada para datos sintéticos en `feat/s4-inscripcion-participantes` (0008, operador, demo); D1–D6 aplicadas como propuestas, D7–D8 abiertas. Operación atómica, FK de cohorte, retiro, traslado, asignaciones y comando sintético. Propuesta y decisiones D1–D8 en [inscripción de participantes](../seguridad/inscripcion-participantes.md). Desbloquea la caracterización y el catálogo fuera de las pruebas, y es requisito de S7–S10.
1. S5 → S16 en el orden del plan, salvo que una decisión de §0 obligue a adelantar algo (p. ej. D3 antes de S8).

**Asistente real:** no se habilita en ningún entorno compartido hasta que estén **a la vez** los controles de S6, el escalamiento de S9 (`EmisorSenales` con `SafetySignal` y cola atendida) y las aprobaciones correspondientes (ADR-010, protocolo SUP-18, corpus SUP-20 y claves rotadas). Retirar `asistente` de `PENDIENTES_DE_CONTROLES` exige las tres cosas.

Leyenda de las columnas: **Hay** = lo que Mariana dejó funcionando; **A medias** = existe pero no está conectado o no es seguro; **Falta** = trabajo real de Julián.

---

## S5 · Flujo editorial, subidas, sanitización y CSP de video

| | |
|---|---|
| **Hay** | Modelo `ContentItem`/`ContentVersion` con 5 formatos y `problemas_para_publicar()` (10–15 min, ≥1 texto, alt-text revisado); migración 0006 con una sola versión publicada por ítem; biblioteca del cuidador con 404 para lo no publicado; completar idempotente con CSRF; alt-text con visión que propone y una persona aprueba (`application/content/alt_text.py`, valida firma y tamaño); 3 módulos de ejemplo sembrados por CLI. |
| **A medias** | Los recursos salen de `static/contenido/` (no hay almacén de subidas). El video solo acepta `www.youtube-nocookie.com` en el modelo, pero la CSP no tiene `frame-src`, así que un video no se mostraría. El consentimiento de servicio se comprueba **fuera** de la transacción del `INSERT` de `content_completion` (TOCTOU menor; en S4 se revalida dentro). |
| **Falta** | Permisos editoriales: el rol `content_editor` existe en `domain/authorization/modelo.py` y en el CHECK de `role_grant` (0003), pero no tiene ningún permiso ni ruta, y no hay rol o separación de revisor; flujo autor → revisor → publicador que escriba `status`/`published_at` llamando a `problemas_para_publicar()` y audite cada transición; subida segura (tipo real por contenido, límite, nombre aleatorio, fuera de la raíz web, servida con `Content-Disposition` y `nosniff`); sanitización nh3 si se admite texto enriquecido (hoy todo es texto plano escapado por Jinja: decidir si hace falta); `frame-src https://www.youtube-nocookie.com` solo en la vista del módulo. |
| **Archivos** | `domain/content/modelo.py`, `application/content/{biblioteca,alt_text}.py`, `infrastructure/db/contenido.py`, `presentation/biblioteca.py`, `presentation/seguridad.py` (CSP), `migrations/versions/0006_*`, [guía editorial](../contenido/guia-editorial.md), [alt-text](../ia/alt-text-vision.md). |
| **Puerto/contrato** | `RepositorioContenido`, `DescriptorImagenes`; `con_propuesta`/`revisar` para el alt-text. |
| **Migraciones** | 0008: rol revisor en el CHECK de `role_grant` si se separa de `content_editor`, tabla de recursos subidos (hash, tipo, tamaño, clave aleatoria), auditoría de transiciones; rol de escritura editorial separado de `crianzapp_app` (hoy la app solo puede leer contenido). |
| **Dependencias** | nh3 (si se adopta) con hash; decisión de almacenamiento (disco del contenedor es de solo lectura: volumen o almacenamiento de objetos). |
| **Pruebas existentes** | `tests/contenido/*`, `tests/db/test_biblioteca.py` (404 de no publicados, 403 sin servicio, idempotencia, rol sin escritura, XSS), e2e de biblioteca con axe. |
| **Pruebas que faltan** | Transiciones permitidas y prohibidas por rol; publicar sin `problemas_para_publicar()` vacío falla; archivo disfrazado (firma ≠ extensión), demasiado grande, nombre con ruta; CSP del módulo con video y sin él; consentimiento retirado entre la comprobación y el `INSERT`. |
| **Riesgos** | Subida servida desde el mismo origen (XSS almacenado vía SVG/HTML); abrir `frame-src` globalmente. |
| **Decisiones** | ¿Texto enriquecido sí o no (nh3)? ¿Dónde viven las subidas en staging? ¿Quién es revisor (investigadora)? |

## S6 · Seguridad del asistente

| | |
|---|---|
| **Hay** | Chat en `/asistente` y API `POST /api/v1/assistant/messages`, `DELETE …/conversation` con CSRF y consentimiento de servicio; 503 sin agente; `HistorialTTL` en memoria (30 min, 6 turnos, tope de conversaciones, ADR-010 **Propuesta**); citas `[Fuente N]` verificadas; `AssistantTurn` sin texto (0007, solo `INSERT`); prueba que vuelca tablas y logs y no encuentra la pregunta; `MAX_CUERPO` 4 KiB y `MAX_CARACTERES_MENSAJE`; adaptadores Groq y Tavily que solo se importan al inyectar el agente. |
| **A medias** | El agente real solo se activa inyectando `asistente=` (bloqueado en staging/producción). `create_app` no pasa `senales`: una detección de riesgo no llegaría a nadie (ver S9). El historial no se comparte entre workers (degradación aceptada en ADR-010, pendiente de tu aceptación). |
| **Falta** | Rate limit y cuota por cuenta (reutilizar `identity_throttle` o tabla propia en PostgreSQL, compartida entre workers); redacción de teléfonos, correos y documentos **antes** de enviar al LLM y a Tavily; lista blanca de salida (solo Groq y Tavily: a nivel de cliente HTTP y, en staging, de red); timeouts por llamada y total del turno; circuit breaker con estado compartido o por worker documentado; suite de prompt injection v1 (directa, indirecta por documentos y por resultados web); manejo de logs (ninguna excepción del SDK con el prompt); verificación del consentimiento de servicio dentro del turno. |
| **Archivos** | `application/assistant/{chat,puertos}.py`, `application/assistant/agente/*`, `infrastructure/llm/groq.py`, `infrastructure/web/tavily.py`, `presentation/asistente.py`, `aplicacion.py` (inyección), [ADR-010](../arquitectura/adr/ADR-010-historial-servidor-ttl.md), [asistente](../ia/asistente.md), [servicios externos](../ia/servicios-externos.md). |
| **Puerto/contrato** | `AssistantPort.responder(mensaje, historial)`, `ClienteLLM`, `BuscadorWeb`, `RegistroTurnos`. |
| **Migraciones** | Cuota por cuenta y ventana (si no se reutiliza `identity_throttle`). |
| **Dependencias** | Claves de Groq y Tavily **rotadas** (pendiente de S1) y en el gestor de secretos de staging; ninguna solicitud real durante el desarrollo de los controles (dobles). |
| **Pruebas existentes** | `tests/chat/*`, `tests/db/test_chat.py`, `tests/asistente/*` (16 omitidas sin corpus, SUP-20), `tests/e2e/test_chat_navegador.py`. |
| **Pruebas que faltan** | 429 por cuenta y por IP; redacción verificada en lo que recibe el doble del LLM; destino fuera de la lista blanca rechazado; timeout y circuito abierto devuelven el mensaje de indisponibilidad sin texto en logs; suite de inyección con criterios de aceptación; consentimiento retirado a mitad del turno. |
| **Riesgos** | Coste y abuso sin cuota; fuga de datos personales al proveedor; inyección indirecta por resultados web. |
| **Decisiones** | Aceptar o ajustar ADR-010; límites concretos de cuota; si el circuit breaker es por worker o compartido. |

## S7 · Check-ins, idempotencia, frecuencia y telemetría

| | |
|---|---|
| **Hay** | Interfaz de 1 clic (estrés, micro-consulta, práctica) con `Idempotency-Key` estable al reintentar (`static/js/checkin.js`, `templates/checkin/_componentes.html`), que **solo aparece si existe el endpoint** `checkins_api.crear`; contrato propuesto en [métricas de adherencia §4](../datos/metricas-adherencia.md); e2e de reintento con la misma clave (con API simulada). |
| **A medias** | Las métricas RC-19.1/19.2 del tablero ya consumen eventos `checkin_respondido`, `sesion_iniciada`, `modulo_abierto`, pero solo desde la fuente sintética. |
| **Falta** | `POST /api/v1/checkins` (endpoint `checkins_api.crear`) con CSRF, consentimiento, validación de ventana y de frecuencia (SUP-02: 1 al iniciar sesión por día y 1 por módulo completado) e idempotencia persistente por (cuenta, clave); telemetría pasiva generada en el servidor (inicio de sesión, módulo abierto, tiempo en módulo) sin que el cliente pueda inventarla; entrada en OpenAPI. |
| **Archivos** | Plantillas y JS de check-in, `application/dashboard/metricas.py` (consumidor), [métricas](../datos/metricas-adherencia.md). |
| **Puerto/contrato** | Contrato HTTP de §4; tipos de evento que espera `metricas.Evento`. |
| **Migraciones** | `checkin` (respuesta, tipo, momento, clave de idempotencia única por cuenta) y `activity_event`; app con `INSERT` y `SELECT` mínimos; retención por definir. |
| **Dependencias** | Vínculo cuenta → participante (inscripción, ver «Transversales»). |
| **Pruebas existentes** | `tests/e2e/test_checkin.py` (interfaz). |
| **Pruebas que faltan** | Misma clave dos veces → un registro; fuera de ventana → 409/422; frecuencia superada; evento pasivo no aceptado desde el cliente; señal de estrés alto hacia S9. |
| **Riesgos** | Eventos inflados desde el cliente; doble conteo. |
| **Decisiones** | Ventana exacta y zona horaria; si «omitido» cuenta como respuesta. |

## S8 · Autorización del tablero, supresión, asistencia, auditoría y export

| | |
|---|---|
| **Hay** | Métricas puras (RC-19.1/2/3, RC-20.1, estrés en 3 bandas, mapa de calor, RC-22 y sentimiento) con supresión por celda k=5; `/equipo/tablero` con SVG accesibles y tabla; fuente sintética rotulada «Datos sintéticos»; [variables](../dashboard/variables.md) con la columna de permiso. |
| **A medias** | La ruta solo exige sesión (`principal()`): **cualquier cuenta autenticada** la ve. Hoy solo arranca en desarrollo y pruebas (guarda). **Supresión complementaria ausente:** con 13 participantes y bandas 7 / 5 / oculta, la oculta se deduce del total (= 1); verificado el 2026-12-02. El `0` se muestra (distingue 0 de 1–4). El parámetro `cohorte` llega por query sin comprobar asignación. |
| **Falta** | Autorización por rol (facilitador asignado, investigadora, admin técnico) y por cohorte con `@requiere` y denegación por defecto; vista individual (mapa de calor por seudónimo) solo para el facilitador asignado y auditada en `audit_event`; T-AGG: el admin técnico solo agregados; supresión complementaria (ocultar la segunda celda más pequeña o redondear totales); fuente real (eventos de S7 y asistencia); registro de asistencia por el facilitador (SUP-07) con su API; export CSV protegido contra CSV injection, con auditoría y expiración. |
| **Archivos** | `presentation/tablero.py`, `application/dashboard/metricas.py`, `sinteticos/tablero.py`, `presentation/authz.py`, [matriz de permisos](../seguridad/matriz-permisos.md). |
| **Puerto/contrato** | `FuenteTablero.cohortes()` y `.datos(cohorte, hasta)`. |
| **Migraciones** | `attendance` (sesión, participante, marcado por, momento) con permisos por rol; vista o función de agregados si el admin técnico consulta por SQL. |
| **Pruebas existentes** | `tests/tablero/*`, `tests/e2e/test_tablero.py` (gráficas, etiquetas, axe). |
| **Pruebas que faltan** | Cuidador → 403/404; facilitador de otra cohorte → 404; admin técnico sin filas individuales; cada acceso a la vista individual deja un `audit_event`; supresión complementaria con totales; CSV con `=`, `+`, `-`, `@` neutralizados. |
| **Riesgos** | Reidentificación por diferencia de totales; exposición del mapa de calor. |
| **Decisiones** | Si se muestra el `0`; política de redondeo; quién puede exportar. |

## S9 · SafetySignal, cola, asignaciones, estados, inactividad y protocolo

| | |
|---|---|
| **Hay** | Detector de riesgo v2 (recall 1,00 en 30 casos **sintéticos** escritos por el equipo, 0/12 falsas alarmas); el agente entrega `risk_category` y `Chat` la emitiría por `EmisorSenales(account, categoria, origen)` sin texto; RC-22.2 y 22.3 en el tablero desde `AssistantTurn`. |
| **A medias** | Ningún emisor está inyectado: `create_app` no pasa `senales`. |
| **Falta** | `SafetySignal` persistente (categoría, origen, estado, asignado, tiempos) con transiciones auditadas; cola del facilitador con autorización por cohorte; disparadores de estrés alto (SUP-03, desde S7) e inactividad (SUP-04) en una tarea programada idempotente; mensaje al cuidador dentro y fuera de horario; borrador del protocolo (SUP-18) para firma, con las líneas 141, 123 y 106 verificadas. |
| **Archivos** | `domain/safety/riesgo.py`, `application/assistant/chat.py` (`EmisorSenales`), [detector](../ia/detector-riesgo.md) §«Contrato con la cola». |
| **Migraciones** | `safety_signal` y su historial de estados (solo `INSERT` en el historial). |
| **Dependencias** | S6 (chat habilitado), S7 (estrés), inscripción. |
| **Pruebas que faltan** | Emisión sin texto (volcado de tablas y logs como en `test_chat.py`); idempotencia de la tarea de inactividad; transiciones inválidas; facilitador de otra cohorte no ve la señal. |
| **Riesgos** | Señal perdida en silencio; falso sentido de seguridad: el detector no está validado con expertos. |
| **Decisiones** | SLA de atención; quién atiende fuera de horario (SUP-18). |

## S10 · Instrumentos, programación, consentimiento, export y pentest 1

| | |
|---|---|
| **Hay** | Motor de escalas (SUS, NPS, UES-SF, WAI-SR, chatbot) con puntuación probada a mano; cuestionario accesible (`templates/instrumentos/cuestionario.html`, `static/js/instrumentos.js`) **sin ruta registrada**; ítems con licencia como «texto pendiente» y borrador; sentimiento léxico (cifra sintética no válida); contrato `POST /api/v1/instrumentos/<codigo>/respuestas` en [instrumentos](../instrumentos/README.md). |
| **Falta** | Persistencia de respuestas con versión del instrumento; programación pre/post/seguimiento por cohorte; finalidad de consentimiento propia (o `research`) revalidada en la transacción; export seudonimizado (RF-16) con bitácora, expiración y sin el enlace de identidad; pentest 1 (OWASP ZAP baseline en CI + revisión manual ASVS L2 de autenticación, sesión y control de acceso) con informe. |
| **Migraciones** | `instrument_response`, `instrument_schedule`, `export_job`. |
| **Dependencias** | SUP-01 y SUP-10 (textos y licencias) antes de cualquier uso real. |
| **Pruebas que faltan** | Respuesta fuera de programación; versión vieja → 409; export sin identidad y con expiración; ZAP sin altas. |
| **Riesgos** | Reproducir ítems con licencia sin permiso; export reidentificable. |

## S11 · Red-team y seguridad del simulador

| | |
|---|---|
| **Hay** | Simulador **guionizado** (sin LLM, ADR-011 **Propuesta**), 6 escenarios en borrador, máquina de estados, límites de 6 turnos y 500 caracteres, riesgo real interrumpe; red-team básico (inyección, `<script>`, riesgo). |
| **A medias** | `presentation/simulador.Practicas` guarda el estado en memoria **sin tope de tamaño** y el ciclo obtener → responder → guardar no es atómico: dos peticiones simultáneas de la misma sesión pueden leer el mismo turno y saltarse el límite de 6. No está en el OpenAPI. Estado por worker (con varios workers, la práctica se reinicia al cambiar de worker). |
| **Falta** | Red-team documentado (detector dentro de la práctica, límites, aislamiento entre sesiones, inyección en el texto del cuidador); tope de prácticas en memoria y por cuenta; atomicidad por clave; rate limit; entrada en OpenAPI; aceptar o ajustar ADR-011. |
| **Pruebas que faltan** | Concurrencia sobre la misma clave; memoria acotada con muchas sesiones; sesión A no alcanza la práctica de B. |

## S12 · Motor de retos diarios, progreso e insignias

| | |
|---|---|
| **Hay** | Banco versionado en borrador; `domain/gimnasio/banco.corregir` y `para_el_cliente` (el navegador nunca recibe la respuesta); insignias SVG y vista de progreso (`templates/gimnasio/*`) **sin ruta registrada**; contrato `POST /api/v1/gimnasio/respuestas` en [gamificación](../funcionalidades/gamificacion.md). |
| **Falta** | Motor de reglas en el servidor (sin otorgar dos veces, sin que el cliente marque nada), reto diario por cuenta, rutas `gimnasio.reto` y progreso, API según el contrato, sin ranking. |
| **Migraciones** | `gym_attempt`, `badge_award` (única por cuenta e insignia). |
| **Pruebas que faltan** | Respuesta falsificada; doble otorgamiento concurrente; reto de otro día. |

## S13 · Muro, moderación, reportes, bloqueos, HMAC, opt-in y boosters

| | |
|---|---|
| **Hay** | Feed (`/muro`) que solo muestra lo aprobado (filtro de dominio), avatares no enlazables, reglas en borrador para firma (SUP-11); aterrizaje `/b/<token>` que delega en `VerificadorEnlaces` y registra el clic sin identidad; RC-19.4 en el tablero. Desde la integración, sin API el muro es **de solo lectura** y lo dice. |
| **A medias** | El token del booster queda en el log de acceso de Gunicorn (verificado; ver [enlaces firmados](../seguridad/enlaces-firmados.md) §1). Sin fuente real de publicaciones. |
| **Falta** | API del muro (`muro_api.publicar`, `.reaccionar`, `.reportar`), cola de pre-moderación, reportes que ocultan, bloqueo, seudónimo, rate limit, sanitización; enlaces HMAC con expiración, replay según el contrato, redacción de logs, `no-referrer` en `/b/`, opt-in por canal (SUP-09), plantillas sin datos sensibles. Ningún envío real. |
| **Migraciones** | `wall_post`, `wall_reaction` (única), `wall_report`, `booster`, `booster_click` (única por `booster_id`). |
| **Pruebas existentes** | `tests/fase4/*`, `tests/db/test_muro_solo_lectura.py`, `tests/e2e/test_muro.py`. |
| **Pruebas que faltan** | Las de [enlaces firmados §3](../seguridad/enlaces-firmados.md); publicación pendiente invisible; reporte oculta; rate limit; XSS almacenado. |

## S14 · Pentest 2, SBOM, backup cifrado y restauración

| | |
|---|---|
| **Hay** | Evaluación final de IA de Mariana (Ragas y zero-shot **pendientes**). |
| **Falta** | Pentest 2 (OWASP Top 10, LLM Top 10, ASVS L2 con evidencia); SBOM (CycloneDX desde los lockfiles con hash) en la CI; backup cifrado de PostgreSQL y simulacro de restauración con RPO/RTO medidos en una base desechable. |
| **Decisiones** | Custodia de la clave de cifrado del backup y del enlace de identidad (pendiente desde S4). |

## S15 · Staging en Railway, monitoreo, alertas e incidentes

| | |
|---|---|
| **Hay** | Contenedor endurecido, `/health/live` y `/health/ready`, `X-Request-ID` en logs, configuración que falla cerrada, `CRIANZAPP_HOSTS_PERMITIDOS` y proxies confiables; guion de usabilidad de Mariana (prueba **no aplicada**). |
| **Falta** | Staging con PostgreSQL administrado, roles separados y secretos de la plataforma; redes del proxy (`CRIANZAPP_PROXIES_REDES`) y dominios; monitoreo y alertas (salud, 5xx, latencia, intentos de login); runbook de respuesta a incidentes; decidir qué piezas se habilitan en staging para la prueba de usabilidad (T5 y T6 dependen del asistente y el simulador: hoy la guarda los bloquea). |
| **Decisiones** | ¿Staging con el simulador para la prueba de usabilidad? Requiere S11 antes o retirar la guarda solo con datos sintéticos y acuerdo explícito. |

## S16 · Capítulos, resultados, documentación y cierre

| | |
|---|---|
| **Hay** | CHANGELOG «Sin publicar», manuales, capítulo de IA de Mariana, esqueleto de capítulos compartidos con lo tuyo marcado «(J)», [lista de publicación](../cierre/publicacion-v1.md). |
| **Falta** | Capítulos de seguridad y privacidad; tu parte de arquitectura, resultados y conclusiones; revisar la lista de publicación. El tag `v1.0.0` solo después de fusionar todo y con la lista completa. |

---

## Transversales (no asignados a una semana)

| Pendiente | Por qué importa | Propuesta |
|---|---|---|
| **Inscripción** (participante + `identity_study_link` + grant `caregiver`) — **prioridad 0** | Sin ella `/api/v1/me/onboarding` y `/program/sessions` dan 404 a toda cuenta: la caracterización y el catálogo solo funcionan en pruebas, que insertan con el rol administrador. El servidor de demo tampoco inscribe. | ✅ Implementada (sintética): [inscripción](../seguridad/inscripcion-participantes.md), funciones de 0008 con `crianzapp_operador`, `flask estudio` y consola de la demo. Falta la aceptación de D1–D6 y las decisiones D7–D8 ([custodia](../seguridad/custodia-identidad.md)). |
| **FK `study_participant.cohort_id → program_cohort`** | Hoy la cohorte es un UUID sin integridad referencial. | FK compuesta `(cohort_id, study_id) → program_cohort (id, study_id)` en 0008, `NOT VALID` + `VALIDATE`, junto con la inscripción (D5); ajustar `aprovisionar` en las pruebas. |
| **Asignación del facilitador** | El CHECK de `role_grant` exige `participant_id` para `facilitator`: la asignación es por participante, pero el tablero agrega por cohorte. | Decidir D3 antes de S8. |
| **Revalidación transaccional del consentimiento** | Biblioteca (y lo nuevo) comprueba el consentimiento antes y escribe después. | Mismo patrón que S4: comprobar dentro de la transacción de escritura. |
| **Custodia criptográfica, rol lector y retención** | Pendiente desde S4 (`identity_study_link`, `audit_event`). | Decidir antes de S10 (export) y S14 (backup). |
| **ADR-010 y ADR-011** | Siguen como **Propuesta** y esperan tu aceptación. | Aceptar o comentar en los PR de S6 y S11. |
