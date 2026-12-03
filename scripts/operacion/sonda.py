"""Sonda de disponibilidad que emite estado y latencia, sin cuerpo de respuesta."""

import json
import os
from time import monotonic
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class SinRedireccion(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def main() -> int:
    url = os.environ.get("CRIANZAPP_MONITOR_URL", "http://127.0.0.1:8000/health/ready")
    partes = urlsplit(url)
    if (
        partes.scheme not in {"http", "https"}
        or not partes.hostname
        or partes.username is not None
        or partes.password is not None
        or partes.path != "/health/ready"
        or partes.query
        or partes.fragment
    ):
        print('{"sonda":"ready","error":"configuracion"}')
        return 2
    inicio = monotonic()
    try:
        with build_opener(SinRedireccion()).open(Request(url, method="GET"), timeout=5) as respuesta:  # noqa: S310
            estado = respuesta.status
    except HTTPError as error:
        estado = error.code
    except (URLError, TimeoutError):
        estado = None
    print(json.dumps({"sonda": "ready", "estado": estado, "latencia_ms": round((monotonic() - inicio) * 1000)}))
    return 0 if estado == 200 else 1


if __name__ == "__main__":
    raise SystemExit(main())
