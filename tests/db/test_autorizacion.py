"""T-AUTHZ y T-PRIV con asignaciones sintéticas y el rol real de PostgreSQL."""

import re
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Event
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, ProgrammingError

from crianzapp import create_app
from crianzapp.application.authorization.acceso import SesionPrograma
from crianzapp.config import cargar_configuracion
from crianzapp.domain.authorization.modelo import Rol
from crianzapp.infrastructure.db import base_de_datos
from crianzapp.infrastructure.db.estudio import OperadorGrants, TransaccionEstudio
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
required: [relacion]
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


def asegurar_cohorte(conn, study, cohort):
    """La cohorte debe existir en el catálogo (FK de 0008); código único con el formato C-01."""
    for intento in range(2600):
        codigo = f"{chr(65 + (cohort.int + intento) % 26)}-{(cohort.int // 26 + intento) % 100:02d}"
        creada = conn.execute(
            text(
                "INSERT INTO program_cohort (id, study_id, code, starts_on, weeks) "
                "VALUES (:id, :study, :code, DATE '2026-01-05', 12) ON CONFLICT DO NOTHING RETURNING id"
            ),
            {"id": cohort, "study": study, "code": codigo},
        ).scalar_one_or_none()
        existe = conn.execute(text("SELECT study_id FROM program_cohort WHERE id = :id"), {"id": cohort}).scalar()
        if creada or existe is not None:
            assert existe == study
            return
    raise AssertionError("sin códigos de cohorte libres")


def aprovisionar(admin, account, study, cohort, participant):
    """Inscripción con el rol administrador, solo para pruebas de autorización de S4.

    La inscripción real la hace el operador con las funciones de 0008 (tests/db/test_inscripcion.py).
    """
    with admin.begin() as conn:
        asegurar_cohorte(conn, study, cohort)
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
    assert staff.get("/api/v1/research/exports").status_code == 405
    assert staff.get(f"/api/v1/research/exports/{uuid4()}").status_code == 404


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


def test_onboarding_permite_omitir_opcionales_y_exige_obligatorios(estudio):
    _, _, _, subjects = estudio
    client, _, _, _, _, _ = subjects[0]
    consentimiento(client, "research")
    assert put(client, {"version": "draft-1", "answers": {"nivel_educativo": "primaria"}}).status_code == 400
    minimal = {"version": "draft-1", "answers": {"relacion": "madre"}}
    assert put(client, minimal).status_code == 204
    assert client.get(ONBOARDING).json == {"onboarding": minimal}


def test_solicitud_en_curso_revalida_despues_de_revocar_grant(estudio, monkeypatch):
    _, admin, _, subjects = estudio
    client, _, _, participant, _, grant = subjects[0]
    consentimiento(client, "research")
    paused, resume = Event(), Event()
    original = TransaccionEstudio.resource

    def paso(self, *args):
        paused.set()
        assert resume.wait(timeout=10)
        return original(self, *args)

    monkeypatch.setattr(TransaccionEstudio, "resource", paso)
    with ThreadPoolExecutor(max_workers=1) as worker:
        request = worker.submit(client.get, PARTICIPANTS + str(participant))
        try:
            assert paused.wait(timeout=10)
            assert OperadorGrants(admin).revocar(grant, uuid4())
        finally:
            resume.set()
        assert request.result(timeout=10).status_code == 404
    assert client.get(PARTICIPANTS + str(participant)).status_code == 401


def test_facilitador_despues_de_retirada_y_punto_de_decision(estudio, catalogo_programa, monkeypatch):
    web, admin, study, subjects = estudio
    owner, _, _, participant, cohort, _ = subjects[0]
    consentimiento(owner, "research")
    facilitator, _, _, _ = asignar(web, admin, study, cohort, participant, Rol.FACILITATOR)
    decided, resume = Event(), Event()
    original = catalogo_programa.sesiones

    def paso(*args):
        decided.set()
        assert resume.wait(timeout=10)
        return original(*args)

    monkeypatch.setattr(catalogo_programa, "sesiones", paso)
    with ThreadPoolExecutor(max_workers=1) as worker:
        request = worker.submit(facilitator.get, SESSIONS, query_string={"participant_id": str(participant)})
        try:
            assert decided.wait(timeout=10)
            consentimiento(owner, "research", False)
        finally:
            resume.set()
        assert request.result(timeout=10).status_code == 200
    assert facilitator.get(SESSIONS, query_string={"participant_id": str(participant)}).status_code == 404


