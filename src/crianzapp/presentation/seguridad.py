"""Seguridad HTTP: cabeceras y CSP (Flask-Talisman), CSRF (Flask-WTF) y proxies confiables.

La CSP solo permite recursos propios. La interfaz no usa scripts hoy; si en el
futuro una plantilla necesita uno en línea, lleva el nonce de la petición:

    <script nonce="{{ csp_nonce() }}">…</script>

Los formularios incluyen el token CSRF con:

    <input type="hidden" name="csrf_token" value="{{ csrf_token() }}">
"""

from __future__ import annotations

import ipaddress
from collections.abc import Iterable
from wsgiref.types import StartResponse, WSGIApplication, WSGIEnvironment

from flask import Flask, Response, g, render_template, request
from flask.typing import ResponseReturnValue
from flask_talisman import Talisman
from flask_wtf.csrf import CSRFError, CSRFProtect
from werkzeug.middleware.proxy_fix import ProxyFix

from crianzapp.config import Configuracion
from crianzapp.presentation.trazabilidad import error_api, es_api

# Solo recursos del propio sitio. Sin 'unsafe-inline', 'unsafe-eval', comodines ni CDN.
CSP = {
    "default-src": "'self'",
    "script-src": "'self'",  # Talisman agrega el nonce de cada petición
    "style-src": "'self'",
    "img-src": "'self'",
    "font-src": "'self'",
    "connect-src": "'self'",
    "object-src": "'none'",
    "base-uri": "'none'",
    "form-action": "'self'",
    "frame-ancestors": "'none'",
}

# Funciones del navegador que la app no usa: se niegan explícitamente.
PERMISOS = {
    "camera": "()",
    "microphone": "()",
    "geolocation": "()",
    "payment": "()",
    "usb": "()",
    "browsing-topics": "()",
}

UN_ANIO_S = 31_536_000
# Endpoints que el orquestador consulta dentro del contenedor, por HTTP plano.
VISTAS_SIN_REDIRECCION_HTTPS = ("salud.vivo", "salud.listo")


def registrar(app: Flask, configuracion: Configuracion) -> None:
    # Cabeceras reenviadas: solo cuentan si la conexión llega desde un proxy configurado.
    # Ver docs/seguridad/proxies-y-hosts.md.
    app.wsgi_app = _CabecerasReenviadas(  # type: ignore[method-assign]
        app.wsgi_app, configuracion.proxies_confiables, configuracion.redes_proxies
    )

    https = configuracion.entorno.usa_https
    csp = dict(CSP)
    if https:
        csp["upgrade-insecure-requests"] = ""

    # Registrado antes que Talisman: Flask ejecuta los after_request en orden inverso, así que
    # este corre después y solo amplía la CSP de la respuesta que lo pidió (ver permitir_marcos).
    app.after_request(_ampliar_frame_src)

    @app.after_request
    def enlace_privado(respuesta: Response) -> Response:
        if request.path.startswith("/b/"):
            respuesta.headers["Referrer-Policy"] = "no-referrer"
            respuesta.headers["Cache-Control"] = "no-store"
        return respuesta

    talisman = Talisman(
        app,
        force_https=https,
        force_https_permanent=True,
        strict_transport_security=https,
        strict_transport_security_max_age=UN_ANIO_S,
        strict_transport_security_include_subdomains=True,
        content_security_policy=csp,
        content_security_policy_nonce_in=["script-src"],
        frame_options="DENY",
        referrer_policy="same-origin",
        permissions_policy=PERMISOS,
        session_cookie_secure=https,
        session_cookie_http_only=True,
        session_cookie_samesite="Lax",
    )
    for vista in VISTAS_SIN_REDIRECCION_HTTPS:
        app.view_functions[vista] = talisman(force_https=False)(app.view_functions[vista])

    CSRFProtect(app)
    app.register_error_handler(CSRFError, _csrf_invalido)


Red = ipaddress.IPv4Network | ipaddress.IPv6Network


class _CabecerasReenviadas:
    """Aplica ProxyFix solo a conexiones que llegan desde las redes de los proxies.

    Contar proxies no basta: cualquiera que llegue directo al servidor podría enviar
    X-Forwarded-* y hacerse pasar por el proxy. Si la conexión no viene de una red
    configurada (o no hay proxies), las cabeceras X-Forwarded-* y Forwarded se quitan
    antes de que nadie las lea: Flask-Talisman, por ejemplo, trata X-Forwarded-Proto:
    https como HTTPS sin preguntar quién lo envió.
    """

    def __init__(self, siguiente: WSGIApplication, proxies: int, redes: tuple[Red, ...]) -> None:
        self.siguiente = siguiente
        self.redes = redes
        self.con_proxy = (
            ProxyFix(siguiente, x_for=proxies, x_proto=proxies, x_host=proxies, x_port=proxies) if proxies else None
        )

    def __call__(self, environ: WSGIEnvironment, start_response: StartResponse) -> Iterable[bytes]:
        if self.con_proxy is not None and self._viene_de_un_proxy(environ.get("REMOTE_ADDR", "")):
            return self.con_proxy(environ, start_response)
        for clave in [c for c in environ if c.startswith("HTTP_X_FORWARDED_") or c == "HTTP_FORWARDED"]:
            del environ[clave]
        return self.siguiente(environ, start_response)

    def _viene_de_un_proxy(self, direccion: str) -> bool:
        try:
            ip = ipaddress.ip_address(direccion)
        except ValueError:
            return False
        return any(ip in red for red in self.redes)


def _csrf_invalido(_error: CSRFError) -> ResponseReturnValue:
    # El motivo exacto (token ausente, vencido o de otra sesión) no se muestra.
    if es_api():
        return error_api(400, "invalid_csrf")
    return render_template("errores/400.html"), 400


# Orígenes que una página puede incrustar, y solo cuando la página lo pide (S5, RC-06).
# Debe coincidir con domain.content.modelo.DOMINIOS_VIDEO: nunca comodines.
MARCOS_PERMITIDOS = frozenset({"https://www.youtube-nocookie.com"})


def permitir_marcos(*origenes: str) -> None:
    """La vista declara que su respuesta incrusta estos orígenes (p. ej. un módulo con video)."""
    desconocidos = set(origenes) - MARCOS_PERMITIDOS
    if desconocidos:
        raise ValueError(f"origen de marco no aprobado: {sorted(desconocidos)}")
    g.crianzapp_marcos = frozenset(origenes)


def _ampliar_frame_src(respuesta: Response) -> Response:
    if g.get("crianzapp_csp_recurso"):
        # Un archivo subido nunca es una página: sin scripts, sin estilos y en un origen opaco.
        respuesta.headers["Content-Security-Policy"] = "default-src 'none'; sandbox; frame-ancestors 'none'"
        return respuesta
    marcos = g.get("crianzapp_marcos")
    csp = respuesta.headers.get("Content-Security-Policy")
    if marcos and csp and "frame-src" not in csp:
        respuesta.headers["Content-Security-Policy"] = f"{csp}; frame-src {' '.join(sorted(marcos))}"
    return respuesta
