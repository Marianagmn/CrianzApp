"""Clasificador de principio TBRI: datos, métricas reproducibles y zero-shot simulado (RC-22.1)."""

import importlib.util
import json
from collections import Counter
from pathlib import Path

import pytest

from crianzapp.infrastructure.knowledge.clasificador_principios import (
    PRINCIPIOS,
    RUTA_DATOS,
    ClasificadorCentroides,
    ClasificadorLLM,
)

RAIZ = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("evaluar_principios", RAIZ / "evaluation/clasificador/evaluar.py")
evaluar = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(evaluar)
ITEMS = json.loads(RUTA_DATOS.read_text(encoding="utf-8"))["items"]


def test_hay_60_preguntas_balanceadas_y_sin_repetir():
    assert Counter(i["principio"] for i in ITEMS) == dict.fromkeys(PRINCIPIOS, 20)
    assert len({i["pregunta"] for i in ITEMS}) == 60


@pytest.mark.parametrize(
    ("pregunta", "esperado"),
    [
        ("Mi hijo se pone furioso cuando tiene hambre antes del almuerzo", "empoderamiento"),
        ("¿Cómo juego con mi hija para que se sienta querida?", "conexion"),
        ("Mi hijo le pega a otros niños, ¿cómo pongo un límite?", "correccion"),
    ],
)
def test_clasifica_casos_claros(pregunta, esperado):
    assert ClasificadorCentroides.desde_archivo().clasificar(pregunta) == esperado


def test_texto_ajeno_queda_sin_etiqueta():
    assert ClasificadorCentroides.desde_archivo().clasificar("xyz qwerty") is None


def test_la_validacion_cruzada_es_reproducible_y_no_baja_de_la_linea_reportada():
    uno, dos = evaluar.validacion_cruzada(ITEMS), evaluar.validacion_cruzada(ITEMS)

    assert uno == dos
    assert uno["macro_f1"] >= 0.78  # cifra reportada en docs/ia/clasificador-principios.md
    assert sum(sum(fila.values()) for fila in uno["matriz"].values()) == 60


def test_metricas_con_un_ejemplo_calculable_a_mano():
    m = evaluar.metricas(["conexion", "conexion", "correccion"], ["conexion", "correccion", "correccion"])

    assert m["f1"]["conexion"] == pytest.approx(0.667, abs=1e-3)
    assert m["f1"]["correccion"] == pytest.approx(0.667, abs=1e-3)
    assert m["matriz"]["conexion"]["correccion"] == 1


def test_zero_shot_normaliza_la_salida_del_llm():
    class LLM:
        def __init__(self, salida):
            self.salida = salida

        def completar(self, mensajes, *, tools, forzar_json):
            mensaje = type("M", (), {"content": self.salida})
            return type("R", (), {"choices": [type("C", (), {"message": mensaje})]})

    assert ClasificadorLLM(LLM(" Corrección.\n")).clasificar("x") == "correccion"
    assert ClasificadorLLM(LLM("no sé")).clasificar("x") is None
