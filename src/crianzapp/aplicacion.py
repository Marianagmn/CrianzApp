"""Composición de la aplicación: configuración, infraestructura y capas web.

Es el único lugar que lee la configuración y conecta las piezas. Arranque:

    flask --app src/crianzapp run                     # desarrollo
    gunicorn --chdir src "crianzapp:create_app()"     # contenedor (ver Dockerfile)
"""

from __future__ import annotations

import mimetypes
from typing import cast

import click
from flask import Flask

from crianzapp.application.identity.cuentas import Identidad
from crianzapp.application.privacy.consentimiento import Consentimiento
from crianzapp.config import Configuracion, Entorno, cargar_configuracion
from crianzapp.infrastructure.credenciales import Argon2id, CorreoSintetico
from crianzapp.infrastructure.db import registrar as registrar_base_de_datos
from crianzapp.infrastructure.db.consentimiento import ConsentimientosPostgres
from crianzapp.infrastructure.db.identidad import IdentidadPostgres
from crianzapp.presentation import registrar as registrar_presentacion
from crianzapp.presentation.auth import registrar as registrar_identidad
from crianzapp.presentation.salud import registrar as registrar_salud
from crianzapp.presentation.seguridad import registrar as registrar_seguridad
from crianzapp.presentation.trazabilidad import registrar as registrar_trazabilidad

CLAVE_CONFIGURACION = "crianzapp.configuracion"

# Las imágenes slim no traen /etc/mime.types: sin esto, la fuente se serviría como
# application/octet-stream. Se registra aquí para no depender del sistema.
mimetypes.add_type("font/woff2", ".woff2")


def create_app(configuracion: Configuracion | None = None) -> Flask:
    """Crea una aplicación nueva. Sin argumento, lee y valida las variables de entorno.

    Cada llamada devuelve una instancia independiente: no hay estado global
    entre aplicaciones, así que las pruebas pueden crear varias.
    """
    configuracion = configuracion or cargar_configuracion()

    # El nombre del paquete hace que Flask use crianzapp/templates y crianzapp/static.
    app = Flask("crianzapp")
    app.config.update(configuracion.para_flask())
    app.extensions[CLAVE_CONFIGURACION] = configuracion

    registrar_salud(app)
    registrar_trazabilidad(app)
    registrar_seguridad(app, configuracion)  # cabeceras, CSP, CSRF
    base = registrar_base_de_datos(app, configuracion.database_url)
    cuentas = IdentidadPostgres(base.motor)
    synthetic = configuracion.entorno is Entorno.PRUEBAS
    correo = CorreoSintetico("http://localhost") if synthetic else None
    if correo is not None:
        app.extensions["crianzapp.correo_sintetico"] = correo
    identidad = Identidad(cuentas, Argon2id(), correo, configuracion.sesion_absoluta)
    consentimiento = Consentimiento(ConsentimientosPostgres(base.motor), synthetic=synthetic)
    registrar_identidad(
        app,
        identidad,
        cuentas,
        consentimiento,
        configuracion.sesion_inactividad,
        configuracion.limite_ip,
        configuracion.intentos_progresivos,
    )
    registrar_presentacion(app)  # capa de presentación (Mariana)
    _registrar_comandos(app)
    return app


def configuracion_de(app: Flask) -> Configuracion:
    return cast(Configuracion, app.extensions[CLAVE_CONFIGURACION])


def _registrar_comandos(app: Flask) -> None:
    @app.cli.command("verificar")
    def verificar() -> None:
        """Muestra el entorno y la base configurada (sin credenciales) y si la app está lista."""
        from crianzapp.presentation.salud import comprobar_dependencias

        configuracion = configuracion_de(app)
        click.echo(f"Entorno: {configuracion.entorno.value}")
        click.echo(f"Base de datos: {configuracion.database_url_sin_credenciales}")
        fallidas = comprobar_dependencias(app)
        if fallidas:
            raise click.ClickException("No está lista: " + ", ".join(fallidas))
        click.echo("Lista.")
