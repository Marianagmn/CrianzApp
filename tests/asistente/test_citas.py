"""Citas numeradas [Fuente N] (S6): verificables contra lo que devolvieron las tools."""

import json
from unittest.mock import patch

from conftest import LLMSimulado, completion, json_final

from crianzapp.application.assistant.agente.agente import AgenteCrianza, citas
from crianzapp.application.assistant.agente.ejemplos import construir_few_shot
from crianzapp.application.assistant.agente.prompt_sistema import AGENTE_SYSTEM_PROMPT

RUTA = "crianzapp.application.assistant.agente.agente"
FRAGMENTOS = [
    {"documento": "Doc A", "pagina": 1, "seccion": None, "texto": "uno"},
    {"documento": "Doc B", "pagina": 2, "seccion": None, "texto": "dos"},
]


def _responder(secuencia, fragmentos=FRAGMENTOS):
    llm = LLMSimulado(secuencia)
    agente = AgenteCrianza(None, llm, registrar_evento=lambda _e: None)
    with patch(f"{RUTA}.buscar_en_base", return_value=fragmentos):
        return agente.responder("¿Cómo manejo las rabietas?"), llm


def _buscar():
    return completion(tool_calls=[{"id": "a", "name": "buscar_en_base", "arguments": {"consulta": "rabietas"}}])


def test_citas_extrae_numeros_en_orden_sin_repetir():
    assert citas("A [Fuente 2]. B [Fuente 1] [Fuente 2]. (Fuente: viejo)") == [2, 1]


def test_cada_resultado_llega_numerado_al_modelo_y_a_la_tabla_de_fuentes():
    resultado, llm = _responder([_buscar(), completion(json_final(["Calma primero [Fuente 2]."]))])

    enviado = json.loads(llm.llamadas[1]["mensajes"][-1]["content"])
    assert [r["fuente"] for r in enviado] == [1, 2]
    assert [(f["fuente"], f["documento"], f["citada"]) for f in resultado["sources"]] == [
        (1, "Doc A", False),
        (2, "Doc B", True),
    ]
    assert "[Fuente 2]" in resultado["answer"]


def test_un_numero_inexistente_pide_correccion_y_no_llega_a_la_persona():
    resultado, llm = _responder(
        [
            _buscar(),
            completion(json_final(["Calma primero [Fuente 7]."])),
            completion(json_final(["Calma primero [Fuente 1]."])),
        ]
    )

    assert len(llm.llamadas) == 3
    assert "[Fuente N]" in llm.llamadas[2]["mensajes"][-1]["content"]
    assert "[Fuente 7]" not in resultado["answer"] and "[Fuente 1]" in resultado["answer"]


def test_el_formato_viejo_ya_no_cuenta_como_cita():
    resultado, _ = _responder(
        [
            _buscar(),
            completion(json_final(["Calma primero (Fuente: Doc A, p.1)."])),
            completion(json_final(["Calma primero (Fuente: Doc A, p.1)."])),
            completion(json_final(["Calma primero (Fuente: Doc A, p.1)."])),
            completion(json_final(["Calma primero (Fuente: Doc A, p.1)."])),
        ]
    )

    assert resultado["mode"] == "no_evidence"


def test_prompt_y_ejemplo_usan_el_formato_numerado():
    assert "[Fuente 1]" in AGENTE_SYSTEM_PROMPT and "(Fuente:" not in AGENTE_SYSTEM_PROMPT
    ejemplo = json.dumps(construir_few_shot(), ensure_ascii=False)
    assert "[Fuente 1]" in ejemplo and '\\"fuente\\": 1' in ejemplo
