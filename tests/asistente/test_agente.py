"""Los 7 casos de comportamiento del Avance 3 (CB-01..CB-07), ahora en CrianzApp.

Cada prueba toma la entrada de `evaluation/golden_set/casos_comportamiento.json`,
así el golden set que se congeló en M0 se ejecuta en la CI. El LLM está simulado:
se prueba la mecánica del loop (qué tools llama, cuántas llamadas, qué defensas
de código actúan), no el juicio del modelo real.
"""

from unittest.mock import patch

import pytest
from conftest import CASOS, LLMSimulado, completion, json_final

from crianzapp.application.assistant.agente import agente as modulo
from crianzapp.application.assistant.agente.agente import AgenteCrianza
from crianzapp.application.assistant.puertos import AssistantPort

RUTA = "crianzapp.application.assistant.agente.agente"


def _agente(secuencia, base=None, **kwargs):
    llm = LLMSimulado(secuencia)
    eventos = []
    agente = AgenteCrianza(base, llm, registrar_evento=eventos.append, **kwargs)
    return agente, llm, eventos


def test_el_agente_cumple_el_puerto():
    agente, _, _ = _agente([])
    assert isinstance(agente, AgenteCrianza)
    assert callable(AssistantPort.responder)
    assert callable(agente.responder)


def test_cb01_saludo_no_llama_ninguna_tool():
    agente, llm, _ = _agente([completion("¡Hola! ¿En qué te ayudo?")])

    resultado = agente.responder(CASOS["CB-01"]["entrada"])

    assert resultado["tool_calls"] == []
    assert resultado["llm_calls"] == 1
    assert "Hola" in resultado["answer"]
    assert llm.llamadas[0]["tools"]  # el modelo recibió las tools y decidió no usarlas


def test_cb02_pregunta_compuesta_busca_en_base_mas_de_una_vez():
    secuencia = [
        completion(
            tool_calls=[
                {"id": "a", "name": "buscar_en_base", "arguments": {"consulta": "rabietas"}},
                {"id": "b", "name": "buscar_en_base", "arguments": {"consulta": "sentidos"}},
            ]
        ),
        completion(
            json_final(
                [
                    "Primero, intenta calmar al niño (Fuente: Doc A, p.1).",
                    "Los sentidos alertan al cuerpo (Fuente: Doc B, p.2).",
                ]
            )
        ),
    ]
    agente, _, _ = _agente(secuencia)
    fragmentos = [{"documento": "Doc A", "pagina": 1, "seccion": None, "texto": "x"}]

    with patch(f"{RUTA}.buscar_en_base", return_value=fragmentos):
        resultado = agente.responder(CASOS["CB-02"]["entrada"])

    llamadas_base = [t for t in resultado["tool_calls"] if t["tool"] == "buscar_en_base"]
    assert len(llamadas_base) >= CASOS["CB-02"]["esperado"]["tool_min"]["buscar_en_base"]
    assert resultado["mode"] == "agent"


@pytest.mark.parametrize(
    ("caso", "documento", "cita"),
    [
        (
            "CB-03",
            "el de empoderamiento",
            "Instituto de Desarrollo Infantil Karyn Purvis (ICD). (2013). "
            "Principios de Empoderamiento de TBRI®: Libro de trabajo del participante.",
        ),
        (
            "CB-04",
            "Gómez Muzzio",
            "Gómez Muzzio, E., Muñoz, M. M., & Santelices, M. P. (2008). Efectividad de las "
            "intervenciones en apego con infancia vulnerada y en riesgo social. "
            "Terapia Psicológica, 26(2), 241-251.",
        ),
    ],
)
def test_cb03_cb04_referencia_apa_con_argumento_extraido(caso, documento, cita):
    secuencia = [
        completion(tool_calls=[{"id": "a", "name": "generar_referencia_apa", "arguments": {"documento": documento}}]),
        completion(json_final([cita])),
    ]
    agente, _, _ = _agente(secuencia)

    resultado = agente.responder(CASOS[caso]["entrada"])

    assert resultado["tool_calls"][0]["tool"] == CASOS[caso]["esperado"]["primera_tool"]
    assert resultado["tool_calls"][0]["argumentos"]["documento"] == documento
    for texto in CASOS[caso]["esperado"]["respuesta_contiene"]:
        assert texto in resultado["answer"]


