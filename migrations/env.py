"""Entorno de Alembic: URL validada desde DATABASE_URL y un solo proceso migrando a la vez."""

from __future__ import annotations

from alembic import context
from sqlalchemy import create_engine, pool, text

from crianzapp.config import cargar_url_base_de_datos
from crianzapp.infrastructure.db import Base

# Los modelos se importan aquí a medida que existan, para que autogenerate los vea.
target_metadata = Base.metadata

# Número fijo para pg_advisory_lock: si dos procesos (p. ej. dos réplicas al
# arrancar) intentan migrar, el segundo espera a que termine el primero.
BLOQUEO_MIGRACIONES = 7_260_219_001


def _migrar_sin_conexion() -> None:
    """`alembic upgrade head --sql`: genera el SQL sin conectarse."""
    context.configure(url=cargar_url_base_de_datos(), target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def _migrar_con_conexion() -> None:
    motor = create_engine(cargar_url_base_de_datos(), poolclass=pool.NullPool, hide_parameters=True)
    with motor.connect() as conexion:
        conexion.execute(text("SELECT pg_advisory_lock(:id)"), {"id": BLOQUEO_MIGRACIONES})
        conexion.commit()
        try:
            context.configure(connection=conexion, target_metadata=target_metadata)
            with context.begin_transaction():
                context.run_migrations()
        finally:
            conexion.execute(text("SELECT pg_advisory_unlock(:id)"), {"id": BLOQUEO_MIGRACIONES})
            conexion.commit()
    motor.dispose()


if context.is_offline_mode():
    _migrar_sin_conexion()
else:
    _migrar_con_conexion()
