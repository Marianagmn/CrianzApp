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
| Registro de solo inserción | auditoría (S4), consentimientos (S3) | `SELECT, INSERT`. **Nunca** `UPDATE` ni `DELETE` |
| Catálogos que solo cambian las migraciones | principios TBRI | `SELECT` |

En una migración:

```python
op.execute("GRANT SELECT, INSERT ON TABLE evento_auditoria TO crianzapp_app")
```

Las secuencias sí tienen un permiso por defecto, `USAGE, SELECT`, para que la app genere identificadores al insertar. Con eso no puede reiniciarlas ni cambiar su valor.

## Cómo se verifica

- `tests/db/test_migraciones.py`: tras `upgrade head`, el rol de la app solo tiene `SELECT` sobre `alembic_version`.
- Job `docker` de la CI, con el rol real: no puede crear tablas, no puede cambiar `alembic_version` y no recibe permisos sobre una tabla nueva creada por el rol de migraciones.

## Bases ya creadas con la política anterior

Los volúmenes locales creados antes de este cambio tienen los permisos por defecto viejos (`SELECT, INSERT, UPDATE, DELETE` sobre toda tabla nueva). Se corrigen sin borrar datos:

```bash
docker compose exec db psql -U crianzapp_admin -d crianzapp -c "ALTER DEFAULT PRIVILEGES FOR ROLE crianzapp_migraciones IN SCHEMA public REVOKE ALL ON TABLES FROM crianzapp_app"
docker compose run --rm migraciones alembic downgrade base   # solo en una base local sin datos que importen
docker compose up -d                                         # vuelve a aplicar 0001 con los permisos nuevos
```

Si la base local tiene datos que importan, en lugar de bajar y subir la migración basta con revocar a mano: `REVOKE ALL ON TABLE alembic_version FROM crianzapp_app; GRANT SELECT ON TABLE alembic_version TO crianzapp_app;`.
