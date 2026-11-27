"""La línea base del Avance 3 no se toca.

Cada archivo de `evaluation/baseline/avance3/` se copió del tag
`avance-3-final` y su SHA-256 quedó en `MANIFEST.json`. Si alguien
"corrige" un número, esta prueba falla.
"""

import hashlib
import json
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
BASELINE = RAIZ / "evaluation" / "baseline" / "avance3"
MANIFEST = json.loads((BASELINE / "MANIFEST.json").read_text(encoding="utf-8"))
METRICAS = ("faithfulness", "answer_relevancy", "context_precision", "context_recall")


def _leer(nombre: str) -> dict:
    return json.loads((BASELINE / nombre).read_text(encoding="utf-8"))


@pytest.mark.parametrize("entrada", MANIFEST["archivos"], ids=lambda e: e["archivo"])
def test_archivo_coincide_con_el_manifest(entrada):
    contenido = (BASELINE / entrada["archivo"]).read_bytes()

    assert hashlib.sha256(contenido).hexdigest() == entrada["sha256"]


def test_no_hay_archivos_fuera_del_manifest():
    en_disco = {p.name for p in BASELINE.glob("*.json")} - {"MANIFEST.json"}

    assert en_disco == {e["archivo"] for e in MANIFEST["archivos"]}


def test_manifest_fija_el_commit_exacto():
    assert MANIFEST["tag"] == "avance-3-final"
    assert len(MANIFEST["commit"]) == 40


def test_pipeline_fijo_de_referencia_tiene_las_cuatro_metricas():
    metricas = _leer("pipeline_fijo_900_120_4.json")["metrics"]

    for nombre in METRICAS:
        assert 0.0 <= metricas[nombre] <= 1.0


def test_corrida_sin_juez_no_reporta_metricas_inventadas():
    corrida = _leer("agente_corrida_2_sin_juez.json")

    assert all(corrida["metrics"][m] is None for m in METRICAS)
    assert corrida["evaluation"]["correct_abstentions"] == 3
