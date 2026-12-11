#!/usr/bin/env bash
# Solo restaura en una base desechable, explícitamente marcada y vacía.
set -euo pipefail
umask 077

respaldo=${1:?Indica el directorio del respaldo cifrado}
base=${PGDATABASE:?Configura PGDATABASE con la base desechable}
firmante=${CRIANZAPP_BACKUP_FIRMANTE:?Configura la huella del firmante autorizado}
if [[ ! $base =~ ^crianzapp_prueba_[a-z0-9_]+$ || ! $firmante =~ ^[0-9A-Fa-f]{40}$ ]]; then
  printf 'PGDATABASE debe indicar una base desechable.\n' >&2
  exit 2
fi
valida=$(psql --no-psqlrc --no-password -v ON_ERROR_STOP=1 -At <<'SQL'
SELECT coalesce(shobj_description(oid, 'pg_database') = 'crianzapp: base desechable de pruebas', false)
       AND NOT EXISTS (
           SELECT 1 FROM pg_catalog.pg_class c
           JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
           WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p', 'v', 'm', 'S')
       )
FROM pg_catalog.pg_database WHERE datname = current_database();
SQL
)
if [[ $valida != t ]]; then
  printf 'La base debe estar vacía y marcada como desechable.\n' >&2
  exit 2
fi

(
  cd -- "$respaldo"
  gpg --batch --status-fd=1 --verify SHA256SUMS.sig SHA256SUMS |
    awk -v clave="${firmante^^}" '$2 == "VALIDSIG" && ($3 == clave || $NF == clave) { valido=1 } END { exit !valido }'
  read -r digest _ < SHA256SUMS
  if [[ ! $digest =~ ^[a-f0-9]{64}$ ]]; then exit 2; fi
  printf '%s  respaldo.pgdump.gpg\n' "$digest" | sha256sum --check --strict --status
)
# Comprobar primero la autenticación del cifrado: si el archivo falla no se abre pg_restore.
gpg --batch --decrypt --output /dev/null --yes -- "$respaldo/respaldo.pgdump.gpg"
gpg --batch --decrypt -- "$respaldo/respaldo.pgdump.gpg" |
  pg_restore --no-password --dbname="$base" --single-transaction --exit-on-error --no-owner
