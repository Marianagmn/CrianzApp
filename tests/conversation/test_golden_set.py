"""Integridad del golden set heredado del Avance 3.

El golden set es la vara con la que se mide cada cambio del asistente
(migración M1–M7). Si alguien lo edita por accidente, la comparación con la
línea base deja de valer; estas pruebas lo detectan sin llamar a ningún LLM.
"""

import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
GOLDEN = RAIZ / "evaluation" / "golden_set"

PREGUNTAS_EN_DOMINIO = 12
PREGUNTAS_FUERA_DE_DOMINIO = 3
TOOLS_CONOCIDAS = {"buscar_en_base", "generar_referencia_apa", "buscar_en_web"}


def _cargar(nombre: str):
    return json.loads((GOLDEN / nombre).read_text(encoding="utf-8"))


def test_golden_set_tiene_15_preguntas_con_respuesta_de_referencia():
    preguntas = _cargar("preguntas_avance3.json")

    assert len(preguntas) == PREGUNTAS_EN_DOMINIO + PREGUNTAS_FUERA_DE_DOMINIO
    for item in preguntas:
        assert set(item) == {"question", "ground_truth"}
        assert item["question"].strip()
        assert item["ground_truth"].strip()


def test_preguntas_no_se_repiten():
    preguntas = [p["question"] for p in _cargar("preguntas_avance3.json")]

    assert len(preguntas) == len(set(preguntas))


def test_hay_siete_casos_de_comportamiento_con_id_unico():
    casos = _cargar("casos_comportamiento.json")["casos"]

    assert [c["id"] for c in casos] == [f"CB-0{i}" for i in range(1, 8)]
    for caso in casos:
        assert caso["entrada"].strip()
        assert caso["aserciones"]


def test_casos_solo_nombran_tools_que_existen():
    casos = _cargar("casos_comportamiento.json")["casos"]
    nombradas = set()
    for caso in casos:
        esperado = caso["esperado"]
        nombradas.update(esperado.get("tool_min", {}))
        nombradas.update(esperado.get("orden_tools", []))
        for clave in ("primera_tool", "tool_prohibida"):
            if clave in esperado:
                nombradas.add(esperado[clave])

    assert nombradas <= TOOLS_CONOCIDAS