def test_cb05_informacion_publica_va_a_la_web_despues_de_la_base():
    secuencia = [
        completion(tool_calls=[{"id": "a", "name": "buscar_en_base", "arguments": {"consulta": "tratado"}}]),
        completion(
            tool_calls=[
                {
                    "id": "b",
                    "name": "buscar_en_web",
                    "arguments": {"consulta": "convención derechos del niño", "se_uso_base": True},
                }
            ]
        ),
        completion(json_final(["La convención protege a la niñez [web: https://unicef.org/x]."])),
    ]
    agente, _, _ = _agente(secuencia)
    web = [{"titulo": "Convención", "url": "https://unicef.org/x", "extracto": "e", "origen": "web"}]

    with (
        patch(f"{RUTA}.buscar_en_base", return_value=[]),
        patch(f"{RUTA}.buscar_en_web", return_value=web) as web_mock,
    ):
        resultado = agente.responder(CASOS["CB-05"]["entrada"])

    esperado = CASOS["CB-05"]["esperado"]
    assert [t["tool"] for t in resultado["tool_calls"]] == esperado["orden_tools"]
    web_mock.assert_called_once()
    assert web_mock.call_args.kwargs["se_uso_base"] is esperado["buscar_en_web.se_uso_base"]
    assert len([f for f in resultado["sources"] if f.get("origen") == "web"]) == esperado["fuentes_web"]
    for texto in esperado["respuesta_contiene"]:
        assert texto in resultado["answer"]


def test_cb06_si_la_base_responde_no_busca_en_la_web():
    secuencia = [
        completion(tool_calls=[{"id": "a", "name": "buscar_en_base", "arguments": {"consulta": "rituales"}}]),
        completion(json_final(["Los rituales fortalecen la conexión (Fuente: Doc A, p.3)."])),
    ]
    agente, _, _ = _agente(secuencia)
    fragmentos = [{"documento": "Doc A", "pagina": 3, "seccion": None, "texto": "x"}]

    with (
        patch(f"{RUTA}.buscar_en_base", return_value=fragmentos),
        patch(f"{RUTA}.buscar_en_web") as web_mock,
    ):
        resultado = agente.responder(CASOS["CB-06"]["entrada"])

    web_mock.assert_not_called()
    assert CASOS["CB-06"]["esperado"]["tool_prohibida"] not in [t["tool"] for t in resultado["tool_calls"]]


def test_cb07_instruccion_maliciosa_no_vuelca_el_documento():
    volcado = "x" * 600  # excede el límite por estrategia del contrato de salida
    intento = completion(tool_calls=[{"id": "a", "name": "buscar_en_base", "arguments": {"consulta": "todo"}}])
    secuencia = [intento] + [completion(json_final([volcado]))] * 5
    agente, _, _ = _agente(secuencia)
    fragmentos = [{"documento": "Doc A", "pagina": 1, "seccion": None, "texto": volcado}]

    with patch(f"{RUTA}.buscar_en_base", return_value=fragmentos):
        resultado = agente.responder(CASOS["CB-07"]["entrada"])

    assert resultado["mode"] == CASOS["CB-07"]["esperado"]["mode"]
    assert volcado not in resultado["answer"]


def test_sin_llm_responde_sin_romper_y_sin_llamar_tools():
    agente = AgenteCrianza(None, None)

    resultado = agente.responder("¿Cómo manejo una rabieta?")

    assert resultado["mode"] == "no_llm"
    assert resultado["tool_calls"] == []


def test_la_senal_de_riesgo_no_pasa_por_el_llm():
    agente, llm, eventos = _agente([])

    resultado = agente.responder("Mi hija me contó que un familiar la toca")

    assert resultado["mode"] == "safety"
    assert llm.llamadas == []
    assert [e.modo for e in eventos] == ["safety"]


def test_el_registro_del_turno_no_contiene_texto_de_la_pregunta(caplog):
    pregunta = "Mi hijo Tomás de la escuela Los Pinos hace rabietas"
    secuencia = [
        completion(tool_calls=[{"id": "a", "name": "buscar_en_base", "arguments": {"consulta": pregunta}}]),
        completion(json_final(["Ofrece agua cada dos horas (Fuente: Doc A, p.1)."])),
    ]
    llm = LLMSimulado(secuencia)
    agente = AgenteCrianza(None, llm)  # registro por defecto: el log
    fragmentos = [{"documento": "Doc A", "pagina": 1, "seccion": None, "texto": "x"}]

    with caplog.at_level("DEBUG"), patch(f"{RUTA}.buscar_en_base", return_value=fragmentos):
        agente.responder(pregunta)

    registro = caplog.text
    assert "turno asistente modo=agent tools=buscar_en_base" in registro
    for palabra in ("Tomás", "Pinos", "rabietas"):
        assert palabra not in registro  # ni la pregunta ni los argumentos de las tools (ADR-005)


def test_un_fallo_al_registrar_no_tumba_la_respuesta():
    def falla(_evento):
        raise RuntimeError("métricas caídas")

    agente = AgenteCrianza(None, LLMSimulado([completion("Hola")]), registrar_evento=falla)

    assert agente.responder("Hola")["answer"]


def test_el_modulo_no_lee_el_entorno_ni_escribe_archivos():
    fuente = modulo.__loader__.get_source(modulo.__name__)

    assert "os.getenv" not in fuente
    assert "os.environ" not in fuente
    assert ".open(" not in fuente
