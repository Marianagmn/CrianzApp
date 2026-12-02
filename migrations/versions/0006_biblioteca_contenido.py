"""Biblioteca de micro-módulos: ítems, versiones y marcas de completado (S5, RC-05, RC-06).

- content_item: un micro-módulo estable (slug) de un principio TBRI.
- content_version: versiones numeradas; los bloques por formato van en JSONB
  (validados en domain/content). Una sola versión publicada por ítem.
- content_completion: «marcar como completado» del cuidador, por cuenta
  (finalidad de servicio: ver su propio avance). Exportarlo al estudio pasa
  por el vínculo seudónimo y el consentimiento de investigación (S7–S8).

La app lee el catálogo e inserta marcas; no edita contenido. Las transiciones
editoriales (RF-17) y sus permisos llegan con el flujo de Julián.
"""

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE content_item (
            id uuid PRIMARY KEY,
            slug text NOT NULL UNIQUE CHECK (slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$' AND length(slug) <= 80),
            principle text NOT NULL CHECK (principle IN ('conexion', 'empoderamiento', 'correccion')),
            position integer NOT NULL DEFAULT 0
        )
        """)
    op.execute("""
        CREATE TABLE content_version (
            id uuid PRIMARY KEY,
            item_id uuid NOT NULL REFERENCES content_item(id),
            number integer NOT NULL CHECK (number >= 1),
            status text NOT NULL CHECK (status IN ('borrador', 'en_revision', 'publicada', 'retirada')),
            title varchar(120) NOT NULL,
            description varchar(300) NOT NULL,
            minutes integer NOT NULL CHECK (minutes BETWEEN 1 AND 60),
            blocks jsonb NOT NULL CHECK (jsonb_typeof(blocks) = 'array' AND octet_length(blocks::text) <= 262144),
            published_at timestamptz,
            UNIQUE (item_id, number),
            CHECK ((status = 'publicada') = (published_at IS NOT NULL) OR status = 'retirada')
        )
        """)
    op.execute(
        "CREATE UNIQUE INDEX ux_content_version_publicada ON content_version (item_id) WHERE status = 'publicada'"
    )
    op.execute("""
        CREATE TABLE content_completion (
            account_id uuid NOT NULL REFERENCES identity_account(id) ON DELETE CASCADE,
            item_id uuid NOT NULL REFERENCES content_item(id),
            version_id uuid NOT NULL REFERENCES content_version(id),
            completed_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (account_id, item_id)
        )
        """)
    op.execute("""
        DO $$
        BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'crianzapp_app') THEN
            REVOKE ALL ON content_item, content_version, content_completion FROM crianzapp_app;
            GRANT SELECT ON content_item, content_version TO crianzapp_app;
            GRANT SELECT, INSERT ON content_completion TO crianzapp_app;
          END IF;
        END $$
        """)


def downgrade() -> None:
    op.execute("DROP TABLE content_completion, content_version, content_item")
