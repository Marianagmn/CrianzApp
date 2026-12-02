"""Entorno de Alembic: URL validada desde DATABASE_URL y un solo proceso migrando a la vez."""

from __future__ import annotations

import logging
import os
import time

from alembic import context
from sqlalchemy import Connection, create_engine, pool, text

from crianzapp.config import cargar_url_base_de_datos
from crianzapp.infrastructure.db import Base

# Los modelos se importan aquí a medida que existan, para que autogenerate los vea.
target_metadata = Base.metadata

# Número fijo para el bloqueo consultivo: si dos procesos (p. ej. dos réplicas al
# arrancar) intentan migrar, el segundo espera a que termine el primero.
BLOQUEO_MIGRACIONES = 7_260_219_001
# Cuánto espera como máximo ese segundo proceso antes de rendirse con un error claro.
ESPERA_MAXIMA_S = int(os.environ.get("CRIANZAPP_MIGRACIONES_ESPERA_S", "120"))

log = logging.getLogger("alembic.env")


def _migrar_sin_conexion() -> None:
    """`alembic upgrade head --sql`: genera el SQL sin conectarse."""
    context.configure(url=cargar_url_base_de_datos(), target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def _tomar_bloqueo(conexion: Connection) -> None:
    limite = time.monotonic() + ESPERA_MAXIMA_S
    while not conexion.execute(text("SELECT pg_try_advisory_lock(:id)"), {"id": BLOQUEO_MIGRACIONES}).scalar_one():
        conexion.commit()
        if time.monotonic() >= limite:
            raise RuntimeError(
                f"Otra migración sigue en curso después de {ESPERA_MAXIMA_S} s. "
                "Reintenta cuando termine (CRIANZAPP_MIGRACIONES_ESPERA_S ajusta la espera)."
            )
        time.sleep(1)
    conexion.commit()


def _soltar_bloqueo(conexion: Connection) -> None:
    # Si esto falla (p. ej. se cortó la conexión), no debe tapar el error original:
    # el bloqueo es de sesión y PostgreSQL lo libera al cerrarse la conexión.
    try:
        conexion.rollback()
        conexion.execute(text("SELECT pg_advisory_unlock(:id)"), {"id": BLOQUEO_MIGRACIONES})
        conexion.commit()
    except Exception as error:
        aviso = "No se pudo liberar el bloqueo de migraciones (%s); se libera al cerrar la conexión"
        log.warning(aviso, type(error).__name__)


def _migrar_con_conexion() -> None:
    motor = create_engine(cargar_url_base_de_datos(), poolclass=pool.NullPool, hide_parameters=True)
    try:
        with motor.connect() as conexion:
            _tomar_bloqueo(conexion)
            try:
                context.configure(connection=conexion, target_metadata=target_metadata)
                with context.begin_transaction():  # si una migración falla, rollback de todo
                    context.run_migrations()
            finally:
                _soltar_bloqueo(conexion)
    finally:
        motor.dispose()


if context.is_offline_mode():
    _migrar_sin_conexion()
else:
    _migrar_con_conexion()
