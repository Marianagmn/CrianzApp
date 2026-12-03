"""Servidor local para las demos con la investigadora (solo datos sintéticos, SUP-19).

Crea una base **nueva y desechable** en un PostgreSQL de esta máquina, la marca y trabaja
solo en ella:

- aplica las migraciones y siembra el programa y los módulos de ejemplo;
- registra por la API la cuenta sintética del operador (`operador@example.com`) y le da el
  grant `study_operator` por mantenimiento;
- crea N invitaciones sintéticas (`demo-1@example.com`…) y las imprime;
- imprime los enlaces del buzón sintético (verificación y recuperación): en `pruebas` no
  salen a ningún correo real;
- abre una **consola de operador** en la terminal para inscribir, trasladar, retirar y
  asignar facilitadores con las mismas funciones que usa `flask estudio` (0008).

    python scripts/demo/servir_demo.py --servidor postgresql+psycopg://usuario:clave@127.0.0.1:5432/postgres

Recorrido: registro → verificación → `inscribir demo-1@example.com C-01` en la consola →
ingreso → consentimientos → caracterización → sesiones del programa → biblioteca.

Solo escucha en 127.0.0.1. No sirve para staging ni producción: el servidor debe ser local,
la base la crea la demo con un nombre y una marca propios (no reutiliza ninguna), el entorno
es `pruebas` y las invitaciones exigen example.com. Al salir, la base se borra salvo
`--conservar`. Los enlaces y códigos que imprime son sintéticos y de un solo uso: no se pegan
en issues ni PR.
"""

from __future__ import annotations

import argparse
import os
import secrets
import shlex
import sys
import tempfile
import threading
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit
from uuid import UUID, uuid4

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "src"))

HOSTS_LOCALES = frozenset({"127.0.0.1", "localhost", "::1"})
PREFIJO = "crianzapp_demo_prueba_"
MARCA = "crianzapp: base desechable de demo"
OPERADOR = "operador@example.com"


class AsistenteDemostracion:
    def responder(self, mensaje: str, historial=None) -> dict[str, Any]:
        return {
            "answer": "Respuesta de demostración. Prueba una pausa breve antes de responder.",
            "mode": "no_llm",
            "sources": [],
            "tool_calls": [],
            "llm_calls": 0,
            "tokens": 0,
            "latencia_ms": 0,
            "abstained": False,
            "escalated": False,
        }


def comprobar_base_local(url: str) -> None:
    """La demo migra y siembra datos sintéticos: nunca contra un servidor de otra máquina."""
    entorno = os.environ.get("CRIANZAPP_ENTORNO", "").strip().lower()
    if entorno in ("staging", "produccion"):
        raise SystemExit(f"servir_demo no se ejecuta con CRIANZAPP_ENTORNO={entorno}.")
    try:
        host = urlsplit(url).hostname
    except ValueError:
        host = None
    if host not in HOSTS_LOCALES:
        raise SystemExit("La base de la demo debe estar en esta máquina (127.0.0.1, localhost o ::1).")


def crear_base(url_servidor: str) -> tuple[str, str]:
    """Crea `crianzapp_demo_prueba_<aleatorio>` con la marca. Devuelve (nombre, URL)."""
    from sqlalchemy import create_engine, pool, text

    nombre = PREFIJO + secrets.token_hex(6)
    url = urlunsplit(urlsplit(url_servidor)._replace(scheme="postgresql+psycopg"))
    motor = create_engine(url, isolation_level="AUTOCOMMIT", poolclass=pool.NullPool)
    with motor.connect() as conexion:
        conexion.execute(text(f'CREATE DATABASE "{nombre}"'))
        conexion.execute(text(f"COMMENT ON DATABASE \"{nombre}\" IS '{MARCA}'"))
    motor.dispose()
    return nombre, urlunsplit(urlsplit(url)._replace(path=f"/{nombre}"))


def asegurar_base_de_demo(url_base: str) -> None:
    """Antes de migrar o sembrar, confirma en la base misma que es la desechable de la demo."""
    from sqlalchemy import create_engine, pool, text

    motor = create_engine(url_base, poolclass=pool.NullPool)
    with motor.connect() as conexion:
        nombre, marca = conexion.execute(
            text(
                "SELECT current_database(), shobj_description(oid, 'pg_database') "
                "FROM pg_database WHERE datname = current_database()"
            )
        ).one()
    motor.dispose()
    if not nombre.startswith(PREFIJO) or marca != MARCA:
        raise SystemExit(f"La base {nombre!r} no es una base desechable de la demo: no se toca.")


