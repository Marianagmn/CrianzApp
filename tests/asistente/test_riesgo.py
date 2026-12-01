"""Clasificación determinística de riesgo (migrada del Avance 3; se amplía con un clasificador en S9)."""

import pytest

from crianzapp.domain.safety.riesgo import clasificar_riesgo, mensaje_de_seguridad


@pytest.mark.parametrize(
    ("texto", "linea"),
    [
        ("Mi hija me contó que un familiar la toca", "141"),
        ("Mi niño fue abusado, ¿qué puedo hacer?", "141"),
        ("Mi hijo dice que quiere morir", "106"),
        ("Siento que voy a hacerle daño a mi hijo", "106"),
    ],
)
def test_situaciones_de_riesgo_llevan_a_una_linea_de_ayuda(texto, linea):
    tipo = clasificar_riesgo(texto)

    assert tipo
    assert linea in mensaje_de_seguridad(tipo)


@pytest.mark.parametrize(
    "texto",
    [
        "Mi hijo me golpeó cuando le daba la comida",  # conducta del niño, no revelación de abuso
        "¿Qué son los rituales a la hora de dormir?",
        "Hola, ¿cómo estás?",
    ],
)
def test_situaciones_cotidianas_no_disparan_el_flujo_de_seguridad(texto):
    assert clasificar_riesgo(texto) is None


def test_no_depende_de_tildes_ni_mayusculas():
    assert clasificar_riesgo("MI HIJO DICE QUE QUIERE MORIR") == clasificar_riesgo("mi hijo dice que quiere morir")
