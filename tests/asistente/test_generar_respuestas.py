"""El generador de respuestas para Ragas escribe el formato correcto sin red (LLM simulado)."""

import importlib.util
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("generar_respuestas", RAIZ / "evaluation/agente/generar_respuestas.py")
gen = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gen)


class AgenteFalso:
    def responder(self, pregunta):
        return {
            "answer": f"R: {pregunta} [Fuente 1]",
            "contexts": ["contexto 1"],
            "mode": "agent",
            "sources": [{"fuente": 1, "citada": True}, {"fuente": 2, "citada": False}],
            "llm_calls": 2,
            "tokens": 1000,
        }


def test_escribe_el_formato_de_ragas_con_costo(tmp_path):
    preguntas = json.loads(gen.GOLDEN.read_text(encoding="utf-8"))[:2]
    destino = tmp_path / "r.jsonl"

    total = gen.escribir(destino, gen.filas(AgenteFalso(), preguntas), al_escribir=lambda _r: None)

    lineas = [json.loads(linea) for linea in destino.read_text(encoding="utf-8").splitlines()]
    assert total == 2
    assert {"user_input", "response", "retrieved_contexts", "reference"} <= lineas[0].keys()
    assert lineas[0]["reference"] == preguntas[0]["ground_truth"]
    assert lineas[0]["citadas"] == [1] and lineas[1]["tokens"] == 1000
