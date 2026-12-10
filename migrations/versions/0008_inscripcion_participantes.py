"""Inscripción de participantes: pertenencia a cohortes, alcance de grants y operaciones del operador.

Propuesta D1–D8 (docs/seguridad/inscripcion-participantes.md), revisable con Mariana:

- `study_participant` gana la FK compuesta a `program_cohort` (D5) y las marcas de inscripción y retiro.
- `study_membership` guarda el historial de pertenencia (D4): un traslado cierra la anterior y abre otra
  conservando el seudónimo (`participant_id`).
- `role_grant`: el facilitador puede tener alcance de cohorte (agregados y asistencia) o de participante
  (asignación individual explícita, D3). Se agregan los roles de operación del estudio (D6), editoriales
  (S5) y de moderación (S13). La FK de participante deja de incluir la cohorte: un grant guarda el alcance
  con que se concedió y un disparador exige que coincida con la cohorte vigente al crearlo.
- Las operaciones son funciones SECURITY DEFINER del dueño del esquema, con `search_path` cerrado y
  nombres cualificados. Solo `crianzapp_operador` puede ejecutarlas; `crianzapp_app` no.

No borra datos: retirar desactiva y revoca, nunca elimina respuestas (D7).
"""

from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

ROLES = (
    "caregiver",
    "facilitator",
    "researcher",
    "technical_admin",
    "content_editor",
    "content_reviewer",
    "content_publisher",
    "study_operator",
    "moderator",
)

FUNCIONES = (
    "study_account_id(text)",
    "study_enroll(uuid, uuid, uuid, uuid)",
    "study_withdraw(uuid, uuid, uuid)",
    "study_transfer(uuid, uuid, uuid, uuid)",
    "study_assign_facilitator(uuid, uuid, uuid, uuid, uuid)",
    "study_revoke_grant(uuid, uuid, uuid)",
)


