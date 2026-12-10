"""Comandos del operador del estudio: `flask estudio …` (D1, D6).

Se conectan con `CRIANZAPP_OPERADOR_DATABASE_URL` (rol `crianzapp_operador`, solo EXECUTE de
las funciones de 0008). Esa URL se lee solo al invocar el comando: la app web no la recibe.
La cuenta que se pasa con `--operador` necesita un grant `study_operator` en el estudio; ese
primer grant lo crea mantenimiento con `autorizar-operador` (rol dueño del esquema).

Hasta que existan el protocolo aprobado y las decisiones D1–D8, solo funcionan en desarrollo
y pruebas, con cuentas sintéticas.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from datetime import UTC, datetime, tzinfo
from uuid import UUID, uuid4

import click
from flask import Flask
from sqlalchemy import Engine, create_engine, pool, text

from crianzapp.application.authorization.inscripcion import OperacionRechazada
from crianzapp.calendario import instante_utc
from crianzapp.config import Entorno, cargar_url_base_de_datos
from crianzapp.domain.authorization.modelo import Rol
from crianzapp.infrastructure.db.inscripcion import OperadorPostgres

VARIABLE_OPERADOR = "CRIANZAPP_OPERADOR_DATABASE_URL"
VARIABLE_MANTENIMIENTO = "CRIANZAPP_MANTENIMIENTO_DATABASE_URL"


def registrar(app: Flask, entorno: Callable[[], Entorno], zona: Callable[[], tzinfo]) -> None:
    grupo = click.Group("estudio", help="Operación del estudio: inscribir, retirar, trasladar y asignar.")
    app.cli.add_command(grupo)

    def motor(variable: str) -> Engine:
        if entorno() not in (Entorno.DESARROLLO, Entorno.PRUEBAS):
            raise click.ClickException("La operación del estudio solo está habilitada con datos sintéticos.")
        url = os.environ.get(variable, "")
        if not url:
            raise click.ClickException(f"Falta {variable}.")
        url = cargar_url_base_de_datos({"DATABASE_URL": url, "CRIANZAPP_ENTORNO": entorno().value})
        return create_engine(url, poolclass=pool.NullPool)

    def servicio() -> OperadorPostgres:
        return OperadorPostgres(motor(VARIABLE_OPERADOR))

    def cohorte(engine: Engine, codigo: str) -> tuple[UUID, UUID]:
        with engine.connect() as conn:
            fila = conn.execute(
                text("SELECT id, study_id FROM program_cohort WHERE code = :c"), {"c": codigo}
            ).one_or_none()
        if fila is None:
            raise click.ClickException(f"No existe la cohorte {codigo}.")
        return UUID(str(fila.id)), UUID(str(fila.study_id))

    def ejecutar[T](accion: Callable[[], T]) -> T:
        try:
            return accion()
        except OperacionRechazada as error:
            raise click.ClickException(f"Rechazado: {error.motivo.value}") from None

    operador_opcion = click.option(
        "--operador", required=True, type=click.UUID, help="Identificador de la cuenta del operador."
    )

    @grupo.command("autorizar-operador")
    @click.argument("email")
    @click.option("--estudio", required=True, type=click.UUID)
    def autorizar_operador(email: str, estudio: UUID) -> None:
        """Mantenimiento: concede `study_operator` (rol dueño del esquema, auditado)."""
        from crianzapp.infrastructure.db.estudio import OperadorGrants

        engine = motor(VARIABLE_MANTENIMIENTO)
        with engine.connect() as conn:
            cuenta = conn.execute(text("SELECT study_account_id(:e)"), {"e": email}).scalar()
        if cuenta is None:
            raise click.ClickException("No existe esa cuenta.")
        grant = OperadorGrants(engine).asignar(
            cuenta, Rol.STUDY_OPERATOR, estudio, None, None, datetime.now(UTC), None, "operations", uuid4()
        )
        click.echo(f"Operador autorizado (grant {grant}).")

    @grupo.command("inscribir")
    @click.argument("email")
    @click.option("--cohorte", "codigo", required=True, help="Código de la cohorte (p. ej. C-01).")
    @operador_opcion
    def inscribir(email: str, codigo: str, operador: UUID) -> None:
        """Inscribe una cuenta verificada en una cohorte (idempotente)."""
        s = servicio()
        cohorte_id, estudio = cohorte(s.engine, codigo)
        solicitud = uuid4()
        resultado = ejecutar(
            lambda: s.inscribir(operador, s.cuenta(email, operador, estudio, solicitud), cohorte_id, solicitud)
        )
        estado = "inscrita" if resultado.creada else "ya estaba inscrita"
        click.echo(f"Cuenta {estado}. Participante: {resultado.participant_id}")

    @grupo.command("programar-instrumento")
    @click.argument("codigo")
    @click.option("--cohorte", "codigo_cohorte", required=True)
    @click.option("--etapa", type=click.Choice(("pre", "post", "seguimiento")), required=True)
    @click.option("--desde", type=click.DateTime(formats=["%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%S"]), required=True)
    @click.option("--hasta", type=click.DateTime(formats=["%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%S"]), required=True)
    def programar_instrumento(codigo: str, codigo_cohorte: str, etapa: str, desde: datetime, hasta: datetime) -> None:
        """Mantenimiento: registra en pruebas una ventana y fija la definición de su versión."""
        from crianzapp.infrastructure.db.instrumentos import programar
        from crianzapp.infrastructure.instrumentos import cargar

        if entorno() is not Entorno.PRUEBAS:
            raise click.ClickException("La programación está habilitada en el entorno de pruebas.")
        engine = motor(VARIABLE_MANTENIMIENTO)
        try:
            with engine.begin() as conn:
                programar(
                    conn,
                    cohorte(engine, codigo_cohorte)[0],
                    cargar(codigo),
                    etapa,
                    instante_utc(desde, zona()),
                    instante_utc(hasta, zona()),
                )
        except ValueError as error:
            raise click.ClickException(str(error)) from None
        click.echo("Instrumento programado.")

    @grupo.command("remitir-solicitud-privacidad")
    @click.argument("ticket", type=click.UUID)
    @click.option("--responsable", type=click.UUID, required=True)
    def remitir_privacidad(ticket: UUID, responsable: UUID) -> None:
        """Mantenimiento: asigna la revisión de un ticket sintético."""
        from crianzapp.application.audit.eventos import Accion, Evento, Objeto
        from crianzapp.infrastructure.db.auditoria import insertar

        if entorno() is not Entorno.PRUEBAS:
            raise click.ClickException("La remisión está habilitada en el entorno de pruebas.")
        engine = motor(VARIABLE_MANTENIMIENTO)
        with engine.begin() as conn:
            remitida = conn.execute(
                text("""
                UPDATE privacy_request AS p SET assigned_to = :responsable, referred_at = clock_timestamp()
                WHERE p.id = :ticket AND p.referred_at IS NULL AND EXISTS (
                    SELECT 1 FROM identity_account a
                    WHERE a.id = :responsable AND a.active AND a.verified_at IS NOT NULL
                ) RETURNING p.id
                """),
                {"ticket": ticket, "responsable": responsable},
            ).scalar_one_or_none()
            if remitida is None:
                raise click.ClickException("No se pudo remitir la solicitud.")
            insertar(
                conn,
                Evento(
                    Accion.PRIVACY_REFER,
                    Objeto.PRIVACY_REQUEST,
                    None,
                    uuid4(),
                    ticket,
                    "maintenance",
                ),
            )
        click.echo("Solicitud remitida para revisión.")

    @grupo.command("senales-inactividad")
    @click.option("--estudio", required=True, type=click.UUID)
    @operador_opcion
    def senales_inactividad(estudio: UUID, operador: UUID) -> None:
        """Crea señales de seguimiento sintéticas. Repetir la tarea conserva un registro por episodio."""
        if entorno() is not Entorno.PRUEBAS:
            raise click.ClickException("La tarea está habilitada en el entorno de pruebas.")
        s = servicio()
        creadas = ejecutar(lambda: s.senales_inactividad(operador, estudio, uuid4(), str(zona())))
        click.echo(f"Señales creadas: {creadas}.")

    @grupo.command("retirar")
    @click.argument("participante", type=click.UUID)
    @operador_opcion
    def retirar(participante: UUID, operador: UUID) -> None:
        """Retira a un participante: desactiva, revoca accesos y sesiones; no borra respuestas."""
        s = servicio()
        hecho = ejecutar(lambda: s.retirar(operador, participante, uuid4()))
        click.echo("Retirado." if hecho else "Ya estaba retirado.")

    @grupo.command("trasladar")
    @click.argument("participante", type=click.UUID)
    @click.option("--cohorte", "codigo", required=True)
    @operador_opcion
    def trasladar(participante: UUID, codigo: str, operador: UUID) -> None:
        """Traslada a otra cohorte del mismo estudio conservando el seudónimo."""
        s = servicio()
        hecho = ejecutar(lambda: s.trasladar(operador, participante, cohorte(s.engine, codigo)[0], uuid4()))
        click.echo("Trasladado." if hecho else "Ya estaba en esa cohorte.")

    @grupo.command("asignar-facilitador")
    @click.argument("email")
    @click.option("--cohorte", "codigo", required=True)
    @click.option("--participante", type=click.UUID, default=None, help="Sin él: acceso agregado de la cohorte.")
    @operador_opcion
    def asignar(email: str, codigo: str, participante: UUID | None, operador: UUID) -> None:
        """Asigna un facilitador a una cohorte o, con --participante, a una persona (D3)."""
        s = servicio()
        cohorte_id, estudio = cohorte(s.engine, codigo)
        solicitud = uuid4()
        grant = ejecutar(
            lambda: s.asignar_facilitador(
                operador, s.cuenta(email, operador, estudio, solicitud), cohorte_id, participante, solicitud
            )
        )
        click.echo(f"Asignado (grant {grant}).")

    @grupo.command("revocar-grant")
    @click.argument("grant", type=click.UUID)
    @operador_opcion
    def revocar(grant: UUID, operador: UUID) -> None:
        """Revoca un grant de facilitador o investigación y cierra las sesiones de esa cuenta."""
        s = servicio()
        hecho = ejecutar(lambda: s.revocar_grant(operador, grant, uuid4()))
        click.echo("Revocado." if hecho else "Ya estaba revocado.")
