"""Señales S9 con PostgreSQL real y asistente simulado. Ninguna comunicación externa."""

from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, SQLAlchemyError

from crianzapp.infrastructure.db import base_de_datos
from crianzapp.infrastructure.db.senales import SenalesPostgres
from crianzapp.sinteticos.sembrado import ESTUDIO_SINTETICO

from .navegador import correr_axe, ingresar, servido
from .test_autorizacion import consentimiento
from .test_checkins import ESTRES, _responder
from .test_identidad import PASSWORD, csrf, login, registrar
from .test_inscripcion import C01, _cuidadora, operacion  # noqa: F401

COLA = "/equipo/senales"
TURNO = "/api/v1/assistant/messages"
TEXTO = "Narrativa sintética que solo debería conocer el adaptador simulado."


class AsistenteRiesgo:
    def responder(self, mensaje, historial=None):
        return {
            "mode": "safety",
            "risk_category": "riesgo_adulto",
            "answer": "Orientación de seguridad del adaptador simulado.",
        }


@pytest.fixture
def asistente():
    return AsistenteRiesgo()


@pytest.fixture
def caso(operacion):  # noqa: F811
    web, admin, servicio, operador = operacion
    client, _email, cuenta, persona = _cuidadora(web, admin, servicio, operador)
    consentimiento(client, "service")
    consentimiento(client, "research")
    return web, admin, servicio, operador, client, cuenta, persona


def _equipo(caso, persona):
    web, admin, servicio, operador, _, _, _ = caso
    cliente, email, *_ = registrar(web, admin)
    servicio.asignar_facilitador(
        operador, servicio.cuenta(email, operador, ESTUDIO_SINTETICO, uuid4()), C01, persona, uuid4()
    )
    assert login(cliente, email).status_code == 200
    return cliente


def _enviar(client):
    return client.post(TURNO, json={"message": TEXTO}, headers={"X-CSRFToken": csrf(client)})


def _transicion(client, senal, accion):
    return client.post(
        f"/api/v1/team/signals/{senal}/transition", json={"accion": accion}, headers={"X-CSRFToken": csrf(client)}
    )


def test_chat_persiste_y_deduplica_una_senal_sin_narrativa(caso, caplog):
    _, admin, _, _, client, _, persona = caso
    primera = _enviar(client)
    segunda = _enviar(client)
    assert primera.status_code == segunda.status_code == 200
    assert "quedó registrada" in primera.json["notice"]
    assert "confirmado" in primera.json["notice"]
    with admin.connect() as conn:
        fila = conn.execute(
            text("SELECT participant_id, category, source, to_jsonb(s)::text FROM safety_signal s")
        ).one()
        assert fila[:3] == (persona, "riesgo_adulto", "chat") and TEXTO not in fila[3]
        assert conn.execute(text("SELECT count(*) FROM audit_event WHERE action = 'safety_emit'")).scalar_one() == 1
    assert TEXTO not in caplog.text


def test_fallo_de_registro_del_chat_se_indica_y_puede_reintentarse(caso, monkeypatch, caplog):
    _, admin, _, _, client, _, _ = caso

    def fuera_de_servicio(*args):
        raise SQLAlchemyError(TEXTO)

    with monkeypatch.context() as parche:
        parche.setattr(SenalesPostgres, "_crear", staticmethod(fuera_de_servicio))
        turno = _enviar(client)
    assert turno.json["mode"] == "safety"
    assert "no quedó registrada" in turno.json["notice"]
    assert "signal_write_failed" in caplog.text and TEXTO not in caplog.text
    assert "quedó registrada" in _enviar(client).json["notice"]
    with admin.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM safety_signal")).scalar_one() == 1


def test_estres_registra_senal_y_respuesta_en_una_misma_transaccion(caso, monkeypatch):
    _, admin, _, _, client, _, _ = caso
    client.get("/mi-cuenta")
    clave = uuid4()

    def fuera_de_servicio(*args):
        raise SQLAlchemyError(TEXTO)

    with monkeypatch.context() as parche:
        parche.setattr(SenalesPostgres, "_crear", staticmethod(fuera_de_servicio))
        assert _responder(client, ESTRES | {"valor": 5}, clave).status_code == 503
    with admin.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM checkin_response")).scalar_one() == 0
    assert _responder(client, ESTRES | {"valor": 5}, clave).status_code == 201
    assert _responder(client, ESTRES | {"valor": 5}, clave).status_code == 200
    with admin.connect() as conn:
        assert conn.execute(text("SELECT category, source FROM safety_signal")).one() == ("estres", "checkin")