def upgrade() -> None:
    # --- Integridad de la cohorte (D5) -------------------------------------------------
    op.execute("""
        ALTER TABLE study_participant
          ADD COLUMN enrolled_at timestamptz NOT NULL DEFAULT clock_timestamp(),
          ADD COLUMN withdrawn_at timestamptz,
          ADD CONSTRAINT study_participant_retiro CHECK ((withdrawn_at IS NULL) = active),
          ADD CONSTRAINT study_participant_cohorte
            FOREIGN KEY (cohort_id, study_id) REFERENCES program_cohort (id, study_id) NOT VALID
        """)
    op.execute("ALTER TABLE study_participant VALIDATE CONSTRAINT study_participant_cohorte")

    # --- Historial de pertenencia (D4) ---------------------------------------------------
    op.execute("""
        CREATE TABLE study_membership (
            id uuid PRIMARY KEY,
            participant_id uuid NOT NULL REFERENCES study_participant (id),
            study_id uuid NOT NULL,
            cohort_id uuid NOT NULL,
            started_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            ended_at timestamptz,
            start_reason text NOT NULL CHECK (start_reason IN ('enrollment', 'transfer')),
            end_reason text CHECK (end_reason IN ('transfer', 'withdrawal')),
            CHECK ((ended_at IS NULL) = (end_reason IS NULL)),
            CHECK (ended_at IS NULL OR ended_at >= started_at),
            FOREIGN KEY (cohort_id, study_id) REFERENCES program_cohort (id, study_id)
        )
        """)
    op.execute("CREATE UNIQUE INDEX ux_membership_abierta ON study_membership (participant_id) WHERE ended_at IS NULL")
    op.execute("CREATE INDEX ix_membership_cohorte ON study_membership (cohort_id, started_at)")

    # --- Alcance de los grants (D3, D6) ------------------------------------------------
    op.execute("""
        DO $$
        DECLARE c record;
        BEGIN
          FOR c IN SELECT conname FROM pg_constraint
                   WHERE conrelid = 'public.role_grant'::regclass
                     AND ((contype = 'c' AND pg_get_constraintdef(oid) LIKE '%technical_admin%')
                       OR (contype = 'f' AND confrelid = 'public.study_participant'::regclass))
          LOOP
            EXECUTE format('ALTER TABLE public.role_grant DROP CONSTRAINT %I', c.conname);
          END LOOP;
        END $$
        """)
    roles = ", ".join(f"'{r}'" for r in ROLES)
    op.execute(f"""
        ALTER TABLE role_grant
          ADD CONSTRAINT role_grant_rol CHECK (role IN ({roles})),
          ADD CONSTRAINT role_grant_alcance_por_rol CHECK (
            (role = 'caregiver' AND participant_id IS NOT NULL)
            OR (role = 'facilitator' AND cohort_id IS NOT NULL)
            OR (role IN ('researcher', 'study_operator', 'moderator')
                AND study_id IS NOT NULL AND cohort_id IS NULL AND participant_id IS NULL)
            OR (role IN ('technical_admin', 'content_editor', 'content_reviewer', 'content_publisher')
                AND participant_id IS NULL)
          ),
          ADD CONSTRAINT role_grant_participante FOREIGN KEY (participant_id) REFERENCES study_participant (id),
          ADD CONSTRAINT role_grant_cohorte
            FOREIGN KEY (cohort_id, study_id) REFERENCES program_cohort (id, study_id) NOT VALID
        """)
    op.execute("ALTER TABLE role_grant VALIDATE CONSTRAINT role_grant_cohorte")
    op.execute(
        "CREATE INDEX ix_grant_participante ON role_grant (participant_id) "
        "WHERE participant_id IS NOT NULL AND revoked_at IS NULL"
    )
    # Un grant de participante solo se crea con la cohorte vigente del participante.
    op.execute("""
        CREATE FUNCTION role_grant_alcance_vigente() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
        BEGIN
          IF NEW.participant_id IS NOT NULL AND NOT EXISTS (
              SELECT 1 FROM public.study_participant p
              WHERE p.id = NEW.participant_id AND p.study_id = NEW.study_id AND p.cohort_id = NEW.cohort_id
          ) THEN
            RAISE EXCEPTION 'crianzapp:alcance_incoherente' USING ERRCODE = 'foreign_key_violation';
          END IF;
          RETURN NEW;
        END $$
        """)
    op.execute("""
        CREATE TRIGGER role_grant_alcance BEFORE INSERT ON role_grant
        FOR EACH ROW EXECUTE FUNCTION role_grant_alcance_vigente()
        """)

    # --- Operaciones del operador del estudio --------------------------------------------
    op.execute(_PRELUDIO)
    op.execute(_CUENTA)
    op.execute(_INSCRIBIR)
    op.execute(_RETIRAR)
    op.execute(_TRASLADAR)
    op.execute(_ASIGNAR)
    op.execute(_REVOCAR)
    for funcion in (*FUNCIONES, "study_require_operator(uuid, uuid)", "study_audit(uuid, text, text, uuid, uuid)"):
        op.execute(f"REVOKE ALL ON FUNCTION {funcion} FROM PUBLIC")
    op.execute("REVOKE ALL ON FUNCTION role_grant_alcance_vigente() FROM PUBLIC")
    op.execute("""
        DO $$
        DECLARE f text;
        BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'crianzapp_app') THEN
            REVOKE ALL ON study_membership FROM crianzapp_app;
          END IF;
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'crianzapp_operador') THEN
            GRANT USAGE ON SCHEMA public TO crianzapp_operador;
            GRANT SELECT ON program_cohort TO crianzapp_operador;  -- catálogo, para resolver códigos
            FOREACH f IN ARRAY ARRAY[
              'study_account_id(text)', 'study_enroll(uuid, uuid, uuid, uuid)',
              'study_withdraw(uuid, uuid, uuid)', 'study_transfer(uuid, uuid, uuid, uuid)',
              'study_assign_facilitator(uuid, uuid, uuid, uuid, uuid)', 'study_revoke_grant(uuid, uuid, uuid)'
            ] LOOP
              EXECUTE format('GRANT EXECUTE ON FUNCTION %s TO crianzapp_operador', f);
            END LOOP;
          END IF;
        END $$
        """)


