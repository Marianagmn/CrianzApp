"""Servicio de chat: historial con TTL en el servidor y AssistantTurn sin texto."""

from uuid import uuid4

import pytest

from crianzapp.application.assistant.chat import AssistantTurn, Chat, HistorialTTL, MensajeInvalido

PREGUNTA = "Mi hija Valentina no quiere dormir"


class Reloj:
    def __init__(self):
        self.ahora = 0.0

    def __call__(self):
        return self.ahora


class AsistenteFalso:
    def __init__(self, modo="agent"):
        self.modo = modo
        self.historiales = []

    def responder(self, mensaje, historial=None):
        self.historiales.append(list(historial or []))
        return {
            "answer": f"Respuesta [Fuente 1] a: {mensaje}",
            "mode": self.modo,
            "notice": None,
            "sources": [
                {"fuente": 1, "origen": "base", "documento": "Doc", "pagina": 3, "texto": "contexto", "citada": True},
                {"fuente": 2, "origen": "web", "url": "https://unicef.org", "citada": False},
            ],
            "tool_calls": [{"tool": "buscar_en_base", "argumentos": {"consulta": mensaje}}],
            "llm_calls": 2,
            "tokens": 900,
            "latencia_ms": 1234.6,
            "principle": "conexion",
            "abstained": False,
            "escalated": self.modo == "safety",
        }


class Registro:
    def __init__(self):
        self.turnos = []

    def registrar(self, account, turno):
        self.turnos.append((account, turno))


def _chat(modo="agent", reloj=None):
    asistente, registro = AsistenteFalso(modo), Registro()
    return Chat(asistente, HistorialTTL(reloj=reloj or Reloj()), registro), asistente, registro


def test_el_historial_lo_pone_el_servidor_por_sesion():
    chat, asistente, _ = _chat()
    cuenta = uuid4()

    chat.conversar(cuenta, "sesion-a", "primera")
    chat.conversar(cuenta, "sesion-a", "segunda")
    chat.conversar(cuenta, "sesion-b", "otra sesión")

    assert asistente.historiales[0] == []
    assert [t["content"] for t in asistente.historiales[1]] == ["primera", "Respuesta [Fuente 1] a: primera"]
    assert asistente.historiales[2] == []  # otra sesión no ve la conversación


def test_el_historial_redacta_la_pregunta_y_la_respuesta_antes_de_guardarlas():
    chat, asistente, _ = _chat()
    cuenta = uuid4()
    chat.conversar(cuenta, "sesion-a", "Mi correo es persona@example.com")
    chat.conversar(cuenta, "sesion-a", "segunda")

    assert [turno["content"] for turno in asistente.historiales[1]] == [
        "Mi correo es [CORREO]",
        "Respuesta [Fuente 1] a: Mi correo es [CORREO]",
    ]


def test_el_historial_expira_por_inactividad_y_tiene_tope():
    reloj = Reloj()
    historial = HistorialTTL(ttl=60, max_turnos=2, max_conversaciones=2, reloj=reloj)
    for i in range(3):
        historial.agregar("a", f"p{i}", f"r{i}")
    assert [t["content"] for t in historial.obtener("a")] == ["p1", "r1", "p2", "r2"]

    reloj.ahora = 61
    assert historial.obtener("a") == []

    for clave in ("x", "y", "z"):
        reloj.ahora += 1
        historial.agregar(clave, "p", "r")
    assert len(historial) == 2 and historial.obtener("x") == []  # se descartó la más antigua


def test_nueva_conversacion_olvida():
    chat, asistente, _ = _chat()
    chat.conversar(uuid4(), "s", "hola")

    chat.nueva_conversacion("s")
    chat.conversar(uuid4(), "s", "de nuevo")

    assert asistente.historiales[-1] == []


def test_un_mensaje_de_riesgo_no_vuelve_al_contexto():
    chat, asistente, _ = _chat(modo="safety")

    chat.conversar(uuid4(), "s", "mensaje de riesgo")
    chat.conversar(uuid4(), "s", "siguiente")

    assert asistente.historiales[-1] == []


