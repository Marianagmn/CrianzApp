"""Bases de datos desechables para las pruebas de persistencia.

Las pruebas de tests/db crean y borran tablas y hacen `alembic downgrade base`.
Para que eso nunca toque una base que importe:

1. CRIANZAPP_PRUEBAS_DATABASE_URL apunta a un *servidor* de pruebas local
   (127.0.0.1, ::1 o localhost), con credenciales propias: no puede ser igual a
   DATABASE_URL ni usarse si CRIANZAPP_ENTORNO es staging o produccion.
2. Cada ejecución crea su propia base, `crianzapp_prueba_<aleatorio>`, marcada
   con un comentario. Todo lo destructivo ocurre solo ahí.
3. Antes de una operación destructiva y antes de borrar la base, se comprueba en
   la base misma que es desechable (nombre y marca). Si no, se detiene.
"""

from __future__ import annotations

import ipaddress
import secrets
from collections.abc import Mapping
from urllib.parse import urlsplit, urlunsplit

from sqlalchemy import Connection, create_engine, pool, text

PREFIJO = "crianzapp_prueba_"
MARCA = "crianzapp: base desechable de pruebas"
ESQUEMAS = {"postgresql", "postgresql+psycopg"}
ENTORNOS_REALES = {"staging", "produccion"}


class BaseNoDesechable(Exception):
    """La configuración o la base no son de pruebas: no se hace nada destructivo."""


def validar_servidor_de_pruebas(url: str, entorno: Mapping[str, str]) -> str:
    """Devuelve la URL normalizada (psycopg 3) o lanza BaseNoDesechable sin mostrar secretos."""
    partes = urlsplit(url)
    if partes.scheme not in ESQUEMAS:
        raise BaseNoDesechable("CRIANZAPP_PRUEBAS_DATABASE_URL debe ser postgresql://…")
    if entorno.get("CRIANZAPP_ENTORNO", "").strip() in ENTORNOS_REALES:
        raise BaseNoDesechable("No se corren pruebas destructivas con CRIANZAPP_ENTORNO=staging o produccion.")
    if url == entorno.get("DATABASE_URL"):
        raise BaseNoDesechable("CRIANZAPP_PRUEBAS_DATABASE_URL no puede ser la misma DATABASE_URL de la aplicación.")
    if not _es_local(partes.hostname):
        raise BaseNoDesechable("El servidor de pruebas debe ser local (127.0.0.1, ::1 o localhost).")
    return urlunsplit(partes._replace(scheme="postgresql+psycopg"))


def crear_base_desechable(url_servidor: str) -> tuple[str, str]:
    """Crea una base nueva y marcada. Devuelve (nombre, URL de la base)."""
    nombre = PREFIJO + secrets.token_hex(6)  # generado aquí: no viene de ninguna entrada
    motor = create_engine(url_servidor, isolation_level="AUTOCOMMIT", poolclass=pool.NullPool)
    with motor.connect() as conexion:
        conexion.execute(text(f'CREATE DATABASE "{nombre}"'))
        conexion.execute(text(f"COMMENT ON DATABASE \"{nombre}\" IS '{MARCA}'"))
    motor.dispose()
    return nombre, urlunsplit(urlsplit(url_servidor)._replace(path=f"/{nombre}"))


def asegurar_desechable(conexion: Connection) -> None:
    """Se llama dentro de la base antes de una operación destructiva."""
    nombre, marca = conexion.execute(
        text(
            "SELECT current_database(), shobj_description(oid, 'pg_database') "
            "FROM pg_database WHERE datname = current_database()"
        )
    ).one()
    if not nombre.startswith(PREFIJO) or marca != MARCA:
        raise BaseNoDesechable(f"La base {nombre!r} no es una base desechable de pruebas: no se toca.")


def borrar_base_desechable(url_servidor: str, nombre: str) -> None:
    if not nombre.startswith(PREFIJO):
        raise BaseNoDesechable(f"{nombre!r} no es una base desechable de pruebas: no se borra.")
    motor = create_engine(url_servidor, isolation_level="AUTOCOMMIT", poolclass=pool.NullPool)
    with motor.connect() as conexion:
        marca = conexion.execute(
            text("SELECT shobj_description(oid, 'pg_database') FROM pg_database WHERE datname = :n"), {"n": nombre}
        ).scalar_one_or_none()
        if marca != MARCA:
            raise BaseNoDesechable(f"{nombre!r} no tiene la marca de base desechable: no se borra.")
        conexion.execute(text(f'DROP DATABASE "{nombre}" WITH (FORCE)'))
    motor.dispose()


def _es_local(host: str | None) -> bool:
    if host in (None, "", "localhost"):
        return host == "localhost"
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False
