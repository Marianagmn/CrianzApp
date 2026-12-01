"""Dobles de prueba del asistente: LLM simulado y corpus sintético.

Ninguna prueba de esta carpeta usa la red ni el corpus TBRI (que no se versiona
en este repositorio público mientras SUP-20 esté pendiente).
"""

import json
import sys
import types
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "src"))

from crianzapp.infrastructure.knowledge.base_local import BaseConocimientoLocal  # noqa: E402

CASOS = {
    caso["id"]: caso
    for caso in json.loads(
        (RAIZ / "evaluation" / "golden_set" / "casos_comportamiento.json").read_text(encoding="utf-8")
    )["casos"]
}

# Corpus escrito para las pruebas (no es texto de los libros TBRI).
CORPUS_SINTETICO = {
    "conexion.md": (
        "# Conexión\n\n## Rituales al dormir\n\n"
        "Los rituales a la hora de dormir dan previsibilidad: bañarse, leer un cuento y apagar la luz "
        "siempre en el mismo orden ayuda a que el niño se sienta seguro y se duerma con calma.\n\n"
        "## Juego compartido\n\n"
        "Jugar diez minutos al día sin pantallas fortalece el vínculo entre el cuidador y el niño."
    ),
    "empoderamiento.md": (
        "# Empoderamiento\n\n## Hidratación y alimentación\n\n"
        "Ofrecer agua y un refrigerio cada dos horas evita que el hambre o la sed se conviertan en "
        "rabietas. El cuerpo regulado facilita que el niño escuche.\n\n"
        "## Sentidos\n\n"
        "Los sentidos avisan al cuerpo de lo que pasa alrededor; demasiados estímulos pueden desbordar."
    ),
}


# Relleno sobre otros temas: el umbral de BM25 es absoluto y está calibrado para un corpus
# de decenas de fragmentos; con solo dos documentos ninguna palabra sería «rara».
_TEMAS_RELLENO = [
    "huerta casera tomates riego compostaje",
    "bicicleta frenos cadena neumáticos taller",
    "receta arepa harina queso sartén",
    "astronomía telescopio galaxias órbita planetas",
    "contabilidad facturas impuestos balance empresa",
    "fútbol torneo goles árbitro estadio",
    "carpintería madera serrucho barniz mesa",
    "acuario peces filtro temperatura plantas",
    "fotografía lente diafragma exposición retrato",
    "senderismo montaña mapa brújula refugio",
    "guitarra acordes cuerdas afinación partitura",
    "electricidad cables enchufe voltaje fusible",
]


@pytest.fixture(scope="session")
def directorio_corpus(tmp_path_factory):
    directorio = tmp_path_factory.mktemp("corpus")
    for nombre, texto in CORPUS_SINTETICO.items():
        (directorio / nombre).write_text(texto, encoding="utf-8")
    for numero, tema in enumerate(_TEMAS_RELLENO):
        palabras = tema.split()
        parrafos = [
            f"## {p.capitalize()}\n\nEste apartado describe {p} con detalle: {' y '.join(palabras)}." for p in palabras
        ]
        (directorio / f"relleno_{numero:02d}.md").write_text(
            f"# {palabras[0]}\n\n" + "\n\n".join(parrafos), encoding="utf-8"
        )
    return directorio


@pytest.fixture(scope="session")
def base(directorio_corpus):
    return BaseConocimientoLocal.cargar(directorio_corpus, usar_vectores=False)


def completion(contenido=None, tool_calls=None, tokens=100):
    """Objeto con la forma de ChatCompletion (API compatible con OpenAI)."""
    llamadas = None
    if tool_calls:
        llamadas = [
            types.SimpleNamespace(
                id=tc["id"],
                function=types.SimpleNamespace(
                    name=tc["name"], arguments=json.dumps(tc["arguments"], ensure_ascii=False)
                ),
            )
            for tc in tool_calls
        ]
    mensaje = types.SimpleNamespace(content=contenido, tool_calls=llamadas)
    return types.SimpleNamespace(
        choices=[types.SimpleNamespace(message=mensaje)], usage=types.SimpleNamespace(total_tokens=tokens)
    )


def json_final(estrategias, **extra):
    datos = {
        "validacion": "Entiendo tu situación.",
        "lectura_conducta": None,
        "estrategias": estrategias,
        "limite_de_la_guia": None,
        "senal_alerta": None,
        "derivar_a_profesional": False,
    }
    datos.update(extra)
    return json.dumps(datos, ensure_ascii=False)


class LLMSimulado:
    """Devuelve las respuestas de la secuencia en orden y guarda qué se le pidió."""

    def __init__(self, secuencia):
        self._secuencia = list(secuencia)
        self.llamadas = []

    def completar(self, mensajes, *, tools, forzar_json):
        self.llamadas.append({"mensajes": list(mensajes), "tools": tools, "forzar_json": forzar_json})
        if not self._secuencia:
            raise AssertionError("el agente pidió más respuestas de las previstas")
        return self._secuencia.pop(0)