@pytest.mark.parametrize("mensaje", ["", "   ", "x" * 1001, None])
def test_longitud_del_mensaje(mensaje):
    chat, asistente, registro = _chat()

    with pytest.raises(MensajeInvalido):
        chat.conversar(uuid4(), "s", mensaje)
    assert asistente.historiales == [] and registro.turnos == []


def test_assistant_turn_no_lleva_texto_y_la_respuesta_solo_fuentes_citadas():
    chat, _, registro = _chat()
    cuenta = uuid4()

    respuesta = chat.conversar(cuenta, "s", PREGUNTA)

    ((registrada, turno),) = registro.turnos
    assert registrada == cuenta
    assert turno == AssistantTurn("agent", ("buscar_en_base",), "conexion", False, False, 2, 900, 1235)
    assert PREGUNTA not in repr(turno) and "Valentina" not in repr(turno)
    assert respuesta.fuentes == [{"fuente": 1, "origen": "base", "documento": "Doc", "pagina": 3}]  # sin el contexto


def test_assistant_turn_tolera_resultados_incompletos():
    turno = AssistantTurn.desde_resultado({"mode": "raro", "tool_calls": ["x"], "answer": "texto"})

    assert turno.modo == "agent" and turno.tools == () and turno.tokens == 0


def test_recomendaciones_y_principio_por_clasificador():
    from crianzapp.application.content.recomendacion import Recomendacion

    class Recomendador:
        def __init__(self):
            self.llamadas = []

        def recomendar(self, consulta, principio=None, excluir=frozenset(), limite=2):
            self.llamadas.append((principio, excluir))
            return [Recomendacion("agua-comida-y-calma", "Agua", "empoderamiento", 12)]

    class Clasificador:
        def clasificar(self, texto):
            return "empoderamiento"

    asistente, registro, recomendador = AsistenteFalso(), Registro(), Recomendador()
    asistente_sin_principio = type(
        "A", (), {"responder": lambda self, m, h=None: {**asistente.responder(m, h), "principle": None}}
    )()
    chat = Chat(
        asistente_sin_principio,
        HistorialTTL(reloj=Reloj()),
        registro,
        recomendador,
        Clasificador(),
        vistos=lambda cuenta: frozenset({"ya-visto"}),
    )

    respuesta = chat.conversar(uuid4(), "s", PREGUNTA)

    assert registro.turnos[0][1].principio == "empoderamiento"
    assert recomendador.llamadas == [("empoderamiento", frozenset({"ya-visto"}))]
    assert respuesta.recomendaciones == (
        {
            "slug": "agua-comida-y-calma",
            "titulo": "Agua",
            "principio": "empoderamiento",
            "minutos": 12,
            "url": "/biblioteca/modulo/agua-comida-y-calma",
        },
    )


def test_sin_recomendacion_en_modo_seguridad():
    class Recomendador:
        def recomendar(self, *a, **k):
            raise AssertionError("no debe recomendar en un turno de riesgo")

    chat = Chat(AsistenteFalso("safety"), HistorialTTL(reloj=Reloj()), Registro(), Recomendador())

    assert chat.conversar(uuid4(), "s", "riesgo").recomendaciones == ()


def test_un_turno_de_riesgo_emite_solo_la_categoria():
    class Emisor:
        def __init__(self):
            self.senales = []

        def emitir(self, account, categoria, origen):
            self.senales.append((account, categoria, origen))

    class AsistenteRiesgo(AsistenteFalso):
        def responder(self, mensaje, historial=None):
            return {**super().responder(mensaje, historial), "mode": "safety", "risk_category": "autolesion"}

    emisor, cuenta = Emisor(), uuid4()
    chat = Chat(AsistenteRiesgo(), HistorialTTL(reloj=Reloj()), Registro(), senales=emisor)

    chat.conversar(cuenta, "s", PREGUNTA)
    Chat(AsistenteFalso(), HistorialTTL(reloj=Reloj()), Registro(), senales=emisor).conversar(cuenta, "s", "hola")

    assert emisor.senales == [(cuenta, "autolesion", "chat")]  # sin texto; el turno normal no emite
