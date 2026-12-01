"""Línea base del esquema (S2).

Revisión: 0001
Anterior: ninguna
Fecha: 2026-12-01

No crea tablas: en S2 la aplicación todavía no guarda datos de negocio
(usuarios, consentimientos y roles llegan en S3 y S4, cada uno con su
migración). Esta revisión fija el punto de partida del historial: después
de `alembic upgrade head`, la base queda marcada en 0001 y todas las
migraciones siguientes cuelgan de aquí. Revertirla deja la base vacía.
"""

from collections.abc import Sequence

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
