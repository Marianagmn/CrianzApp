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
  -v clave_app="$CRIANZAPP_DB_APP_PASSWORD" \
  -v clave_operador="${CRIANZAPP_DB_OPERADOR_PASSWORD:-}" <<'SQL'
CREATE ROLE crianzapp_migraciones LOGIN PASSWORD :'clave_migraciones';
CREATE ROLE crianzapp_app LOGIN PASSWORD :'clave_app';
-- Operador del estudio (inscripción, retiro, traslado y asignaciones): solo EXECUTE sobre las
-- funciones de 0008, nunca tablas. Sin clave definida, nace sin LOGIN y no se puede usar.
CREATE ROLE crianzapp_operador NOLOGIN;
SELECT format('ALTER ROLE crianzapp_operador LOGIN PASSWORD %L', :'clave_operador')
 WHERE :'clave_operador' <> '' \gexec

REVOKE ALL ON DATABASE :"base" FROM PUBLIC;
GRANT CONNECT ON DATABASE :"base" TO crianzapp_migraciones, crianzapp_app, crianzapp_operador;

REVOKE ALL ON SCHEMA public FROM PUBLIC;
ALTER SCHEMA public OWNER TO crianzapp_migraciones;
GRANT USAGE ON SCHEMA public TO crianzapp_app, crianzapp_operador;

-- Sin permisos por defecto sobre tablas: cada migración concede, tabla por tabla, solo lo
-- que la app necesita (una tabla de auditoría, por ejemplo, solo INSERT y SELECT). Así
-- alembic_version y cualquier tabla técnica nueva nacen sin permisos para la app.
-- Ver docs/seguridad/permisos-bd.md.
--
-- Secuencias sí: USAGE permite que la app genere identificadores al insertar, sin poder
-- reiniciarlas ni cambiarlas (eso exigiría UPDATE o ser dueño).
ALTER DEFAULT PRIVILEGES FOR ROLE crianzapp_migraciones IN SCHEMA public
  GRANT USAGE ON SEQUENCES TO crianzapp_app;
SQL
