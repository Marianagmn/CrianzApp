"""Captura inmutable del texto publicado para una versión de consentimiento."""

from alembic import op

revision = "0002a"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE consent_version
          ADD COLUMN content text, ADD COLUMN content_sha256 text,
          ADD COLUMN language text NOT NULL DEFAULT 'es',
          ADD COLUMN published_at timestamptz,
          ADD COLUMN evidence_legacy boolean NOT NULL DEFAULT false,
          ADD CONSTRAINT ck_consent_version_language CHECK (language ~ '^[a-z]{2,3}(-[A-Za-z0-9]{2,8})*$'),
          ADD CONSTRAINT ck_consent_version_content CHECK (octet_length(content) BETWEEN 1 AND 65536);
        UPDATE consent_version
          SET content = text_ref, content_sha256 = encode(sha256(convert_to(text_ref, 'UTF8')), 'hex'),
              evidence_legacy = true;
        ALTER TABLE consent_version
          ALTER COLUMN content SET NOT NULL, ALTER COLUMN content_sha256 SET NOT NULL;
        """)
    op.execute("""
        CREATE FUNCTION consent_lock_catalog_write() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog AS $$
        BEGIN
          PERFORM pg_advisory_xact_lock(1395866627, 1);
          IF TG_OP = 'TRUNCATE' THEN
            RAISE EXCEPTION 'El catálogo conserva las versiones publicadas';
          END IF;
          RETURN NULL;
        END
        $$;
        CREATE TRIGGER consent_catalog_order
          BEFORE INSERT OR UPDATE OR DELETE OR TRUNCATE ON consent_version
          FOR EACH STATEMENT EXECUTE FUNCTION consent_lock_catalog_write();
        """)
    op.execute("""
        CREATE FUNCTION consent_guard_version() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog AS $$
        BEGIN
          IF TG_OP = 'INSERT' THEN
            IF NEW.evidence_legacy OR btrim(NEW.content) = '' OR btrim(NEW.text_ref) = '' THEN
              RAISE EXCEPTION 'Una versión nueva requiere contenido y referencia';
            END IF;
            NEW.content_sha256 := encode(sha256(convert_to(NEW.content, 'UTF8')), 'hex');
            NEW.published_at := clock_timestamp();
            RETURN NEW;
          END IF;
          IF TG_OP = 'DELETE' THEN
            RAISE EXCEPTION 'El catálogo conserva las versiones publicadas';
          END IF;
          IF (NEW.purpose, NEW.version, NEW.text_ref, NEW.draft, NEW.content, NEW.content_sha256,
              NEW.language, NEW.published_at, NEW.evidence_legacy)
             IS DISTINCT FROM
             (OLD.purpose, OLD.version, OLD.text_ref, OLD.draft, OLD.content, OLD.content_sha256,
              OLD.language, OLD.published_at, OLD.evidence_legacy) THEN
            RAISE EXCEPTION 'El contenido publicado requiere una versión nueva';
          END IF;
          RETURN NEW;
        END
        $$;
        CREATE TRIGGER consent_version_immutable BEFORE INSERT OR UPDATE OR DELETE ON consent_version
          FOR EACH ROW EXECUTE FUNCTION consent_guard_version();
        REVOKE ALL ON FUNCTION consent_lock_catalog_write(), consent_guard_version() FROM PUBLIC;
        """)


def downgrade() -> None:
    op.execute("""
        DROP TRIGGER consent_version_immutable ON consent_version;
        DROP TRIGGER consent_catalog_order ON consent_version;
        DROP FUNCTION consent_guard_version(), consent_lock_catalog_write();
        ALTER TABLE consent_version
          DROP CONSTRAINT ck_consent_version_language, DROP CONSTRAINT ck_consent_version_content,
          DROP COLUMN content, DROP COLUMN content_sha256, DROP COLUMN language,
          DROP COLUMN published_at, DROP COLUMN evidence_legacy;
        """)
