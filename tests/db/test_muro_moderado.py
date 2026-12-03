"""Premoderación, seudónimos, reportes y bloqueo en PostgreSQL y Chromium."""

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy import event, text

from crianzapp import create_app
from crianzapp.config import cargar_configuracion
from crianzapp.domain.authorization.modelo import Rol
from crianzapp.infrastructure.db import base_de_datos
from crianzapp.infrastructure.db.estudio import OperadorGrants
from crianzapp.sinteticos.sembrado import ESTUDIO_SINTETICO

from .navegador import correr_axe, ingresar, servido
from .test_autorizacion import consentimiento
from .test_identidad import PASSWORD, csrf, login, registrar
from .test_inscripcion import C01, C02, _cuidadora, operacion  # noqa: F401

API = "/api/v1/muro/publicaciones"
TEXTO = "Hoy nos tomamos un momento para escucharnos."


@pytest.fixture
def muro(operacion, variables):  # noqa: F811
    _, admin, servicio, operador = operacion
    app = create_app(cargar_configuracion(variables), muro_postgres=True)
    motor = base_de_datos(app).motor

    @event.listens_for(motor, "connect")
    def como_app(raw, _record):
        with raw.cursor() as cursor:
            cursor.execute("SET ROLE crianzapp_app")
        raw.commit()

    autor, email, cuenta, persona = _cuidadora(app, admin, servicio, operador)
    lector, *_ = _cuidadora(app, admin, servicio, operador)
    otra_cohorte, *_ = _cuidadora(app, admin, servicio, operador, C02)
    for cliente in (autor, lector, otra_cohorte):
        consentimiento(cliente, "service")
    moderador, correo, *_ = registrar(app, admin)
    OperadorGrants(admin).asignar(
        servicio.cuenta(correo, operador, ESTUDIO_SINTETICO, uuid4()),
        Rol.MODERATOR,
        ESTUDIO_SINTETICO,
        None,
        None,
        datetime.now(UTC),
        None,
        "operations",
        uuid4(),
    )
    assert login(moderador, correo).status_code == 200
    yield app, admin, autor, lector, otra_cohorte, moderador, email, cuenta, persona
    motor.dispose()


def _post(cliente, ruta, contenido):
    return cliente.post(ruta, json=contenido, headers={"X-CSRFToken": csrf(cliente)})


def _publicar(cliente, texto=TEXTO, anonima=True):
    return _post(cliente, API, {"tipo": "historia", "texto": texto, "anonima": anonima})


def test_premoderacion_reacciones_reportes_y_bloqueo(muro):
    _, admin, autor, lector, ajeno, moderador, correo, cuenta, persona = muro
    assert _publicar(autor, "<b>formato</b>").status_code == 400
    assert _publicar(autor, "Correo persona@example.com").status_code == 400
    creada = _publicar(autor, anonima=False)
    assert creada.status_code == 201
    ruta = f"{API}/{creada.json['id']}"
    assert TEXTO.encode() not in lector.get("/muro").data
    assert _post(lector, ruta + "/moderacion", {"accion": "aprobar"}).status_code == 404
    assert TEXTO.encode() in moderador.get("/equipo/muro").data
    assert _post(moderador, ruta + "/moderacion", {"accion": "aprobar"}).status_code == 204
    feed = lector.get("/muro").data
    assert TEXTO.encode() in feed and b"Familia" in feed
    assert all(str(x).encode() not in feed for x in (correo, cuenta, persona))
    assert TEXTO.encode() not in ajeno.get("/muro").data
    assert _post(ajeno, ruta + "/reacciones", {"tipo": "apoyo"}).status_code == 404
    assert _post(lector, ruta + "/reacciones", {"tipo": "apoyo"}).json["conteo"] == 1
    assert _post(lector, ruta + "/reacciones", {"tipo": "apoyo"}).json["conteo"] == 1
    assert _post(lector, ruta + "/reportes", {}).status_code == 204
    assert TEXTO.encode() not in lector.get("/muro").data
    assert _post(moderador, ruta + "/moderacion", {"accion": "bloquear"}).status_code == 204
    assert _publicar(autor).status_code == 403
    assert _post(moderador, ruta + "/moderacion", {"accion": "aprobar"}).status_code == 409
    with admin.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM wall_reaction")).scalar_one() == 1
        eventos = (
            conn.execute(text("SELECT action FROM audit_event WHERE object_kind = 'wall_post' ORDER BY occurred_at"))
            .scalars()
            .all()
        )
        assert eventos == ["wall_post", "wall_approve", "wall_report", "wall_block"]


def test_pregunta_semanal_y_retira_visibilidad_con_consentimiento(muro):
    _, _, autor, lector, ajeno, moderador, *_ = muro
    pregunta = f"/api/v1/muro/cohortes/{C01}/preguntas"
    assert _post(lector, pregunta, {"texto": "¿Qué les ayudó esta semana?"}).status_code == 404
    assert _post(moderador, pregunta, {"texto": "¿Qué les ayudó esta semana?"}).status_code == 201
    assert b"les ayud" in lector.get("/muro").data
    assert b"les ayud" not in ajeno.get("/muro").data
    creada = _publicar(autor)
    ruta = f"{API}/{creada.json['id']}/moderacion"
    assert _post(moderador, ruta, {"accion": "aprobar"}).status_code == 204
    consentimiento(autor, "service", False)
    assert TEXTO.encode() not in lector.get("/muro").data


@pytest.mark.e2e
def test_publicacion_real_en_cola_en_chromium(muro):
    app, _, _, _, _, moderador, email, *_ = muro
    with servido(app) as (base, navegador):
        pagina = ingresar(navegador, base, email, PASSWORD)
        pagina.goto(base + "/muro")
        assert correr_axe(pagina) == []
        pagina.get_by_label("Tu mensaje").fill(TEXTO)
        pagina.get_by_role("button", name="Enviar a revisión").click()
        pagina.get_by_text("quedó en revisión", exact=False).wait_for()
    assert TEXTO.encode() in moderador.get("/equipo/muro").data
