# Auditoría de seguridad

S4 registra RF-21 en `audit_event`. La escritura incluye acción, tipo y
referencia autorizada de objeto, resultado, hora del servidor, actor interno,
rol efectivo cuando se conoce, motivo codificado y UUID de solicitud. El
servidor genera `X-Request-ID` para cada petición y usa el mismo identificador
en el error JSON y en el evento. La aplicación no copia IDs de correlación
enviados por el cliente.

Las mutaciones de cuenta, credencial, sesión, consentimiento, grants y
onboarding escriben su evento dentro de la transacción que cambia el estado.
Un error de inserción durante una mutación produce rollback y un error HTTP
503 con ID de solicitud. Las denegaciones relevantes se escriben en otra
transacción tras revertir cualquier trabajo de la operación. Las denegaciones
del estudio conservan actor y acción sin copiar el ID ingresado. Se registra
la primera denegación por actor y acción dentro de un minuto. Los rechazos y
límites de login se registran con códigos y presupuesto por IP y minuto,
sin guardar correo ni IP bruta en el evento. Errores de persistencia se
correlacionan en el log técnico usando únicamente el tipo de excepción.

`crianzapp_app` tiene INSERT en `audit_event`. El rol propietario controla el
esquema. La lectura operativa requiere un rol separado y un procedimiento
acordado. PostgreSQL impide que el rol de ejecución ordinario lea, actualice,
borre o trunque estos eventos. El propietario de la tabla y los superusuarios
requieren controles operativos separados. El historial de consentimiento
concede a la aplicación SELECT e INSERT para responder al titular.

El registro de auditoría no contiene cuerpos, respuestas de caracterización,
credenciales, tokens, correos ni contenido del asistente. Su finalidad es
seguridad operacional. Retención, lectores institucionales y exportación de
auditoría requieren acuerdo. La aplicación usa un rol común de PostgreSQL
para ejecutar las consultas de identidad y estudio. La frontera de permisos
de enlace es lógica y limita el acceso directo por SQL. La custodia
criptográfica y la separación de servicios siguen pendientes de decisión.

## Aprovisionamiento y revocación

Usar los comandos Flask `asignar-grant` y `revocar-grant` desde un entorno de
mantenimiento con el rol propietario del esquema. El flujo web opera con
`crianzapp_app`, que solo lee grants. La asignación requiere vigencia y motivo
codificado. La revocación y asignación invalidan las sesiones de esa cuenta
en la misma transacción que registra la evidencia. Para cambiar alcance,
revocar y emitir un grant corregido. Las asignaciones a participantes validan
la combinación de estudio y cohorte en PostgreSQL. Mantener el historial de
operadores por fuera de la sesión web mediante la custodia de las credenciales
del rol de mantenimiento. Los eventos CLI registran el grant y un UUID de
operación, con actor de aplicación vacío y rol técnico `db_maintenance`.

T-AUTHZ y T-PRIV prueban la correlación, el rollback ante fallo de escritura,
la persistencia del evento denegado y la revocación concurrente.

## Revocación y punto de decisión

Las transacciones del estudio adquieren primero el bloqueo de la cuenta
del actor, después el de su sesión y luego el bloqueo compartido del
catálogo. Mantenimiento de grants conserva el orden cuenta y sesión, y
publicar una versión usa el bloqueo exclusivo del catálogo desde antes
de cambiar filas. El caso de uso consulta vigencia y asignación dentro
de esa misma transacción. Para el cuidador, el bloqueo de su cuenta
serializa las escrituras con la retirada de consentimiento. El facilitador
solo realiza lecturas. El punto de decisión de consentimiento de un
tercero es el snapshot de la sentencia que consulta
`study_facilitator_consent`. Si una retirada confirma después de ese
snapshot, la lectura ya autorizada puede terminar. Las nuevas decisiones
posteriores al commit de retirada se deniegan. Un grant que expire
después de la decisión puede dejar terminar la lectura en curso.

Los eventos de ráfaga guardan la primera ocurrencia por clave y minuto.
Los contadores temporales retienen un recuento acotado mientras dura esa
ventana. Los éxitos sensibles, los cambios de estado y sus revocaciones
se registran sin muestreo. La supresión reduce detalle sobre ráfagas y no
sirve para reconstruir cada solicitud. Los comandos actuales registran
el rol técnico compartido. Cuando haya identidades de mantenimiento
individuales, incorporar un identificador opaco entregado por el
proveedor autenticado, con la operación, rol autorizado y UUID de
correlación. La CLI no recibe una identidad afirmada libremente.
