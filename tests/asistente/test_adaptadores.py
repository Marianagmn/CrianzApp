"""Adaptadores de Groq y Tavily: conservan los parámetros de la línea base y nunca exponen la clave."""

import types

import pytest

from crianzapp.infrastructure.llm.groq import ClienteGroq
from crianzapp.infrastructure.web.tavily import BuscadorTavily

CLAVE = "clave-sintetica-de-prueba"


class _Completions:
    def __init__(self):
        self.parametros = None

    def create(self, **parametros):
        self.parametros = parametros
        return "respuesta"


def _cliente_groq_falso():
    completions = _Completions()
    return types.SimpleNamespace(chat=types.SimpleNamespace(completions=completions)), completions


def test_groq_con_tools_usa_los_parametros_de_la_linea_base():
    falso, completions = _cliente_groq_falso()
    tools = [{"type": "function", "function": {"name": "x"}}]

    ClienteGroq(CLAVE, cliente=falso).completar([{"role": "user", "content": "hola"}], tools=tools, forzar_json=False)

    p = completions.parametros
    assert p["model"] == "openai/gpt-oss-120b"
    assert (p["temperature"], p["max_completion_tokens"], p["reasoning_effort"]) == (0.3, 2500, "low")
    assert p["tools"] == tools and p["tool_choice"] == "auto"
    assert "response_format" not in p


def test_groq_correccion_de_formato_va_sin_tools():
    falso, completions = _cliente_groq_falso()

    ClienteGroq(CLAVE, cliente=falso).completar([], tools=None, forzar_json=True)

    assert completions.parametros["response_format"] == {"type": "json_object"}
    assert "tools" not in completions.parametros  # Groq no permite combinar tools con json_object


@pytest.mark.parametrize("adaptador", [ClienteGroq, BuscadorTavily])
def test_sin_clave_no_se_crea_y_la_clave_nunca_aparece_en_repr(adaptador):
    with pytest.raises(ValueError):
        adaptador("")

    assert CLAVE not in repr(adaptador(CLAVE, cliente=object()))


def test_tavily_pasa_dominios_y_limite_sin_cambiarlos():
    llamadas = []
    falso = types.SimpleNamespace(search=lambda **kw: llamadas.append(kw) or {"results": []})

    BuscadorTavily(CLAVE, cliente=falso).search("tema", include_domains=["who.int"], max_results=3)

    assert llamadas == [{"query": "tema", "include_domains": ["who.int"], "max_results": 3}]
