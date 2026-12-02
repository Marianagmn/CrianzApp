"""Modelo de contenido: formatos de RC-06, reglas de publicación y serialización JSONB."""

from uuid import uuid4

import pytest

from crianzapp.domain.content.modelo import (
    ContenidoInvalido,
    ContentItem,
    ContentVersion,
    Descargable,
    Estado,
    EstadoAltText,
    Formato,
    Infografia,
    Principio,
    Resumen,
    Texto,
    Video,
    bloque_a_dict,
    bloque_desde_dict,
)
from crianzapp.sinteticos.contenido_ejemplo import MODULOS

TEXTO = Texto("Título", ("Un párrafo.",))
INFOGRAFIA = Infografia(recurso="ejemplo/a.png", titulo="Pasos")
VIDEO = Video("https://www.youtube-nocookie.com/embed/abc", "Video", "Transcripción completa.")
RESUMEN = Resumen(("Punto uno.",))
DESCARGABLE = Descargable("guias/guia.pdf", "Guía", "application/pdf", 20_000)


def _version(bloques, minutos=12):
    return ContentVersion(uuid4(), uuid4(), 1, Estado.BORRADOR, "Módulo", "Descripción", minutos, tuple(bloques))


@pytest.mark.parametrize("bloque", [TEXTO, INFOGRAFIA, VIDEO, RESUMEN, DESCARGABLE], ids=lambda b: b.formato.value)
def test_cada_formato_sobrevive_ida_y_vuelta_por_json(bloque):
    assert bloque_desde_dict(bloque_a_dict(bloque)) == bloque


def test_estan_los_cinco_formatos_de_rc06():
    assert {f.value for f in Formato} == {"texto", "infografia", "video", "resumen", "descargable"}


def test_infografia_sin_alt_text_revisado_no_se_publica():
    propuesta = Infografia("ejemplo/a.png", "Pasos", "Texto del modelo", EstadoAltText.PROPUESTO, "Texto del modelo")

    for infografia in (INFOGRAFIA, propuesta):
        problemas = _version([TEXTO, infografia]).problemas_para_publicar()
        assert any("alt-text revisado" in p for p in problemas)

    revisada = Infografia("ejemplo/a.png", "Pasos", "Texto", EstadoAltText.APROBADO, "Texto")
    assert _version([TEXTO, revisada]).problemas_para_publicar() == []


@pytest.mark.parametrize("minutos", [9, 16])
def test_duracion_fuera_de_10_a_15_minutos_no_se_publica(minutos):
    assert _version([TEXTO], minutos).problemas_para_publicar() == ["La duración debe estar entre 10 y 15 minutos."]


def test_sin_texto_estructurado_no_se_publica():
    assert "Falta al menos un bloque de texto estructurado." in _version([RESUMEN]).problemas_para_publicar()


@pytest.mark.parametrize(
    "url",
    [
        "http://www.youtube-nocookie.com/embed/abc",
        "https://www.youtube.com/embed/abc",
        "https://evil.example/embed",
        "javascript:alert(1)",
        "https://user@www.youtube-nocookie.com/embed/abc",
    ],
)
def test_video_solo_https_y_dominio_aprobado(url):
    with pytest.raises(ContenidoInvalido):
        Video(url, "Video", "Transcripción")


@pytest.mark.parametrize(
    "recurso", ["../secreto.png", "/etc/passwd", "a.exe", "https://x/a.png", "A.PNG", "a/../b.png"]
)
def test_recursos_son_claves_relativas_seguras(recurso):
    with pytest.raises(ContenidoInvalido):
        Infografia(recurso=recurso, titulo="x")


def test_descargable_solo_pdf_y_tamano_acotado():
    with pytest.raises(ContenidoInvalido):
        Descargable("a/b.pdf", "Guía", "text/html", 10)
    with pytest.raises(ContenidoInvalido):
        Descargable("a/b.pdf", "Guía", "application/pdf", 50_000_000)


def test_json_con_formato_o_campos_desconocidos_se_rechaza():
    with pytest.raises(ContenidoInvalido):
        bloque_desde_dict({"formato": "html", "contenido": "<script>"})
    with pytest.raises(ContenidoInvalido):
        bloque_desde_dict({"formato": "texto", "titulo": "x", "parrafos": ["y"], "html": "<b>"})


def test_slug_seguro():
    with pytest.raises(ContenidoInvalido):
        ContentItem(uuid4(), "Con Espacios", Principio.CONEXION, 1)


def test_los_ejemplos_cubren_los_tres_principios_y_son_publicables():
    assert {item.principio for item, _ in MODULOS} == set(Principio)
    for _item, version in MODULOS:
        assert version.problemas_para_publicar() == []
