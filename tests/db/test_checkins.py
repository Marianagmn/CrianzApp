"""S7 con el rol web, PostgreSQL 16 y la interfaz de Mariana."""

from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from sqlalchemy import text

from crianzapp.sinteticos.contenido_ejemplo import sembrar_contenido

from .navegador import correr_axe, ingresar, servido
from .test_autorizacion import consentimiento
from .test_biblioteca import SLUG, _completar, _cuidador
from .test_identidad import PASSWORD, csrf, login
from .test_inscripcion import C01, _cuidadora, operacion  # noqa: F401

API = "/api/v1/checkins"
ESTRES = {"tipo": "estres", "momento": "inicio_sesion", "valor": 4}
MODULO = {"tipo": "modulo", "momento": "fin_modulo", "modulo": SLUG, "valor": 3}
PRACTICA = {"tipo": "practica", "momento": "semana", "modulo": SLUG, "valor": 2}


@pytest.fixture
def cuidadora(operacion):  # noqa: F811
    web, admin, servicio, operador = operacion
    sembrar_contenido(admin)
    client, email, cuenta, participante = _cuidadora(web, admin, servicio, operador)
    consentimiento(client, "service")
    consentimiento(client, "research")
    return web, admin, client, email, cuenta, participante


def _responder(client, datos, clave=None):
    return client.post(API, json=datos, headers={"X-CSRFToken": csrf(client), "Idempotency-Key": str(clave or uuid4())})


def test_el_servidor_ofrece_y_verifica_la_clave_y_el_consentimiento(cuidadora):
    _web, admin, client, _email, _cuenta, _participante = cuidadora
    clave = uuid4()
    assert _responder(client, ESTRES, clave).status_code == 409
    assert b'data-tipo="estres"' in client.get("/mi-cuenta").data
    assert _responder(client, ESTRES, clave).status_code == 201
    assert _responder(client, ESTRES, clave).status_code == 200
    assert _responder(client, ESTRES | {"valor": 5}, clave).json["error"]["code"] == "idempotency_conflict"
    assert _responder(client, ESTRES).json["error"]["code"] == "checkin_window"
    assert b'data-tipo="estres"' not in client.get("/mi-cuenta").data
    consentimiento(client, "service", False)
    assert _responder(client, ESTRES, clave).status_code == 403

    with admin.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM checkin_offer")).scalar_one() == 1
        assert conn.execute(text("SELECT value FROM checkin_response")).scalar_one() == 4


def test_api_solo_admite_titular_sesion_y_cuerpo_valido(cuidadora):
    web, admin, client, _email, _cuenta, _participante = cuidadora
    client.get("/mi-cuenta")
    assert _responder(web.test_client(), ESTRES).status_code == 401
    visitante = _cuidador(web, admin)
    assert _responder(visitante, ESTRES).status_code == 403
    assert client.post(API, json=ESTRES).status_code == 400
    assert _responder(client, ESTRES, "no-es-uuid").status_code == 400
    for contenido in (
        ESTRES | {"valor": True},
        ESTRES | {"valor": 6},
        ESTRES | {"omitido": True},
        ESTRES | {"participante": str(uuid4())},
        ESTRES | {"comentario": "x"},
        ESTRES | {"momento": "semana"},
        MODULO | {"modulo": ""},
        MODULO | {"comentario": " "},
    ):
        assert _responder(client, contenido).status_code == 400


def test_envios_concurrentes_con_claves_repetidas_y_distintas(cuidadora):
    web, admin, client, _email, _cuenta, _participante = cuidadora
    client.get("/mi-cuenta")
    clave = uuid4()

    def enviar(clave):
        otro = web.test_client()
        otro._cookies = client._cookies.copy()
        return _responder(otro, ESTRES, clave).status_code

    with ThreadPoolExecutor(max_workers=6) as hilos:
        respuestas = list(hilos.map(enviar, [clave] * 6))
    assert sorted(respuestas) == [200] * 5 + [201]
    with ThreadPoolExecutor(max_workers=4) as hilos:
        assert list(hilos.map(enviar, [uuid4() for _ in range(4)])) == [409] * 4
    with admin.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM checkin_response")).scalar_one() == 1


