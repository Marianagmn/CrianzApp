# Diccionario de datos

La primera tabla recoge la base de identidad y estudio. El esquema en revisión llega a Alembic `0022`. La titularidad funcional corresponde a Julián para
identidad, consentimientos, autorización y auditoría, y a Mariana para
caracterización, catálogo y semilla. «App» significa `crianzapp_app`.
La clasificación aplica también en pruebas. Los datos seudonimizados siguen
siendo potencialmente personales. Toda retención institucional está pendiente.

| Tabla · campos | Tipo | Finalidad y necesidad | Sensibilidad | Permisos y restricciones | Retención de referencia · requisito |
|---|---|---|---|---|---|
| identity_account · id | UUID | Identidad interna aleatoria | Identificador personal | PK, app SELECT/INSERT | Pendiente · RF-01 |
| identity_account · email | varchar(254) | Verificación y recuperación | Contacto identificable | Único, normalizado, app SELECT/INSERT | Pendiente · RF-01 |
| identity_account · password_hash | text | Verificar credenciales | Secreto derivado | Argon2id, app SELECT/INSERT/UPDATE | Hasta reemplazo; política de cuenta pendiente · RF-01 |
| identity_account · active, verified_at, created_at, password_changed_at | boolean, timestamptz | Aptitud y trazabilidad de cuenta | Metadato de identidad | App SELECT/INSERT; UPDATE solo en verificación y fecha de cambio | Pendiente · RF-01 |
| identity_invitation · digest, email, expires_at | char(64), varchar(254), timestamptz | Invitación por correo, uso único | Contacto y derivado de secreto | PK digest, app SELECT/DELETE; aprovisionamiento separado | Hasta consumo o vencimiento · RF-01 |
| identity_token · digest, account_id, purpose, expires_at | char(64), UUID, text, timestamptz | Confirmar correo o restablecer clave | Derivado de secreto y vínculo | FK cuenta, propósito acotado, único por cuenta y propósito, app SELECT/INSERT/UPDATE/DELETE | Hasta consumo o vencimiento · RF-01 |
| identity_session · digest, account_id, csrf_secret | char(64), UUID, text | Cargar sesión y comprobar formularios | Autenticación sensible | PK digest, FK cuenta, app SELECT/INSERT/DELETE | Hasta revocación o vencimiento · RF-01 |
| identity_session · created_at, last_used, expires_at | timestamptz | Expiración por inactividad y absoluta | Metadatos de uso técnico | App SELECT/INSERT/DELETE; UPDATE solo último uso | Hasta revocación o vencimiento · ADR-009 |
| identity_throttle · scope, attempts, blocked_until, expires_at | char(64), integer, timestamptz | Límites de solicitudes y auditoría | Seudónimo de seguridad | PK derivada, contador positivo, app SELECT/INSERT/UPDATE/DELETE | Ventana y purga · RF-01/RF-21 |
| consent_version · purpose, version, text_ref, draft, current_version | text, boolean | Identificar evidencia y texto informado | Configuración | PK compuesta, una vigente por finalidad, app SELECT | Pendiente · RF-03/RC-03 |
| consent_version · content, content_sha256, language, published_at, evidence_legacy | text, timestamptz, boolean | Evidencia exacta de texto por versión y marca de catálogo anterior | Configuración y evidencia | Inmutables tras publicación, app SELECT, nuevas versiones con texto UTF-8 de hasta 64 KiB | Pendiente · RF-03/RC-03 |
| consent_record · id, position, account_id, actor_id | UUID, bigint | Titular, actor y orden de evidencia | Personal | PK/orden único, FK cuentas, titular igual al actor, app SELECT/INSERT | Pendiente · RF-03/RC-03 |
| consent_record · purpose, version, accepted, channel, occurred_at | text, boolean, timestamptz | Evidencia de aceptar o retirar por finalidad | Preferencias privadas | FK catálogo, canal cerrado, app SELECT/INSERT | Pendiente · RF-03/RC-03 |
| role_grant · id, account_id, role, study_id, cohort_id, participant_id | UUID, text | Conceder solo alcance y rol emitidos | Metadato de acceso seudónimo | PK/FK, alcance compuesto cuando hay participante, app SELECT | Pendiente · RF-02 |
| role_grant · starts_at, ends_at, revoked_at, reason_code | timestamptz, text | Vigencia y motivación del privilegio | Metadato de seguridad | Vigencia consistente y motivo cerrado, app SELECT | Pendiente · RF-02 |
| program_cohort · id, study_id, code, starts_on, weeks | UUID, text, date, smallint | Calendario del programa por cohorte | Configuración del programa | PK, código `C-01` único, semanas 1–52, app SELECT | Mientras dure el estudio · RF-02/RC-04 |
| program_session · id, cohort_id, number, scheduled_on, principle, published | UUID, smallint, date, text, boolean | Sesiones semanales que ve la cohorte | Configuración del programa | FK cohorte (CASCADE), único por cohorte y número, principio TBRI cerrado, app SELECT | Mientras dure el estudio · RF-02/RC-04 |
| content_item · id, slug, principle, position | UUID, text, integer | Micro-módulo estable por principio | Configuración del programa | PK, slug único y validado, app SELECT | Mientras dure el estudio · RC-05 |
| content_version · id, item_id, number, status, title, description, minutes, blocks, published_at | UUID, integer, text, varchar, JSONB, timestamptz | Versiones numeradas con bloques por formato | Contenido editorial | Único por ítem y número, una sola publicada por ítem, JSONB ≤ 256 KiB, app SELECT | Mientras dure el estudio · RC-05/RC-06 |
| content_completion · account_id, item_id, version_id, completed_at | UUID, timestamptz | Avance propio del cuidador | Uso del servicio | PK cuenta + ítem (idempotente), app SELECT/INSERT, borrado en cascada con la cuenta | Mientras exista la cuenta · RF-07 |
| assistant_turn · account_id, occurred_at, mode, tools, principle, abstained, escalated, llm_calls, tokens, latency_ms | UUID, timestamptz, text, text[], boolean, smallint, integer | Uso del asistente para el dashboard (RC-22) **sin texto** (ADR-005, ADR-010) | Metadato de uso | Modo, tools y principio cerrados; app solo INSERT; cascada con la cuenta | Pendiente de definir con Julián · RC-22 |
| study_participant · id, study_id, cohort_id, active, enrolled_at, withdrawn_at | UUID, boolean, timestamptz | Seudónimo aleatorio (`gen_random_uuid`, no deriva de la cuenta) y cohorte vigente | Personal seudonimizado | PK, identidad separada, app SELECT; FK compuesta `(cohort_id, study_id) → program_cohort` (0008); `withdrawn_at` exigido si `active = false`; solo el operador escribe, vía funciones | Retención pendiente (D7) · RF-02/RF-04 |
| study_membership · id, participant_id, study_id, cohort_id, started_at, ended_at, start_reason, end_reason | UUID, timestamptz, text | Historial de pertenencia a cohortes (inscripción, traslado, retiro) para métricas históricas coherentes | Personal seudonimizado | Una pertenencia abierta por participante (índice único parcial), FK a cohorte; **sin acceso de la app**; solo funciones del operador (0008) | Retención pendiente (D7) |
| identity_study_link · account_id, participant_id, linked_at | UUID, timestamptz | Resolver titular del seudónimo | Enlace restringido | FK a identidad y estudio, cardinalidad 1:1; la app solo usa `study_own_participant`; el operador lo crea con `study_enroll` (0008) | Custodia y retención pendientes (D7, D8) · RF-02/RF-04 |
| study_onboarding · participant_id, schema_version, answers, updated_at | UUID, varchar(40), JSONB, timestamptz | Caracterización mínima por rangos | Datos potencialmente sensibles | PK/FK, 4096 bytes, esquema cerrado, app SELECT/INSERT/UPDATE | Pendiente · RF-04/SUP-05 |
| audit_event · id, actor_id, effective_role, action, object_kind, object_id | UUID, varchar | Identificar acciones y referencias permitidas | Metadato de seguridad | PK/FK actor opcional, app INSERT | Pendiente · RF-21 |
| audit_event · outcome, occurred_at, request_id, reason_code | text, timestamptz, UUID, varchar | Correlación y resultado de operación | Metadato de seguridad | Resultado cerrado, índices de solicitud y tiempo, app INSERT | Pendiente · RF-21 |

