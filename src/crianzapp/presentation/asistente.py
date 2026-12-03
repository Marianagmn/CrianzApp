"""Chat del asistente en la app autenticada (S6, RC-07).

- `GET /asistente`: la pantalla. Privada, `no-store`, con consentimiento de servicio.
- `POST /api/v1/assistant/messages` `{"message": "..."}`: un turno. CSRF obligatorio.
- `DELETE /api/v1/assistant/conversation`: «Nueva conversación» (olvida el historial).

El historial se identifica con el digest de la sesión: al cerrar sesión o
vencer, ese historial ya no se alcanza y expira por TTL. Nada de esta capa
escribe el texto en logs.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from flask import Blueprint, Flask, Response, jsonify, make_response, render_template, request
from flask.typing import ResponseReturnValue

from crianzapp.application.assistant.chat import MAX_CARACTERES_MENSAJE, Chat, MensajeInvalido
from crianzapp.application.assistant.seguridad import ServicioNoDisponible, cuota_del_turno
from crianzapp.application.privacy.consentimiento import Consentimiento, Finalidad
from crianzapp.domain.identity.modelo import SesionAutorizada
from crianzapp.infrastructure.db.cuotas import CuotasPostgres
from crianzapp.presentation.auth import principal, principal_sesion
from crianzapp.presentation.trazabilidad import error_api

MAX_CUERPO = 4096  # bytes: 1000 caracteres en UTF-8 y el JSON que los envuelve


def registrar(
    app: Flask,
    chat: Chat | None,
    consentimiento: Consentimiento,
    cuotas: CuotasPostgres,
    sesion_vigente: Callable[[SesionAutorizada], bool],
) -> None:
    html = Blueprint("asistente", __name__)
    api = Blueprint("asistente_api", __name__, url_prefix="/api/v1/assistant")

    @html.get("/asistente")
    def pantalla() -> ResponseReturnValue:
        account = principal()
        if not consentimiento.vigente(account, Finalidad.SERVICE):
            respuesta = make_response(render_template("biblioteca/sin_servicio.html"), 403)
        else:
            respuesta = make_response(
                render_template("asistente/chat.html", disponible=chat is not None, maximo=MAX_CARACTERES_MENSAJE)
            )
        respuesta.headers["Cache-Control"] = "no-store"
        return respuesta

    def _permitido() -> Response | None:
        account = principal()
        if not consentimiento.vigente(account, Finalidad.SERVICE):
            return error_api(403)
        if chat is None:
            return error_api(503)
        return None

    @api.post("/messages")
    def mensaje() -> ResponseReturnValue:
        if (bloqueo := _permitido()) is not None:
            return bloqueo
        assert chat is not None  # noqa: S101  # nosec B101
        request.max_content_length = MAX_CUERPO
        datos: Any = request.get_json(silent=True)
        if not isinstance(datos, dict) or set(datos) != {"message"} or not isinstance(datos["message"], str):
            return error_api(400)
        sesion = principal_sesion()
        if cuotas.admitir(sesion.account_id, request.remote_addr or "") is not None:
            return error_api(429)
        reserva = cuotas.reservar_turno(sesion.account_id)
        if reserva is None:
            return error_api(429, "turn_in_progress")
        try:
            clave = _clave(sesion.digest)
            with cuota_del_turno(lambda: cuotas.consumir_llm(sesion.account_id)):
                respuesta = chat.conversar(sesion.account_id, clave, datos["message"])
            if not sesion_vigente(sesion):
                chat.nueva_conversacion(clave)
                return error_api(401)
            if not consentimiento.vigente(sesion.account_id, Finalidad.SERVICE):
                chat.nueva_conversacion(clave)
                return error_api(403)
            if _clave(sesion.digest) != clave:
                chat.nueva_conversacion(clave)
                return error_api(409, "conversation_changed")
        except MensajeInvalido:
            return error_api(400, "invalid_message")
        except ServicioNoDisponible:
            return error_api(503)  # sin detalle del proveedor: podría contener el mensaje
        finally:
            cuotas.liberar_turno(sesion.account_id, reserva)
        salida = jsonify(
            answer=respuesta.texto,
            sources=list(respuesta.fuentes),
            mode=respuesta.modo,
            notice=respuesta.aviso,
            recommendations=list(respuesta.recomendaciones),
        )
        salida.headers["Cache-Control"] = "no-store"
        return salida

    @api.delete("/conversation")
    def nueva() -> ResponseReturnValue:
        if (bloqueo := _permitido()) is not None:
            return bloqueo
        assert chat is not None  # noqa: S101  # nosec B101
        digest = principal_sesion().digest
        chat.nueva_conversacion(_clave(digest))  # olvida la de este proceso
        cuotas.nueva_generacion(digest)  # y deja inalcanzable la de cualquier otro worker
        return "", 204

    def _clave(digest: str) -> str:
        """Historial por sesión y generación: la generación es compartida entre workers."""
        return f"{digest}:{cuotas.generacion(digest)}"

    app.register_blueprint(html)
    app.register_blueprint(api)
