"""Recepción sintética de solicitudes RF-20 y seguimiento por su titular."""

from datetime import tzinfo
from uuid import UUID

from flask import Blueprint, Flask, abort, make_response, redirect, render_template, request, url_for
from flask.typing import ResponseReturnValue
from sqlalchemy import Engine, text

from crianzapp.application.audit.eventos import Accion, Evento, Objeto
from crianzapp.infrastructure.db.auditoria import insertar
from crianzapp.infrastructure.db.checkins import sesion_activa
from crianzapp.presentation.auth import principal_sesion
from crianzapp.presentation.trazabilidad import request_id

TIPOS = {
    "consulta": "Solicitar acceso a mis datos",
    "correccion": "Solicitar una corrección",
    "retiro": "Solicitar el retiro del estudio",
    "supresion": "Solicitar la supresión de datos",
}


def registrar(app: Flask, motor: Engine, zona: tzinfo) -> None:
    bp = Blueprint("privacidad", __name__)

    @bp.get("/mi-cuenta/privacidad")
    @bp.post("/mi-cuenta/privacidad")
    def solicitudes() -> ResponseReturnValue:
        sesion = principal_sesion()
        datos = {"cuenta": sesion.account_id}
        with motor.begin() as conn:
            if not sesion_activa(conn, sesion):
                abort(401)
            if request.method == "POST":
                tipo = request.form.get("tipo", "")
                if tipo not in TIPOS or len(request.form.getlist("tipo")) != 1:
                    abort(400)
                creada = conn.execute(
                    text("""
                        INSERT INTO privacy_request (account_id, kind) VALUES (:cuenta, :tipo)
                        ON CONFLICT (account_id, kind) WHERE referred_at IS NULL DO NOTHING RETURNING id
                    """),
                    datos | {"tipo": tipo},
                ).scalar_one_or_none()
                if creada is not None:
                    insertar(
                        conn,
                        Evento(
                            Accion.PRIVACY_REQUEST,
                            Objeto.PRIVACY_REQUEST,
                            sesion.account_id,
                            UUID(request_id()),
                            creada,
                        ),
                    )
                return redirect(url_for("privacidad.solicitudes"), code=303)
            entradas = conn.execute(
                text("""
                    SELECT id, kind, opened_at, review_by, referred_at FROM privacy_request
                    WHERE account_id = :cuenta ORDER BY opened_at DESC LIMIT 50
                """),
                datos,
            ).all()
        salida = make_response(render_template("identidad/privacidad.html", tipos=TIPOS, entradas=entradas, zona=zona))
        salida.headers["Cache-Control"] = "no-store"
        return salida

    app.register_blueprint(bp)