## Ampliación de esquema en revisión

Identificador seudonimizado significa que la aplicación puede resolver el
vínculo interno bajo control de acceso. Las vidas útiles técnicas
indicadas limitan uso o visibilidad. La política de retención, purga
operativa, custodia de exportaciones y conservación de respaldos requiere
decisión institucional.

| Revisión | Tabla · campos principales | Finalidad y clasificación | Vigencia o restricción |
|---|---|---|---|
| 0008 | `study_membership` · participante, estudio, cohorte y período | Historial seudonimizado de inscripción | Cohorte y estudio con FK compuesta. Cambios de pertenencia vía operador. |
| 0009 | `content_transition`, `content_asset` · transición, actor, recurso, MIME, tamaño, hash y nombre privado | Trazabilidad editorial y recurso interno | Plantilla revisada y versión publicada inmutable. Descarga autorizada. |
| 0010 | `checkin_offer`, `checkin_response` · tipo, período, ventana, valor, etiqueta y huella de la solicitud | Adherencia y estrés seudonimizados, sin comentario persistido | Una respuesta por oferta, claves idempotentes. Ventanas provisionales. |
| 0010 | `study_activity` · tipo, día local, versión de módulo y tiempo estimado | Interacción seudonimizada | Eventos generados por el servidor y tiempo estimado acotado. |
| 0011 | `dashboard_admin_scope`, `study_attendance`, `dashboard_release` · alcance, sesión, marca, corte e informe | Alcance operativo, asistencia seudonimizada, informe agregado | Corte único por cohorte y asistencia hasta cierre. Se inhibe el informe si cambia la población elegible. |
| 0012 | `safety_signal` · participante, cohorte, categoría, fuente y tiempos de atención | Dato de alta sensibilidad, sin relato | Cola del facilitador asignado. Audita asignación, atención y cierre. |
| 0013 | `instrument_version`, `instrument_schedule`, `instrument_response` · definición, fase, ventana, respuestas y subescalas | Configuración versionada y respuestas seudonimizadas sensibles | Ventana y consentimiento. Puntaje en servidor. |
| 0013 | `research_export` · investigadora, estudio, creación, vencimiento y revocación | Permiso vinculado a cuenta y estudio | 15 minutos, revocable. El permiso no contiene el CSV. |
| 0014 | `simulator_practice`, `simulator_replay` · estado, puntuación, expiración y respuesta del motor | Estado temporal y puntaje, sin texto de entrada persistido | Aislado por sesión, seis turnos y expiración de 30 minutos. |
| 0015 | `gym_challenge`, `gym_attempt`, `gym_badge` · día, ítem, opción, retroalimentación e insignia | Progreso individual seudonimizado | Una oferta e intento diario. Otorgamiento de insignia idempotente. |
| 0016 | `booster_delivery`, `booster_click` · envío, cuenta, módulo, canal, vigencia y marca de clic | Relación operativa separada del identificador de clic | Opt-in revocable y primer clic idempotente. La app no tiene acceso directo a estas tablas. |
| 0017 | `wall_post`, `wall_reaction`, `wall_report`, `wall_block`, `wall_question` · cuerpo, alias, estado, señales de moderación y pregunta | Contenido sintético y actividad seudonimizada | Titularidad y cohorte. Solo publicaciones aprobadas en el feed. |

