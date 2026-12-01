"""Índice de conocimiento (BM25 + vectores opcionales), migrado del Avance 3.

Dos grupos:
- Carga y fragmentación con documentos sintéticos: corren siempre.
- Recuperación sobre el corpus TBRI real: el corpus no se versiona en este
  repositorio público mientras SUP-20 esté pendiente. Corren si
  `CRIANZAPP_CORPUS_DIR` apunta a una copia local
  (p. ej. AsistenteCrianza/docs/base_conocimiento); si no, se omiten con el motivo.
"""

import os
import re
from pathlib import Path

import pytest
from docx import Document
from pypdf import PdfWriter

from crianzapp.infrastructure.knowledge.base_local import (
    EXTENSIONES_ADMITIDAS,
    FUENTES_EXCLUIDAS,
    SOLAPAMIENTO_FRAGMENTO,
    TAMANO_FRAGMENTO,
    BaseConocimientoLocal,
    _archivos_admitidos,
    _leer_texto,
)

# ---------------------------------------------------------------- siempre


def test_configuracion_de_fragmentos_es_la_de_la_linea_base():
    assert (TAMANO_FRAGMENTO, SOLAPAMIENTO_FRAGMENTO) == (900, 120)  # 900/120/4, docs/ia/linea-base-avance3.md
    assert {".pdf", ".docx", ".txt", ".md", ".html", ".htm"} == EXTENSIONES_ADMITIDAS


def test_markdown_provisional_se_excluye_y_el_derivado_se_admite(tmp_path):
    (tmp_path / "guia_crianza.md").write_text("Contenido provisional.", encoding="utf-8")
    (tmp_path / "34.md").write_text("# Documento derivado\nContenido extraído.", encoding="utf-8")

    archivos = _archivos_admitidos(tmp_path)

    assert {"guia_crianza.md"} == FUENTES_EXCLUIDAS
    assert [a.name for a in archivos] == ["34.md"]


def test_lectores_extraen_texto_y_ubicacion(tmp_path):
    (tmp_path / "guia.txt").write_text("Contenido de texto.", encoding="utf-8")
    (tmp_path / "guia.md").write_text("# Sección principal\nContenido Markdown.", encoding="utf-8")
    (tmp_path / "guia.html").write_text(
        "<html><head><title>No se indexa</title></head><body>"
        "<h1>Encabezado útil</h1><p>Texto visible&nbsp;para indexar.</p>"
        "<script>secreto()</script></body></html>",
        encoding="utf-8",
    )
    documento = Document()
    documento.add_heading("Sección DOCX", level=1)
    documento.add_paragraph("Contenido de Word.")
    documento.save(tmp_path / "guia.docx")
    escritor = PdfWriter()
    escritor.add_blank_page(width=612, height=792)
    with (tmp_path / "guia.pdf").open("wb") as archivo:
        escritor.write(archivo)

    assert "Contenido de texto." in _leer_texto(tmp_path / "guia.txt")[0][0]
    assert _leer_texto(tmp_path / "guia.md")[0][1]["section"] == "Sección principal"
    assert _leer_texto(tmp_path / "guia.docx")[0][1]["section"] == "Sección DOCX"
    assert _leer_texto(tmp_path / "guia.pdf")[0][1]["page"] == 1
    html = _leer_texto(tmp_path / "guia.html")
    assert html[0][1]["section"] == "Encabezado útil"
    assert "Texto visible para indexar." in html[0][0]
    assert "secreto" not in " ".join(texto for texto, _ in html)


def test_sin_directorio_de_vectores_la_busqueda_es_solo_lexica(directorio_corpus):
    base = BaseConocimientoLocal.cargar(directorio_corpus)  # sin directorio_vectorstore

    assert base.vectores_disponibles is False
    assert base.buscar("rituales a la hora de dormir")


def test_directorio_de_vectores_se_inyecta_no_se_lee_del_entorno(directorio_corpus, tmp_path, monkeypatch):
    destino = tmp_path / "vectores"
    monkeypatch.setenv("RAG_VECTORSTORE_DIR", str(tmp_path / "no-se-usa"))
    llamadas = []

    def preparar(_cls, _fragmentos, _ids, ruta, *_args, **_kwargs):
        llamadas.append(ruta)
        return object(), object()

    monkeypatch.setattr(BaseConocimientoLocal, "_preparar_vectores", classmethod(preparar))
    BaseConocimientoLocal.cargar(directorio_corpus, destino)

    assert llamadas == [destino.resolve()]


