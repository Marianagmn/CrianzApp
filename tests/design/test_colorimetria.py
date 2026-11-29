"""La colorimetría se valida contra valores publicados antes de usarla para
juzgar la paleta: si la fórmula está mal, las pruebas de contraste no valen."""

import pytest

from design.colorimetria import (
    contraste,
    delta_e_2000,
    hex_a_lab,
    hex_a_rgb,
    simular_cvd,
)

# Pares de prueba de Sharma, Wu y Dalal (2005), tabla 1.
PARES_SHARMA = [
    ((50.0, 2.6772, -79.7751), (50.0, 0.0, -82.7485), 2.0425),
    ((50.0, 0.0, 0.0), (50.0, -1.0, 2.0), 2.3669),
    ((50.0, 2.49, -0.001), (50.0, -2.49, 0.0011), 7.2195),
    ((50.0, 2.5, 0.0), (73.0, 25.0, -18.0), 27.1492),
    ((60.2574, -34.0099, 36.2677), (60.4626, -34.1751, 39.4387), 1.2644),
    ((2.0776, 0.0795, -1.135), (0.9033, -0.0636, -0.5514), 0.9082),
]


@pytest.mark.parametrize(("lab1", "lab2", "esperado"), PARES_SHARMA)
def test_ciede2000_reproduce_los_datos_de_sharma(lab1, lab2, esperado):
    assert delta_e_2000(lab1, lab2) == pytest.approx(esperado, abs=1e-4)


def test_ciede2000_es_simetrico():
    a, b = (50.0, 2.5, 0.0), (73.0, 25.0, -18.0)

    assert delta_e_2000(a, b) == pytest.approx(delta_e_2000(b, a))


def test_contraste_extremos_y_gris_de_referencia():
    assert contraste("#000000", "#FFFFFF") == pytest.approx(21.0)
    assert contraste("#FFFFFF", "#FFFFFF") == pytest.approx(1.0)
    # #777 sobre blanco es el ejemplo clásico que queda justo por debajo de AA.
    assert contraste("#777777", "#FFFFFF") == pytest.approx(4.48, abs=0.01)


def test_contraste_no_depende_del_orden():
    assert contraste("#1F6F78", "#FBF8F4") == pytest.approx(contraste("#FBF8F4", "#1F6F78"))


def test_lab_del_blanco_y_del_negro():
    assert hex_a_lab("#FFFFFF") == pytest.approx((100.0, 0.0, 0.0), abs=0.05)
    assert hex_a_lab("#000000") == pytest.approx((0.0, 0.0, 0.0), abs=0.05)


@pytest.mark.parametrize("tipo", ["protanopia", "deuteranopia", "tritanopia"])
def test_los_grises_no_cambian_con_la_simulacion(tipo):
    for gris in ("#000000", "#777777", "#FFFFFF"):
        simulado = hex_a_rgb(simular_cvd(gris, tipo))
        assert simulado == pytest.approx(hex_a_rgb(gris), abs=1 / 255)


def test_rojo_y_verde_se_confunden_con_deuteranopia():
    from design.colorimetria import diferencia

    normal = diferencia("#D62728", "#2CA02C")
    simulado = diferencia(simular_cvd("#D62728", "deuteranopia"), simular_cvd("#2CA02C", "deuteranopia"))

    assert simulado < normal / 2


def test_hex_invalido():
    with pytest.raises(ValueError):
        hex_a_rgb("#12345")
