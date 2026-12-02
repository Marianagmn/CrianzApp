"""Línea base del esquema (S2).

Revisión: 0001
Anterior: ninguna
Fecha: 2026-12-01

No crea tablas: en S2 la aplicación todavía no guarda datos de negocio
(usuarios, consentimientos y roles llegan en S3 y S4, cada uno con su
migración). Esta revisión fija el punto de partida del historial: después
de `alembic upgrade head`, la base queda marcada en 0001 y todas las
migraciones siguientes cuelgan de aquí. Revertirla deja la base vacía.

Permisos: el rol de la aplicación (crianzapp_app) solo puede LEER
alembic_version, para que /health/ready compare la versión del esquema.
Nunca puede cambiarla. Cada tabla de negocio concederá en su propia
migración solo los permisos que necesite (ver docs/seguridad/permisos-bd.md).
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # El rol solo existe donde se creó (docker/postgres/initdb); en otras bases no se hace nada.
    op.execute(
        """
        DO $$
        BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'crianzapp_app') THEN
            REVOKE ALL ON TABLE alembic_version FROM crianzapp_app;
            GRANT SELECT ON TABLE alembic_version TO crianzapp_app;
          END IF;
        END
        $$
        """
    )


def downgrade() -> None:
    pass