def test_recupera_del_corpus_sintetico_con_ubicacion(base):
    fragmentos = base.buscar("¿Qué son los rituales a la hora de dormir?", limite=3)  # entrada de CB-06

    assert fragmentos
    assert fragmentos[0].fuente == "conexion.md"
    assert fragmentos[0].section


@pytest.mark.parametrize(
    "consulta",
    [
        "¿Cuál es la velocidad recomendada para la órbita de los satélites de baja altura alrededor de Marte?",
        "¿Cuáles son las tasas actuales del impuesto a la renta para empresas en Colombia?",
        "¿Qué vacuna necesita un niño de 3 años?",
    ],
)
def test_preguntas_fuera_de_dominio_no_traen_evidencia(base, consulta):
    assert base.buscar(consulta) == []


# ---------------------------------------------------------------- corpus real

CORPUS_REAL = os.environ.get("CRIANZAPP_CORPUS_DIR", "")
requiere_corpus = pytest.mark.skipif(
    not CORPUS_REAL or not Path(CORPUS_REAL).is_dir(),
    reason="Sin CRIANZAPP_CORPUS_DIR: el corpus TBRI no se versiona aquí (SUP-20)",
)

CASOS_CORPUS = [
    ("¿Cuáles son las tres reglas para las relaciones utilizadas en el grupo de cuidado según TBRI?", "03.", {12}),
    ("¿Qué significan las siglas de la Respuesta IDEAL en los Principios de Corrección de TBRI?", "03.", {19}),
    ("¿Cuáles son los cuatro Niveles de Respuesta de TBRI frente a un comportamiento desafiante?", "03.", {22, 23, 27}),
    ("¿Qué funciones cumplen los sentidos según el documento de Principios de Empoderamiento de TBRI?", "04.", {8}),
    ("¿Qué son los sentidos internos descritos en TBRI y en qué consisten?", "04.", {10}),
    (
        "¿Por qué es tan importante la hidratación y el control de la glucemia cada dos horas en niños "
        "con antecedentes difíciles?",
        "04.",
        {16},
    ),
    ("¿Qué conductas presentan los bebés con un estilo de apego evitativo según Bowlby/TBRI?", "02.", {7, 9}),
    (
        "¿Cuáles son las tres estrategias para relacionarse que se trabajan en los Principios de Conexión de TBRI?",
        "02.",
        {17},
    ),
    ("Según el artículo de Gómez Muzzio et al. (2008), ¿qué es la sensibilidad parental según Ainsworth?", "34.", {5}),
    (
        "¿Qué tres modalidades de psicoterapia basadas en evidencia se revisan en el artículo de Gómez Muzzio (2008)?",
        "34.",
        {7},
    ),
    (
        "Según la revisión sistemática de Lin-Lewry et al. (2024), ¿qué efectos tienen las intervenciones "
        "digitales en los padres durante el primer año postparto?",
        "39.",
        {1, 6, 7, 8},
    ),
    (
        "¿Qué moderadores o factores clave incrementaron la efectividad de las intervenciones digitales según "
        "Lin-Lewry et al. (2024)?",
        "39.",
        {1, 5, 6},
    ),
]


@pytest.fixture(scope="module")
def base_real():
    return BaseConocimientoLocal.cargar(CORPUS_REAL, usar_vectores=False)


@requiere_corpus
@pytest.mark.parametrize(("consulta", "prefijo", "paginas"), CASOS_CORPUS)
def test_corpus_real_recupera_la_pagina_esperada(base_real, consulta, prefijo, paginas):
    fragmentos = base_real.buscar(consulta, limite=6)

    assert any(f.fuente.startswith(prefijo) and f.page in paginas for f in fragmentos), [
        (f.fuente, f.page) for f in fragmentos
    ]


@requiere_corpus
@pytest.mark.parametrize(
    "consulta",
    [
        "¿Cómo puedo ayudar a un niño a conciliar el sueño?",
        "¿Qué hago si mi niño tiene dificultades para conciliar el sueño?",
        "¿Qué hábitos puedo implementar antes de acostarlo?",
        "¿Cómo puedo establecer una rutina nocturna para mi hijo?",
    ],
)
def test_corpus_real_parafrasis_de_sueno_sin_pasajes_de_comida(base_real, consulta):
    comida = re.compile(r"\b(?:desayuno|glucemia|hidratacion|merienda|comida|waffles)\b", re.IGNORECASE)
    fragmentos = base_real.buscar(consulta, limite=6)

    assert any(f.page == 20 and "Empoderamiento" in f.fuente for f in fragmentos)
    assert not any(comida.search(f.texto) for f in fragmentos)
