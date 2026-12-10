# Matriz de permisos y rutas de identidad, estudio y práctica

RF-01, RF-02, RF-03, RF-04 y RF-21. La matriz conceptual está en
[Datos, privacidad y seguridad §2](../arquitectura/04-datos-privacidad-ia-seguridad.md).
S indica acceso dentro del alcance, A agregado o codificado, N denegado y C
condicionado. «Propio» exige el enlace interno y un grant de cuidador vigente.
«Asignado» exige un grant de facilitador para el participante, en el estudio y
cohorte exactos. Las actividades del estudio están habilitadas únicamente en
modo de pruebas con datos sintéticos.

| Ruta | Visitante | Cuidador | Facilitador | Investigador | Admin técnico | Editor | Alcance y consentimiento | Pruebas |
|---|---|---|---|---|---|---|---|---|
| GET /, /marco-tbri, /transparencia-ia, /static/* | S | S | S | S | S | S | Público | test_publico, test_csp_navegador |
| GET /health/live, /health/ready | S | S | S | S | S | S | Operación, respuesta mínima | test_factory, test_postgresql |
| GET /api/v1/auth/csrf | S | S | S | S | S | S | Sesión del navegador | test_identidad, test_demo_sintetica |
| POST /api/v1/auth/register, /verify, /recovery, /recovery/confirm (bajo /auth) | C | C | C | C | C | C | Entorno sintético, operador, canal local y CSRF | test_registro, test_token_vencido, test_recuperacion, test_https |
| POST /api/v1/auth/login | C | C | C | C | C | C | Credenciales, estado, CSRF y límites, sin requerir consentimiento | test_rotacion, test_bloqueo |
| POST /api/v1/auth/logout, /auth/password (bajo /api/v1) | N | S | S | S | S | S | Cuenta propia y CSRF | test_rotacion, test_recuperacion |
| GET /api/v1/me | N | S | S | S | S | S | Identificador de la cuenta propia | test_identidad, test_roles_sin_acceso |
| GET/POST /api/v1/me/consents | N | S | S | S | S | S | Titular, versión vigente, CSRF para POST | test_consentimiento_vigente |
| GET /api/v1/participants/{id} | N | C propio | C asignado | N | N | N | Cuenta activa, servicio e investigación vigentes del titular | test_titular_asignado, test_facilitador, test_roles_sin_acceso |
| GET/PUT /api/v1/me/onboarding | N | C propio | N | N | N | N | Igual al anterior, esquema y CSRF para PUT | test_titular_asignado, test_rechaza_mass_assignment, test_roles_sin_acceso |
| GET /api/v1/program/sessions | N | C propio | C asignado | N | N | N | Puerto del catálogo cuando esté conectado, participa la cohorte autorizada | test_facilitador con adaptador sintético |
| GET de registro, login, recuperación, verificación y restablecimiento en Jinja | C | C | C | C | C | C | Se habilitan al integrar las plantillas de Mariana | Contrato de S3 |
| GET /mi-cuenta, /consentimientos | N | S | S | S | S | S | Cuenta propia; requieren plantillas | Contrato de S3 |
| CLI asignar-grant, revocar-grant | N | N | N | N | N | N | Identidad de mantenimiento de PostgreSQL, acción auditada | test_revocacion, test_fk_impide_grant |

Las rutas de estudio devuelven 401 sin sesión y 404 ante un recurso inválido,
inexistente o fuera de alcance. Las mutaciones sin CSRF devuelven 400 en el
control transversal. La API reserva 403 para denegaciones en las que conocer
la existencia del recurso esté permitido. El decorador exige una sesión y resuelve el identificador de alcance.
Cada caso de uso toma la decisión y audita en la misma transacción que
lee o modifica datos. La prueba de contrato compara el mapa de Flask
con OpenAPI y exige una política declarada a cada ruta del estudio. Los filtros de persistencia restringen las consultas
por titular o grant de participante. Los grants de mantenimiento se serializan
por cuenta y revocan sus sesiones al cambiar privilegios.

## Alcances de grant (0008, propuesta D3/D6)

| Grant | Alcance | Puede | No puede |
|---|---|---|---|
| `caregiver` | Participante propio | Sus recursos del estudio, con consentimiento vigente | Ver a otros participantes |
| `facilitator` de cohorte (`participant_id` nulo) | Cohorte | Agregados de la cohorte y registrar asistencia (S8) | Ver datos individuales: `/api/v1/participants/<id>` responde 404 |
| `facilitator` de participante | Participante asignado | Datos individuales con consentimiento del titular; señales de seguridad (S9) | Ver participantes no asignados |
| `study_operator` | Estudio | Inscribir, retirar, trasladar y asignar con las funciones de 0008 | Leer respuestas, consentimientos o el enlace de identidad |
| `researcher` | Estudio | Agregados y, en S10, export seudonimizado autorizado | Identidad y respuestas individuales en la app |
| `technical_admin` | Sin estudio | Operación técnica y agregados permitidos | Datos individuales (T-AGG): no recibe acceso automático |
| `content_editor`, `content_reviewer`, `content_publisher` | Sin participante | Flujo editorial (S5) | Datos del estudio |
| `moderator` | Estudio | Cola de moderación del muro (S13) | Identidad de quien publica o reporta |

Una cuenta con cualquier grant distinto de `caregiver` no se puede inscribir como
participante, y una cuenta inscrita no puede recibir un grant de facilitador.

## Check-ins (S7)

| Ruta | Cuidador | Equipo | Alcance y consentimiento |
|---|---|---|---|
| POST /api/v1/checkins | C propio | N | Participación activa, grant de cuidador vigente, oferta del servidor, CSRF, clave idempotente y consentimiento de servicio. El comentario requiere consentimiento de investigación |

## Tablero PostgreSQL (S8)

| Ruta | Cuidador | Facilitador | Investigadora | Admin técnico |
|---|---|---|---|---|
| GET /equipo/tablero | N | A cohorte; C individual asignado | A estudio | A alcance autorizado |
| GET /equipo/tablero/exportar | N | A cohorte | A estudio | A alcance autorizado |
| POST /api/v1/team/attendance | N | C cohorte y sesión realizada | N | N |

Los agregados requieren el corte de publicación. Se revalidan el
consentimiento y la pertenencia para cada persona incluida.

## Señales (S9)

`/equipo/senales` y `POST /api/v1/team/signals/{id}/transition` requieren
facilitador asignado al participante, cohorte, consentimiento y sesión
vigentes. La asignación y las transiciones se auditan. El tablero de
cohorte, el rol técnico y el operador carecen de acceso a señales
individuales. La tarea sintética de inactividad exige al operador un
grant de estudio.

## Instrumentos y exportación de investigación (S10)

| Recurso | Cuidador | Investigación | Otros |
|---|---|---|---|
| `/instrumentos`, `/api/v1/instrumentos/{codigo}/respuestas` | C propio, ventana y consentimientos vigentes | N | N |
| `/api/v1/research/exports` y descarga/revocación por UUID | N | C estudio, sesión propia y permiso vigente para descargar | N |

Los controles se prueban con datos sintéticos y guardas por entorno.

## Flujo editorial (S5)

| Acción | Grant vigente | Restricción |
|---|---|---|
| Crear, editar, enviar | `content_editor` | Borrador editable, envío a revisión. |
| Solicitar cambios, aprobar | `content_reviewer` | Otra cuenta revisa la versión. Se deniega la revisión de su propio contenido. |
| Publicar, retirar | `content_publisher` | Puede publicar aunque también sea autora, una vez que otra cuenta aprobó la versión y se cumplen las comprobaciones de publicación. Retiro solo sobre contenido publicado. |
| Consultar y descargar la versión publicada | Cuenta con acceso de biblioteca | Sesión y consentimiento de servicio vigentes. Los recursos inéditos requieren autorización editorial. |

## Práctica y comunidad (S11–S13)

| Recurso | Actor | Requisitos |
|---|---|---|
| `/practicar` y turnos/pista de `/api/v1/simulador` | Cuidador | Participación y sesión vigentes, consentimiento, alcance de la práctica y límites. |
| `/gimnasio`, progreso y `/api/v1/gimnasio/respuestas` | Cuidador | Participación propia y consentimiento. Corrección e insignias controladas por el servidor. |
| `/muro` y publicación, reacciones o reportes | Cuidador | Cohorte propia, finalidad vigente y reglas de moderación. El feed muestra lo aprobado. |
| `/equipo/muro` y moderación o preguntas semanales | `moderator` | Estudio con grant vigente. La cola presenta contenido y estado con seudónimo. |
| `/b/{token}` | Titular de un enlace vigente | Firma y vencimiento verificados, canal consentido y envío vigente. Un clic por envío. La biblioteca conserva sus propios controles de acceso. |

El uso real del muro, simulador y boosters requiere las revisiones
enumeradas en el [estado del plan](../plan/estado.md#funcionalidades-deshabilitadas-o-sintéticas).

## Solicitudes de privacidad (RF-20)

| Recurso | Actor | Alcance |
|---|---|---|
| GET y POST `/mi-cuenta/privacidad` | Titular con sesión vigente | Solo tickets de la cuenta. POST con CSRF y tipo de solicitud acotado. |
| `flask estudio remitir-solicitud-privacidad` | Mantenimiento sintético | Remite un ticket a una cuenta activa y verificada. Registra la remisión y conserva el origen de datos. |

Un ticket remitido queda a la espera de decisión institucional. El procedimiento
de acceso, rectificación, retiro, supresión y tratamiento de copias se aprueba
antes del uso real.

## Solicitudes voluntarias de apoyo (RF-13)

| Recurso | Actor | Alcance |
|---|---|---|
| `/mi-cuenta/apoyo`, `GET/POST /api/v1/support/requests` | Titular | Inscripción, sesión y consentimientos de servicio y contacto vigentes. Solo la cohorte actual. POST con CSRF y clave idempotente. |
| `/equipo/apoyo`, `GET /api/v1/team/support-requests` | Facilitador | Grant individual en la cohorte actual del titular y los mismos consentimientos. Visualiza sus tickets y los que están disponibles para asumir. |
| `POST /api/v1/team/support-requests/{ticket}/transition` | Facilitador con alcance individual | Toma un ticket disponible o cierra uno propio. Registra la transición y aplica CSRF. |

La asignación automática elige un facilitador individual vigente. Si el
grant deja de estar vigente, otro facilitador individual puede asumir un
ticket abierto dentro del alcance. Retiro del consentimiento de servicio o
contacto, retiro de inscripción y traslado cancelan las solicitudes abiertas.
La solicitud registra preferencias y estado sin enviar comunicaciones.