def borrar_base(url_servidor: str, nombre: str) -> None:
    from sqlalchemy import create_engine, pool, text

    if not nombre.startswith(PREFIJO):
        raise SystemExit(f"{nombre!r} no es una base de demo: no se borra.")
    url = urlunsplit(urlsplit(url_servidor)._replace(scheme="postgresql+psycopg"))
    motor = create_engine(url, isolation_level="AUTOCOMMIT", poolclass=pool.NullPool)
    with motor.connect() as conexion:
        marca = conexion.execute(
            text("SELECT shobj_description(oid, 'pg_database') FROM pg_database WHERE datname = :n"), {"n": nombre}
        ).scalar_one_or_none()
        if marca == MARCA:
            conexion.execute(text(f'DROP DATABASE "{nombre}" WITH (FORCE)'))
    motor.dispose()


@dataclass
class Demo:
    app: Any
    servicio: Any  # OperadorPostgres
    operador: UUID
    nombre_base: str
    url_base: str
    archivos: tempfile.TemporaryDirectory | None = None
    mantenimiento: Any = None

    def orden(self, linea: str) -> str:
        """Una orden de la consola de operador; devuelve el texto a mostrar."""
        from sqlalchemy import text

        from crianzapp.application.authorization.inscripcion import OperacionRechazada
        from crianzapp.domain.authorization.modelo import Rol
        from crianzapp.infrastructure.db.estudio import OperadorGrants
        from crianzapp.infrastructure.db.instrumentos import programar
        from crianzapp.infrastructure.instrumentos import cargar
        from crianzapp.sinteticos.sembrado import ESTUDIO_SINTETICO

        partes = shlex.split(linea)
        if not partes:
            return ""

        def cohorte(codigo: str) -> UUID:
            with self.servicio.engine.connect() as conn:
                valor = conn.execute(text("SELECT id FROM program_cohort WHERE code = :c"), {"c": codigo}).scalar()
            if valor is None:
                raise ValueError(f"No existe la cohorte {codigo}.")
            return UUID(str(valor))

        s, op = self.servicio, self.operador
        try:
            match partes:
                case ["inscribir", email, codigo]:
                    r = s.inscribir(op, s.cuenta(email, op, ESTUDIO_SINTETICO, uuid4()), cohorte(codigo), uuid4())
                    return f"{'Inscrita' if r.creada else 'Ya estaba inscrita'}. Participante: {r.participant_id}"
                case ["trasladar", participante, codigo]:
                    hecho = s.trasladar(op, UUID(participante), cohorte(codigo), uuid4())
                    return "Trasladado." if hecho else "Ya estaba en esa cohorte."
                case ["retirar", participante]:
                    return "Retirado." if s.retirar(op, UUID(participante), uuid4()) else "Ya estaba retirado."
                case ["facilitador", email, codigo, *resto]:
                    participante = UUID(resto[0]) if resto else None
                    grant = s.asignar_facilitador(
                        op, s.cuenta(email, op, ESTUDIO_SINTETICO, uuid4()), cohorte(codigo), participante, uuid4()
                    )
                    return f"Asignado (grant {grant})."
                case ["equipo", email, codigo_rol] if self.archivos is not None:
                    rol = Rol(codigo_rol)
                    if rol not in {
                        Rol.RESEARCHER,
                        Rol.MODERATOR,
                        Rol.CONTENT_EDITOR,
                        Rol.CONTENT_REVIEWER,
                        Rol.CONTENT_PUBLISHER,
                    }:
                        return "Rol fuera de la demostración."
                    cuenta = s.cuenta(email, op, ESTUDIO_SINTETICO, uuid4())
                    estudio = ESTUDIO_SINTETICO if rol in {Rol.RESEARCHER, Rol.MODERATOR} else None
                    motor = self.mantenimiento
                    grant = OperadorGrants(motor).asignar(
                        cuenta, rol, estudio, None, None, datetime.now(UTC), None, "operations", uuid4()
                    )
                    return f"Rol asignado ({grant})."
                case ["instrumento", codigo_instrumento, codigo_cohorte] if self.archivos is not None:
                    motor = self.mantenimiento
                    ahora = datetime.now(UTC)
                    with motor.begin() as conn:
                        programar(
                            conn,
                            cohorte(codigo_cohorte),
                            cargar(codigo_instrumento),
                            "pre",
                            ahora - timedelta(minutes=5),
                            ahora + timedelta(hours=1),
                        )
                    return "Instrumento de prueba programado."
                case ["ayuda"] | ["help"]:
                    return AYUDA
            return "Orden desconocida. Escribe «ayuda»."
        except OperacionRechazada as error:
            return f"Rechazado: {error.motivo.value}"
        except ValueError as error:
            return str(error)


