"""Sentimiento del micro-feedback: negación, intensificadores y regresión del conjunto (RC-21.5)."""

import importlib.util
import json
from pathlib import Path

import pytest

from crianzapp.application.dashboard import metricas as m
from crianzapp.infrastructure.knowledge.sentimiento import clasificar

RAIZ = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("evaluar_sentimiento", RAIZ / "evaluation/sentimiento/evaluar.py")
evaluar = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(evaluar)


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("Me sirvió", "positivo"),
        ("No me sirvió", "negativo"),
        ("No me gustó nada", "negativo"),
        ("Lo terminé", "neutral"),
        ("Más o menos", "neutral"),
        ("MUY ÚTIL!!!", "positivo"),
    ],
)
def test_negacion_y_normalizacion(texto, esperado):
    assert clasificar(texto) == esperado


@pytest.mark.parametrize("conjunto", ["desarrollo", "prueba"])
def test_regresion_del_conjunto(conjunto):
    casos = json.loads((RAIZ / "evaluation/sentimiento/casos.json").read_text(encoding="utf-8"))[conjunto]
    assert evaluar.evaluar(casos)["macro_f1"] >= 0.9


def test_en_el_tablero_solo_agregados_con_supresion():
    datos = m.DatosCohorte(
        "C-01", None, 1, tuple(f"P{i}" for i in range(6)), (), sentimientos=("positivo",) * 5 + ("negativo",)
    )

    assert [(b.etiqueta, b.cuenta) for b in m.distribucion_sentimiento(datos)] == [
        ("Positivo", 5),
        ("Neutral", 0),
        ("Negativo", None),
    ]
