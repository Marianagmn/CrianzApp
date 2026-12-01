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

from crianzapp.config import Configuracion, cargar_configuracion
from crianzapp.infrastructure.db import registrar as registrar_base_de_datos
from crianzapp.presentation import registrar as registrar_presentacion
from crianzapp.presentation.salud import registrar as registrar_salud
from crianzapp.presentation.seguridad import registrar as registrar_seguridad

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
    registrar_seguridad(app, configuracion)  # cabeceras, CSP, CSRF
    registrar_base_de_datos(app, configuracion.database_url)  # no conecta todavía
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
