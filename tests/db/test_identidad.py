"""T-AUTH y T-CONSENT con PostgreSQL, cookies reales del cliente y correo sintético."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import event, text
from sqlalchemy.exc import ProgrammingError

from crianzapp import create_app
from crianzapp.config import cargar_configuracion
from crianzapp.infrastructure.credenciales import Argon2id
from crianzapp.infrastructure.db import base_de_datos, crear_motor
from crianzapp.infrastructure.db.identidad import IdentidadPostgres

PASSWORD = uuid4().hex
NEW_PASSWORD = uuid4().hex
ROOT = Path(__file__).resolve().parents[2]
AUTH = "/api/v1/auth/"
ME = "/api/v1/me"


@pytest.fixture
def identidad_app(url_postgres, variables, rol_app, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", url_postgres)
    monkeypatch.setenv("CRIANZAPP_ENTORNO", "pruebas")
    admin = crear_motor(url_postgres)
    cfg = Config(str(ROOT / "alembic.ini"))
    command.upgrade(cfg, "head")
    web = create_app(cargar_configuracion(variables))
    engine = base_de_datos(web).motor

    @event.listens_for(engine, "connect")
    def app_role(raw, _record):
        with raw.cursor() as cursor:
            cursor.execute("SET ROLE crianzapp_app")
        raw.commit()

    yield web, admin
    engine.dispose()
    command.downgrade(cfg, "0001")
    admin.dispose()


def csrf(client):
    return client.get(AUTH + "csrf").json["csrf_token"]


def post(client, path, values=None, *, token=None):
    return client.post(path, json=values if values is not None else {}, headers={"X-CSRFToken": token or csrf(client)})


def correo(web, email, purpose):
    return web.extensions["crianzapp.correo_sintetico"].take(email, purpose).split("#token=")[1]


def registrar(web, admin, *, verify=True):
    client = web.test_client()
    email = f"{uuid4().hex}@example.com"
    invitation = IdentidadPostgres(admin).invitacion_sintetica(email)
    data = {"email": email.upper(), "password": PASSWORD, "invitation": invitation}
    assert post(client, AUTH + "register", data).status_code == 202
    verify_token = correo(web, email, "verify")
    if verify:
        assert post(client, AUTH + "verify", {"token": verify_token}).status_code == 204
    return client, email, data, verify_token


def login(client, email, password=PASSWORD):
    return post(client, AUTH + "login", {"email": email, "password": password})


def editar(admin, statement, **params):
    with admin.begin() as conn:
        conn.execute(text(statement), params)


def test_argon2id_salt_limite_y_rehash():
    from argon2 import PasswordHasher

    service = Argon2id()
    first = service.hash(PASSWORD)
    assert first.startswith("$argon2id$")
    assert first != service.hash(PASSWORD)
    assert service.verify(first, PASSWORD)
    assert not service.verify(first, NEW_PASSWORD)
    assert not service.needs_rehash(first)
    assert service.needs_rehash(PasswordHasher(time_cost=2, memory_cost=8192).hash(PASSWORD))


def test_registro_csrf_invitacion_y_verificacion(identidad_app):
    web, admin = identidad_app
    client, email, data, verify_token = registrar(web, admin, verify=False)
    assert post(client, AUTH + "register", data).json == {"received": True}
    assert post(client, AUTH + "register", {**data, "role": "investigator"}).status_code == 400
    assert post(client, AUTH + "register", {**data, "email": "incorrecto"}).status_code == 400
    assert post(client, AUTH + "register", {**data, "password": "x" * 129}).status_code == 400
    denied = client.post(AUTH + "verify", json={"token": verify_token})
    assert denied.json["error"]["code"] == "invalid_csrf"
    assert denied.json["error"]["request_id"] == denied.headers["X-Request-ID"]
    unknown = login(client, "unknown@example.com", NEW_PASSWORD)
    assert unknown.status_code == login(client, email).status_code == 401
    assert unknown.json["error"]["message"] == login(client, email, NEW_PASSWORD).json["error"]["message"]
    assert post(client, AUTH + "verify", {"token": verify_token}).status_code == 204
    assert post(client, AUTH + "verify", {"token": verify_token}).status_code == 400
    assert login(client, email).status_code == 200


def test_rotacion_logout_revocacion_y_cookie_manipulada(identidad_app):
    web, admin = identidad_app
    client, email, _, _ = registrar(web, admin)
    old_csrf = csrf(client)
    anonymous = client.get_cookie("crianzapp").value
    result = post(
        client, AUTH + "login?next=https://outside.example", {"email": email, "password": PASSWORD}, token=old_csrf
    )
    assert result.status_code == 200 and "Location" not in result.headers
    cookie = client.get_cookie("crianzapp").value
    assert cookie != anonymous and cookie.startswith("s.")
    assert all(v in result.headers["Set-Cookie"] for v in ("HttpOnly", "Path=/", "SameSite=Lax"))
    assert "Domain=" not in result.headers["Set-Cookie"]
    assert result.json["csrf_token"] != old_csrf
    assert client.get(ME).headers["Cache-Control"] == "no-store"
    assert client.get(ME).headers["Referrer-Policy"] == "no-referrer"
    other = web.test_client()
    other.set_cookie("crianzapp", anonymous)
    assert other.get(ME).status_code == 401
    other.set_cookie("crianzapp", cookie + "x")
    assert other.get(ME).status_code == 401
    assert client.get(AUTH + "logout").status_code == 405
    assert post(client, AUTH + "logout", token=old_csrf).status_code == 400
    assert post(client, AUTH + "logout").status_code == 204
    assert client.get_cookie("crianzapp") is None
    other.set_cookie("crianzapp", cookie)
    assert other.get(ME).status_code == 401


@pytest.mark.parametrize(
    "change",
    [
        "UPDATE identity_session SET last_used = clock_timestamp() - interval '31 minutes'",
        "UPDATE identity_session SET expires_at = clock_timestamp() - interval '1 second'",
        "UPDATE identity_account SET active = false",
    ],
)
def test_expiracion_y_cuenta_deshabilitada(identidad_app, change):
    web, admin = identidad_app
    client, email, _, _ = registrar(web, admin)
    assert login(client, email).status_code == 200
    editar(admin, change)
    assert client.get(ME).status_code == 401
    if "active" in change:
        assert login(client, email).status_code == 401
    cli = web.test_cli_runner()
    assert cli.invoke(args=["purgar-identidad"]).exit_code == 0
    assert cli.invoke(args=["purgar-identidad"]).exit_code == 0


def test_bloqueo_compartido_y_respuestas_neutras(identidad_app, variables):
    web, admin = identidad_app
    client, email, _, _ = registrar(web, admin)
    for _ in range(5):
        assert login(client, email, NEW_PASSWORD).status_code == 401
    other_web = create_app(cargar_configuracion(variables))
    try:
        assert login(other_web.test_client(), email).status_code == 401
    finally:
        base_de_datos(other_web).motor.dispose()
    editar(admin, "UPDATE identity_throttle SET expires_at = clock_timestamp() - interval '1 second'")
    assert login(client, email).status_code == 200
    editar(admin, "UPDATE identity_throttle SET attempts = 40")
    assert login(web.test_client(), email).status_code == 429


def test_recuperacion_atomica_y_cambio_revoca_todas(identidad_app):
    web, admin = identidad_app
    client, email, _, _ = registrar(web, admin)
    assert login(client, email).status_code == 200
    first = post(client, AUTH + "recovery", {"email": email})
    unknown = post(client, AUTH + "recovery", {"email": "unknown@example.com"})
    assert first.status_code == unknown.status_code == 202 and first.json == unknown.json
    reset = correo(web, email, "recovery")

    def consume():
        return post(
            web.test_client(), AUTH + "recovery/confirm", {"token": reset, "password": NEW_PASSWORD}
        ).status_code

    with ThreadPoolExecutor(max_workers=2) as workers:
        assert sorted(workers.map(lambda _: consume(), range(2))) == [204, 400]
    assert client.get(ME).status_code == 401
    assert login(client, email).status_code == 401
    assert login(client, email, NEW_PASSWORD).status_code == 200
    other = web.test_client()
    assert login(other, email, NEW_PASSWORD).status_code == 200
    assert post(client, AUTH + "password", {"current_password": NEW_PASSWORD, "password": PASSWORD}).status_code == 204
    assert other.get(ME).status_code == 401


def test_token_vencido_y_rotacion_de_recuperacion(identidad_app):
    web, admin = identidad_app
    client, email, _, verify = registrar(web, admin, verify=False)
    editar(admin, "UPDATE identity_token SET expires_at = clock_timestamp() - interval '1 second'")
    assert post(client, AUTH + "verify", {"token": verify}).status_code == 400
    user, email, _, _ = registrar(web, admin)
    for _ in range(2):
        assert post(user, AUTH + "recovery", {"email": email}).status_code == 202
        token = correo(web, email, "recovery")
        if _ == 0:
            previous = token
    assert post(user, AUTH + "recovery/confirm", {"token": previous, "password": NEW_PASSWORD}).status_code == 400
    editar(admin, "UPDATE identity_token SET expires_at = clock_timestamp() - interval '1 second'")
    assert post(user, AUTH + "recovery/confirm", {"token": token, "password": NEW_PASSWORD}).status_code == 400


def test_consentimiento_vigente_historial_y_version(identidad_app):
    web, admin = identidad_app
    client, email, _, _ = registrar(web, admin)
    assert login(client, email).status_code == 200
    path = ME + "/consents"
    values = {"purpose": "research", "version": "draft-1", "accepted": True}
    assert all(not option["accepted"] and option["draft"] for option in client.get(path).json["choices"])
    for _ in range(2):
        assert post(client, path, values).status_code == 204
    assert post(client, path, {**values, "account_id": str(uuid4())}).status_code == 400
    assert post(client, path, {**values, "accepted": False}).status_code == 204
    assert post(client, path, values).status_code == 204
    assert [o["purpose"] for o in client.get(path).json["choices"] if o["accepted"]] == ["research"]
    with admin.begin() as conn:
        assert conn.execute(text("SELECT count(*) FROM consent_record")).scalar_one() == 3
        conn.execute(text("UPDATE consent_version SET current_version = false WHERE purpose = 'research'"))
        conn.execute(
            text("""
            INSERT INTO consent_version (purpose, version, text_ref, draft, current_version, content)
            VALUES ('research', 'draft-2', 'consent/research/draft-2', true, true, 'BORRADOR sintético v2')
        """)
        )
    assert post(client, path, values).status_code == 409
    assert all(not option["accepted"] for option in client.get(path).json["choices"])
    assert client.get(ME).status_code == 200
    assert UUID(client.get(ME).json["account_id"])
    engine = base_de_datos(web).motor
    for sql in ("UPDATE consent_record SET accepted = false", "DELETE FROM consent_record", "TRUNCATE consent_record"):
        with engine.begin() as conn:
            assert conn.execute(text("SELECT current_user")).scalar_one() == "crianzapp_app"
            with pytest.raises(ProgrammingError):
                conn.execute(text(sql))


def test_https_prefijo_seguro_y_registro_cerrado(identidad_app, variables):
    web, admin = identidad_app
    _, email, _, _ = registrar(web, admin)
    staging = create_app(
        cargar_configuracion(
            {
                **variables,
                "CRIANZAPP_ENTORNO": "staging",
                "CRIANZAPP_HOSTS_PERMITIDOS": "localhost",
            }
        )
    )
    try:
        client = staging.test_client()
        origin = "https://localhost"
        csrf_response = client.get(AUTH + "csrf", base_url=origin)
        headers = {"X-CSRFToken": csrf_response.json["csrf_token"], "Referer": origin + "/ingresar"}
        denied = client.post(AUTH + "register", base_url=origin, json={}, headers=headers)
        assert denied.status_code == 503
        response = client.post(
            AUTH + "login", base_url=origin, json={"email": email, "password": PASSWORD}, headers=headers
        )
        cookie = response.headers["Set-Cookie"]
        assert response.status_code == 200
        assert cookie.startswith("__Host-crianzapp=s.")
        assert all(flag in cookie for flag in ("Secure", "HttpOnly", "SameSite=Lax", "Path=/"))
        assert "Domain=" not in cookie
    finally:
        base_de_datos(staging).motor.dispose()


def test_limite_progresivo_exacto_antes_de_argon2(identidad_app, monkeypatch):
    web, admin = identidad_app
    client, email, _, _ = registrar(web, admin)
    calls = []
    verify = Argon2id.verify

    def instrumentado(self, encoded, password):
        calls.append(True)
        return verify(self, encoded, password) if password == PASSWORD else False

    monkeypatch.setattr(Argon2id, "verify", instrumentado)
    for n in range(1, 6):
        assert login(client, email, NEW_PASSWORD).status_code == 401
        assert len(calls) == n
    for _ in range(2):
        assert login(client, email, NEW_PASSWORD).status_code == 401
        assert len(calls) == 5
    editar(admin, "UPDATE identity_throttle SET blocked_until = clock_timestamp() - interval '1 second'")
    assert login(client, email).status_code == 200
    assert len(calls) == 6


def test_presupuestos_concurrentes_compartidos_y_aislados(identidad_app):
    from concurrent.futures import ThreadPoolExecutor

    web, admin = identidad_app
    first = IdentidadPostgres(base_de_datos(web).motor)
    other = IdentidadPostgres(admin)
    key = uuid4().bytes
    scope = "login|pair|cuenta-a|ip-1"
    with ThreadPoolExecutor(max_workers=8) as workers:
        results = list(
            workers.map(
                lambda n: (first if n % 2 else other).limit(key, scope, 3, 600, progressive=True),
                range(8),
            )
        )
    assert sum(results) == 3
    assert first.limit(key, "login|pair|cuenta-a|ip-2", 3, 600, progressive=True)
    assert first.limit(key, "login|pair|cuenta-b|ip-1", 3, 600, progressive=True)
    assert first.limit(key, "login|ip|ip-1", 1, 600)
    assert not other.limit(key, "login|ip|ip-1", 1, 600)
    editar(admin, "UPDATE identity_throttle SET expires_at = clock_timestamp() - interval '1 second'")
    assert other.limit(key, scope, 3, 600, progressive=True)
    assert first.limit(key, "login|ip|ip-1", 1, 600)


def test_recuperacion_respuesta_neutra_en_cuatro_estados(identidad_app):
    from statistics import median
    from time import perf_counter_ns

    web, admin = identidad_app
    client, enabled, _, _ = registrar(web, admin)
    _, pending, _, _ = registrar(web, admin, verify=False)
    _, inactive, _, _ = registrar(web, admin)
    editar(admin, "UPDATE identity_account SET active = false WHERE email = :email", email=inactive)
    states = {"enabled": enabled, "pending": pending, "inactive": inactive, "missing": f"{uuid4().hex}@example.com"}
    timings = {state: [] for state in states}
    responses = []
    csrf_token = csrf(client)
    order = tuple(states)
    for n in range(5):
        for state in order[n % len(order) :] + order[: n % len(order)]:
            started = perf_counter_ns()
            responses.append(post(client, AUTH + "recovery", {"email": states[state]}, token=csrf_token))
            timings[state].append(perf_counter_ns() - started)
    print(
        "Recuperación local (mediana ms, cinco solicitudes por estado):",
        {state: round(median(samples) / 1_000_000, 2) for state, samples in timings.items()},
    )
    assert {
        (
            r.status_code,
            r.data,
            r.content_length,
            r.content_type,
            r.headers["Cache-Control"],
            r.headers["Referrer-Policy"],
            "Set-Cookie" in r.headers,
        )
        for r in responses
    } == {(202, responses[0].data, responses[0].content_length, "application/json", "no-store", "no-referrer", False)}
    assert all(UUID(r.headers["X-Request-ID"]) for r in responses)
    with admin.connect() as conn:
        recovery = (
            conn.execute(
                text("""
            SELECT a.email FROM identity_token t JOIN identity_account a ON t.account_id = a.id
            WHERE t.purpose = 'recovery'
        """)
            )
            .scalars()
            .all()
        )
    assert recovery == [enabled]


def test_login_pendiente_no_sobrevive_a_recuperacion(identidad_app, monkeypatch):
    from threading import Event

    web, admin = identidad_app
    client, email, _, _ = registrar(web, admin)
    assert post(client, AUTH + "recovery", {"email": email}).status_code == 202
    token = correo(web, email, "recovery")
    verified, resume = Event(), Event()
    verify = Argon2id.verify

    def instrumentado(self, encoded, password):
        valid = verify(self, encoded, password)
        if password == PASSWORD and valid:
            verified.set()
            assert resume.wait(timeout=10)
        return valid

    monkeypatch.setattr(Argon2id, "verify", instrumentado)
    with ThreadPoolExecutor(max_workers=1) as worker:
        future = worker.submit(lambda: login(web.test_client(), email))
        try:
            assert verified.wait(timeout=10)
            assert (
                post(client, AUTH + "recovery/confirm", {"token": token, "password": NEW_PASSWORD}).status_code == 204
            )
        finally:
            resume.set()
        assert future.result(timeout=10).status_code == 401
    assert login(client, email, NEW_PASSWORD).status_code == 200


def test_consentimiento_vuelve_a_validar_sesion_despues_de_logout(identidad_app, monkeypatch):
    from threading import Event

    from crianzapp.infrastructure.db.consentimiento import ConsentimientosPostgres

    web, admin = identidad_app
    client, email, _, _ = registrar(web, admin)
    assert login(client, email).status_code == 200
    other = web.test_client()
    other.set_cookie("crianzapp", client.get_cookie("crianzapp").value)
    stopped, resume = Event(), Event()
    original = ConsentimientosPostgres.record

    def instrumentado(self, *args):
        stopped.set()
        assert resume.wait(timeout=10)
        return original(self, *args)

    monkeypatch.setattr(ConsentimientosPostgres, "record", instrumentado)
    with ThreadPoolExecutor(max_workers=1) as worker:
        future = worker.submit(
            post, client, ME + "/consents", {"purpose": "service", "version": "draft-1", "accepted": True}
        )
        try:
            assert stopped.wait(timeout=10)
            assert post(other, AUTH + "logout").status_code == 204
        finally:
            resume.set()
        assert future.result(timeout=10).status_code == 401
    with admin.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM consent_record")).scalar_one() == 0


def test_evidencia_publicada_y_retirada_de_una_version_anterior(identidad_app):
    from hashlib import sha256

    web, admin = identidad_app
    client, email, _, _ = registrar(web, admin)
    assert login(client, email).status_code == 200
    path = ME + "/consents"
    values = {"purpose": "research", "version": "draft-1", "accepted": True}
    assert post(client, path, values).status_code == 204
    with pytest.raises(ProgrammingError, match="requiere una versión nueva"):
        editar(admin, "UPDATE consent_version SET content = 'Otro texto' WHERE purpose = 'research'")
    with admin.begin() as conn:
        conn.execute(text("UPDATE consent_version SET current_version = false WHERE purpose = 'research'"))
        conn.execute(
            text("""
            INSERT INTO consent_version (purpose, version, text_ref, draft, current_version, content)
            VALUES ('research', 'draft-revisado', 'research/revisado/es', true, true, 'BORRADOR en español')
        """)
        )
    choice = next(v for v in client.get(path).json["choices"] if v["purpose"] == "research")
    assert not choice["accepted"] and choice["prior_acceptance_version"] == "draft-1"
    assert choice["content_sha256"] == sha256(choice["content"].encode()).hexdigest()
    assert choice["published_at"] and choice["language"] == "es" and not choice["evidence_legacy"]
    for version in ("draft-revisado", "draft-revisado", "draft-1"):
        assert post(client, path, {**values, "version": version, "accepted": False}).status_code == 204
    with admin.connect() as conn:
        assert conn.execute(text("SELECT version, accepted FROM consent_record ORDER BY position")).all() == [
            ("draft-1", True),
            ("draft-1", False),
        ]


def test_fallo_del_almacenamiento_de_sesion_falla_cerrado(identidad_app, monkeypatch, caplog):
    from sqlalchemy.exc import SQLAlchemyError

    web, admin = identidad_app
    client, email, _, _ = registrar(web, admin)
    assert login(client, email).status_code == 200
    cookie = client.get_cookie("crianzapp").value

    def unavailable(*_args):
        raise SQLAlchemyError("detalle sintético que no se debe registrar")

    monkeypatch.setattr(IdentidadPostgres, "use_session", unavailable)
    response = client.get(ME)
    assert response.status_code == 401
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers["X-Request-ID"] in caplog.text
    assert cookie not in caplog.text and "detalle sintético" not in caplog.text
