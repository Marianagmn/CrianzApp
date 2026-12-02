# Autenticación y consentimiento

Contrato para RF-01, RF-03 y RC-03. La API comparte origen con la interfaz Jinja.
ADR-009 está aceptada (2026-12-02). RF-01 y HU-01 requieren invitación. El correo se
recorta, convierte a minúsculas y valida como ASCII con dominio DNS, con máximo
de 254 caracteres. La aplicación solo aprovisiona invitaciones sintéticas para
`example.com` en pruebas. Staging y producción conservan cerrados registro,
verificación y recuperación hasta contar con un canal de correo aprobado.

| Método y URL | Endpoint | Campos JSON | Éxito |
|---|---|---|---|
| GET /api/v1/auth/csrf | auth.csrf | — | 200 `csrf_token` |
| POST /api/v1/auth/register | auth.registro | email, password, invitation | 202 neutro |
| POST /api/v1/auth/verify | auth.verificar | token | 204 |
| POST /api/v1/auth/login | auth.login | email, password | 200 con csrf_token rotado |
| POST /api/v1/auth/logout | auth.logout | — | 204 |
| POST /api/v1/auth/recovery | auth.recuperar | email | 202 neutro |
| POST /api/v1/auth/recovery/confirm | auth.restablecer | token, password | 204 |
| POST /api/v1/auth/password | auth.cambiar | current_password, password | 204 y cierre de sesiones |
| GET /api/v1/me | auth.perfil | — | 200 con account_id |
| GET /api/v1/me/consents | auth.consentimientos | — | 200 con choices |
| POST /api/v1/me/consents | auth.decidir | purpose, version, accepted (booleano) | 204 |

El contrato toma `/me/consents` de arquitectura §8. El titular se obtiene de
la sesión. La API rechaza cualquier campo adicional. Las escrituras reciben
JSON y requieren `X-CSRFToken`. La API es same-origin.
El error JSON contiene `error.code`, `error.message` y `error.request_id`.
Los códigos HTTP son 400 para entrada o CSRF inválido, 401 para autenticación
requerida o fallida, 409 para versión no vigente, 429 para límite de IP, y
503 cuando el flujo depende de una integración cerrada.

El blueprint `identidad` sirve las páginas HTML.
`identidad.registro` sigue siendo el endpoint para el CTA público.
La API ignora parámetros de redirección en la URL y rechaza campos JSON extra.
La interfaz recibe `csrf_token()` y usa destinos locales generados con `url_for`.

## Vistas de integración

Las pantallas se habilitan al incorporar la plantilla respectiva. Las vistas GET
de `identidad` son `registro` → `/registro`, `login` → `/ingresar`,
`recuperar` → `/recuperar-clave`, `verificar` → `/verificar-correo`,
`restablecer` → `/restablecer-clave`, `inicio` → `/mi-cuenta` y
`consentimientos` → `/consentimientos`. Las plantillas viven en
`identidad/<endpoint>.html`. Las dos últimas reciben también `account_id` y
`choices` y requieren sesión. Para la interfaz, las escrituras se hacen a
la API y las redirecciones se eligen con rutas locales después de una
respuesta exitosa. Tras login, se debe reemplazar el token CSRF previo con
el devuelto por el servidor. Logout requiere POST y CSRF.

El correo sintético entrega enlaces con el token en el fragmento. La pantalla
debe tomarlo y eliminar el fragmento del historial antes de enviar el token en
el cuerpo JSON. Las vistas de identidad y la API usan `Cache-Control: no-store`
y `Referrer-Policy: no-referrer`. La prueba `test_identidad.py` demuestra
el flujo con un buzón local en memoria y cuentas `example.com`.

## Operación

Argon2id usa 64 MiB, tres iteraciones y un carril, con sal administrada por
argon2-cffi. Los límites se aplican antes de ejecutar Argon2id. PostgreSQL
comparte una ventana de 10 minutos entre workers. El límite por IP se aplica
por operación. El login suma límites por pareja correo/IP con espera
exponencial acotada y por correo normalizado para frenar intentos distribuidos.
Los identificadores de estos contadores son HMAC, derivados con la clave
de la aplicación. Los límites globales por IP y correo son temporales.

| Variable | Valor inicial |
|---|---|
| CRIANZAPP_SESION_INACTIVIDAD | 1800 segundos |
| CRIANZAPP_SESION_ABSOLUTA | 43200 segundos |
| CRIANZAPP_AUTH_LIMITE_IP | 40 solicitudes por operación y ventana |
| CRIANZAPP_AUTH_INTENTOS | 5 intentos antes del bloqueo progresivo |

Ejecutar `flask --app src/crianzapp purgar-identidad` con la configuración
habitual de aplicación para eliminar filas expiradas. La transacción de logout
elimina la sesión. Las transacciones de cambio y recuperación de clave revocan
todas las sesiones y serializan con el alta de nuevas sesiones mediante
el bloqueo de la cuenta. Para iniciar una sesión nueva se emiten un identificador
opaco y un secreto CSRF nuevos. La cookie previa de visitante solo contiene
estado CSRF firmado. Las versiones de consentimiento se administran por
migraciones controladas. Cada finalidad requiere reaceptación al cambiar de
versión, y el historial usa un orden estable por titular y finalidad.