def test_modulo_practica_y_telemetria_seudonimizada(cuidadora, caplog):
    _web, admin, client, email, cuenta, participante = cuidadora
    client.post("/api/v1/auth/logout", headers={"X-CSRFToken": csrf(client)})
    assert login(client, email).status_code == 200
    url = f"/biblioteca/modulo/{SLUG}"
    assert b'data-tipo="modulo"' not in client.get(url).data
    assert client.get(url).status_code == 200
    assert _responder(client, MODULO).status_code == 409
    assert _completar(client).status_code == _completar(client).status_code == 204
    vista = client.get(url)
    assert b'data-tipo="modulo"' in vista.data and b'data-tipo="practica"' in vista.data
    marcador = "Fue útil para persona@example.com"
    consentimiento(client, "research", False)
    assert _responder(client, MODULO | {"comentario": marcador}).status_code == 403
    consentimiento(client, "research")
    assert _responder(client, MODULO | {"comentario": marcador}).status_code == 201
    assert _responder(client, PRACTICA).status_code == 201
    assert _responder(client, PRACTICA).status_code == 409

    with admin.connect() as conn:
        filas = conn.execute(
            text("""
            SELECT kind, participant_id, cohort_id, estimated_seconds FROM study_activity ORDER BY occurred_at
        """)
        ).all()
        assert [f.kind for f in filas] == ["inicio_sesion", "modulo_abierto", "modulo_completado"]
        assert all(f.participant_id == participante != cuenta and f.cohort_id == C01 for f in filas)
        assert 0 <= filas[-1].estimated_seconds <= 1200
        assert (
            conn.execute(text("SELECT sentiment FROM checkin_response WHERE kind = 'modulo'")).scalar_one()
            == "positivo"
        )
        for tabla in ("checkin_offer", "checkin_response", "study_activity"):
            valores = conn.execute(text(f"SELECT to_jsonb(t)::text FROM {tabla} t")).scalars()  # noqa: S608
            assert all(marcador not in json and email not in json for json in valores)
    assert marcador not in caplog.text


def test_una_oferta_vencida_no_acepta_respuestas(cuidadora):
    _web, admin, client, _email, _cuenta, _participante = cuidadora
    assert b'data-tipo="estres"' in client.get("/mi-cuenta").data
    with admin.begin() as conn:
        conn.execute(
            text("""
            UPDATE checkin_offer SET offered_at = clock_timestamp() - interval '2 days',
                                      expires_at = clock_timestamp() - interval '1 day'
        """)
        )
    assert _responder(client, ESTRES).status_code == 409


@pytest.mark.e2e
def test_checkin_real_en_chromium_y_axe(cuidadora):
    web, admin, _client, email, _cuenta, _participante = cuidadora
    with servido(web) as (base, navegador):
        pagina = ingresar(navegador, base, email, PASSWORD)
        pagina.locator('[data-tipo="estres"] [data-valor="4"]').click()
        pagina.get_by_text("¡Gracias! Quedó guardado.").wait_for()
        assert correr_axe(pagina) == []
        pagina.reload()
        assert pagina.locator('[data-tipo="estres"]').count() == 0
    with admin.connect() as conn:
        assert conn.execute(text("SELECT value FROM checkin_response")).scalar_one() == 4


def test_traslado_preserva_la_cohorte_de_un_checkin_omitido(operacion, cuidadora):  # noqa: F811
    from .test_inscripcion import C02

    _web, _admin, servicio, operador = operacion
    _web, admin, client, email, _cuenta, participante = cuidadora
    client.get("/mi-cuenta")
    omitido = {"tipo": "estres", "momento": "inicio_sesion", "omitido": True}
    assert _responder(client, omitido).status_code == 201
    assert servicio.trasladar(operador, participante, C02, uuid4())
    assert login(client, email).status_code == 200
    assert _responder(client, ESTRES).status_code == 409

    with admin.connect() as conn:
        fila = conn.execute(
            text("""
            SELECT o.cohort_id, r.value FROM checkin_offer o JOIN checkin_response r ON r.offer_id = o.id
        """)
        ).one()
        assert fila.cohort_id == C01 and fila.value is None
        assert conn.execute(text("SELECT count(*) FROM study_membership")).scalar_one() == 2
