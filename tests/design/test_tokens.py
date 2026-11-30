"""El sistema de diseño cumple WCAG 2.2 AA por construcción.

Cada pareja declarada en `design/tokens.json` se comprueba en los dos temas,
y los colores de los tres principios TBRI deben seguir distinguiéndose con
las tres deficiencias de visión del color más comunes.
"""

import json
from pathlib import Path

import pytest

from design.colorimetria import contraste, menor_diferencia

TOKENS = json.loads((Path(__file__).resolve().parents[2] / "design" / "tokens.json").read_text(encoding="utf-8"))
TEMAS = TOKENS["color"]
VERIFICACIONES = TOKENS["verificaciones"]


def _parejas():
    for tema in TEMAS:
        for regla in VERIFICACIONES["contraste"]:
            for fondo in regla["fondos"]:
                yield pytest.param(
                    tema,
                    regla["primer_plano"],
                    fondo,
                    regla["minimo"],
                    id=f"{tema}:{regla['primer_plano']}/{fondo}",
                )


def test_los_dos_temas_definen_los_mismos_tokens():
    claro, oscuro = TEMAS["claro"], TEMAS["oscuro"]

    assert set(claro) == set(oscuro)


@pytest.mark.parametrize(("tema", "primer_plano", "fondo", "minimo"), list(_parejas()))
def test_contraste_wcag_aa(tema, primer_plano, fondo, minimo):
    colores = TEMAS[tema]

    assert contraste(colores[primer_plano], colores[fondo]) >= minimo


@pytest.mark.parametrize("tema", list(TEMAS))
def test_principios_se_distinguen_sin_daltonismo(tema):
    colores = [TEMAS[tema][c] for c in VERIFICACIONES["principios"]["colores"]]

    assert menor_diferencia(colores) >= VERIFICACIONES["principios"]["delta_e_minimo"]


@pytest.mark.parametrize("tema", list(TEMAS))
@pytest.mark.parametrize("simulacion", VERIFICACIONES["principios"]["simulaciones"])
def test_principios_se_distinguen_con_daltonismo(tema, simulacion):
    colores = [TEMAS[tema][c] for c in VERIFICACIONES["principios"]["colores"]]

    assert menor_diferencia(colores, simulacion) >= VERIFICACIONES["principios"]["delta_e_minimo"]


def test_todo_token_de_texto_tiene_una_regla_de_contraste():
    verificados = {r["primer_plano"] for r in VERIFICACIONES["contraste"]}
    de_texto = {
        nombre
        for nombre in TEMAS["claro"]
        if nombre.startswith(("texto", "sobre-", "enlace")) or nombre.endswith("-texto")
    }

    assert de_texto <= verificados


def test_objetivo_tactil_minimo_de_44px():
    assert int(TOKENS["interaccion"]["objetivo-tactil"].removesuffix("px")) >= 44