## Serialización de operaciones y límites

Los presupuestos los comparten todos los workers que usan la misma base y
clave de aplicación. Cada operación consume primero el presupuesto por IP.
El login consume además presupuesto por identidad normalizada y por pareja
identidad/IP. Cada ventana dura 600 segundos desde su primer intento. En la
pareja, los intentos 1 a N se admiten. El intento N abre una pausa de un
segundo y la solicitud N+1 que llegue durante esa pausa termina antes de
Argon2id. Durante la pausa, el contador y su vencimiento se conservan.
Al vencer la pausa se admite un intento, que abre la pausa siguiente
(2, 4, 8 segundos hasta un máximo de 256). Al vencer la ventana pueden
admitirse de nuevo N intentos. El login exitoso reinicia el presupuesto de
pareja. El límite de IP y el distribuido por identidad conservan su ventana.
Abuso sostenido puede consumir presupuestos sucesivos y provocar
indisponibilidad temporal para un titular. No hay un bloqueo persistente de
la cuenta por rechazos. Se aplica Argon2id a la confirmación de recuperación
solo después de encontrar un token vigente en la base. La transacción de
consumo comprueba de nuevo ese token.

Usar PostgreSQL para los límites es una propuesta de ajuste a ADR-007,
pendiente de decisión conjunta. Permite reservas atómicas entre procesos y
reutiliza la infraestructura existente. El equipo mantiene el SQL, la
prueba de concurrencia y la purga de filas vencidas. Un fallo de la base
impide ejecutar las operaciones protegidas por el presupuesto.

La recuperación sintética usa la misma sentencia de elegibilidad y
emisión para los cuatro estados de cuenta. Persistir y entregar un mensaje
sigue generando trabajo adicional en la rama elegible. El canal de correo
real queda cerrado. Para habilitarlo, el contrato debe aceptar primero una
solicitud duradera neutra y resolver elegibilidad y envío fuera de la
petición HTTP. Una cola u outbox deberá definir idempotencia, reintentos,
caducidad, custodia de tokens y trazabilidad sin contenido sensible.
El código actual no usa pausas artificiales ni garantiza tiempos idénticos.

El cambio de contraseña y las mutaciones de consentimiento vuelven a
comprobar cuenta y sesión dentro de la transacción. El orden es cuenta,
sesión y catálogo cuando corresponda. Logout bloquea la cuenta antes de
borrar la sesión. Una operación que llegó primero a su punto de decisión y
mantiene los bloqueos puede terminar antes de la revocación. Si la
revocación confirma primero, la mutación que seguía en curso se deniega.
El login vuelve a comprobar la credencial bajo bloqueo de cuenta antes de
crear una nueva sesión. Las lecturas ordinarias pueden terminar con el
estado comprobado al abrir su petición.

## Evidencia y retirada

El catálogo identifica propósito, versión, referencia estable, texto UTF-8,
idioma, fecha de publicación y SHA-256 de los bytes del texto. Cambiar un
texto requiere publicar otra versión. Las versiones anteriores siguen como
evidencia. Las descripciones sintéticas anteriores a la migración
`0002a` llevan `evidence_legacy: true` y carecen de fecha de publicación.
Conservan lo que devolvía el catálogo de entonces, sin demostrar qué
mostró una pantalla. SUP-17 continúa pendiente.

El selector devuelve `prior_acceptance_version` si la última decisión de
la finalidad fue positiva. Puede enviarse esa versión con `accepted: false`
aunque haya cambiado la versión vigente. También puede enviarse la versión
actual para esa retirada. El historial conserva la versión de la aceptación
retirada y repetir la operación es idempotente. Una aceptación nueva exige
la versión vigente. La retirada detiene operaciones dependientes según la
política y conserva evidencia; la revisión institucional de tratamientos
anteriores y retención se solicita al responsable de datos por el canal
operativo que apruebe la institución.

## Contrato para formularios

Las vistas Jinja sirven páginas GET. Sus formularios accesibles deben usar
JavaScript propio para enviar JSON same-origin a las rutas API. Usar
`Content-Type: application/json` y `X-CSRFToken` en escrituras, actualizar el
token tras login y navegar desde la interfaz a rutas internas conocidas
tras cada éxito. La interfaz muestra los errores JSON junto al formulario
y conserva el foco apropiado. Logout recibe un POST y responde 204.

Para verificación y restablecimiento, cargar un módulo propio compatible
con CSP e invocar `tomarTokenDeEnlace` de `static/js/identidad.js` antes de
iniciar cualquier solicitud. El módulo quita el fragmento mediante
`history.replaceState` y devuelve el token en memoria. El formulario lo
envía solo en el cuerpo JSON. Las vistas sensibles conservan `no-store`
y `no-referrer`. Los textos y el comportamiento visual corresponden a la
integración de las plantillas de Mariana.

La interfaz presenta `content` como texto con escapado de Jinja o
`textContent` en JavaScript. Conserva los saltos de línea y evita
transformar o concatenar otro texto bajo el mismo identificador de versión.
