"""S6 con PostgreSQL: cuotas compartidas, un turno a la vez, historial entre workers y consentimiento."""

import logging
import threading
import time
from uuid import uuid4

import pytest
from sqlalchemy import text

from crianzapp import create_app
from crianzapp.application.assistant.seguridad import ServicioNoDisponible
from crianzapp.config import cargar_configuracion
from crianzapp.infrastructure.db import base_de_datos
from crianzapp.infrastructure.db.cuotas import CuotasPostgres, Limites, clave

from .test_chat import MENSAJES, AsistenteFalso, _cuidador, _enviar
from .test_identidad import csrf

MARCADOR = "dato-privado-9f2c"


@pytest.fixture
def asistente():
    return AsistenteFalso()


def test_limite_por_minuto_exacto_y_429(identidad_app):
    web, admin = identidad_app
    client = _cuidador(web, admin)

    codigos = [_enviar(client).status_code for _ in range(Limites().por_minuto + 1)]

    assert codigos == [200] * Limites().por_minuto + [429]
    assert (
        client.post(MENSAJES, json={"message": "x"}, headers={"X-CSRFToken": csrf(client)}).json["error"]["code"]
        == "rate_limited"
    )


def test_presupuesto_diario_de_llamadas_al_llm(identidad_app):
    web, _admin = identidad_app
    cuotas = CuotasPostgres(base_de_datos(web).motor, Limites(llm_por_dia=3))
    cuenta, ip = uuid4(), "198.51.100.7"

    assert cuotas.admitir(cuenta, ip) is None
    assert [cuotas.consumir_llm(cuenta) for _ in range(4)] == [True, True, True, False]
    assert cuotas.admitir(cuenta, ip) == "presupuesto"
    assert cuotas.admitir(uuid4(), ip) is None  # otra cuenta no se ve afectada


def test_una_reserva_vencida_no_puede_liberar_la_del_turno_siguiente(identidad_app):
    web, admin = identidad_app
    cuotas = CuotasPostgres(base_de_datos(web).motor)
    cuenta = uuid4()
    primera = cuotas.reservar_turno(cuenta)
    assert primera is not None
    with admin.begin() as conn:
        conn.execute(
            text("UPDATE identity_throttle SET expires_at = clock_timestamp() WHERE scope = :clave"),
            {"clave": clave("curso", cuenta)},
        )
    segunda = cuotas.reservar_turno(cuenta)
    assert segunda is not None and segunda != primera

    cuotas.liberar_turno(cuenta, primera)
    assert cuotas.reservar_turno(cuenta) is None
    cuotas.liberar_turno(cuenta, segunda)
    assert cuotas.reservar_turno(cuenta) is not None


def test_limite_por_ip_compartido_entre_cuentas(identidad_app):
    web, _admin = identidad_app
    cuotas = CuotasPostgres(base_de_datos(web).motor, Limites(por_ip_minuto=3))
    ip = "198.51.100.8"

    resultados = [cuotas.admitir(uuid4(), ip) for _ in range(4)]

    assert resultados == [None, None, None, "ip"]


class AsistenteLento(AsistenteFalso):
    def __init__(self):
        super().__init__()
        self.adentro = threading.Event()
        self.soltar = threading.Event()

    def responder(self, mensaje, historial=None):
        self.adentro.set()
        self.soltar.wait(5)
        return super().responder(mensaje, historial)


@pytest.mark.parametrize("asistente", [AsistenteLento()])
def test_un_turno_a_la_vez_por_cuenta(identidad_app, asistente):
    web, admin = identidad_app
    client = _cuidador(web, admin)
    otra = web.test_client()
    otra._cookies = client._cookies  # otra pestaña de la misma sesión
    resultado = {}

    hilo = threading.Thread(target=lambda: resultado.setdefault("primero", _enviar(client).status_code))
    hilo.start()
    assert asistente.adentro.wait(5)
    segundo = _enviar(otra)
    asistente.soltar.set()
    hilo.join(5)

    assert resultado["primero"] == 200
    assert segundo.status_code == 429 and segundo.json["error"]["code"] == "turn_in_progress"
    assert _enviar(client).status_code == 200  # la reserva se liberó


def test_nueva_conversacion_invalida_el_historial_en_otro_worker(identidad_app, variables, asistente):
    """Dos instancias de la app (dos workers) con memoria propia y la misma base."""
    web_a, admin = identidad_app
    web_b = create_app(cargar_configuracion(variables), esquema=None, catalogo_programa=None, asistente=asistente)
    motor_b = base_de_datos(web_b).motor

    @__import__("sqlalchemy").event.listens_for(motor_b, "connect")
    def como_app(raw, _record):
        with raw.cursor() as cursor:
            cursor.execute("SET ROLE crianzapp_app")
        raw.commit()

    cliente_a = _cuidador(web_a, admin)
    cliente_b = web_b.test_client()
    cliente_b._cookies = cliente_a._cookies

    assert _enviar(cliente_b, "primera pregunta").status_code == 200  # historial en B
    assert _enviar(cliente_b, "segunda").status_code == 200
    assert asistente.historiales[-1] != []  # B recuerda
    borrado = cliente_a.delete("/api/v1/assistant/conversation", headers={"X-CSRFToken": csrf(cliente_a)})
    assert _enviar(cliente_b, "tercera").status_code == 200

    assert borrado.status_code == 204
    assert asistente.historiales[-1] == []  # B ya no alcanza el historial anterior
    motor_b.dispose()


def test_logout_impide_recuperar_el_historial(identidad_app, asistente):
    web, admin = identidad_app
    client = _cuidador(web, admin)
    _enviar(client)
    client.post("/api/v1/auth/logout", headers={"X-CSRFToken": csrf(client)})

    assert _enviar(client).status_code == 401


class AsistenteQueRetira(AsistenteFalso):
    def __init__(self):
        super().__init__()
        self.retirar = None

    def responder(self, mensaje, historial=None):
        self.retirar()
        return super().responder(mensaje, historial)


@pytest.mark.parametrize("asistente", [AsistenteQueRetira()])
def test_si_el_consentimiento_se_retira_durante_el_turno_la_respuesta_se_descarta(identidad_app, asistente):
    web, admin = identidad_app
    client = _cuidador(web, admin)
    cuenta = client.get("/api/v1/me").json["account_id"]

    def retirar():
        with admin.begin() as conn:
            conn.execute(
                text("""
                INSERT INTO consent_record (id, account_id, actor_id, purpose, version, accepted, channel)
                SELECT gen_random_uuid(), :a, :a, purpose, version, false, 'web'
                FROM consent_version WHERE purpose = 'service' AND current_version
                """),
                {"a": cuenta},
            )

    asistente.retirar = retirar
    respuesta = _enviar(client, f"pregunta {MARCADOR}")

    assert respuesta.status_code == 403 and MARCADOR not in respuesta.get_data(as_text=True)


class AsistenteCaido:
    def responder(self, mensaje, historial=None):
        raise ServicioNoDisponible


@pytest.mark.parametrize("asistente", [AsistenteCaido()])
def test_proveedor_caido_responde_503_sin_texto(identidad_app, asistente, caplog):
    web, admin = identidad_app
    client = _cuidador(web, admin)
    with caplog.at_level(logging.DEBUG):
        respuesta = _enviar(client, f"mi pregunta {MARCADOR}")
        time.sleep(0)

    assert respuesta.status_code == 503 and respuesta.json["error"]["code"] == "unavailable"
    assert MARCADOR not in caplog.text
    assert _enviar(client).status_code == 503  # la reserva del turno se liberó igual