def test_nueva_version_invalida_consulta_individual(estudio):
    web, admin, study, subjects = estudio
    owner, _, _, participant, cohort, _ = subjects[0]
    consentimiento(owner, "research")
    facilitator, _, _, _ = asignar(web, admin, study, cohort, participant, Rol.FACILITATOR)
    url = PARTICIPANTS + str(participant)
    assert set(facilitator.get(url).json) == {"participant_id", "cohort_id"}
    with admin.begin() as conn:
        conn.execute(text("UPDATE consent_version SET current_version = false WHERE purpose = 'research'"))
        conn.execute(
            text("""
            INSERT INTO consent_version (purpose, version, text_ref, draft, current_version, content)
            VALUES ('research', 'draft-v2', 'draft/research/v2', true, true, 'BORRADOR v2')
        """)
        )
    assert facilitator.get(url).status_code == 404
    assert owner.get(ONBOARDING).status_code == 404


def test_matriz_api_exige_politica_a_todas_las_rutas_de_estudio(variables, esquema_onboarding, catalogo_programa):
    from pathlib import Path

    import yaml

    from crianzapp.domain.authorization.modelo import Permiso

    web = create_app(
        cargar_configuracion(variables | {"CRIANZAPP_TABLERO_POSTGRES": "true"}),
        esquema=esquema_onboarding,
        catalogo_programa=catalogo_programa,
        simulador=True,
        muro_postgres=True,
    )
    contrato = Path(__file__).resolve().parents[2] / "docs/arquitectura/openapi-s3-s4.yaml"
    paths = yaml.safe_load(contrato.read_text())["paths"]
    methods = {}
    protected = {}
    for rule in web.url_map.iter_rules():
        if rule.rule.startswith("/api/v1/"):
            route = re.sub(r"<(?:\w+:)?(\w+)>", r"{\1}", rule.rule.removeprefix("/api/v1"))
            methods.setdefault(route, set()).update(rule.methods - {"HEAD", "OPTIONS"})
            if rule.endpoint.startswith("authz."):
                protected[rule.endpoint] = web.view_functions[rule.endpoint].permiso_estudio
    assert methods == {name: {method.upper() for method in endpoints} for name, endpoints in paths.items()}
    assert protected == {
        "authz.participante": Permiso.PARTICIPANT_READ,
        "authz.consultar": Permiso.ONBOARDING_READ,
        "authz.actualizar": Permiso.ONBOARDING_WRITE,
        "authz.sesiones": Permiso.PROGRAM_SESSIONS_READ,
    }
    visitor = web.test_client()
    assert visitor.get(PARTICIPANTS + str(uuid4())).status_code == 401
    assert visitor.get(SESSIONS).status_code == 401
    assert visitor.get(ONBOARDING).status_code == 401
    assert put(visitor, payload()).status_code == 401


def test_permisos_columna_y_funciones_de_enlace(identidad_app):
    web, _ = identidad_app
    engine = base_de_datos(web).motor
    with engine.connect() as conn:
        assert conn.execute(text("SELECT current_user")).scalar_one() == "crianzapp_app"
        for table, column in (
            ("identity_account", "email"),
            ("identity_session", "account_id"),
            ("identity_token", "account_id"),
            ("identity_throttle", "scope"),
            ("study_onboarding", "participant_id"),
        ):
            assert not conn.execute(
                text("SELECT has_column_privilege(:table, :column, 'UPDATE')"),
                {"table": table, "column": column},
            ).scalar_one()
        functions = conn.execute(
            text("""
            SELECT p.proname, p.prosecdef, p.proconfig, (p.proowner = n.nspowner OR p.proowner = (
                       SELECT datdba FROM pg_database WHERE datname = current_database()
                   )) AS schema_owner,
                   EXISTS (
                     SELECT 1 FROM aclexplode(coalesce(p.proacl, acldefault('f', p.proowner))) acl
                     WHERE acl.grantee = 0 AND acl.privilege_type = 'EXECUTE'
                   ) AS public_execute
            FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
            WHERE n.nspname = 'public' AND p.proname IN ('study_own_participant', 'study_facilitator_consent')
            ORDER BY p.proname
        """)
        ).all()
        assert len(functions) == 2
        assert all(
            row.prosecdef
            and row.proconfig == ["search_path=pg_catalog"]
            and row.schema_owner
            and not row.public_execute
            for row in functions
        )
        assert conn.execute(text("SELECT study_own_participant(NULL)")).scalar_one() is None
        assert conn.execute(text("SELECT study_facilitator_consent(NULL, NULL, true)")).scalar_one() is False


