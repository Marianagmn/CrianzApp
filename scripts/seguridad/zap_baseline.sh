#!/usr/bin/env bash
# Escaneo pasivo sobre el stack desechable, en una red interna de Docker.
set -euo pipefail
umask 077

raiz=$(git rev-parse --show-toplevel)
trabajo=$(mktemp -d)
proyecto="crianzapp-zap-${trabajo##*.}"
proyecto=${proyecto,,}
imagen=ghcr.io/zaproxy/zaproxy@sha256:d0fa70b1d435b883ed66ab97f8b50a5406dc75e9fbaeef80a8884293c8f9437c
export CRIANZAPP_ENTORNO=desarrollo
export CRIANZAPP_TABLERO_POSTGRES=false
export CRIANZAPP_HOSTS_PERMITIDOS=app,localhost,127.0.0.1
export CRIANZAPP_DB_OPERADOR_PASSWORD=""
for clave in SECRET_KEY POSTGRES_PASSWORD CRIANZAPP_DB_MIGRACIONES_PASSWORD CRIANZAPP_DB_APP_PASSWORD; do
  printf -v "$clave" '%s' "$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
  export "${clave?}"
done

cat > "$trabajo/compose.zap.yaml" <<YAML
services:
  app:
    image: $proyecto:local
    ports: !reset []
  migraciones:
    image: $proyecto:local
networks:
  interna:
    internal: true
YAML

compose() {
  docker compose --env-file /dev/null -p "$proyecto" -f "$raiz/compose.yaml" -f "$trabajo/compose.zap.yaml" "$@"
}

limpiar() {
  compose down -v >/dev/null
  rm -f "$trabajo/compose.zap.yaml" "$trabajo/zap/zap.yaml" "$trabajo/zap/zap-baseline.conf"
  rmdir "$trabajo/zap" "$trabajo"
}
trap limpiar EXIT

mkdir -m 1777 "$trabajo/zap"
install -m 0644 "$raiz/scripts/seguridad/zap-baseline.conf" "$trabajo/zap/"
compose up --build --wait --wait-timeout 120
resultado=0
docker run --rm --network "${proyecto}_interna" \
  --mount "type=bind,source=$trabajo/zap,target=/zap/wrk" \
  "$imagen" zap-baseline.py -t http://app:8000 -m 1 -T 5 -s -c zap-baseline.conf || resultado=$?
printf '\nRutas observadas en el acceso del stack, sin salud del contenedor:\n'
compose logs --no-color --no-log-prefix app |
  sed -nE 's/^"([A-Z]+) ([^ ?"]+) HTTP\/[0-9.]+" ([0-9]+).*/\1 \2 \3/p' |
  awk '$2 !~ /^\/health\//' | LC_ALL=C sort -u
exit "$resultado"
