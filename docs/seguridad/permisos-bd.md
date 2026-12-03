# Permisos en PostgreSQL

- **Dueño:** Julián · **Riesgos:** R-02 y R-24 del [modelo de amenazas](modelo-amenazas.md)
- **Dónde se crean los roles:** `docker/postgres/initdb/10-roles.sh` (local). En staging se crean con el mismo esquema en S15.

## Roles

| Rol | Para qué | Puede |
|---|---|---|
| `crianzapp_admin` (superusuario de la imagen) | Administrar el servidor | Todo. No lo usa ni la app ni las migraciones |
| `crianzapp_migraciones` | Aplicar migraciones (Alembic) | Es dueño del esquema `public`: crea, altera y borra tablas |
| `crianzapp_app` | La aplicación | Conectarse, usar el esquema y **solo lo que cada tabla le conceda**. No puede crear, alterar ni borrar tablas |

## Política para tablas

**Nada por defecto.** No hay `ALTER DEFAULT PRIVILEGES` sobre tablas: cada migración que crea una tabla concede al rol de la app solo lo que necesita, en la misma migración. Así ninguna tabla nueva (técnica o de negocio) nace con permisos de más.

| Tipo de tabla | Ejemplo | Permisos para `crianzapp_app` |
|---|---|---|
| Técnica de Alembic | `alembic_version` | `SELECT` (lo usa `/health/ready`). Lo concede la línea base `0001` |
| Datos que la app crea y edita | perfil, preferencias | `SELECT, INSERT, UPDATE` y `DELETE` solo si existe ese caso de uso |
| Registro de solo inserción | Auditoría, consentimientos | Auditoría `INSERT`. Consentimientos `SELECT, INSERT`. Sin privilegio de modificación, borrado o truncado |
| Catálogos que solo cambian las migraciones | principios TBRI | `SELECT` |

En una migración:

```python
op.execute("GRANT INSERT ON TABLE audit_event TO crianzapp_app")
```

Las secuencias sí tienen un permiso por defecto, `USAGE, SELECT`, para que la app genere identificadores al insertar. Con eso no puede reiniciarlas ni cambiar su valor.

## Cómo se verifica

- `tests/db/test_migraciones.py`: tras `upgrade head`, el rol de la app solo tiene `SELECT` sobre `alembic_version`.
- Job `docker` de la CI, con el rol real: no puede crear tablas, no puede cambiar `alembic_version` y no recibe permisos sobre una tabla nueva creada por el rol de migraciones.

## Bases ya creadas con la política anterior

Los volúmenes creados antes de la política pueden conservar permisos
por defecto antiguos. Corregir los grants como administrador de la base
antes de aplicar migraciones nuevas preserva datos y versiones:

```sql
ALTER DEFAULT PRIVILEGES FOR ROLE crianzapp_migraciones IN SCHEMA public
  REVOKE ALL ON TABLES FROM crianzapp_app;
REVOKE ALL ON TABLE alembic_version FROM crianzapp_app;
GRANT SELECT ON TABLE alembic_version TO crianzapp_app;
```

Las migraciones 0002 y 0003 revocan explícitamente los permisos heredados
del rol de aplicación en cada tabla nueva y vuelven a conceder solo los
necesarios. La tabla de enlace no concede acceso directo y las funciones
de resolución revocan EXECUTE para PUBLIC. Los comandos de grants se
ejecutan con el rol propietario (ver [Auditoría](auditoria.md)).

La revisión 0004 integra 0002a con 0003 sin cambiar las revisiones
publicadas y restringe UPDATE a las columnas usadas por el adaptador.
El init de PostgreSQL otorga CONNECT y USAGE al rol web, sin CREATE ni
TEMPORARY. Para un volumen creado con el init anterior, el propietario de
la base puede aplicar `REVOKE TEMPORARY ON DATABASE crianzapp FROM crianzapp_app`
y verificar el privilegio efectivo. Hacer la comprobación con la cuenta de
ejecución y revisar cualquier concesión heredada antes de utilizar la base.