def test_auditoria_identidad_por_accion_y_muestreo(identidad_app, monkeypatch):
    from crianzapp.infrastructure.credenciales import Argon2id

    from .test_identidad import AUTH, NEW_PASSWORD, PASSWORD, correo

    web, admin = identidad_app
    client, email, _, _ = registrar(web, admin)
    original = Argon2id.verify

    def solo_entrada_valida(self, encoded, password):
        return original(self, encoded, password) if password == PASSWORD else False

    with monkeypatch.context() as mocked:
        mocked.setattr(Argon2id, "verify", solo_entrada_valida)
        for _ in range(6):
            assert login(client, email, NEW_PASSWORD).status_code == 401
        editar(admin, "UPDATE identity_throttle SET blocked_until = clock_timestamp() - interval '1 second'")
        assert login(client, email).status_code == 200
    consentimiento(client, "service")
    consentimiento(client, "service", False)
    assert post(client, AUTH + "recovery", {"email": email}).status_code == 202
    reset = correo(web, email, "recovery")
    assert post(client, AUTH + "recovery/confirm", {"token": reset, "password": NEW_PASSWORD}).status_code == 204
    assert login(client, email, NEW_PASSWORD).status_code == 200
    assert post(client, AUTH + "password", {"current_password": NEW_PASSWORD, "password": PASSWORD}).status_code == 204
    assert login(client, email).status_code == 200
    assert post(client, AUTH + "logout").status_code == 204
    with admin.connect() as conn:
        events = conn.execute(
            text("""
            SELECT action, count(*), bool_and(actor_id IS NULL) AS actor_anonimo
            FROM audit_event GROUP BY action
        """)
        ).all()
    actions = {row.action: row.count for row in events}
    assert actions == {
        "verify": 1,
        "login": 3,
        "login_failed": 1,
        "login_limit": 1,
        "consent_accept": 1,
        "consent_withdraw": 1,
        "recovery": 1,
        "reset": 1,
        "credential_change": 1,
        "session_revocation": 2,
        "logout": 1,
    }
    assert all(row.actor_anonimo == (row.action in {"login_failed", "login_limit"}) for row in events)


@pytest.mark.parametrize("environment", ["staging", "produccion"])
def test_entornos_reales_mantienen_cerrados_borradores_y_estudio(estudio, variables, environment):
    from crianzapp import create_app
    from crianzapp.config import cargar_configuracion

    from .test_identidad import AUTH, PASSWORD

    _, _, _, subjects = estudio
    _, email, _, participant, _, _ = subjects[0]
    deployed = create_app(
        cargar_configuracion(
            {
                **variables,
                "CRIANZAPP_ENTORNO": environment,
                "CRIANZAPP_HOSTS_PERMITIDOS": "localhost",
            }
        )
    )
    origin = "https://localhost"
    visitor = deployed.test_client()
    try:
        seed = visitor.get(AUTH + "csrf", base_url=origin)
        headers = {"X-CSRFToken": seed.json["csrf_token"], "Referer": origin + "/ingresar"}
        assert (
            visitor.post(AUTH + "register?synthetic=true", base_url=origin, headers=headers, json={}).status_code == 503
        )
        assert (
            visitor.post(AUTH + "recovery", base_url=origin, headers=headers, json={"email": email}).status_code == 503
        )
        assert (
            visitor.post(
                AUTH + "login",
                base_url=origin,
                headers=headers,
                json={"email": email, "password": PASSWORD},
            ).status_code
            == 200
        )
        assert visitor.get(ME + "/consents", base_url=origin).json == {"choices": []}
        assert visitor.get(PARTICIPANTS + str(participant) + "?synthetic=true", base_url=origin).status_code == 404
    finally:
        base_de_datos(deployed).motor.dispose()
