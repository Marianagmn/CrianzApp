"""RF-13 sobre PostgreSQL, con permisos reales y sesiones distintas."""

from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from sqlalchemy import text

from crianzapp.sinteticos.sembrado import ESTUDIO_SINTETICO

from .test_autorizacion import consentimiento
from .test_identidad import csrf, login, registrar
from .test_inscripcion import C01, C02, _cuidadora, operacion  # noqa: F401

SOLICITUDES = "/api/v1/support/requests"
EQUIPO = "/api/v1/team/support-requests"
PREFERENCIAS = {"categoria": "practica", "horario": "manana", "canal": "llamada"}


def _crear(cliente, clave=None, datos=PREFERENCIAS):
    return cliente.post(
        SOLICITUDES,
        json=datos,
        headers={
            "X-CSRFToken": csrf(cliente),
            "Idempotency-Key": str(clave or uuid4()),
        },
    )


def _equipo(fixture, participante, cohorte=C01):
    web, admin, servicio, operador = fixture
    cliente, correo, _, _ = registrar(web, admin)
    cuenta = servicio.cuenta(correo, operador, ESTUDIO_SINTETICO, uuid4())
    grant = servicio.asignar_facilitador(operador, cuenta, cohorte, participante, uuid4())
    assert login(cliente, correo).status_code == 200
    return cliente, grant, correo


def _accion(cliente, ticket, accion):
    return cliente.post(
        f"{EQUIPO}/{ticket}/transition", json={"accion": accion}, headers={"X-CSRFToken": csrf(cliente)}
    )


def test_ambito_individual_consentimiento_y_cancelacion(operacion):  # noqa: F811
    web, admin, servicio, operador = operacion
    cuidador, _, _, participante = _cuidadora(web, admin, servicio, operador)
    otro, _, _, _ = _cuidadora(web, admin, servicio, operador, C02)
    cohortal, _, _ = _equipo(operacion, None)
    facilitador, _, correo_facilitador = _equipo(operacion, participante)
    assert web.test_client().get(SOLICITUDES).status_code == 401
    assert _crear(cuidador).status_code == 403
    consentimiento(cuidador, "service")
    assert _crear(cuidador).status_code == 403
    consentimiento(cuidador, "contact")
    assert cuidador.post(SOLICITUDES, json=PREFERENCIAS).status_code == 400
    assert _crear(cuidador, datos=PREFERENCIAS | {"relato": "inventado"}).status_code == 400
    clave = uuid4()
    primera = _crear(cuidador, clave)
    assert primera.status_code == 201
    assert primera.json["estado"] == "asignada" and primera.json["plazo_confirmado"] is False
    ticket = primera.json["id"]
    assert _crear(cuidador, clave).json["id"] == ticket
    assert _crear(cuidador, clave, PREFERENCIAS | {"canal": "plataforma"}).status_code == 409
    assert _crear(cuidador).status_code == 409
    consentimiento(otro, "service")
    consentimiento(otro, "contact")
    assert otro.get(SOLICITUDES).json["solicitudes"] == []
    assert cohortal.get(EQUIPO).status_code == 404
    assert _accion(cohortal, ticket, "cerrar").status_code == 404
    assert facilitador.get(EQUIPO).json["solicitudes"][0]["id"] == ticket
    assert "assigned_to" not in facilitador.get(EQUIPO).json["solicitudes"][0]

    consentimiento(cuidador, "contact", False)
    assert _accion(facilitador, ticket, "cerrar").status_code == 404
    assert facilitador.get(EQUIPO).json["solicitudes"] == []
    assert cuidador.get(SOLICITUDES).status_code == 403
    consentimiento(cuidador, "contact")
    assert _crear(cuidador, clave).json["estado"] == "cancelada"
    nueva = _crear(cuidador)
    assert nueva.status_code == 201
    assert servicio.trasladar(operador, participante, C02, uuid4())
    assert cuidador.get(SOLICITUDES).status_code == 401
    assert _accion(facilitador, nueva.json["id"], "cerrar").status_code == 401
    assert login(facilitador, correo_facilitador).status_code == 200
    assert _accion(facilitador, nueva.json["id"], "cerrar").status_code == 404
    with admin.connect() as conn:
        acciones = (
            conn.execute(text("SELECT action FROM audit_event WHERE object_id = :id"), {"id": ticket}).scalars().all()
        )
        assert set(acciones) >= {"support_create", "support_assign", "support_cancel"}
        assert conn.execute(text("SELECT count(*) FROM safety_signal")).scalar_one() == 0
        assert (
            conn.execute(
                text("SELECT cancelled_at FROM support_request WHERE id = :ticket"), {"ticket": nueva.json["id"]}
            ).scalar_one()
            is not None
        )


def test_reintentos_concurrentes_reasignacion_y_limite(operacion):  # noqa: F811
    web, admin, servicio, operador = operacion
    cuidador, _, _, participante = _cuidadora(web, admin, servicio, operador)
    consentimiento(cuidador, "service")
    consentimiento(cuidador, "contact")
    clave = uuid4()

    def enviar(clave):
        cliente = web.test_client()
        cliente._cookies = cuidador._cookies.copy()
        return _crear(cliente, clave)

    with ThreadPoolExecutor(max_workers=4) as hilos:
        respuestas = list(hilos.map(enviar, [clave] * 4))
    assert sorted(r.status_code for r in respuestas) == [200, 200, 200, 201]
    assert {r.json["estado"] for r in respuestas} == {"recibida"}
    tickets = {r.json["id"] for r in respuestas}
    assert len(tickets) == 1
    ticket = tickets.pop()

    primero, grant, _ = _equipo(operacion, participante)
    segundo, _, _ = _equipo(operacion, participante)
    with ThreadPoolExecutor(max_workers=2) as hilos:
        resultados = list(hilos.map(lambda c: _accion(c, ticket, "asignar").status_code, (primero, segundo)))
    assert sorted(resultados) == [204, 404]
    if resultados[0] == 204:
        assert servicio.revocar_grant(operador, grant, uuid4())
        assert _accion(segundo, ticket, "asignar").status_code == 204
    assert _accion(segundo, ticket, "cerrar").status_code == 204
    assert _accion(segundo, ticket, "cerrar").status_code == 204
    for _ in range(2):
        r = _crear(cuidador)
        assert r.status_code == 201
        assert _accion(segundo, r.json["id"], "cerrar").status_code == 204
    assert _crear(cuidador).status_code == 429
