"""Catálogo del programa: cohortes y sesiones semanales (S4, RF-05).

Mariana define los modelos; los UUID de estudio y cohorte son las mismas
referencias de integración que usa la autorización de Julián (0003). No se
agrega una llave foránea desde study_participant: esas filas ya existen con
cohortes que todavía no están en el catálogo (pruebas de S4). Vincularlas con
una FK validada queda como decisión conjunta (docs/datos/diccionario.md).

Solo las migraciones y el sembrado de datos sintéticos (rol de migraciones)
escriben aquí: la app solo lee.
"""

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE program_cohort (
            id uuid PRIMARY KEY,
            study_id uuid NOT NULL,
            code text NOT NULL UNIQUE CHECK (code ~ '^[A-Z]-[0-9]{2}$'),
            starts_on date NOT NULL,
            weeks integer NOT NULL CHECK (weeks BETWEEN 1 AND 52),
            UNIQUE (id, study_id)
        )
        """)
    op.execute("""
        CREATE TABLE program_session (
            id uuid PRIMARY KEY,
            cohort_id uuid NOT NULL REFERENCES program_cohort(id) ON DELETE CASCADE,
            number integer NOT NULL CHECK (number BETWEEN 1 AND 52),
            scheduled_on date NOT NULL,
            principle text NOT NULL CHECK (principle IN ('conexion', 'empoderamiento', 'correccion')),
            published boolean NOT NULL DEFAULT true,
            UNIQUE (cohort_id, number)
        )
        """)
    op.execute("CREATE INDEX ix_program_cohort_study ON program_cohort (study_id)")
    op.execute("""
        DO $$
        BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'crianzapp_app') THEN
            REVOKE ALL ON program_cohort, program_session FROM crianzapp_app;
            GRANT SELECT ON program_cohort, program_session TO crianzapp_app;
          END IF;
        END $$
        """)


def downgrade() -> None:
    op.execute("DROP TABLE program_session, program_cohort")
