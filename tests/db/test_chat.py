"""T-CHAT con PostgreSQL: ni la pregunta ni la respuesta quedan en la BD ni en los logs."""

import logging

import pytest
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError

from crianzapp.infrastructure.db import base_de_datos

from .test_autorizacion import consentimiento
from .test_identidad import csrf, login, registrar

PREGUNTA = "Mi hija Valentina Restrepo del jardín Arcoíris muerde a otros niños"
RESPUESTA = "Respuesta-única-7f3a: acompáñala con calma [Fuente 1]."
MENSAJES = "/api/v1/assistant/messages"


class AsistenteFalso:
    def __init__(self):
        self.historiales = []

    def responder(self, mensaje, historial=None):
        self.historiales.append(list(historial or []))
        return {
            "answer": RESPUESTA,
            "mode": "agent",
            "notice": None,
            "sources": [{"fuente": 1, "origen": "base", "documento": "Doc", "texto": PREGUNTA, "citada": True}],
            "tool_calls": [{"tool": "buscar_en_base", "argumentos": {"consulta": mensaje}}],
            "llm_calls": 2,
            "tokens": 500,
            "latencia_ms": 12.0,
            "principle": "correccion",
            "abstained": False,
            "escalated": False,
        }


@pytest.fixture
def asistente():
    return AsistenteFalso()


def _cuidador(web, admin, servicio=True):
    client, email, _datos, _token = registrar(web, admin)
    assert login(client, email).status_code == 200
    if servicio:
        consentimiento(client, "service")
    return client


def _enviar(client, mensaje=PREGUNTA):
    return client.post(MENSAJES, json={"message": mensaje}, headers={"X-CSRFToken": csrf(client)})


def _volcado(admin):
    """Todo el contenido de todas las tablas del esquema público, como texto."""
    with admin.connect() as conn:
        tablas = conn.execute(text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")).scalars().all()
        return "\n".join(
            str(conn.execute(text(f"SELECT coalesce(json_agg(t)::text, '') FROM \"{tabla}\" t")).scalar_one())  # noqa: S608  # nosec B608
            for tabla in tablas
        )


def test_ni_la_pregunta_ni_la_respuesta_quedan_en_bd_ni_logs(identidad_app, asistente, caplog):
    web, admin = identidad_app
    client = _cuidador(web, admin)

    with caplog.at_level(logging.DEBUG):
        respuesta = _enviar(client)
        segunda = _enviar(client, "¿Y si lo hace en el parque?")

    assert respuesta.status_code == 200 and segunda.status_code == 200
    assert respuesta.json["answer"] == RESPUESTA
    assert respuesta.json["sources"] == [{"fuente": 1, "origen": "base", "documento": "Doc"}]  # sin el contexto
    assert respuesta.headers["Cache-Control"] == "no-store"
    assert [t["content"] for t in asistente.historiales[1]] == [PREGUNTA, RESPUESTA]  # historial del servidor
    volcado = _volcado(admin)
    for secreto in (PREGUNTA, "Valentina", "Arcoíris", RESPUESTA, "7f3a", "parque"):
        assert secreto not in volcado
        assert secreto not in caplog.text
    with admin.connect() as conn:
        filas = conn.execute(text("SELECT mode, tools, principle, abstained, escalated FROM assistant_turn")).all()
    assert [tuple(f) for f in filas] == [("agent", ["buscar_en_base"], "correccion", False, False)] * 2


def test_csrf_consentimiento_y_longitud(identidad_app):
    web, admin = identidad_app
    sin_servicio = _cuidador(web, admin, servicio=False)
    client = _cuidador(web, admin)

    assert client.post(MENSAJES, json={"message": "hola"}).status_code == 400  # sin CSRF
    assert _enviar(sin_servicio).status_code == 403
    assert sin_servicio.get("/asistente").status_code == 403
    assert _enviar(client, "x" * 1001).status_code == 400
    extra = client.post(MENSAJES, json={"message": "hola", "history": []}, headers={"X-CSRFToken": csrf(client)})
    assert extra.status_code == 400  # el navegador ya no puede mandar historial
    assert web.test_client().post(MENSAJES, json={"message": "hola"}).status_code in (400, 401)


def test_nueva_conversacion_y_pantalla(identidad_app, asistente):
    web, admin = identidad_app
    client = _cuidador(web, admin)
    _enviar(client)

    borrado = client.delete("/api/v1/assistant/conversation", headers={"X-CSRFToken": csrf(client)})
    _enviar(client)
    pantalla = client.get("/asistente")

    assert borrado.status_code == 204
    assert asistente.historiales[-1] == []
    assert pantalla.status_code == 200 and "data-chat" in pantalla.get_data(as_text=True)


def test_el_rol_de_la_app_solo_inserta_turnos(identidad_app):
    web, admin = identidad_app
    _enviar(_cuidador(web, admin))

    with base_de_datos(web).motor.connect() as conn, pytest.raises(ProgrammingError):
        conn.execute(text("SELECT * FROM assistant_turn"))


@pytest.mark.parametrize("asistente", [None])
def test_sin_asistente_el_chat_no_esta_disponible(identidad_app, asistente):
    web, admin = identidad_app
    client = _cuidador(web, admin)

    assert _enviar(client).status_code == 503
    pagina = client.get("/asistente").get_data(as_text=True)
    assert "todavía no está disponible" in pagina and "chat.js" not in pagina
