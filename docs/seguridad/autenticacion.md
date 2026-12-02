# Autenticación y consentimiento

Contrato para RF-01, RF-03 y RC-03. La API comparte origen con la interfaz Jinja.
ADR-009 sigue en propuesta. RF-01 y HU-01 requieren invitación. El correo se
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
la sesión. Cualquier campo adicional se rechaza. Las escrituras requieren
`X-CSRFToken` (API) o `csrf_token` (formulario); no se permite CORS.
El error JSON contiene `error.code`, `error.message` y `error.request_id`.
Los códigos HTTP son 400 para entrada o CSRF inválido, 401 para autenticación
requerida o fallida, 409 para versión no vigente, 429 para límite de IP, y
503 cuando el flujo depende de una integración cerrada.

La UI puede llamar a la API same-origin o usar las rutas HTML del blueprint
`identidad`. `identidad.registro` sigue siendo el endpoint para el CTA público.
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