def downgrade() -> None:
    for funcion in reversed(FUNCIONES):
        op.execute(f"DROP FUNCTION {funcion}")
    op.execute("DROP FUNCTION study_audit(uuid, text, text, uuid, uuid), study_require_operator(uuid, uuid)")
    op.execute("DROP TRIGGER role_grant_alcance ON role_grant")
    op.execute("DROP FUNCTION role_grant_alcance_vigente()")
    op.execute("DROP INDEX ix_grant_participante")
    op.execute("""
        ALTER TABLE role_grant
          DROP CONSTRAINT role_grant_cohorte,
          DROP CONSTRAINT role_grant_participante,
          DROP CONSTRAINT role_grant_alcance_por_rol,
          DROP CONSTRAINT role_grant_rol
        """)
    # Las restricciones de 0003 vuelven sin validar las filas existentes (NOT VALID): un grant creado
    # con 0008 (operador, facilitador de cohorte, traslado) no se borra para poder bajar la versión.
    op.execute("""
        ALTER TABLE role_grant
          ADD CONSTRAINT role_grant_check3 CHECK (
            (role IN ('caregiver', 'facilitator') AND participant_id IS NOT NULL)
            OR (role = 'researcher' AND study_id IS NOT NULL AND participant_id IS NULL)
            OR (role IN ('technical_admin', 'content_editor') AND participant_id IS NULL)
          ) NOT VALID,
          ADD CONSTRAINT role_grant_participant_id_study_id_cohort_id_fkey
            FOREIGN KEY (participant_id, study_id, cohort_id)
            REFERENCES study_participant (id, study_id, cohort_id) NOT VALID
        """)
    op.execute("DROP TABLE study_membership")
    op.execute("""
        ALTER TABLE study_participant
          DROP CONSTRAINT study_participant_cohorte,
          DROP CONSTRAINT study_participant_retiro,
          DROP COLUMN withdrawn_at,
          DROP COLUMN enrolled_at
        """)


# Errores: RAISE con mensaje 'crianzapp:<código>' (SQLSTATE P0001); la capa Python los traduce.
_PRELUDIO = """
CREATE FUNCTION study_require_operator(p_operator uuid, p_study uuid) RETURNS void
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
BEGIN
  IF NOT EXISTS (
      SELECT 1 FROM public.role_grant g
      JOIN public.identity_account a ON a.id = g.account_id AND a.active AND a.verified_at IS NOT NULL
      WHERE g.account_id = p_operator AND g.role = 'study_operator' AND g.study_id = p_study
        AND g.revoked_at IS NULL AND g.starts_at <= statement_timestamp()
        AND (g.ends_at IS NULL OR g.ends_at > statement_timestamp())
  ) THEN
    RAISE EXCEPTION 'crianzapp:operador_no_autorizado';
  END IF;
END $$;

CREATE FUNCTION study_audit(p_operator uuid, p_action text, p_kind text, p_object uuid, p_request uuid)
RETURNS void LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
  INSERT INTO public.audit_event (id, actor_id, effective_role, action, object_kind, object_id, outcome, request_id)
  VALUES (gen_random_uuid(), p_operator, 'study_operator', p_action, p_kind, p_object, 'success', p_request)
$$;
"""

_CUENTA = """
CREATE FUNCTION study_account_id(p_email text) RETURNS uuid
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
  SELECT id FROM public.identity_account WHERE email = lower(btrim(p_email))
$$;
"""

_INSCRIBIR = """
CREATE FUNCTION study_enroll(p_operator uuid, p_account uuid, p_cohort uuid, p_request uuid)
RETURNS TABLE (participant uuid, created boolean)
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE
  v_study uuid;
  v_link uuid;
  v_actual record;
  v_participant uuid;
BEGIN
  SELECT c.study_id INTO v_study FROM public.program_cohort c WHERE c.id = p_cohort;
  IF v_study IS NULL THEN
    RAISE EXCEPTION 'crianzapp:cohorte_inexistente';
  END IF;
  PERFORM public.study_require_operator(p_operator, v_study);
  -- El bloqueo de la cuenta serializa inscripciones concurrentes de la misma persona.
  PERFORM 1 FROM public.identity_account a
   WHERE a.id = p_account AND a.active AND a.verified_at IS NOT NULL FOR UPDATE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'crianzapp:cuenta_no_elegible';
  END IF;
  SELECT l.participant_id INTO v_link FROM public.identity_study_link l WHERE l.account_id = p_account;
  IF v_link IS NOT NULL THEN
    SELECT p.study_id, p.cohort_id, p.active INTO v_actual FROM public.study_participant p WHERE p.id = v_link;
    IF v_actual.active AND v_actual.cohort_id = p_cohort THEN
      participant := v_link; created := false;  -- idempotente: misma inscripción, nada nuevo
      RETURN NEXT; RETURN;
    END IF;
    RAISE EXCEPTION 'crianzapp:ya_inscrita';
  END IF;
  IF EXISTS (SELECT 1 FROM public.role_grant g WHERE g.account_id = p_account AND g.revoked_at IS NULL
             AND g.role <> 'caregiver') THEN
    -- Una cuenta del equipo no se inscribe como participante (separación de funciones).
    RAISE EXCEPTION 'crianzapp:cuenta_del_equipo';
  END IF;
  v_participant := gen_random_uuid();  -- seudónimo: no deriva de la cuenta ni del correo
  INSERT INTO public.study_participant (id, study_id, cohort_id) VALUES (v_participant, v_study, p_cohort);
  INSERT INTO public.identity_study_link (account_id, participant_id) VALUES (p_account, v_participant);
  INSERT INTO public.study_membership (id, participant_id, study_id, cohort_id, start_reason)
  VALUES (gen_random_uuid(), v_participant, v_study, p_cohort, 'enrollment');
  INSERT INTO public.role_grant (id, account_id, role, study_id, cohort_id, participant_id, starts_at, reason_code)
  VALUES (gen_random_uuid(), p_account, 'caregiver', v_study, p_cohort, v_participant,
          statement_timestamp(), 'enrollment');
  DELETE FROM public.identity_session s WHERE s.account_id = p_account;
  PERFORM public.study_audit(p_operator, 'enroll', 'participant', v_participant, p_request);
  PERFORM public.study_audit(p_operator, 'session_revocation', 'account', p_account, p_request);
  participant := v_participant; created := true;
  RETURN NEXT;
END $$;
"""

