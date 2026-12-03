# Preparación de Railway

La configuración usa el formato Infrastructure as Code
`.railway/railway.ts` y prepara tres servicios: aplicación, migraciones
y PostgreSQL. El repositorio conserva PostgreSQL 16. Fijar la versión
mayor 16 en el servicio administrado cuando se aprovisione y verificar
`server_version_num` antes de la primera migración.

- [Infrastructure as Code de Railway](https://docs.railway.com/infrastructure-as-code).
- [PostgreSQL de Railway](https://docs.railway.com/databases/postgresql).
- [Healthchecks de Railway](https://docs.railway.com/deployments/healthchecks).

## Configuración por servicio

| Servicio | Variables y permisos |
|---|---|
| Aplicación | `DATABASE_URL` privado como `crianzapp_app`, `SECRET_KEY`, hosts permitidos y configuración verificada de proxies, volumen en `/var/lib/crianzapp/archivos` |
| Migraciones | `DATABASE_URL` privado como `crianzapp_migraciones`. El comando valida el rol y PostgreSQL 16 antes de ejecutar Alembic |
| PostgreSQL | Servicio privado. Custodia de administración y roles separados. El operador permanece sin LOGIN hasta la activación autorizada |

Railway inyecta `PORT`. Gunicorn escucha con IPv6 para red privada y
conserva el puerto 8000 como valor local. Configurar como hosts el dominio
aprobado, `healthcheck.railway.app` y el host local del health check del
contenedor. Antes de exponer la app, verificar TLS, confianza de
`X-Forwarded-*` con los CIDR de los proxies efectivos y quién controla
cabeceras y logs del borde. Mantener el esquema privado y almacenamiento
protegido. Se necesita comprobar el propietario UID 10001 del volumen.

## Orden de puesta en marcha

1. Obtener autorización de la propietaria, presupuesto, dominio y entorno.
2. Revisar el plan de Railway con las credenciales y servicios aprobados.
3. Crear los roles con el procedimiento de [permisos BD](../seguridad/permisos-bd.md), siguiendo `docker/postgres/initdb/10-roles.sh` como referencia local. Separar ambos DSN.
4. Ejecutar el servicio de migraciones y comprobar una sola revisión en
   `alembic_version`. Habilitar la aplicación de la misma revisión.
5. Verificar `/health/live` y `/health/ready`, cabeceras, TLS, hosts y proxy
   antes de asociar un dominio autorizado.
6. Activar monitoreo y alertas cuando se asignen responsables. Rotar y
   provisionar claves de IA por los canales aprobados al cerrar sus dependencias.

La definición IaC se validó sintácticamente. El ensayo local con Docker
verificó PostgreSQL 16, el rol de migraciones, la revisión `0017`, Gunicorn
en IPv6 y puerto 8111, el UID 10001, la sonda y HTTP 200 de disponibilidad. Pendientes de plataforma:
proyecto, cuenta, plan, dominio, redes de proxy y secreto por servicio.


## Evidencia de operación autorizada

Registrar la revisión aplicada, la respuesta de ambos endpoints de salud,
la revisión de Alembic y las pruebas de hosts y proxies. Ejecutar la
[sonda y el procedimiento de incidentes](incidentes.md) desde el entorno
autorizado y repetir la [restauración](respaldo-y-recuperacion.md) en una
base desechable antes de promover un cambio de esquema. Cualquier prueba
de comunicaciones externas debe seguir el aval de la función.

## Parámetros del ensayo definitivo

`CRIANZAPP_ZONA_HORARIA` usa una zona IANA, Bogotá por defecto. Gunicorn usa
un proceso y cuatro hilos para conservar el historial local. `PORT` e IPv6
siguen disponibles. El timeout del proceso carece de alcance sobre la
duración de cada petición con hilos. Antes de habilitar el asistente,
validar un límite de extremo a extremo con proveedores y proxy autorizados.
[ADR-010](../arquitectura/adr/ADR-010-historial-servidor-ttl.md).

La validación de plataforma requiere acceso al proyecto y entorno,
consentimiento de presupuesto, plan de PostgreSQL 16, cuentas separadas,
dominio y DNS, CIDR del proxy y destinatarios de alertas. Los ensayos se
realizaron en Docker. [Seguimiento](../cierre/integracion-final.md).
