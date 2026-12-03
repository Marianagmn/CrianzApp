"""Autorización de S8 con grants y PostgreSQL reales."""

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
from .test_inscripcion import C01, _cuidadora, operacion  # noqa: F401

TABLERO = "/equipo/tablero"
CSV = f"{TABLERO}/exportar?cohorte=C-01"
ASISTENCIA = "/api/v1/team/attendance"


@pytest.fixture
def equipo(operacion, variables):  # noqa: F811
    _, admin, servicio, operador = operacion
    app = create_app(cargar_configuracion(variables | {"CRIANZAPP_TABLERO_POSTGRES": "true"}))
    motor = base_de_datos(app).motor

    @event.listens_for(motor, "connect")
    def como_app(raw, _record):
        with raw.cursor() as cursor:
            cursor.execute("SET ROLE crianzapp_app")
        raw.commit()

    client, _, _, participante = _cuidadora(app, admin, servicio, operador)
    consentimiento(client, "service")
    consentimiento(client, "research")
    yield app, admin, servicio, operador, client, participante
    motor.dispose()


def _facilitador(equipo, participante):
    app, admin, servicio, operador, _, _ = equipo
    cliente, email, _, _ = registrar(app, admin)
    cuenta = servicio.cuenta(email, operador, ESTUDIO_SINTETICO, uuid4())
    servicio.asignar_facilitador(operador, cuenta, C01, participante, uuid4())
    assert login(cliente, email).status_code == 200
    return cliente, email


def _asistir(cliente, sesion, participante, estado="presente"):
    datos = {"sesion": str(sesion), "participante": str(participante), "estado": estado}
    return cliente.post(ASISTENCIA, json=datos, headers={"X-CSRFToken": csrf(cliente)})


def _fechas(admin, dias):
    with admin.begin() as conn:
        inicio = conn.execute(
            text("""
                UPDATE program_cohort SET
                    starts_on = (clock_timestamp() AT TIME ZONE 'America/Bogota')::date - :dias,
                    weeks = 1
                WHERE id = :c RETURNING starts_on
            """),
            {"c": C01, "dias": dias},
        ).scalar_one()
        conn.execute(
            text(
                "UPDATE study_membership SET started_at = clock_timestamp() - interval '30 days' WHERE cohort_id = :c"
            ),
            {"c": C01},
        )
        return conn.execute(
            text("""
                UPDATE program_session SET scheduled_on = :inicio
                WHERE cohort_id = :c AND number = 1 RETURNING id
            """),
            {"c": C01, "inicio": inicio},
        ).scalar_one()


def test_cuidador_y_equipo_solo_ven_el_alcance_otorgado(equipo):
    app, admin, _, _, cuidador, persona = equipo
    general, _ = _facilitador(equipo, None)
    asignado, _ = _facilitador(equipo, persona)

    assert app.test_client().get(TABLERO).status_code == 401
    assert cuidador.get(TABLERO).status_code == 404
    assert general.get(TABLERO).status_code == 200
    assert general.get(f"{TABLERO}?cohorte=C-02").status_code == 404
    assert general.get(f"{TABLERO}?participante={persona}").status_code == 404
    vista = asignado.get(f"{TABLERO}?participante={persona}")
    assert vista.status_code == 200 and b"grafica-calor" in vista.data
    assert asignado.get(f"{TABLERO}?participante={uuid4()}").status_code == 404
    assert asignado.get(CSV).status_code == 404
    consentimiento(cuidador, "research", False)
    assert asignado.get(f"{TABLERO}?participante={persona}").status_code == 404
    with admin.connect() as conn:
        assert (
            conn.execute(
                text("""
            SELECT count(*) FROM audit_event
            WHERE action = 'dashboard_individual' AND object_id = :p AND outcome = 'success'
        """),
                {"p": persona},
            ).scalar_one()
            == 1
        )


def test_admin_tecnico_requiere_alcance_explicito_y_solo_obtiene_agregados(equipo):
    app, admin, servicio, operador, _, persona = equipo
    cliente, email, _, _ = registrar(app, admin)
    cuenta = servicio.cuenta(email, operador, ESTUDIO_SINTETICO, uuid4())
    OperadorGrants(admin).asignar(
        cuenta, Rol.TECHNICAL_ADMIN, None, None, None, datetime.now(UTC), None, "operations", uuid4()
    )
    assert login(cliente, email).status_code == 200
    assert cliente.get(TABLERO).status_code == 404
    with admin.begin() as conn:
        conn.execute(
            text("INSERT INTO dashboard_admin_scope (account_id, study_id, cohort_id) VALUES (:a, :s, :c)"),
            {"a": cuenta, "s": ESTUDIO_SINTETICO, "c": C01},
        )
    assert cliente.get(TABLERO).status_code == 200
    assert cliente.get(f"{TABLERO}?participante={persona}").status_code == 404
    sesion = _fechas(admin, 1)
    assert _asistir(cliente, sesion, persona).status_code == 404


def test_asistencia_solo_para_facilitador_de_cohorte_y_participante_elegible(equipo):
    _, admin, _, _, _, persona = equipo
    general, _ = _facilitador(equipo, None)
    asignado, _ = _facilitador(equipo, persona)
    sesion = _fechas(admin, 1)
    assert _asistir(asignado, sesion, persona).status_code == 404
    assert _asistir(general, sesion, uuid4()).status_code == 404
    assert _asistir(general, sesion, persona).status_code == 204
    assert _asistir(general, sesion, persona, "ausente").status_code == 204
    with admin.connect() as conn:
        assert conn.execute(text("SELECT attended FROM study_attendance")).scalar_one() is False


def test_exportacion_fija_sin_identidades_y_se_inhibe_si_cambia_el_consentimiento(equipo):
    _, admin, _, _, cuidador, persona = equipo
    cliente, _ = _facilitador(equipo, None)
    _fechas(admin, 10)
    primera = cliente.get(CSV)
    assert primera.status_code == 200
    assert primera.headers["Cache-Control"] == "no-store"
    assert "attachment" in primera.headers["Content-Disposition"]
    assert str(persona).encode() not in primera.data
    assert b'"participantes","",""' in primera.data
    assert cliente.get(CSV + "&dia=2026-11-01").status_code == 400
    assert cliente.get(CSV).data == primera.data
    consentimiento(cuidador, "research", False)
    assert cliente.get(CSV).status_code == 404
    with admin.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM dashboard_release")).scalar_one() == 1


@pytest.mark.e2e
def test_se_registra_asistencia_desde_el_tablero_en_chromium(equipo):
    app, admin, _, _, _, persona = equipo
    _, email = _facilitador(equipo, None)
    _fechas(admin, 1)
    with servido(app) as (base, navegador):
        pagina = ingresar(navegador, base, email, PASSWORD)
        pagina.goto(base + TABLERO)
        pagina.get_by_label("Participante", exact=True).select_option(str(persona))
        pagina.get_by_role("button", name="Guardar asistencia").click()
        pagina.get_by_text("Cambios guardados.").wait_for()
        assert correr_axe(pagina) == []
    with admin.connect() as conn:
        assert conn.execute(text("SELECT attended FROM study_attendance")).scalar_one() is True
