"""Persistencia en PostgreSQL 16 con SQLAlchemy 2 y psycopg 3.

- Un motor (pool de conexiones) por aplicación, creado por `create_app`.
  Crearlo no abre conexiones: la primera se abre cuando alguien la pide.
- Una sesión por petición (`sesion()`), guardada en `flask.g`. Al terminar
  la petición se cierra; si la petición falló, antes se hace rollback.
- El esquema solo cambia con migraciones de Alembic (`migrations/`), nunca
  con `Base.metadata.create_all()`.
- Las capas `domain` y `application` no importan este módulo: usan puertos.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import cast

from alembic.script import ScriptDirectory
from flask import Flask, current_app, g
from sqlalchemy import Engine, MetaData, create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from crianzapp.presentation.salud import agregar_comprobacion

CLAVE_EXTENSION = "crianzapp.base_de_datos"
# Migraciones del repositorio (o de /app en la imagen): src/crianzapp/infrastructure/db → raíz.
DIRECTORIO_MIGRACIONES = Path(__file__).resolve().parents[4] / "migrations"
_CLAVE_SESION = "crianzapp_sesion_bd"

# Tiempos de espera (segundos o milisegundos, según el parámetro de PostgreSQL).
TIEMPO_CONEXION_S = 5  # abrir una conexión
TIEMPO_POOL_S = 10  # esperar una conexión libre del pool
TIEMPO_CONSULTA_MS = 15_000  # ninguna consulta de la app debería tardar más (límite contra abusos)

# Nombres estables para índices y restricciones: Alembic los necesita para
# poder generar migraciones que se puedan revertir.
CONVENCION_NOMBRES = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

log = logging.getLogger(__name__)


class Base(DeclarativeBase):
    """Base de los modelos ORM. Los modelos llegan con sus funcionalidades (S3 en adelante)."""

    metadata = MetaData(naming_convention=CONVENCION_NOMBRES)


def crear_motor(url: str) -> Engine:
    return create_engine(
        url,
        pool_pre_ping=True,  # descarta conexiones muertas antes de usarlas
        pool_size=5,
        max_overflow=5,
        pool_timeout=TIEMPO_POOL_S,
        pool_recycle=1800,
        hide_parameters=True,  # los valores de las consultas no salen en logs ni excepciones
        connect_args={
            "connect_timeout": TIEMPO_CONEXION_S,
            "application_name": "crianzapp",
            "options": f"-c statement_timeout={TIEMPO_CONSULTA_MS}",
        },
    )


def revision_esperada(directorio: Path = DIRECTORIO_MIGRACIONES) -> str | None:
    """La última migración del código: la que el esquema debe tener para que la app funcione."""
    try:
        return ScriptDirectory(str(directorio)).get_current_head()
    except Exception:
        log.exception("No se encontraron las migraciones en %s", directorio)
        return None


class BaseDeDatos:
    def __init__(self, motor: Engine, revision: str | None = None) -> None:
        self.motor = motor
        self.fabrica_sesiones = sessionmaker(motor, expire_on_commit=False)
        self.revision = revision

    def comprobar(self) -> bool:
        """True si PostgreSQL responde a una consulta técnica inocua."""
        try:
            with self.motor.connect() as conexion:
                conexion.execute(text("SELECT 1"))
        except SQLAlchemyError as error:
            # Solo el tipo de error: el mensaje del controlador puede incluir el host.
            log.warning("La base de datos no responde (%s)", type(error).__name__)
            return False
        return True

    def comprobar_esquema(self) -> bool:
        """True si la base tiene aplicada la última migración del código."""
        if self.revision is None:
            return False
        try:
            with self.motor.connect() as conexion:
                aplicada = conexion.execute(text("SELECT version_num FROM alembic_version")).scalar_one_or_none()
        except SQLAlchemyError as error:
            log.warning("No se pudo leer la versión del esquema (%s)", type(error).__name__)
            return False
        if aplicada != self.revision:
            log.warning("El esquema está en %s y el código espera %s", aplicada, self.revision)
            return False
        return True


def registrar(app: Flask, url: str) -> BaseDeDatos:
    base = BaseDeDatos(crear_motor(url), revision_esperada())
    app.extensions[CLAVE_EXTENSION] = base
    app.teardown_appcontext(_cerrar_sesion)
    agregar_comprobacion(app, "base_de_datos", base.comprobar)
    # La app no arranca a servir con un esquema viejo o sin migrar (p. ej. migraciones pendientes).
    agregar_comprobacion(app, "esquema", base.comprobar_esquema)
    return base


def base_de_datos(app: Flask | None = None) -> BaseDeDatos:
    return cast(BaseDeDatos, (app or current_app).extensions[CLAVE_EXTENSION])


def sesion() -> Session:
    """La sesión de la petición actual; se crea la primera vez que se pide."""
    if _CLAVE_SESION not in g:
        setattr(g, _CLAVE_SESION, base_de_datos().fabrica_sesiones())
    return cast(Session, getattr(g, _CLAVE_SESION))


def _cerrar_sesion(error: BaseException | None) -> None:
    actual: Session | None = g.pop(_CLAVE_SESION, None)
    if actual is None:
        return
    if error is not None:
        actual.rollback()
    actual.close()  # devuelve la conexión al pool; lo no confirmado se descarta
