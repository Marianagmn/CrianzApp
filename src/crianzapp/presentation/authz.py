"""Rutas privadas del estudio y decorador de permiso y alcance."""

from collections.abc import Callable
from dataclasses import asdict
from functools import wraps
from uuid import UUID, uuid4

import click
from flask import Blueprint, Flask, Response, abort, jsonify, request
from flask.typing import ResponseReturnValue
from sqlalchemy.exc import SQLAlchemyError

from crianzapp.application.authorization.acceso import AccesoDenegado, CatalogoPrograma, SeguridadEstudio, Solicitud
from crianzapp.application.authorization.onboarding import EsquemaNoDisponible, VersionOnboardingInvalida
from crianzapp.domain.authorization.modelo import Permiso, Rol
from crianzapp.infrastructure.db.estudio import OperadorGrants
from crianzapp.presentation.auth import entrada, principal_sesion
from crianzapp.presentation.trazabilidad import error_api, request_id


def registrar(
    app: Flask, service: SeguridadEstudio, operator: OperadorGrants, catalogo: CatalogoPrograma | None
) -> None:
    def requiere(
        permiso: Permiso, alcance: Callable[..., str | None]
    ) -> Callable[..., Callable[..., ResponseReturnValue]]:
        """Resuelve principal y alcance. El caso de uso decide y audita en su transacción."""

        def decorate(view: Callable[[Solicitud], ResponseReturnValue]) -> Callable[..., ResponseReturnValue]:
            @wraps(view)
            def protected(**values: str) -> ResponseReturnValue:
                query = Solicitud(principal_sesion(), UUID(request_id()))
                try:
                    raw = alcance(**values)
                    if raw is not None:
                        query = Solicitud(query.session, query.request_id, UUID(raw))
                except ValueError:
                    service.denegar(query, permiso)
                    raise AccesoDenegado from None
                return view(query)

            protected.__dict__["permiso_estudio"] = permiso
            return protected

        return decorate

    bp = Blueprint("authz", __name__, url_prefix="/api/v1")

    @bp.errorhandler(AccesoDenegado)
    def no_encontrado(_error: AccesoDenegado) -> Response:
        return error_api(404)

    @bp.errorhandler(EsquemaNoDisponible)
    def esquema(_error: EsquemaNoDisponible) -> Response:
        return error_api(503)

    @bp.errorhandler(VersionOnboardingInvalida)
    def version(_error: VersionOnboardingInvalida) -> Response:
        return error_api(409, "onboarding_version")

    @bp.errorhandler(ValueError)
    def payload(_error: ValueError) -> Response:
        return error_api(400)

    @bp.errorhandler(SQLAlchemyError)
    def almacenamiento(error: SQLAlchemyError) -> Response:
        app.logger.error("estudio_bd request_id=%s error=%s", request_id(), type(error).__name__)
        return error_api(503)

    @bp.get("/participants/<participant_id>")
    @requiere(Permiso.PARTICIPANT_READ, lambda participant_id: participant_id)
    def participante(query: Solicitud) -> Response:
        resource = service.ver_participante(query)
        return jsonify(participant_id=resource.scope.participant_id, cohort_id=resource.scope.cohort_id)

    @bp.get("/me/onboarding")
    @requiere(Permiso.ONBOARDING_READ, lambda: None)
    def consultar(query: Solicitud) -> Response:
        record = service.ver_onboarding(query)
        return jsonify(onboarding=asdict(record) if record is not None else None)

    @bp.put("/me/onboarding")
    @requiere(Permiso.ONBOARDING_WRITE, lambda: None)
    def actualizar(query: Solicitud) -> tuple[str, int]:
        data = entrada("version", "answers")
        if not isinstance(data["version"], str) or not isinstance(data["answers"], dict):
            abort(400)
        service.guardar_onboarding(query, data["version"], data["answers"])
        return "", 204

    if catalogo is not None:
        programa = catalogo

        @bp.get("/program/sessions")
        @requiere(Permiso.PROGRAM_SESSIONS_READ, lambda: request.args.get("participant_id"))
        def sesiones(query: Solicitud) -> Response:
            return jsonify(sessions=[asdict(item) for item in service.ver_sesiones(query, programa)])

    app.register_blueprint(bp)

    @app.cli.command("revocar-grant")
    @click.argument("grant_id", type=click.UUID)
    def revocar_grant(grant_id: UUID) -> None:
        """Revoca un grant desde la cuenta de mantenimiento de PostgreSQL."""
        try:
            revoked = operator.revocar(grant_id, uuid4())
        except SQLAlchemyError as error:
            raise click.ClickException("No se pudo revocar el grant con el rol configurado.") from error
        if not revoked:
            raise click.ClickException("El grant ya se revocó o no está disponible.")
        click.echo("Grant revocado y sesiones invalidadas.")

    @app.cli.command("asignar-grant")
    @click.argument("account", type=click.UUID)
    @click.argument("role", type=click.Choice([r.value for r in Rol]))
    @click.option("--study", type=click.UUID)
    @click.option("--cohort", type=click.UUID)
    @click.option("--participant", type=click.UUID)
    @click.option("--reason", type=click.Choice(["enrollment", "assignment", "protocol", "operations"]), required=True)
    @click.option("--hours", type=click.IntRange(1, 8_760), required=True)
    def asignar_grant(
        account: UUID,
        role: str,
        study: UUID | None,
        cohort: UUID | None,
        participant: UUID | None,
        reason: str,
        hours: int,
    ) -> None:
        """Aprovisiona un grant con vigencia y motivo desde la cuenta de mantenimiento."""
        from datetime import UTC, datetime, timedelta

        start = datetime.now(UTC)
        try:
            grant = operator.asignar(
                account, Rol(role), study, cohort, participant, start, start + timedelta(hours=hours), reason, uuid4()
            )
        except SQLAlchemyError as error:
            raise click.ClickException("No se pudo asignar el grant. Revisa rol, cuenta y alcance.") from error
        click.echo(str(grant))