Las funciones `study_own_participant(uuid)` y
`study_facilitator_consent(uuid, uuid, boolean)` son SECURITY DEFINER y
pertenecen al rol de migraciones en Docker. Usan `search_path=pg_catalog`,
tablas calificadas en `public` y EXECUTE explícito para la aplicación.
El UUID nulo devuelve ausencia de vínculo o `false`, respectivamente.
La primera devuelve el seudónimo para el UUID de cuenta recibido. La segunda
devuelve un booleano para el facilitador, participante y modo recibidos,
con grant vigente y consentimiento del titular. El rol web comparte
credenciales para todos los usuarios de la app. Si el rol ejecuta SQL
arbitrario, puede resolver vínculos de los UUID de cuenta a los que accede
y consultar el booleano con los argumentos que él mismo elija. La frontera
que verifica el principal HTTP y su alcance es la transacción del caso de
uso. La custodia criptográfica y la identidad individual de mantenimiento
quedan pendientes de diseño institucional.

## Operador del estudio (0008)

`crianzapp_operador` es un rol separado del dueño del esquema y de la app. Solo tiene
`USAGE` en `public`, `SELECT` en `program_cohort` (catálogo, para resolver códigos) y
`EXECUTE` en seis funciones `SECURITY DEFINER` del dueño del esquema:
`study_account_id`, `study_enroll`, `study_withdraw`, `study_transfer`,
`study_assign_facilitator` y `study_revoke_grant`. No puede leer ni escribir
`study_participant`, `identity_study_link`, `study_membership` ni `role_grant`
directamente (probado en `tests/db/test_inscripcion.py`).

- Todas usan `SET search_path = pg_catalog, pg_temp` y nombres `public.` cualificados,
  tienen `REVOKE ALL … FROM PUBLIC` y la app no puede ejecutarlas.
- Cada una exige que la cuenta del operador tenga un grant `study_operator` vigente en el
  estudio y audita a su nombre. El primer grant de operador lo crea mantenimiento con el
  rol dueño (`flask estudio autorizar-operador`, auditado como `grant_assign`).
- Las credenciales del operador nunca llegan al servicio `app`: los comandos leen
  `CRIANZAPP_OPERADOR_DATABASE_URL` solo al invocarse. En Docker, sin
  `CRIANZAPP_DB_OPERADOR_PASSWORD` el rol existe sin `LOGIN`.
- Riesgo residual: quien tenga la credencial del operador puede inscribir o retirar
  cuentas del estudio para el que su cuenta tenga grant. La custodia de esa credencial
  forma parte de D8.

## Actividad del estudio (0010)

`crianzapp_app` tiene SELECT e INSERT en `checkin_offer`, `checkin_response`
y `study_activity`. Las tres tablas conservan el alcance de la cohorte en el
momento del evento, a través de la oferta o del evento de actividad. El vínculo
privado de identidad sigue siendo accesible solo mediante la función autorizada.

## Tablero y asistencia (0011)

`dashboard_admin_scope` se concede solo para lectura a la app. Escribe el
rol de mantenimiento. `dashboard_release` admite lectura e inserción.
`study_attendance` admite lectura e inserción, con actualización acotada
a la marca, su fecha y la cuenta que la anotó. Las funciones de consulta
del tablero están revocadas de PUBLIC.

## Instrumentos y permisos de exportación (0013)

Solo mantenimiento puede publicar definiciones y programar ventanas.
`crianzapp_app` lee ambas tablas, lee e inserta `instrument_response`
y `research_export`, y solo actualiza `revoked_at` del permiso de exportación.
El rol no lee directamente el vínculo privado de identidad.

## Fase 4 (0014–0017)

Las prácticas conservan estado efímero, puntajes y reintentos bajo la
sesión web. Gimnasio y muro usan escritura por inserción, con actualización
del estado del muro por columna. Las tablas de envíos de booster y clics
quedan fuera del rol web. Ese rol ejecuta una función acotada para contar
el primer clic con opt-in vigente.