_RETIRAR = """
CREATE FUNCTION study_withdraw(p_operator uuid, p_participant uuid, p_request uuid) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE
  v_row record;
  v_account uuid;
BEGIN
  SELECT p.study_id, p.active INTO v_row FROM public.study_participant p WHERE p.id = p_participant FOR UPDATE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'crianzapp:participante_inexistente';
  END IF;
  PERFORM public.study_require_operator(p_operator, v_row.study_id);
  IF NOT v_row.active THEN
    RETURN false;  -- ya retirado: idempotente
  END IF;
  UPDATE public.study_participant SET active = false, withdrawn_at = clock_timestamp() WHERE id = p_participant;
  UPDATE public.study_membership SET ended_at = clock_timestamp(), end_reason = 'withdrawal'
   WHERE participant_id = p_participant AND ended_at IS NULL;
  UPDATE public.role_grant SET revoked_at = clock_timestamp()
   WHERE participant_id = p_participant AND revoked_at IS NULL;
  SELECT l.account_id INTO v_account FROM public.identity_study_link l WHERE l.participant_id = p_participant;
  DELETE FROM public.identity_session s WHERE s.account_id = v_account;
  -- También las sesiones de los facilitadores que perdieron su asignación individual.
  DELETE FROM public.identity_session s USING public.role_grant g
   WHERE g.participant_id = p_participant AND g.role = 'facilitator' AND s.account_id = g.account_id;
  PERFORM public.study_audit(p_operator, 'withdraw', 'participant', p_participant, p_request);
  RETURN true;
END $$;
"""

_TRASLADAR = """
CREATE FUNCTION study_transfer(p_operator uuid, p_participant uuid, p_cohort uuid, p_request uuid) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE
  v_row record;
  v_study uuid;
  v_account uuid;
BEGIN
  SELECT p.study_id, p.cohort_id, p.active INTO v_row
    FROM public.study_participant p WHERE p.id = p_participant FOR UPDATE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'crianzapp:participante_inexistente';
  END IF;
  PERFORM public.study_require_operator(p_operator, v_row.study_id);
  IF NOT v_row.active THEN
    RAISE EXCEPTION 'crianzapp:participante_retirado';
  END IF;
  SELECT c.study_id INTO v_study FROM public.program_cohort c WHERE c.id = p_cohort;
  IF v_study IS NULL OR v_study <> v_row.study_id THEN
    RAISE EXCEPTION 'crianzapp:cohorte_de_otro_estudio';
  END IF;
  IF v_row.cohort_id = p_cohort THEN
    RETURN false;  -- ya está en esa cohorte: idempotente
  END IF;
  SELECT l.account_id INTO v_account FROM public.identity_study_link l WHERE l.participant_id = p_participant;
  UPDATE public.study_membership SET ended_at = clock_timestamp(), end_reason = 'transfer'
   WHERE participant_id = p_participant AND ended_at IS NULL;
  INSERT INTO public.study_membership (id, participant_id, study_id, cohort_id, start_reason)
  VALUES (gen_random_uuid(), p_participant, v_study, p_cohort, 'transfer');
  -- Los accesos de la cohorte anterior (cuidador y asignaciones individuales) terminan.
  DELETE FROM public.identity_session s USING public.role_grant g
   WHERE g.participant_id = p_participant AND g.revoked_at IS NULL AND s.account_id = g.account_id;
  UPDATE public.role_grant SET revoked_at = clock_timestamp()
   WHERE participant_id = p_participant AND revoked_at IS NULL;
  UPDATE public.study_participant SET cohort_id = p_cohort WHERE id = p_participant;
  INSERT INTO public.role_grant (id, account_id, role, study_id, cohort_id, participant_id, starts_at, reason_code)
  VALUES (gen_random_uuid(), v_account, 'caregiver', v_study, p_cohort, p_participant,
          statement_timestamp(), 'enrollment');
  PERFORM public.study_audit(p_operator, 'transfer', 'participant', p_participant, p_request);
  RETURN true;
END $$;
"""

