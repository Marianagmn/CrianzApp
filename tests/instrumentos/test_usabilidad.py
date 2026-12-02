"""Análisis de usabilidad: SUS por persona, IC 95 % y éxito por tarea, con un CSV inventado.

La fixture y su cálculo a mano están en tests/instrumentos/fixtures/ (README.md).
"""

import csv
import importlib.util
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
EJEMPLO = Path(__file__).resolve().parent / "fixtures" / "usabilidad_ejemplo.csv"
_spec = importlib.util.spec_from_file_location("analizar_usabilidad", RAIZ / "evaluation/usabilidad/analizar.py")
analizar = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(analizar)


def test_analisis_del_ejemplo_calculado_a_mano():
    with EJEMPLO.open(encoding="utf-8") as entrada:
        resultado = analizar.analizar(list(csv.DictReader(entrada)))

    assert resultado["sus_por_participante"] == {"U01": 85.0, "U02": 50.0, "U03": 100.0}
    assert resultado["sus_media"] == 78.3 and resultado["adjetivo"] == "Buena"
    assert resultado["sus_ic95"][0] < 78.3 < resultado["sus_ic95"][1]
    assert resultado["tareas"]["t1"] == {"exito_sin_ayuda": 1.0, "exito_total": 1.0, "mediana_seg": 95.0}
    assert resultado["sus_ic95"] == (14.6, 142.0)
    assert resultado["tareas"]["t3"]["exito_total"] == 0.67
    assert resultado["tareas"]["t3"]["exito_sin_ayuda"] == 0.33


def test_adjetivos_de_bangor():
    assert [analizar.adjetivo(x) for x in (90, 75, 60, 40)] == ["Excelente", "Buena", "Aceptable", "Pobre"]
