"""El agente entrega principio, abstención y escalado para AssistantTurn."""

from crianzapp.application.assistant.agente.agente import (
    AVISO_PROFESIONAL,
    MENSAJE_SIN_EVIDENCIA,
    AgenteCrianza,
    principio_de,
)


def test_principio_sale_de_las_fuentes_citadas_de_la_base():
    fuentes = [
        {"origen": "base", "documento": "TBRI — Principios de Corrección", "citada": True},
        {"origen": "base", "documento": "Principios de Conexión", "citada": True},
        {"origen": "base", "documento": "Principios de CONEXIÓN II", "citada": True},
        {"origen": "base", "documento": "Empoderamiento", "citada": False},
        {"origen": "web", "documento": "empoderamiento", "citada": True},
    ]

    assert principio_de(fuentes) == "conexion"
    assert principio_de([]) is None


def test_abstencion_escalado_y_seguridad():
    eventos = []
    agente = AgenteCrianza(None, None, registrar_evento=eventos.append)

    seguridad = agente.responder("me quiero suicidar")
    sin_llm = agente.responder("hola")
    resultado = agente._resultado(f"Algo.\n\n{AVISO_PROFESIONAL}", [], [], "agent", None, [], 1)
    abstencion = agente._resultado(MENSAJE_SIN_EVIDENCIA, [], [], "no_evidence", None, [], 1)

    assert seguridad["mode"] == "safety" and seguridad["escalated"] is True
    assert sin_llm["mode"] == "no_llm"
    assert resultado["escalated"] is True and resultado["abstained"] is False
    assert abstencion["abstained"] is True
    assert [e.modo for e in eventos] == ["safety", "agent", "no_evidence"]  # no_llm no se registra
    assert eventos[0].escalado is True
