"""Contrato HTTP de identidad y consentimiento para Jinja y API same-origin."""

from collections.abc import Callable, Mapping
from dataclasses import asdict
from typing import Any
from uuid import UUID

import click
from flask import Blueprint, Flask, Response, abort, g, jsonify, render_template, request
from flask.typing import ResponseReturnValue
from flask_login import LoginManager, login_user, logout_user
from flask_wtf.csrf import generate_csrf
from jinja2 import TemplateNotFound
from sqlalchemy.exc import SQLAlchemyError

from crianzapp.application.audit.eventos import Accion, Motivo, Objeto
from crianzapp.application.identity.cuentas import Identidad, digest
from crianzapp.application.privacy.consentimiento import (
    Consentimiento,
    CuentaNoDisponible,
    Eleccion,
    Finalidad,
    VersionNoVigente,
)
from crianzapp.domain.identity.modelo import SesionAutorizada, normalizar_email, validar_password
from crianzapp.infrastructure.db.auditoria import AuditoriaPostgres
from crianzapp.infrastructure.db.identidad import IdentidadPostgres
from crianzapp.presentation.auth.sesiones import SesionesPostgres, sesion_web
from crianzapp.presentation.trazabilidad import error_api, request_id

MAX_BODY = 8_192


class Usuario:
    is_active = True
    is_authenticated = True
    is_anonymous = False

    def __init__(self, account_id: UUID) -> None:
        self.id = str(account_id)

    def get_id(self) -> str:
        return self.id


def principal() -> UUID:
    from flask_login import current_user

    if not current_user.is_authenticated:
        abort(401)
    return UUID(current_user.get_id())


def principal_sesion() -> SesionAutorizada:
    account = principal()
    actual = sesion_web()
    if actual.token is None:
        abort(401)
    return SesionAutorizada(account, digest(actual.token), actual.idle)


def representar_eleccion(choice: Eleccion) -> dict[str, Any]:
    response = asdict(choice)
    response["published_at"] = choice.published_at.isoformat() if choice.published_at is not None else None
    return response


def entrada(*fields: str) -> Mapping[str, Any]:
    request.max_content_length = MAX_BODY
    if not fields and not request.is_json:
        return {}
    data = request.get_json()
    if not isinstance(data, dict) or set(data) != set(fields):
        abort(400)
    return data


def cadenas(*fields: str) -> list[str]:
    data = entrada(*fields)
    values = [data[field] for field in fields]
    if not all(isinstance(value, str) for value in values):
        abort(400)
    return values


