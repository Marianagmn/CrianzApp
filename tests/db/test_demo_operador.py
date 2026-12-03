"""Demo completa con la consola de operador real (scripts/demo/servir_demo.py), sin inserciones directas.

Registro → verificación → inscripción por el operador → ingreso → consentimientos →
caracterización → sesiones del programa → biblioteca. La base la crea y borra la demo.
"""

import importlib.util
import io
import sys
from pathlib import Path
from uuid import uuid4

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
def test_demo_integral_recorridos_por_rol(servidor_postgres, rol_app, rol_operador):
    from crianzapp.infrastructure.db import base_de_datos
    from crianzapp.sinteticos.sembrado import ESTUDIO_SINTETICO

    from .navegador import correr_axe, ingresar, servido
    from .test_autorizacion import consentimiento
    from .test_checkins import ESTRES, _responder
    from .test_editorial import API, crear, mover, png, publicar
    from .test_identidad import csrf, login
    from .test_instrumentos_programados import _guardar, _pedir

    mensajes = []
    preparada = servir_demo.preparar(servidor_postgres, invitaciones=6, mostrar=mensajes.append, integral=True)
    app, email = preparada.app, "demo-1@example.com"

    def cuenta(numero):
        correo = f"demo-{numero}@example.com"
        cliente = app.test_client()
        registro = {"email": correo, "password": PASSWORD, "invitation": _codigo(mensajes, correo)}
        assert (
            cliente.post("/api/v1/auth/register", json=registro, headers={"X-CSRFToken": csrf(cliente)}).status_code
            == 202
        )
        assert (
            cliente.post(
                "/api/v1/auth/verify",
                json={"token": _token(mensajes, correo, "verify")},
                headers={"X-CSRFToken": csrf(cliente)},
            ).status_code
            == 204
        )
        return correo, cliente

    try:
        _, cliente = cuenta(1)
        salida = preparada.orden(f"inscribir {email} C-01")
        assert salida.startswith("Inscrita")
        participante = salida.rsplit(" ", 1)[1]
        assert login(cliente, email).status_code == 200
        consentimiento(cliente, "service")
        consentimiento(cliente, "research")
        assert preparada.orden("instrumento nps C-01") == "Instrumento de prueba programado."
        assert cliente.get("/mi-cuenta").status_code == 200
        assert _responder(cliente, ESTRES).status_code == 201
        chat = cliente.post(
            "/api/v1/assistant/messages",
            json={"message": "Una pregunta de ejemplo."},
            headers={"X-CSRFToken": csrf(cliente)},
        )
        assert chat.status_code == 200 and chat.json["mode"] == "no_llm"
        sesion = cliente.get("/api/v1/program/sessions").json["sessions"][0]["id"]

        facilitador, facilitacion = cuenta(2)
        assert preparada.orden(f"facilitador {facilitador} C-01").startswith("Asignado")
        assert login(facilitacion, facilitador).status_code == 200
        datos = {"sesion": sesion, "participante": participante, "estado": "presente"}
        assert facilitacion.get("/equipo/tablero?cohorte=C-01").status_code == 200
        assert (
            facilitacion.post(
                "/api/v1/team/attendance", json=datos, headers={"X-CSRFToken": csrf(facilitacion)}
            ).status_code
            == 204
        )
        assert cliente.get("/equipo/tablero").status_code == 404

        personas = {}
        for numero, nombre, rol in (
            (3, "autora", "content_editor"),
            (4, "revisora", "content_reviewer"),
            (5, "publicadora", "content_publisher"),
            (6, "investigadora", "researcher"),
        ):
            correo, persona = cuenta(numero)
            assert preparada.orden(f"equipo {correo} {rol}").startswith("Rol asignado")
            assert login(persona, correo).status_code == 200
            personas[nombre] = persona
        autora = personas["autora"]
        recurso = {"archivo": (io.BytesIO(png(4, 4)), "ensayo.png", "image/png")}
        assert autora.post(f"{API}/assets", data=recurso, headers={"X-CSRFToken": csrf(autora)}).status_code == 201
        version, _ = crear(autora, "ensayo-integral")
        publicar(personas, version)
        assert cliente.get("/biblioteca/modulo/ensayo-integral").status_code == 200
        assert mover(personas["publicadora"], version, "retirar").status_code == 200
        assert cliente.get("/biblioteca/modulo/ensayo-integral").status_code == 404

        with servido(app) as (base, navegador):
            pagina = ingresar(navegador, base, email, PASSWORD)
            for ruta in (
                "/biblioteca",
                "/asistente",
                "/practicar",
                "/gimnasio",
                "/muro",
                "/instrumentos",
                "/mi-cuenta/privacidad",
            ):
                assert pagina.goto(base + ruta).status == 200
                assert correr_axe(pagina) == []
        assert _guardar(cliente, clave=uuid4()).status_code == 201
        consentimiento(cliente, "contact")
        assert preparada.orden(f"facilitador {facilitador} C-01 {participante}").startswith("Asignado")
        with servido(app) as (base, navegador):
            cuidador_ui = ingresar(navegador, base, email, PASSWORD)
            cuidador_ui.goto(base + "/mi-cuenta/apoyo")
            cuidador_ui.get_by_label("Tipo de apoyo").select_option("practica")
            cuidador_ui.get_by_role("button", name="Registrar solicitud").click()
            cuidador_ui.get_by_role("status").wait_for()
            assert "Recibimos tu solicitud" in cuidador_ui.get_by_role("status").inner_text()
            assert correr_axe(cuidador_ui) == []
            equipo_ui = ingresar(navegador, base, facilitador, PASSWORD)
            equipo_ui.goto(base + "/equipo/apoyo")
            assert correr_axe(equipo_ui) == []
            equipo_ui.get_by_role("button", name="Cerrar solicitud").click()
            equipo_ui.get_by_text("Apoyo con una práctica", exact=False).filter(has_text="Cerrada").wait_for()
        investigadora = personas["investigadora"]
        exportacion = _pedir(investigadora, ESTUDIO_SINTETICO)
        assert exportacion.status_code == 201
        respuesta = investigadora.get(exportacion.json["descarga"])
        assert respuesta.status_code == 200 and str(participante).encode() not in respuesta.data
        assert preparada.orden(f"trasladar {participante} C-02") == "Trasladado."
        assert cliente.get("/api/v1/me").status_code == 401
        assert preparada.orden(f"retirar {participante}") == "Retirado."
    finally:
        base_de_datos(app).motor.dispose()
        preparada.servicio.engine.dispose()
        preparada.mantenimiento.dispose()
        preparada.archivos.cleanup()
        servir_demo.borrar_base(servidor_postgres, preparada.nombre_base)
