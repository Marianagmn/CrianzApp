"""Sesión autenticada opaca. La cookie anónima solo firma el secreto de CSRF."""

from uuid import UUID

from flask import Flask, Request, Response, session
from flask.sessions import SecureCookieSession, SecureCookieSessionInterface, SessionMixin
from sqlalchemy.exc import SQLAlchemyError

from crianzapp.application.identity.cuentas import SesionNueva, digest
from crianzapp.domain.identity.modelo import token_valido
from crianzapp.infrastructure.db.identidad import IdentidadPostgres
from crianzapp.presentation.trazabilidad import request_id


class SesionWeb(SecureCookieSession):
    idle = 0
    token: str | None = None
    account_id: UUID | None = None
    revoked = False
    issued = False

    def iniciar(self, nueva: SesionNueva) -> None:
        self.clear()
        self.token = nueva.token
        self.account_id = nueva.account_id
        self.issued = True
        self["csrf_token"] = nueva.csrf_secret

    def cerrar(self) -> None:
        self.clear()
        self.account_id = None
        self.token = None
        self.issued = False
        self.revoked = True


def sesion_web() -> SesionWeb:
    if not isinstance(session, SesionWeb):
        raise RuntimeError("Interfaz de sesión sin configurar")
    return session


class SesionesPostgres(SecureCookieSessionInterface):
    def __init__(self, store: IdentidadPostgres, idle: int) -> None:
        self.store = store
        self.idle = idle

    def open_session(self, app: Flask, request: Request) -> SesionWeb:
        value = request.cookies.get(self.get_cookie_name(app), "")
        if value.startswith("s."):
            token = value[2:]
            if request.path.startswith(("/static/", "/health/")) or not token_valido(token):
                return SesionWeb()
            try:
                data = self.store.use_session(digest(token), self.idle)
            except SQLAlchemyError as error:
                app.logger.warning("sesion_bd request_id=%s error=%s", request_id(), type(error).__name__)
                return SesionWeb()
            if data is None:
                return SesionWeb()
            account_id, csrf_secret = data
            opened = SesionWeb({"_user_id": str(account_id), "_fresh": True, "csrf_token": csrf_secret})
            opened.idle = self.idle
            opened.token = token
            opened.account_id = account_id
            return opened
        anonymous = super().open_session(app, request)
        csrf = anonymous.get("csrf_token") if anonymous is not None else None
        return SesionWeb({"csrf_token": csrf} if isinstance(csrf, str) else {})

    def save_session(self, app: Flask, session: SessionMixin, response: Response) -> None:
        if not isinstance(session, SesionWeb):
            return
        if session.accessed or session.token is not None:
            response.vary.add("Cookie")
        secure = self.get_cookie_secure(app)
        name = self.get_cookie_name(app)
        if session.revoked:
            response.delete_cookie(name, path="/", secure=secure, httponly=True, samesite="Lax")
        elif session.token is not None:
            if session.issued:
                response.set_cookie(name, "s." + session.token, path="/", secure=secure, httponly=True, samesite="Lax")
        elif session.modified:
            csrf = session.get("csrf_token")
            anonymous = SecureCookieSession({"csrf_token": csrf} if isinstance(csrf, str) else {})
            anonymous.modified = True
            super().save_session(app, anonymous, response)
