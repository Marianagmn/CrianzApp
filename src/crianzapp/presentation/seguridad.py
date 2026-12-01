"""Seguridad HTTP: cabeceras y CSP (Flask-Talisman), CSRF (Flask-WTF) y proxies confiables.

La CSP solo permite recursos propios. La interfaz no usa scripts hoy; si en el
futuro una plantilla necesita uno en línea, lleva el nonce de la petición:

    <script nonce="{{ csp_nonce() }}">…</script>

Los formularios incluyen el token CSRF con:

    <input type="hidden" name="csrf_token" value="{{ csrf_token() }}">
"""

from __future__ import annotations

from collections.abc import Iterable
from wsgiref.types import StartResponse, WSGIApplication, WSGIEnvironment

from flask import Flask, render_template
from flask.typing import ResponseReturnValue
from flask_talisman import Talisman
from flask_wtf.csrf import CSRFError, CSRFProtect
from werkzeug.middleware.proxy_fix import ProxyFix

from crianzapp.config import Configuracion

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
    n = configuracion.proxies_confiables
    if n:
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=n, x_proto=n, x_host=n, x_port=n)  # type: ignore[method-assign]
    else:
        # Sin proxies confiables, ninguna cabecera X-Forwarded-* o Forwarded vale nada. Se
        # quitan antes de que alguien las lea: Flask-Talisman, por ejemplo, trata
        # X-Forwarded-Proto: https como HTTPS aunque no lo envíe un proxy.
        app.wsgi_app = _SinCabecerasReenviadas(app.wsgi_app)  # type: ignore[method-assign]

    https = configuracion.entorno.usa_https
    csp = dict(CSP)
    if https:
        csp["upgrade-insecure-requests"] = ""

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


class _SinCabecerasReenviadas:
    def __init__(self, siguiente: WSGIApplication) -> None:
        self.siguiente = siguiente

    def __call__(self, environ: WSGIEnvironment, start_response: StartResponse) -> Iterable[bytes]:
        for clave in [c for c in environ if c.startswith("HTTP_X_FORWARDED_") or c == "HTTP_FORWARDED"]:
            del environ[clave]
        return self.siguiente(environ, start_response)


def _csrf_invalido(_error: CSRFError) -> ResponseReturnValue:
    # El motivo exacto (token ausente, vencido o de otra sesión) no se muestra.
    return render_template("errores/400.html"), 400
