"""Comprueba PostgreSQL y el rol antes de ejecutar Alembic en el servicio de migraciones."""

from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from crianzapp.config import ConfiguracionInvalida, cargar_url_base_de_datos
from crianzapp.infrastructure.db import crear_motor


def main() -> int:
    try:
        motor = crear_motor(cargar_url_base_de_datos())
        try:
            with motor.connect() as conn:
                rol, version = conn.execute(text("SELECT current_user, current_setting('server_version_num')")).one()
        finally:
            motor.dispose()
        if rol != "crianzapp_migraciones" or int(version) // 10_000 != 16:
            print("Se requiere PostgreSQL 16 y el rol crianzapp_migraciones.")
            return 2
        command.upgrade(Config("alembic.ini"), "head")
    except (SQLAlchemyError, ConfiguracionInvalida) as error:
        print(f"No se aplicaron las migraciones. Tipo de error: {type(error).__name__}.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
