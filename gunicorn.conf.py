"""Configuración de Gunicorn para el contenedor. La app se crea con crianzapp:create_app()."""

import logging
import os
import re

from gunicorn.glogging import Logger

_PATRON_BOOSTER = re.compile(r"(?i)(?:/|%2f)(?:b|%62)(?:/|%2f)[^\s?\x22\x27]+")


def _redactar_enlace(texto: str) -> str:
    return _PATRON_BOOSTER.sub("/b/[redactado]", texto)


class _FormatoPrivado(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return _redactar_enlace(super().format(record))


class RegistroGunicorn(Logger):
    def setup(self, cfg):
        super().setup(cfg)
        for handler in self.error_log.handlers:
            formatter = handler.formatter
            handler.setFormatter(_FormatoPrivado(formatter._fmt if formatter else None))

    def atoms(self, resp, req, environ, request_time):
        atoms = super().atoms(resp, req, environ, request_time)
        return {k: _redactar_enlace(v) if isinstance(v, str) else v for k, v in atoms.items()}


logger_class = RegistroGunicorn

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
