"""S10: etapas, puntuación, versiones y permiso de exportación bajo el rol web."""

import csv
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from io import StringIO
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text

from crianzapp.domain.authorization.modelo import Rol
from crianzapp.infrastructure.db.estudio import OperadorGrants
from crianzapp.infrastructure.db.instrumentos import programar
from crianzapp.infrastructure.instrumentos import cargar
from crianzapp.sinteticos.sembrado import ESTUDIO_SINTETICO

from .navegador import correr_axe, ingresar, servido
from .test_autorizacion import consentimiento
from .test_identidad import PASSWORD, csrf, login, registrar
from .test_inscripcion import C01, _cuidadora, operacion  # noqa: F401

API = "/api/v1/instrumentos/nps/respuestas"
EXPORT = "/api/v1/research/exports"
RESPUESTA = {"version": "nps-1", "respuestas": {"n01": 10}}


@pytest.fixture
def estudio(operacion):  # noqa: F811
    web, admin, servicio, operador = operacion
    client, email, cuenta, participante = _cuidadora(web, admin, servicio, operador)
    consentimiento(client, "service")
    consentimiento(client, "research")
    ahora = datetime.now(UTC)
    with admin.begin() as conn:
        programar(conn, C01, cargar("nps"), "pre", ahora - timedelta(minutes=1), ahora + timedelta(minutes=5))
    return web, admin, client, email, cuenta, participante


def _guardar(client, cuerpo=RESPUESTA, clave=None):
    return client.post(
        API, json=cuerpo, headers={"X-CSRFToken": csrf(client), "Idempotency-Key": str(clave or uuid4())}
    )


def _investigadora(estudio):
    web, admin, *_ = estudio
    client, email, *_ = registrar(web, admin)
    with admin.connect() as conn:
        account = conn.execute(text("SELECT id FROM identity_account WHERE email = :e"), {"e": email}).scalar_one()
    OperadorGrants(admin).asignar(
        account, Rol.RESEARCHER, ESTUDIO_SINTETICO, None, None, datetime.now(UTC), None, "protocol", uuid4()
    )
    assert login(client, email).status_code == 200
    return client


def _pedir(client, estudio=ESTUDIO_SINTETICO):
    return client.post(EXPORT, json={"estudio": str(estudio)}, headers={"X-CSRFToken": csrf(client)})


def test_version_puntuacion_validacion_y_consentimiento(estudio):
    _, admin, client, *_ = estudio
    assert b"nps-1" in client.get("/instrumentos/nps").data
    assert _guardar(client, RESPUESTA | {"version": "antigua"}).status_code == 409
    assert _guardar(client, RESPUESTA | {"respuestas": {"n01": True}}).status_code == 400
    assert _guardar(client, RESPUESTA | {"total": 100}).status_code == 400
    clave = uuid4()
    assert _guardar(client, clave=clave).status_code == 201
    assert _guardar(client, clave=clave).status_code == 200
    assert _guardar(client, RESPUESTA | {"respuestas": {"n01": 0}}, clave).status_code == 409
    consentimiento(client, "research", False)
    assert _guardar(client, clave=clave).status_code == 403
    with admin.connect() as conn:
        assert conn.execute(text("SELECT total FROM instrument_response")).scalar_one() == 100


def test_programacion_inmutable_y_envios_concurrentes(estudio):
    web, admin, client, *_ = estudio
    ahora = datetime.now(UTC)
    nps = cargar("nps")
    with pytest.raises(ValueError, match="cruza"), admin.begin() as conn:
        programar(conn, C01, nps, "post", ahora, ahora + timedelta(minutes=2))
    with pytest.raises(ValueError, match="cambió"), admin.begin() as conn:
        programar(conn, C01, replace(nps, nombre="Otra definición"), "post", ahora, ahora + timedelta(days=1))
    with admin.begin() as conn:
        programar(conn, C01, nps, "post", ahora + timedelta(days=1), ahora + timedelta(days=2))
        programar(conn, C01, nps, "seguimiento", ahora + timedelta(days=10), ahora + timedelta(days=11))

    def enviar(_):
        otro = web.test_client()
        otro._cookies = client._cookies.copy()
        return _guardar(otro).status_code

    with ThreadPoolExecutor(max_workers=4) as hilos:
        assert sorted(hilos.map(enviar, range(4))) == [201, 409, 409, 409]


def test_exportacion_autorizada_caducable_revocable_sin_identidad(estudio):
    web, admin, cuidador, email, cuenta, persona = estudio
    assert _guardar(cuidador).status_code == 201
    investigadora = _investigadora(estudio)
    otra_investigadora = _investigadora(estudio)
    assert _pedir(cuidador).status_code == 404
    assert _pedir(investigadora, uuid4()).status_code == 404
    creada = _pedir(investigadora)
    assert creada.status_code == 201
    url = creada.json["descarga"]
    assert web.test_client().get(url).status_code == 401
    assert otra_investigadora.get(url).status_code == 404
    descarga = investigadora.get(url)
    assert descarga.status_code == 200 and descarga.headers["Cache-Control"] == "no-store"
    filas = list(csv.DictReader(StringIO(descarga.get_data(as_text=True))))
    assert len(filas) == 1 and filas[0]["total"] == "100.00"
    assert all(str(valor).encode() not in descarga.data for valor in (email, cuenta, persona))
    consentimiento(cuidador, "research", False)
    assert len(list(csv.DictReader(StringIO(investigadora.get(url).get_data(as_text=True))))) == 0
    assert investigadora.delete(url, headers={"X-CSRFToken": csrf(investigadora)}).status_code == 204
    assert investigadora.get(url).status_code == 404
    vencida = _pedir(investigadora).json["descarga"]
    with admin.begin() as conn:
        conn.execute(
            text("""
                UPDATE research_export SET created_at = now() - interval '1 hour',
                                           expires_at = now() - interval '1 minute' WHERE id = :id
            """),
            {"id": UUID(vencida.rsplit("/", 1)[-1])},
        )
    assert investigadora.get(vencida).status_code == 404


@pytest.mark.e2e
def test_questionario_real_de_la_etapa_pre_en_chromium(estudio):
    web, admin, _, email, *_ = estudio
    with servido(web) as (base, navegador):
        pagina = ingresar(navegador, base, email, PASSWORD)
        pagina.get_by_role("link", name="Cuestionarios disponibles").click()
        pagina.get_by_role("link", name="Recomendación (NPS)").click()
        assert correr_axe(pagina) == []
        pagina.locator('[name="n01"][value="10"]').check()
        pagina.get_by_role("button", name="Enviar respuestas").click()
        pagina.get_by_text("¡Gracias! Tus respuestas quedaron guardadas.").wait_for()
    with admin.connect() as conn:
        assert conn.execute(text("SELECT total FROM instrument_response")).scalar_one() == 100


def test_solicitar_exportacion_exige_autenticacion_reciente(estudio):
    _, admin, _, _, _, _ = estudio
    investigadora = _investigadora(estudio)
    with admin.begin() as conn:
        conn.execute(
            text("""
            UPDATE identity_session SET created_at = clock_timestamp() - interval '16 minutes'
            WHERE account_id IN (SELECT account_id FROM role_grant WHERE role = 'researcher')
        """)
        )
    assert _pedir(investigadora).status_code == 403
