"""Flujo editorial (RF-17) y recursos subidos (S5).

- `content_version`: estado `aprobada`, autor, fechas y nota de revisión. Un disparador hace
  cumplir en la base lo mismo que el dominio: solo se editan borradores, solo se admiten las
  transiciones del flujo y nada se borra. Sigue habiendo una sola versión publicada por ítem.
- `content_transition`: historial de cada transición (quién, con qué rol, cuándo), sin datos
  de participantes.
- `content_asset`: metadatos de los archivos subidos (tipo detectado, tamaño, SHA-256, clave
  aleatoria del almacén). El contenido vive fuera de la base y de la raíz web.

La app gana escritura editorial acotada por columnas; la autorización por rol y la separación
de funciones se comprueban en la aplicación dentro de la misma transacción.
"""

from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        DO $$
        DECLARE c record;
        BEGIN
          FOR c IN SELECT conname FROM pg_constraint
                   WHERE conrelid = 'public.content_version'::regclass AND contype = 'c'
                     AND pg_get_constraintdef(oid) LIKE '%en_revision%'
          LOOP
            EXECUTE format('ALTER TABLE public.content_version DROP CONSTRAINT %I', c.conname);
          END LOOP;
        END $$
        """)
    op.execute("""
        ALTER TABLE content_version
          ADD CONSTRAINT content_version_estado
            CHECK (status IN ('borrador', 'en_revision', 'aprobada', 'publicada', 'retirada')),
          ADD COLUMN author_id uuid REFERENCES identity_account (id),
          ADD COLUMN created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
          ADD COLUMN updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
          ADD COLUMN review_note varchar(500)
        """)
    op.execute("""
        CREATE FUNCTION content_version_reglas() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
        BEGIN
          IF TG_OP = 'DELETE' THEN
            RAISE EXCEPTION 'crianzapp:version_no_se_borra';
          END IF;
          IF OLD.status <> 'borrador' AND (
               NEW.title, NEW.description, NEW.minutes, NEW.blocks, NEW.item_id, NEW.number, NEW.author_id
             ) IS DISTINCT FROM (
               OLD.title, OLD.description, OLD.minutes, OLD.blocks, OLD.item_id, OLD.number, OLD.author_id
             ) THEN
            RAISE EXCEPTION 'crianzapp:version_inmutable';
          END IF;
          IF NEW.status <> OLD.status AND (OLD.status, NEW.status) NOT IN (
               ('borrador', 'en_revision'), ('en_revision', 'borrador'), ('en_revision', 'aprobada'),
               ('aprobada', 'publicada'), ('publicada', 'retirada')
             ) THEN
            RAISE EXCEPTION 'crianzapp:transicion_invalida';
          END IF;
          IF OLD.status = 'publicada' AND NEW.published_at IS DISTINCT FROM OLD.published_at THEN
            RAISE EXCEPTION 'crianzapp:version_inmutable';
          END IF;
          RETURN NEW;
        END $$
        """)
    op.execute("""
        CREATE TRIGGER content_version_reglas BEFORE UPDATE OR DELETE ON content_version
        FOR EACH ROW EXECUTE FUNCTION content_version_reglas()
        """)
    op.execute("REVOKE ALL ON FUNCTION content_version_reglas() FROM PUBLIC")
    op.execute("""
        CREATE TABLE content_transition (
            id uuid PRIMARY KEY,
            version_id uuid NOT NULL REFERENCES content_version (id),
            action text NOT NULL CHECK (action IN ('crear', 'enviar', 'solicitar_cambios', 'aprobar',
                                                   'publicar', 'retirar', 'retiro_por_nueva_version')),
            from_status text,
            to_status text NOT NULL,
            actor_id uuid NOT NULL REFERENCES identity_account (id),
            effective_role varchar(24) NOT NULL,
            note varchar(500),
            occurred_at timestamptz NOT NULL DEFAULT clock_timestamp()
        )
        """)
    op.execute("CREATE INDEX ix_transition_version ON content_transition (version_id, occurred_at)")
    op.execute("""
        CREATE TABLE content_asset (
            id uuid PRIMARY KEY,
            storage_key char(32) NOT NULL UNIQUE CHECK (storage_key ~ '^[0-9a-f]{32}$'),
            sha256 char(64) NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),
            media_type text NOT NULL CHECK (media_type IN ('image/png', 'image/jpeg', 'image/webp', 'application/pdf')),
            size_bytes integer NOT NULL CHECK (size_bytes BETWEEN 1 AND 10485760),
            display_name varchar(120) NOT NULL,
            uploaded_by uuid NOT NULL REFERENCES identity_account (id),
            uploaded_at timestamptz NOT NULL DEFAULT clock_timestamp()
        )
        """)
    op.execute("""
        DO $$
        BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'crianzapp_app') THEN
            REVOKE ALL ON content_transition, content_asset FROM crianzapp_app;
            GRANT INSERT ON content_item TO crianzapp_app;
            GRANT INSERT ON content_version TO crianzapp_app;
            GRANT UPDATE (status, title, description, minutes, blocks, published_at, updated_at, review_note)
              ON content_version TO crianzapp_app;
            GRANT SELECT, INSERT ON content_transition, content_asset TO crianzapp_app;
          END IF;
        END $$
        """)


def downgrade() -> None:
    op.execute("DROP TABLE content_asset, content_transition")
    op.execute("DROP TRIGGER content_version_reglas ON content_version")
    op.execute("DROP FUNCTION content_version_reglas()")
    op.execute("""
        DO $$
        BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'crianzapp_app') THEN
            REVOKE INSERT ON content_item FROM crianzapp_app;
            REVOKE INSERT, UPDATE ON content_version FROM crianzapp_app;
          END IF;
        END $$
        """)
    op.execute("UPDATE content_version SET status = 'en_revision' WHERE status = 'aprobada'")
    op.execute("""
        ALTER TABLE content_version
          DROP CONSTRAINT content_version_estado,
          DROP COLUMN review_note,
          DROP COLUMN updated_at,
          DROP COLUMN created_at,
          DROP COLUMN author_id,
          ADD CHECK (status IN ('borrador', 'en_revision', 'publicada', 'retirada'))
        """)