def test_cola_asignacion_concurrente_seguimiento_y_cierre_auditados(caso):
    _, admin, _, _, cuidador, _, persona = caso
    assert _enviar(cuidador).status_code == 200
    general = _equipo(caso, None)
    actores = [_equipo(caso, persona), _equipo(caso, persona)]
    with admin.connect() as conn:
        senal = conn.execute(text("SELECT id FROM safety_signal")).scalar_one()
    assert cuidador.get(COLA).status_code == general.get(COLA).status_code == 404
    assert b"Riesgo de da" in actores[0].get(COLA).data
    assert _transicion(actores[0], senal, "cerrar").status_code == 409
    with ThreadPoolExecutor(max_workers=2) as hilos:
        estados = list(hilos.map(lambda a: _transicion(a, senal, "asignar").status_code, actores))
    assert sorted(estados) == [204, 404]
    ganador = actores[estados.index(204)]
    assert _transicion(ganador, senal, "atender").status_code == 204
    assert _transicion(ganador, senal, "cerrar").status_code == 204
    assert _transicion(ganador, senal, "cerrar").status_code == 204
    assert b"No hay se" in ganador.get(COLA).data
    with admin.connect() as conn:
        acciones = (
            conn.execute(
                text("""
            SELECT action FROM audit_event
            WHERE object_id = :s AND outcome = 'success' ORDER BY occurred_at
        """),
                {"s": senal},
            )
            .scalars()
            .all()
        )
        assert acciones == ["safety_emit", "safety_assign", "safety_acknowledge", "safety_close"]


def test_inactividad_es_idempotente_y_no_concede_ejecucion_al_rol_web(caso):
    web, admin, servicio, operador, cuidador, _, persona = caso
    with admin.begin() as conn:
        conn.execute(
            text("UPDATE program_cohort SET starts_on = current_date - 9, weeks = 3 WHERE id = :c"), {"c": C01}
        )
        conn.execute(
            text("UPDATE study_membership SET started_at = now() - interval '8 days' WHERE participant_id = :p"),
            {"p": persona},
        )
    with pytest.raises(DBAPIError), base_de_datos(web).motor.begin() as conn:
        conn.execute(
            text("SELECT study_signal_inactivity(:o, :e, :r)"), {"o": operador, "e": ESTUDIO_SINTETICO, "r": uuid4()}
        )
    assert servicio.senales_inactividad(operador, ESTUDIO_SINTETICO, uuid4()) == 1
    assert servicio.senales_inactividad(operador, ESTUDIO_SINTETICO, uuid4()) == 0
    facilitador = _equipo(caso, persona)
    with admin.connect() as conn:
        senal = conn.execute(text("SELECT id FROM safety_signal WHERE category = 'inactividad'")).scalar_one()
    for paso in ("asignar", "atender", "cerrar"):
        assert _transicion(facilitador, senal, paso).status_code == 204
    assert servicio.senales_inactividad(operador, ESTUDIO_SINTETICO, uuid4()) == 0
    consentimiento(cuidador, "research", False)
    assert servicio.senales_inactividad(operador, ESTUDIO_SINTETICO, uuid4()) == 0


@pytest.mark.e2e
def test_facilitador_puede_revisar_y_cerrar_una_senal_en_chromium(caso):
    web, admin, servicio, operador, cuidador, _, persona = caso
    assert _enviar(cuidador).status_code == 200
    _, email, *_ = registrar(web, admin)
    servicio.asignar_facilitador(
        operador, servicio.cuenta(email, operador, ESTUDIO_SINTETICO, uuid4()), C01, persona, uuid4()
    )
    with servido(web) as (base, navegador):
        pagina = ingresar(navegador, base, email, PASSWORD)
        pagina.goto(base + COLA)
        assert correr_axe(pagina) == []
        for titulo in ("Asignarme", "Marcar revisada", "Cerrar"):
            with pagina.expect_navigation():
                pagina.get_by_role("button", name=titulo, exact=True).click()
        pagina.get_by_text("No hay señales pendientes en tus asignaciones.").wait_for()
