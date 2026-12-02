"""T-AUTHZ y T-PRIV con asignaciones sintéticas y el rol real de PostgreSQL."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, ProgrammingError

from crianzapp.application.authorization.acceso import SesionPrograma
from crianzapp.domain.authorization.modelo import Rol
from crianzapp.infrastructure.db import base_de_datos
from crianzapp.infrastructure.db.estudio import OperadorGrants
from crianzapp.infrastructure.esquema_onboarding import cargar_esquema
from crianzapp.sinteticos.generador import generar

from .test_identidad import ME, csrf, editar, login, post, registrar

PARTICIPANTS = "/api/v1/participants/"
ONBOARDING = ME + "/onboarding"
SESSIONS = "/api/v1/program/sessions"


@pytest.fixture
def esquema_onboarding(tmp_path):
    path = tmp_path / "caracterizacion.yaml"
    path.write_text("""
version: draft-1
draft: true
fields:
  rango_edad_cuidador: ["18-24", "25-34"]
  relacion: [madre, padre]
  nivel_educativo: [primaria, secundaria]
  rango_edad_nino: ["0-1", "1-2"]
""")
    return cargar_esquema(path)


class CatalogoSintetico:
    def __init__(self):
        self.filas = {}

    def sesiones(self, study, cohort):
        return self.filas.get((study, cohort), [])


@pytest.fixture
def catalogo_programa():
    return CatalogoSintetico()


def consentimiento(client, purpose, accepted=True):
    data = {"purpose": purpose, "version": "draft-1", "accepted": accepted}
    assert post(client, ME + "/consents", data).status_code == 204


def aprovisionar(admin, account, study, cohort, participant):
    with admin.begin() as conn:
        conn.execute(
            text("INSERT INTO study_participant (id, study_id, cohort_id) VALUES (:id, :study, :cohort)"),
            {"id": participant, "study": study, "cohort": cohort},
        )
        conn.execute(
            text("INSERT INTO identity_study_link (account_id, participant_id) VALUES (:account, :participant)"),
            {"account": account, "participant": participant},
        )
    return OperadorGrants(admin).asignar(
        account, Rol.CAREGIVER, study, cohort, participant, datetime.now(UTC), None, "enrollment", uuid4()
    )


@pytest.fixture
def estudio(identidad_app, catalogo_programa):
    web, admin = identidad_app
    study = uuid4()
    demo = generar(semilla=117, cohortes=2, por_cohorte=1, semanas=1)
    cohort_ids = {record.cohorte_id: uuid4() for record in demo.cohortes}
    for session in demo.sesiones:
        catalogo_programa.filas[study, cohort_ids[session.cohorte_id]] = [SesionPrograma(uuid4(), 1)]
    subjects = []
    for profile in demo.participantes:
        client, email, _, _ = registrar(web, admin)
        assert login(client, email).status_code == 200
        account = UUID(client.get(ME).json["account_id"])
        participant = uuid4()
        cohort = cohort_ids[profile.cohorte_id]
        grant = aprovisionar(admin, account, study, cohort, participant)
        assert login(client, email).status_code == 200  # el cambio de privilegios revocó la sesión
        consentimiento(client, "service")
        subjects.append((client, email, account, participant, cohort, grant))
    return web, admin, study, subjects


def asignar(web, admin, study, cohort, participant, role, *, expired=False):
    client, email, _, _ = registrar(web, admin)
    assert login(client, email).status_code == 200
    account = UUID(client.get(ME).json["account_id"])
    end = datetime.now(UTC)
    start = end - timedelta(hours=2) if expired else end
    grant = OperadorGrants(admin).asignar(
        account,
        role,
        study,
        cohort,
        participant,
        start,
        end - timedelta(hours=1) if expired else None,
        "assignment",
        uuid4(),
    )
    assert login(client, email).status_code == 200
    return client, email, account, grant


def payload():
    return {
        "version": "draft-1",
        "answers": {
            "rango_edad_cuidador": "18-24",
            "relacion": "madre",
            "nivel_educativo": "primaria",
            "rango_edad_nino": "0-1",
        },
    }


def put(client, values):
    return client.put(ONBOARDING, json=values, headers={"X-CSRFToken": csrf(client)})


def test_titular_asignado_solo_con_consentimiento(estudio):
    web, _, _, subjects = estudio
    a, _, _, pa, ca, _ = subjects[0]
    b, _, _, pb, _, _ = subjects[1]
    assert web.test_client().get(ONBOARDING).status_code == 401
    assert a.get(ONBOARDING).status_code == 404
    assert put(a, payload()).status_code == 404
    consentimiento(a, "research")
    assert a.get(PARTICIPANTS + str(pa)).json == {"participant_id": str(pa), "cohort_id": str(ca)}
    assert a.get(PARTICIPANTS + str(pb)).status_code == 404
    assert a.get(PARTICIPANTS + "id-malformado").status_code == 404
    assert b.get(PARTICIPANTS + str(pa)).status_code == 404
    assert a.get(ONBOARDING).json == {"onboarding": None}
    assert put(a, payload()).status_code == 204
    assert a.get(ONBOARDING).json == {"onboarding": payload()}
    consentimiento(a, "research", False)
    assert a.get(ONBOARDING).status_code == 404
    assert a.get(ME).status_code == 200


def test_facilitador_asignado_y_vigencia(estudio, catalogo_programa):
    web, admin, study, subjects = estudio
    a, _, _, pa, ca, _ = subjects[0]
    b, _, _, pb, _, _ = subjects[1]
    consentimiento(a, "research")
    consentimiento(b, "research")
    facilitator, _, _, _ = asignar(web, admin, study, ca, pa, Rol.FACILITATOR)
    expired, _, _, _ = asignar(web, admin, study, ca, pa, Rol.FACILITATOR, expired=True)
    assert facilitator.get(PARTICIPANTS + str(pa)).status_code == 200
    assert facilitator.get(PARTICIPANTS + str(pb)).status_code == 404
    assert facilitator.get(ONBOARDING).status_code == 404
    assert expired.get(PARTICIPANTS + str(pa)).status_code == 404
    assert facilitator.get(SESSIONS, query_string={"participant_id": str(pa)}).json["sessions"] == [
        {
            "id": str(catalogo_programa.filas[study, ca][0].id),
            "number": 1,
        }
    ]
    assert facilitator.get(SESSIONS, query_string={"participant_id": str(pb)}).status_code == 404
    consentimiento(a, "research", False)
    assert facilitator.get(PARTICIPANTS + str(pa)).status_code == 404


@pytest.mark.parametrize("role", [Rol.RESEARCHER, Rol.TECHNICAL_ADMIN, Rol.CONTENT_EDITOR])
def test_roles_sin_acceso_a_identidad_ni_respuestas_individuales(estudio, role):
    web, admin, study, subjects = estudio
    a, _, _, participant, _, _ = subjects[0]
    consentimiento(a, "research")
    assert put(a, payload()).status_code == 204
    staff, _, _, _ = asignar(web, admin, study, None, None, role)
    assert set(staff.get(ME).json) == {"account_id"}
    assert staff.get(PARTICIPANTS + str(participant)).status_code == 404
    assert staff.get(ONBOARDING).status_code == 404
    assert put(staff, payload()).status_code == 404
    assert staff.get("/api/v1/research/exports").status_code == 404


def test_rechaza_mass_assignment_campos_sensibles_y_version(estudio):
    _, _, _, subjects = estudio
    client, _, _, participant, cohort, _ = subjects[0]
    consentimiento(client, "research")
    values = payload()
    for field, value in (
        ("role", "technical_admin"),
        ("participant_id", str(participant)),
        ("cohort_id", str(cohort)),
        ("nombre_nino", "sintético"),
        ("diagnostico", "sintético"),
    ):
        assert put(client, {**values, "answers": {**values["answers"], field: value}}).status_code == 400
    assert put(client, {**values, "participant_id": str(participant)}).status_code == 400
    assert put(client, {**values, "answers": {**values["answers"], "relacion": ["madre"]}}).status_code == 400
    assert put(client, {**values, "answers": {**values["answers"], "relacion": "otra"}}).status_code == 400
    assert put(client, {**values, "version": "draft-0"}).status_code == 409
    assert client.put(ONBOARDING, json=values).status_code == 400
    assert put(client, {**values, "answers": {"relacion": "x" * 10_000}}).status_code == 413
    assert client.get(ONBOARDING).json == {"onboarding": None}


def test_revocacion_en_concurrencia_y_cuenta_inactiva(estudio):
    _, admin, _, subjects = estudio
    a, _, account, participant, _, grant = subjects[0]
    b, _, other, _, _, _ = subjects[1]
    consentimiento(a, "research")
    operator = OperadorGrants(admin)
    with ThreadPoolExecutor(max_workers=2) as workers:
        assert sorted(workers.map(lambda _: operator.revocar(grant, uuid4()), range(2))) == [False, True]
    assert a.get(PARTICIPANTS + str(participant)).status_code == 401
    editar(admin, "UPDATE identity_account SET active = false WHERE id = :id", id=other)
    assert b.get(ONBOARDING).status_code == 401
    with admin.connect() as conn:
        assert (
            conn.execute(
                text("SELECT count(*) FROM identity_session WHERE account_id = :id"), {"id": account}
            ).scalar_one()
            == 0
        )
        assert conn.execute(text("SELECT count(*) FROM audit_event WHERE action = 'grant_revoke'")).scalar_one() == 1


def test_auditoria_correlacion_denegacion_y_permisos(estudio, caplog):
    web, admin, _, subjects = estudio
    client, email, account, _, _, _ = subjects[0]
    unknown = client.get(PARTICIPANTS + str(uuid4()), headers={"X-Request-ID": "provided"})
    assert unknown.status_code == 404
    request_ref = UUID(unknown.headers["X-Request-ID"])
    assert unknown.json["error"]["request_id"] == str(request_ref)
    consentimiento(client, "research")
    success = put(client, payload())
    assert success.status_code == 204
    with admin.connect() as conn:
        rows = conn.execute(
            text("""
            SELECT actor_id, outcome, action, object_id, effective_role, reason_code FROM audit_event
            WHERE request_id IN (:denied, :written) ORDER BY outcome
            """),
            {"denied": request_ref, "written": UUID(success.headers["X-Request-ID"])},
        ).all()
        assert tuple(rows[0]) == (account, "denied", "participant_read", None, None, "out_of_scope")
        assert rows[1].outcome == "success" and rows[1].action == "onboarding_write"
        assert rows[1].effective_role == "caregiver" and rows[1].object_id is not None
    for sql in (
        "SELECT * FROM audit_event",
        "UPDATE audit_event SET action = 'modified'",
        "DELETE FROM audit_event",
        "TRUNCATE audit_event",
        "SELECT * FROM identity_study_link",
        "UPDATE role_grant SET revoked_at = null",
    ):
        with pytest.raises(ProgrammingError), base_de_datos(web).motor.begin() as conn:
            assert conn.execute(text("SELECT current_user")).scalar_one() == "crianzapp_app"
            conn.execute(text(sql))
    assert email not in caplog.text and "relacion" not in caplog.text


def test_fallo_auditoria_revierte_mutacion_y_error_neutro(estudio):
    _, admin, _, subjects = estudio
    client, _, _, _, _, _ = subjects[0]
    consentimiento(client, "research")
    editar(admin, "REVOKE INSERT ON audit_event FROM crianzapp_app")
    try:
        result = put(client, payload())
        assert result.status_code == 503
        assert "audit_event" not in result.get_data(as_text=True)
        with admin.connect() as conn:
            assert conn.execute(text("SELECT count(*) FROM study_onboarding")).scalar_one() == 0
    finally:
        editar(admin, "GRANT INSERT ON audit_event TO crianzapp_app")
    assert put(client, payload()).status_code == 204


def test_fk_impide_grant_de_otra_cohorte(estudio):
    _, admin, study, subjects = estudio
    _, _, account, participant, _, _ = subjects[0]
    cohort_b = subjects[1][4]
    with pytest.raises(IntegrityError):
        OperadorGrants(admin).asignar(
            account,
            Rol.FACILITATOR,
            study,
            cohort_b,
            participant,
            datetime.now(UTC),
            None,
            "assignment",
            uuid4(),
        )


def test_yaml_solo_estructura_confiable_y_campos_autorizados(tmp_path):
    path = tmp_path / "malformed.yaml"
    for raw in (
        "!!python/object:builtins.object {}",
        "version: draft-1\ndraft: true\nfields: {nombre_nino: [a]}",
        "version: draft-1\ndraft: true\nfields: {relacion: [123]}",
        "x" * 16_385,
    ):
        path.write_text(raw)
        with pytest.raises(ValueError):
            cargar_esquema(path)
