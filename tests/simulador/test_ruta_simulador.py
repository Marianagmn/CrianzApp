"""El simulador es fase 4: solo existe con la bandera, y exige sesión."""

import secrets
from pathlib import Path

from crianzapp import create_app
from crianzapp.config import cargar_configuracion
from crianzapp.infrastructure.simulador import cargar

VARIABLES = {
    "CRIANZAPP_ENTORNO": "pruebas",
    "SECRET_KEY": secrets.token_hex(32),
    "DATABASE_URL": "postgresql://crianzapp_app:sintetica@127.0.0.1:1/crianzapp_pruebas",
}


def test_sin_bandera_no_existe_y_con_bandera_pide_sesion():
    apagado = create_app(cargar_configuracion(VARIABLES)).test_client()
    encendido = create_app(cargar_configuracion(VARIABLES), simulador=True).test_client()

    assert apagado.get("/practicar").status_code == 404
    assert encendido.get("/practicar").status_code == 401
    assert encendido.get("/practicar/conexion-llegada-jardin").status_code == 401


def test_el_documento_para_la_investigadora_esta_al_dia_con_el_yaml():
    documento = (Path(__file__).resolve().parents[2] / "docs/contenido/escenarios-simulador.md").read_text(
        encoding="utf-8"
    )
    _version, _borrador, escenarios = cargar()

    for escenario in escenarios:
        assert escenario.titulo in documento and escenario.referencia["buena"] in documento
        assert escenario.evitar_descripcion and escenario.evitar_descripcion in documento