| 0018 | Resolución de cuenta, auditoría de alcance y trigger de grant | Trazabilidad del operador con UUID de correlación, sin correo en auditoría | Una firma acotada para el rol de operador, sin lectura directa de identidad |
| 0019 | Función de inactividad con zona IANA | Usa el último evento y el día civil del estudio | Señal idempotente por episodio, sin relato |
| 0020 | `privacy_request` · titular, clase, fecha, plazo interno y remisión | Solicitud de derechos con metadatos personales mínimos | Titular de sesión. Mantenimiento asigna revisión. Sin texto libre ni acciones de borrado |
| 0021 | `booster_delivery.scheduled_at` | Instante UTC acordado para entregar en canal sintético | Consentimiento vigente, horario y expiración límites del envío |

| 0022 | `support_request` · participante, cohorte, clave idempotente, categoría, franja, canal y marcas de estado | Apoyo voluntario seudonimizado. Opciones cerradas, sin relato ni datos de contacto | Solo pruebas. Una abierta por participante, tres registros por 24 h. Cancelación al retirar servicio/contacto o cambiar la inscripción. |

Los privilegios exactos se comprueban en
`tests/db/test_migraciones.py::PRIVILEGIOS_APP`. El acceso, la finalidad y
la visibilidad de cada actor se describen en la [matriz de permisos](../seguridad/matriz-permisos.md).