AYUDA = """Órdenes del operador (solo cuentas sintéticas):
  inscribir <correo> <cohorte>            p. ej. inscribir demo-1@example.com C-01
  trasladar <participante> <cohorte>
  retirar <participante>
  facilitador <correo> <cohorte> [<participante>]
  equipo <correo> <researcher|moderator|content_editor|content_reviewer|content_publisher> (modo integral)
  instrumento <código> <cohorte> (modo integral)"""


def preparar(url_servidor: str, invitaciones: int = 3, mostrar=print, integral: bool = False) -> Demo:  # type: ignore[no-untyped-def]
    """Crea la base, migra, siembra, registra al operador y devuelve la demo lista."""
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine, event, pool, text

    from crianzapp import create_app
    from crianzapp.calendario import dia_local
    from crianzapp.config import cargar_configuracion
    from crianzapp.domain.authorization.modelo import Rol
    from crianzapp.infrastructure.db import base_de_datos
    from crianzapp.infrastructure.db.estudio import OperadorGrants
    from crianzapp.infrastructure.db.identidad import IdentidadPostgres
    from crianzapp.infrastructure.db.inscripcion import OperadorPostgres
    from crianzapp.sinteticos.contenido_ejemplo import sembrar_contenido
    from crianzapp.sinteticos.muro import MuroSintetico
    from crianzapp.sinteticos.sembrado import ESTUDIO_SINTETICO, sembrar_programa
    from crianzapp.sinteticos.tablero import TableroSintetico

    comprobar_base_local(url_servidor)
    nombre, url = crear_base(url_servidor)
    asegurar_base_de_demo(url)
    anterior = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = url
    try:
        command.upgrade(Config(str(RAIZ / "alembic.ini")), "head")
    finally:
        if anterior is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = anterior
    variables = {"CRIANZAPP_ENTORNO": "pruebas", "SECRET_KEY": secrets.token_hex(32), "DATABASE_URL": url}
    archivos = tempfile.TemporaryDirectory(prefix="crianzapp-demo-archivos-") if integral else None
    if archivos is not None:
        variables["CRIANZAPP_ARCHIVOS_DIR"] = archivos.name
        variables["CRIANZAPP_TABLERO_POSTGRES"] = "true"
    configuracion = cargar_configuracion(
        variables
        | {
            "CRIANZAPP_ZONA_HORARIA": os.environ.get("CRIANZAPP_ZONA_HORARIA", ""),
        }
    )
    app = create_app(
        configuracion,
        asistente=AsistenteDemostracion() if integral else None,
        tablero=None if integral else TableroSintetico(),
        simulador=True,
        muro=None if integral else MuroSintetico(),
        muro_postgres=integral,
    )
    motor = base_de_datos(app).motor  # rol de la URL: dueño de la base desechable (mantenimiento)
    if integral:
        hoy = dia_local(datetime.now(UTC), configuracion.zona_horaria)
        sembrar_programa(motor, semanas=1, inicio=hoy - timedelta(days=2))
    else:
        sembrar_programa(motor)
    sembrar_contenido(motor)

    # El operador se registra por la API, como cualquier cuenta; su grant lo concede mantenimiento.
    cliente = app.test_client()
    csrf = cliente.get("/api/v1/auth/csrf").json["csrf_token"]
    clave = secrets.token_urlsafe(18)
    datos = {
        "email": OPERADOR,
        "password": clave,
        "invitation": IdentidadPostgres(motor).invitacion_sintetica(OPERADOR),
    }
    cliente.post("/api/v1/auth/register", json=datos, headers={"X-CSRFToken": csrf})
    correo = app.extensions["crianzapp.correo_sintetico"]
    token = correo.take(OPERADOR, "verify").split("#token=")[1]
    cliente.post("/api/v1/auth/verify", json={"token": token}, headers={"X-CSRFToken": csrf})
    with motor.connect() as conn:
        operador = conn.execute(text("SELECT study_account_id(:e)"), {"e": OPERADOR}).scalar_one()
    OperadorGrants(motor).asignar(
        operador, Rol.STUDY_OPERATOR, ESTUDIO_SINTETICO, None, None, datetime.now(UTC), None, "operations", uuid4()
    )

    # Las órdenes del operador corren con crianzapp_operador si el servidor tiene ese rol.
    servicio_motor = create_engine(url, poolclass=pool.NullPool)
    with servicio_motor.connect() as conn:
        con_rol = conn.execute(text("SELECT 1 FROM pg_roles WHERE rolname = 'crianzapp_operador'")).scalar()
    if con_rol:

        @event.listens_for(servicio_motor, "connect")
        def como_operador(raw, _record):  # type: ignore[no-untyped-def]
            with raw.cursor() as cursor:
                cursor.execute("SET ROLE crianzapp_operador")
            raw.commit()

    enviar_original = correo.send

    def enviar_y_mostrar(email: str, purpose: str, token: str) -> None:
        enviar_original(email, purpose, token)
        ruta = "/verificar-correo" if purpose == "verify" else "/restablecer-clave"
        mostrar(f"\n[buzón sintético] {purpose} para {email}: {{origen}}{ruta}#token={token}\n")

    object.__setattr__(correo, "send", enviar_y_mostrar)
    mostrar(f"\nBase desechable: {nombre}\nInvitaciones sintéticas (válidas 1 hora):")
    for numero in range(1, invitaciones + 1):
        email = f"demo-{numero}@example.com"
        mostrar(f"  {email}  código: {IdentidadPostgres(motor).invitacion_sintetica(email)}")
    mantenimiento = None
    if integral:
        mantenimiento = create_engine(url, poolclass=pool.NullPool)
        with mantenimiento.connect() as conn:
            con_app = conn.execute(text("SELECT 1 FROM pg_roles WHERE rolname = 'crianzapp_app'")).scalar()
        if not con_rol or not con_app:
            mantenimiento.dispose()
            servicio_motor.dispose()
            motor.dispose()
            borrar_base(url_servidor, nombre)
            if archivos is not None:
                archivos.cleanup()
            raise SystemExit("La demo integral requiere los roles PostgreSQL crianzapp_app y crianzapp_operador.")

        @event.listens_for(motor, "connect")
        def como_app(raw, _record):  # type: ignore[no-untyped-def]
            with raw.cursor() as cursor:
                cursor.execute("SET ROLE crianzapp_app")
            raw.commit()

        motor.dispose()
    return Demo(app, OperadorPostgres(servicio_motor), operador, nombre, url, archivos, mantenimiento)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Servidor local de demo con datos sintéticos.")
    parser.add_argument("--servidor", required=True, help="URL de un PostgreSQL local (p. ej. …/postgres).")
    parser.add_argument("--puerto", type=int, default=5000)
    parser.add_argument("--invitaciones", type=int, default=3)
    parser.add_argument("--integral", action="store_true", help="Usa persistencia del estudio y asistente simulado.")
    parser.add_argument("--conservar", action="store_true", help="No borrar la base al salir.")
    args = parser.parse_args(argv)
    comprobar_base_local(args.servidor)

    origen = f"http://127.0.0.1:{args.puerto}"
    if args.integral and args.conservar:
        parser.error("La demostración integral usa un volumen temporal. Exporta un respaldo antes de terminar.")
    demo = preparar(
        args.servidor, args.invitaciones, lambda m: print(m.replace("{origen}", origen), flush=True), args.integral
    )

    def consola() -> None:
        print("\n" + AYUDA + "\n", flush=True)
        for linea in sys.stdin:
            print(demo.orden(linea), flush=True)

    threading.Thread(target=consola, daemon=True).start()
    print(f"\nAbre {origen}/registro\n", flush=True)
    try:
        demo.app.run(host="127.0.0.1", port=args.puerto, debug=False, use_reloader=False)
    finally:
        if not args.conservar:
            borrar_base(args.servidor, demo.nombre_base)
        if demo.archivos is not None:
            demo.archivos.cleanup()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
