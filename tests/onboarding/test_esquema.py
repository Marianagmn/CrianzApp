"""El YAML de caracterización, sus etiquetas y el generador sintético dicen lo mismo."""

from flask import Flask

from crianzapp.aplicacion import RUTA_ESQUEMA_ONBOARDING
from crianzapp.application.authorization.onboarding import CAMPOS_SUP05
from crianzapp.infrastructure.esquema_onboarding import cargar_esquema
from crianzapp.sinteticos import generador

ESQUEMA = cargar_esquema(RUTA_ESQUEMA_ONBOARDING)


def _preguntas():
    # Las etiquetas viven en la plantilla para que se puedan reescribir sin tocar Python.
    entorno = Flask("crianzapp").jinja_env
    return entorno.get_template("onboarding/_preguntas.html").module.PREGUNTAS


def test_el_esquema_entregado_cubre_exactamente_sup05_y_sigue_en_borrador():
    assert set(ESQUEMA.campos) == CAMPOS_SUP05
    assert ESQUEMA.required == CAMPOS_SUP05
    assert ESQUEMA.draft is True  # pasa a False solo con la firma de la investigadora (SUP-05)


def test_cada_codigo_tiene_etiqueta_y_no_sobran_etiquetas():
    preguntas = _preguntas()
    assert set(preguntas) == set(ESQUEMA.campos)
    for campo, opciones in ESQUEMA.campos.items():
        assert set(preguntas[campo]["opciones"]) == opciones, campo
        assert preguntas[campo]["pregunta"].strip() and preguntas[campo]["ayuda"].strip()


def test_toda_pregunta_permite_no_responder():
    for campo, opciones in ESQUEMA.campos.items():
        assert "prefiero_no_decir" in opciones, campo


def test_los_perfiles_sinteticos_usan_codigos_del_esquema():
    datos = generador.generar(semilla=7, cohortes=2, por_cohorte=10, semanas=2)
    for perfil in datos.participantes:
        respuestas = {campo: getattr(perfil, campo) for campo in CAMPOS_SUP05}
        assert ESQUEMA.validar(ESQUEMA.version, respuestas) == respuestas
