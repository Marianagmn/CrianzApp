#!/usr/bin/env bash
# Respaldar por flujo directo a GnuPG. La conexión PostgreSQL usa las variables PG*.
set -euo pipefail
umask 077

destino=${1:?Indica un directorio nuevo para el respaldo cifrado}
receptor=${CRIANZAPP_BACKUP_DESTINATARIO:?Configura la huella del destinatario de GnuPG}
firmante=${CRIANZAPP_BACKUP_FIRMANTE:?Configura la huella del firmante de GnuPG}
: "${PGDATABASE:?Configura PGDATABASE}"
if [[ ! $receptor =~ ^[0-9A-Fa-f]{40}$ || ! $firmante =~ ^[0-9A-Fa-f]{40}$ ]]; then
  printf 'Usa la huella completa de la clave de respaldo.\n' >&2
  exit 2
fi

mkdir -m 700 -- "$destino"
borrar_incompleto() {
  rm -f -- "$destino/respaldo.pgdump.gpg" "$destino/SHA256SUMS" "$destino/SHA256SUMS.sig"
  rmdir -- "$destino"
}
trap borrar_incompleto EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

pg_dump --no-password --format=custom --no-owner |
  gpg --batch --encrypt --trust-model always --recipient "$receptor" --output "$destino/respaldo.pgdump.gpg"
(
  cd -- "$destino"
  sha256sum respaldo.pgdump.gpg > SHA256SUMS
  gpg --batch --local-user "$firmante" --detach-sign --output SHA256SUMS.sig SHA256SUMS
)
trap - EXIT INT TERM
