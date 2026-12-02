"""Configuración de Gunicorn para el contenedor. La app se crea con crianzapp:create_app()."""

import os

# El paquete vive en src/ (layout src).
pythonpath = "src"
bind = "0.0.0.0:8000"
workers = int(os.environ.get("WEB_CONCURRENCY", "2"))
# Si una petición tarda más, el worker se reinicia en lugar de quedar colgado.
timeout = 30
graceful_timeout = 20
# Archivos temporales del latido de los workers en memoria: el sistema de archivos es de solo lectura.
worker_tmp_dir = "/dev/shm"  # noqa: S108 (memoria compartida del contenedor, no un temporal compartido)
accesslog = "-"
errorlog = "-"
# Formato del log de acceso sin la query string: puede llevar datos que no deben quedar en logs.
access_log_format = '%(h)s "%(m)s %(U)s %(H)s" %(s)s %(b)s %(L)ss request_id=%({x-request-id}o)s'
# La app crea la configuración en cada worker; no se comparte estado entre procesos.
preload_app = False
# Sin socket de control (gunicornc): no se administra en caliente y sería superficie extra.
control_socket_disable = True
# Gunicorn no interpreta X-Forwarded-*: lo decide la app según desde qué red llega la conexión
# (docs/seguridad/proxies-y-hosts.md).
secure_scheme_headers: dict[str, str] = {}
