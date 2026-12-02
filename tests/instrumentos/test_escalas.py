"""Motor de instrumentos: puntuación verificable a mano y validación estricta (S10, RC-21)."""

import pytest

from crianzapp.domain.instruments.escalas import (
    Instrumento,
    InstrumentoInvalido,
    Item,
    RespuestaInvalida,
    nps_de_grupo,
    puntuar,
)
from crianzapp.infrastructure.instrumentos import cargar, disponibles


def _sus(valores):
    return {f"s{i:02d}": v for i, v in enumerate(valores, start=1)}


@pytest.mark.parametrize(
    ("valores", "esperado"),
    [
        ([3] * 10, 50.0),  # todo neutral
        ([5, 1] * 5, 100.0),  # el mejor caso
        ([1, 5] * 5, 0.0),  # el peor caso
        # Impares (4,4,5,4,5) aportan 3+3+4+3+4 = 17; pares (2,1,2,2,1) aportan 3+4+3+3+4 = 17; 34 por 2,5 = 85.
        ([4, 2, 4, 1, 5, 2, 4, 2, 5, 1], 85.0),
    ],
)
def test_sus_segun_brooke(valores, esperado):
    assert puntuar(cargar("sus"), _sus(valores)).total == esperado


def test_nps_individual_y_de_grupo():
    nps = cargar("nps")

    assert [puntuar(nps, {"n01": v}).total for v in (10, 8, 3)] == [100.0, 0.0, -100.0]
    # 5 promotores, 3 pasivos, 2 detractores de 10: (50 % - 20 %) = 30.
    assert nps_de_grupo([9, 10, 9, 10, 9, 7, 8, 7, 2, 6]) == 30.0
    assert nps_de_grupo([]) is None


def test_ues_sf_invierte_usabilidad_percibida_y_promedia_subescalas():
    ues = cargar("ues_sf")
    respuestas = {f"u{i:02d}": 4 for i in range(1, 13)}
    respuestas.update({"u04": 1, "u05": 1, "u06": 1})  # «me frustró» bajo = buena usabilidad

    puntaje = puntuar(ues, respuestas)

    assert puntaje.subescalas["usabilidad_percibida"] == 5.0
    assert puntaje.subescalas["atencion_focalizada"] == 4.0
    assert puntaje.total == pytest.approx((9 * 4 + 3 * 5) / 12, abs=0.01)


def test_porcentaje_del_maximo_para_la_escala_del_chatbot():
    chatbot = cargar("chatbot")

    assert puntuar(chatbot, {f"c{i:02d}": 5 for i in range(1, 12)}).total == 100.0
    assert puntuar(chatbot, {f"c{i:02d}": 3 for i in range(1, 12)}).total == 50.0


@pytest.mark.parametrize(
    "respuestas",
    [
        {"n01": 11},
        {"n01": True},
        {"n01": "9"},
        {"n01": 9, "comentario": "texto libre"},
        {},
    ],
)
def test_respuestas_invalidas_se_rechazan(respuestas):
    with pytest.raises(RespuestaInvalida):
        puntuar(cargar("nps"), respuestas)


def test_definiciones_invalidas_se_rechazan():
    with pytest.raises(InstrumentoInvalido):
        Instrumento("x", "X", "1", "promedio", 1, 5, ("a", "b"), (Item("i1", "t"),), {"s": ("i9",)})
    with pytest.raises(InstrumentoInvalido):
        cargar("../secreto")


def test_todos_los_instrumentos_cargan_y_los_pendientes_estan_marcados_borrador():
    for codigo in disponibles():
        instrumento = cargar(codigo)
        pendiente = any("pendiente" in item.texto for item in instrumento.items)
        assert not pendiente or instrumento.borrador, codigo
    assert set(disponibles()) == {"sus", "nps", "ues_sf", "wai_sr", "chatbot"}
