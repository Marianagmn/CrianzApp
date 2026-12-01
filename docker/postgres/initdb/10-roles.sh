#!/bin/sh
# Roles separados para CrianzApp. PostgreSQL lo ejecuta una sola vez, al crear el volumen.
#
#   crianzapp_migraciones  dueño del esquema public: crea y modifica tablas (Alembic)
#   crianzapp_app          la aplicación: solo lee y escribe datos, no cambia el esquema
#
# El superusuario (POSTGRES_USER) queda solo para administrar. Las contraseñas llegan por
# variables de entorno y psql las cita con :'variable' (sin interpolarlas en el SQL).
set -eu

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
  -v base="$POSTGRES_DB" \
  -v clave_migraciones="$CRIANZAPP_DB_MIGRACIONES_PASSWORD" \
  -v clave_app="$CRIANZAPP_DB_APP_PASSWORD" <<'SQL'
CREATE ROLE crianzapp_migraciones LOGIN PASSWORD :'clave_migraciones';
CREATE ROLE crianzapp_app LOGIN PASSWORD :'clave_app';

REVOKE ALL ON DATABASE :"base" FROM PUBLIC;
GRANT CONNECT, TEMPORARY ON DATABASE :"base" TO crianzapp_migraciones, crianzapp_app;

REVOKE ALL ON SCHEMA public FROM PUBLIC;
ALTER SCHEMA public OWNER TO crianzapp_migraciones;
GRANT USAGE ON SCHEMA public TO crianzapp_app;

-- Todo lo que creen las migraciones queda disponible para la app, sin permisos de esquema.
ALTER DEFAULT PRIVILEGES FOR ROLE crianzapp_migraciones IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO crianzapp_app;
ALTER DEFAULT PRIVILEGES FOR ROLE crianzapp_migraciones IN SCHEMA public
  GRANT USAGE, SELECT ON SEQUENCES TO crianzapp_app;
SQL