def registrar(
    app: Flask,
    identity: Identidad,
    store: IdentidadPostgres,
    consent: Consentimiento,
    idle: int,
    ip_limit: int,
    failures: int,
    audit: AuditoriaPostgres,
    ofrecer_estres: Callable[[SesionAutorizada], bool] | None = None,
) -> None:
    app.session_interface = SesionesPostgres(store, idle)
    login_manager = LoginManager(app)
    login_manager.session_protection = None  # el identificador opaco y la vigencia se verifican en PostgreSQL
    app.config["MAX_CONTENT_LENGTH"] = MAX_BODY
    app.config["SESSION_COOKIE_PATH"] = "/"
    app.config["SESSION_COOKIE_DOMAIN"] = None
    secret = app.secret_key
    if not isinstance(secret, str):
        raise RuntimeError("Falta configurar SECRET_KEY")
    key = secret.encode()
    api = Blueprint("auth", __name__, url_prefix="/api/v1")
    html = Blueprint("identidad", __name__)

    def cargar_usuario(user_id: str) -> Usuario | None:
        account = sesion_web().account_id
        return Usuario(account) if account is not None and str(account) == user_id else None

    login_manager.user_loader(cargar_usuario)

    def disponible() -> None:
        if identity.mail is None:
            abort(503)

    def auditar_login(ip: str, action: Accion, reason: Motivo) -> None:
        if store.limit(key, f"audit|{action.value}|{ip}", 1, 60):
            audit.denegacion(action, Objeto.ACCOUNT, None, UUID(request_id()), reason)

    def limite(action: str) -> str:
        ip = request.remote_addr or "unknown"
        if not store.limit(key, f"{action}|ip|{ip}", ip_limit, 600):
            if action == "login":
                auditar_login(ip, Accion.LOGIN_LIMIT, Motivo.RATE_LIMIT)
            abort(429)
        return ip

    @api.errorhandler(SQLAlchemyError)
    def almacenamiento(error: SQLAlchemyError) -> Response:
        app.logger.error("identidad_bd request_id=%s error=%s", request_id(), type(error).__name__)
        return error_api(503)

    @api.errorhandler(ValueError)
    def invalido(_error: ValueError) -> Response:
        return error_api(400)

    @api.errorhandler(VersionNoVigente)
    def version(_error: VersionNoVigente) -> Response:
        return error_api(409, "consent_version")

    @api.errorhandler(CuentaNoDisponible)
    def cuenta(_error: CuentaNoDisponible) -> Response:
        return error_api(401)

    @api.get("/auth/csrf")
    def csrf() -> Response:
        return jsonify(csrf_token=generate_csrf())

    @api.post("/auth/register")
    def registro() -> tuple[dict[str, bool], int]:
        disponible()
        limite("register")
        identity.registro(*cadenas("email", "password", "invitation"))
        return {"received": True}, 202

    @api.post("/auth/verify")
    def verificar() -> tuple[str, int]:
        disponible()
        limite("verify")
        (token,) = cadenas("token")
        if not identity.consumir("verify", token):
            abort(400)
        return "", 204

    @api.post("/auth/login")
    def login() -> Response:
        ip = limite("login")
        email, password = cadenas("email", "password")
        email = normalizar_email(email)
        validar_password(password)
        scope = f"login|pair|{email}|{ip}"
        if not store.limit(key, scope, failures, 600, progressive=True):
            auditar_login(ip, Accion.LOGIN_LIMIT, Motivo.RATE_LIMIT)
            return error_api(401)
        # El límite distribuido es mayor que el de pareja y usa la misma respuesta neutra.
        if not store.limit(key, f"login|account|{email}", ip_limit * 2, 600):
            auditar_login(ip, Accion.LOGIN_LIMIT, Motivo.RATE_LIMIT)
            return error_api(401)
        actual = sesion_web()
        new = identity.login(email, password, actual.token)
        if new is None:
            auditar_login(ip, Accion.LOGIN_FAILED, Motivo.CREDENTIAL_REJECTED)
            return error_api(401)
        store.reset_limit(key, scope)
        actual.iniciar(new)
        login_user(Usuario(new.account_id), remember=False)
        g.pop("csrf_token", None)
        return jsonify(csrf_token=generate_csrf())

    @api.post("/auth/logout")
    def logout() -> tuple[str, int]:
        entrada()
        identity.logout(principal_sesion())
        actual = sesion_web()
        logout_user()
        actual.cerrar()
        return "", 204

    @api.post("/auth/recovery")
    def recuperar() -> tuple[dict[str, bool], int]:
        disponible()
        limite("recovery")
        (email,) = cadenas("email")
        email = normalizar_email(email)
        if store.limit(key, f"recovery|account|{email}", failures, 600):
            identity.recuperar(email)
        return {"received": True}, 202

    @api.post("/auth/recovery/confirm")
    def restablecer() -> tuple[str, int]:
        disponible()
        limite("reset")
        token, password = cadenas("token", "password")
        if not identity.consumir("recovery", token, password):
            abort(400)
        if sesion_web().token is not None:
            identity.logout(principal_sesion())
            logout_user()
            sesion_web().cerrar()
        return "", 204

    @api.post("/auth/password")
    def cambiar() -> tuple[str, int]:
        session = principal_sesion()
        limite("change")
        if not identity.cambiar(session, *cadenas("current_password", "password")):
            abort(401)
        logout_user()
        sesion_web().cerrar()
        return "", 204

    @api.get("/me")
    def perfil() -> Response:
        return jsonify(account_id=principal())

    @api.get("/me/consents")
    def consentimientos() -> Response:
        return jsonify(choices=[representar_eleccion(choice) for choice in consent.choices(principal())])

    @api.post("/me/consents")
    def decidir() -> tuple[str, int]:
        session = principal_sesion()
        data = entrada("purpose", "version", "accepted")
        purpose, version, accepted = data["purpose"], data["version"], data["accepted"]
        if not isinstance(purpose, str) or not isinstance(version, str) or type(accepted) is not bool:
            abort(400)
        consent.decidir(session, Finalidad(purpose), version, accepted, "api")
        return "", 204

    def pantalla(template: str, *, privada: bool = False) -> ResponseReturnValue:
        contexto: dict[str, object] = {"csrf_token": generate_csrf}
        if privada:
            account = principal()
            contexto["account_id"] = account
            contexto["choices"] = consent.choices(account)
            if template == "identidad/inicio.html" and request.method == "GET" and ofrecer_estres is not None:
                contexto["ofrecer_estres"] = ofrecer_estres(principal_sesion())
        return render_template(template, **contexto)

    app.register_blueprint(api)
    pantallas = (
        ("registro", "/registro", False),
        ("login", "/ingresar", False),
        ("recuperar", "/recuperar-clave", False),
        ("verificar", "/verificar-correo", False),
        ("restablecer", "/restablecer-clave", False),
        ("inicio", "/mi-cuenta", True),
        ("consentimientos", "/consentimientos", True),
    )
    for endpoint, ruta, privada in pantallas:
        template = f"identidad/{endpoint}.html"
        try:
            app.jinja_env.get_template(template)
        except TemplateNotFound:
            continue

        def vista(template: str = template, privada: bool = privada) -> ResponseReturnValue:
            return pantalla(template, privada=privada)

        html.add_url_rule(ruta, endpoint, vista)
    app.register_blueprint(html)

    @app.cli.command("purgar-identidad")
    def purgar() -> None:
        """Elimina sesiones, tokens, invitaciones y límites vencidos."""
        store.purge(idle)
        click.echo("Purga completada.")
