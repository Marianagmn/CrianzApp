"""Demo completa con la consola de operador real (scripts/demo/servir_demo.py), sin inserciones directas.

Registro → verificación → inscripción por el operador → ingreso → consentimientos →
caracterización → sesiones del programa → biblioteca. La base la crea y borra la demo.
"""

import importlib.util
import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine, pool, text

from .test_identidad import PASSWORD

RAIZ = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("servir_demo_db", RAIZ / "scripts/demo/servir_demo.py")
servir_demo = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = servir_demo  # @dataclass lo necesita
_spec.loader.exec_module(servir_demo)


@pytest.fixture
def demo(servidor_postgres, rol_app, rol_operador):
    mensajes = []
    preparada = servir_demo.preparar(servidor_postgres, invitaciones=1, mostrar=mensajes.append)
    yield preparada, mensajes
    preparada.servicio.engine.dispose()
    from crianzapp.infrastructure.db import base_de_datos

    base_de_datos(preparada.app).motor.dispose()
    servir_demo.borrar_base(servidor_postgres, preparada.nombre_base)


def _codigo(mensajes, email):
    return next(m for m in mensajes if email in m and "código:" in m).rsplit(" ", 1)[1]


def _token(mensajes, email, proposito):
    return next(m for m in reversed(mensajes) if f"{proposito} para {email}" in m).split("#token=")[1].strip()


def test_recorrido_completo_de_la_demo(demo):
    preparada, mensajes = demo
    app, email = preparada.app, "demo-1@example.com"
    cliente = app.test_client()

    def post(ruta, datos=None, metodo="post"):
        csrf = cliente.get("/api/v1/auth/csrf").json["csrf_token"]
        return getattr(cliente, metodo)(ruta, json=datos or {}, headers={"X-CSRFToken": csrf})

    registro = {"email": email, "password": PASSWORD, "invitation": _codigo(mensajes, email)}
    assert post("/api/v1/auth/register", registro).status_code == 202
    assert post("/api/v1/auth/verify", {"token": _token(mensajes, email, "verify")}).status_code == 204

    salida = preparada.orden(f"inscribir {email} C-01")
    assert salida.startswith("Inscrita. Participante:")
    assert preparada.orden(f"inscribir {email} C-01").startswith("Ya estaba inscrita")
    assert preparada.orden("inscribir nadie@example.com C-01") == "Rechazado: cuenta_inexistente"
    assert preparada.orden(f"inscribir {email} Z-99") == "No existe la cohorte Z-99."

    assert post("/api/v1/auth/login", {"email": email, "password": PASSWORD}).status_code == 200
    for finalidad in ("service", "research"):
        version = next(c for c in cliente.get("/api/v1/me/consents").json["choices"] if c["purpose"] == finalidad)
        decision = {"purpose": finalidad, "version": version["version"], "accepted": True}
        assert post("/api/v1/me/consents", decision).status_code == 204
    esquema = app.extensions["crianzapp.esquema_onboarding"]
    respuestas = {campo: "prefiero_no_decir" for campo in esquema.campos}
    guardado = post("/api/v1/me/onboarding", {"version": esquema.version, "answers": respuestas}, "put")
    assert guardado.status_code == 204
    assert cliente.get("/caracterizacion").status_code == 200
    assert cliente.get("/api/v1/me/onboarding").json["onboarding"]["answers"] == respuestas
    assert len(cliente.get("/api/v1/program/sessions").json["sessions"]) > 0
    assert cliente.get("/biblioteca").status_code == 200

    participante = salida.rsplit(" ", 1)[1]
    assert preparada.orden(f"retirar {participante}") == "Retirado."
    assert post("/api/v1/auth/login", {"email": email, "password": PASSWORD}).status_code == 200
    assert cliente.get("/api/v1/me/onboarding").status_code == 404


def test_la_demo_trabaja_solo_en_su_base_marcada(demo, servidor_postgres):
    preparada, _ = demo
    motor = create_engine(preparada.url_base, poolclass=pool.NullPool)
    with motor.connect() as conn:
        nombre, marca = conn.execute(
            text(
                "SELECT current_database(), shobj_description(oid, 'pg_database') FROM pg_database "
                "WHERE datname = current_database()"
            )
        ).one()
    motor.dispose()

    assert nombre.startswith(servir_demo.PREFIJO) and marca == servir_demo.MARCA
    with pytest.raises(SystemExit, match="no es una base desechable"):
        servir_demo.asegurar_base_de_demo(servidor_postgres)  # la base del servidor no se toca


@pytest.mark.e2e
def test_demo_integral_recorrido_del_cuidador(servidor_postgres, rol_app, rol_operador):
    from crianzapp.infrastructure.db import base_de_datos

    from .navegador import correr_axe, ingresar, servido
    from .test_autorizacion import consentimiento
    from .test_identidad import csrf, login

    mensajes = []
    preparada = servir_demo.preparar(servidor_postgres, invitaciones=1, mostrar=mensajes.append, integral=True)
    app, email = preparada.app, "demo-1@example.com"
    cliente = app.test_client()
    try:
        registro = {"email": email, "password": PASSWORD, "invitation": _codigo(mensajes, email)}
        assert (
            cliente.post("/api/v1/auth/register", json=registro, headers={"X-CSRFToken": csrf(cliente)}).status_code
            == 202
        )
        assert (
            cliente.post(
                "/api/v1/auth/verify",
                json={"token": _token(mensajes, email, "verify")},
                headers={"X-CSRFToken": csrf(cliente)},
            ).status_code
            == 204
        )
        assert preparada.orden(f"inscribir {email} C-01").startswith("Inscrita")
        assert login(cliente, email).status_code == 200
        consentimiento(cliente, "service")
        consentimiento(cliente, "research")
        assert preparada.orden("instrumento nps C-01") == "Instrumento de prueba programado."
        with servido(app) as (base, navegador):
            pagina = ingresar(navegador, base, email, PASSWORD)
            for ruta in ("/biblioteca", "/practicar", "/gimnasio", "/muro", "/instrumentos", "/mi-cuenta/privacidad"):
                assert pagina.goto(base + ruta).status == 200
                assert correr_axe(pagina) == []
    finally:
        base_de_datos(app).motor.dispose()
        preparada.servicio.engine.dispose()
        preparada.mantenimiento.dispose()
        preparada.archivos.cleanup()
        servir_demo.borrar_base(servidor_postgres, preparada.nombre_base)