_ASIGNAR = """
CREATE FUNCTION study_assign_facilitator(
  p_operator uuid, p_facilitator uuid, p_cohort uuid, p_participant uuid, p_request uuid
) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE
  v_study uuid;
  v_grant uuid;
BEGIN
  SELECT c.study_id INTO v_study FROM public.program_cohort c WHERE c.id = p_cohort;
  IF v_study IS NULL THEN
    RAISE EXCEPTION 'crianzapp:cohorte_inexistente';
  END IF;
  PERFORM public.study_require_operator(p_operator, v_study);
  PERFORM 1 FROM public.identity_account a
   WHERE a.id = p_facilitator AND a.active AND a.verified_at IS NOT NULL FOR UPDATE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'crianzapp:cuenta_no_elegible';
  END IF;
  IF EXISTS (SELECT 1 FROM public.identity_study_link l WHERE l.account_id = p_facilitator) THEN
    RAISE EXCEPTION 'crianzapp:cuenta_participante';  -- un participante no atiende a otros
  END IF;
  IF p_participant IS NOT NULL AND NOT EXISTS (
      SELECT 1 FROM public.study_participant p
      WHERE p.id = p_participant AND p.cohort_id = p_cohort AND p.active) THEN
    RAISE EXCEPTION 'crianzapp:participante_fuera_de_cohorte';
  END IF;
  SELECT g.id INTO v_grant FROM public.role_grant g
   WHERE g.account_id = p_facilitator AND g.role = 'facilitator' AND g.cohort_id = p_cohort
     AND g.participant_id IS NOT DISTINCT FROM p_participant AND g.revoked_at IS NULL
     AND (g.ends_at IS NULL OR g.ends_at > statement_timestamp());
  IF v_grant IS NOT NULL THEN
    RETURN v_grant;  -- ya asignado: idempotente
  END IF;
  v_grant := gen_random_uuid();
  INSERT INTO public.role_grant (id, account_id, role, study_id, cohort_id, participant_id, starts_at, reason_code)
  VALUES (v_grant, p_facilitator, 'facilitator', v_study, p_cohort, p_participant,
          statement_timestamp(), 'assignment');
  DELETE FROM public.identity_session s WHERE s.account_id = p_facilitator;
  PERFORM public.study_audit(p_operator, 'grant_assign', 'grant', v_grant, p_request);
  PERFORM public.study_audit(p_operator, 'session_revocation', 'account', p_facilitator, p_request);
  RETURN v_grant;
END $$;
"""

_REVOCAR = """
CREATE FUNCTION study_revoke_grant(p_operator uuid, p_grant uuid, p_request uuid) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE
  v_row record;
BEGIN
  SELECT g.account_id, g.study_id, g.role, g.revoked_at INTO v_row
    FROM public.role_grant g WHERE g.id = p_grant FOR UPDATE;
  IF NOT FOUND OR v_row.study_id IS NULL THEN
    RAISE EXCEPTION 'crianzapp:grant_inexistente';
  END IF;
  PERFORM public.study_require_operator(p_operator, v_row.study_id);
  IF v_row.role IN ('caregiver', 'study_operator') THEN
    -- El grant de cuidador se termina retirando o trasladando; el de operador, por mantenimiento.
    RAISE EXCEPTION 'crianzapp:grant_no_revocable';
  END IF;
  IF v_row.revoked_at IS NOT NULL THEN
    RETURN false;
  END IF;
  UPDATE public.role_grant SET revoked_at = clock_timestamp() WHERE id = p_grant;
  DELETE FROM public.identity_session s WHERE s.account_id = v_row.account_id;
  PERFORM public.study_audit(p_operator, 'grant_revoke', 'grant', p_grant, p_request);
  RETURN true;
END $$;
"""
