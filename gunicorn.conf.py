"""Configuración de Gunicorn para el contenedor. La app se crea con crianzapp:create_app()."""

import logging
import os
import re

from gunicorn.glogging import Logger

_ID_EN_RUTA = re.compile(r"(?i)/[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}(?=/|$)")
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
        privados = {k: _redactar_enlace(v) if isinstance(v, str) else v for k, v in atoms.items()}
        ruta = privados.get("U")
        if isinstance(ruta, str):
            privados["U"] = _ID_EN_RUTA.sub("/[id]", ruta)
        return privados


logger_class = RegistroGunicorn

# El paquete vive en src/ (layout src).
pythonpath = "src"
puerto = int(os.environ.get("PORT", "8000"))
host = "[::]" if os.environ.get("CRIANZAPP_BIND_IPV6") == "1" else "0.0.0.0"  # noqa: S104  # nosec B104 (red del contenedor)
bind = f"{host}:{puerto}"
# Un proceso con varios hilos: el historial del chat (HistorialTTL, ADR-010) vive en la memoria
# del proceso. Con dos o más, un turno que cae en otro proceso pierde el contexto de la
# conversación. Subir WEB_CONCURRENCY solo cuando el historial sea compartido (auditoría, A2).
workers = int(os.environ.get("WEB_CONCURRENCY", "1"))
# Hilos por proceso (worker gthread): atienden peticiones concurrentes compartiendo la memoria.
threads = int(os.environ.get("GUNICORN_THREADS", "4"))
# Con gthread, timeout vigila el latido del proceso. La aplicación acota sus operaciones de E/S.
timeout = 30
graceful_timeout = 20
# Archivos temporales del latido de los workers en memoria: el sistema de archivos es de solo lectura.
worker_tmp_dir = "/dev/shm"  # noqa: S108 (memoria compartida del contenedor, no un temporal compartido)
accesslog = "-"
errorlog = "-"
# Formato del log de acceso sin la query string: puede llevar datos que no deben quedar en logs.
access_log_format = '"%(m)s %(U)s %(H)s" %(s)s %(b)s %(L)ss request_id=%({x-request-id}o)s'
# La app crea la configuración en cada worker; no se comparte estado entre procesos.
preload_app = False
# Sin socket de control (gunicornc): no se administra en caliente y sería superficie extra.
control_socket_disable = True
# Gunicorn no interpreta X-Forwarded-*: lo decide la app según desde qué red llega la conexión
# (docs/seguridad/proxies-y-hosts.md).
secure_scheme_headers: dict[str, str] = {}
