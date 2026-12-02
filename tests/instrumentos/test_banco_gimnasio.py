"""Banco del gimnasio (S12): corrección en el servidor, sin la respuesta hacia el cliente."""

import pytest

from crianzapp.domain.gimnasio.banco import RespuestaInvalida, cargar, corregir, para_el_cliente

BANCO = cargar()


def test_banco_versionado_con_ambos_tipos_y_las_insignias_de_sup14():
    tipos = {i.tipo for i in BANCO.items}
    assert tipos == {"necesidad", "verdadero_falso"} and BANCO.borrador
    assert {i.codigo for i in BANCO.insignias} >= {"guardian-conexion", "maestro-regulacion"}
    assert {i.principio for i in BANCO.items} == {"conexion", "empoderamiento", "correccion"}


def test_corregir_necesidad_y_verdadero_falso():
    assert corregir(BANCO, "nc01", "hambre_sed").correcta
    assert not corregir(BANCO, "nc01", "conexion").correcta
    assert corregir(BANCO, "vf02", False).correcta
    assert corregir(BANCO, "vf02", True).respuesta_correcta == "Falso"


@pytest.mark.parametrize(("id_", "respuesta"), [("nc01", "otra"), ("nc01", 1), ("vf01", "true"), ("zz99", True)])
def test_respuestas_falsificadas_se_rechazan(id_, respuesta):
    with pytest.raises(RespuestaInvalida):
        corregir(BANCO, id_, respuesta)


def test_el_cliente_no_recibe_la_respuesta():
    for item in BANCO.items:
        datos = para_el_cliente(item)
        assert "correcta" not in datos and "explicacion" not in datos
