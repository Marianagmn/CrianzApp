"""Pipeline de alt-text: valida la imagen, normaliza la propuesta y exige revisión humana."""

import struct
import zlib

import pytest

from crianzapp.application.content.alt_text import (
    PROMPT_ALT_TEXT,
    ImagenNoAdmitida,
    PropuestaVacia,
    con_propuesta,
    normalizar,
    proponer,
    revisar,
    tasa_aceptacion,
    validar_imagen,
)
from crianzapp.domain.content.modelo import MAX_ALT_TEXT, EstadoAltText, Infografia
from crianzapp.infrastructure.llm.vision import DescriptorGroq


def png(ancho=2, alto=2) -> bytes:
    """Un PNG real mínimo, generado aquí (sin imágenes del corpus ni de terceros)."""

    def trozo(tipo, datos):
        return struct.pack(">I", len(datos)) + tipo + datos + struct.pack(">I", zlib.crc32(tipo + datos))

    filas = b"".join(b"\x00" + b"\xff\x00\x00" * ancho for _ in range(alto))
    cabecera = struct.pack(">IIBBBBB", ancho, alto, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + trozo(b"IHDR", cabecera) + trozo(b"IDAT", zlib.compress(filas)) + trozo(b"IEND", b"")


class DescriptorFalso:
    modelo = "falso-vision"

    def __init__(self, respuesta):
        self.respuesta = respuesta
        self.llamadas = []

    def describir(self, imagen, tipo_mime, instrucciones):
        self.llamadas.append((imagen, tipo_mime, instrucciones))
        return self.respuesta


INFOGRAFIA = Infografia(recurso="ejemplo/a.png", titulo="Tres pasos")


def test_propone_con_el_titulo_como_contexto_y_queda_pendiente_de_revision():
    descriptor = DescriptorFalso("La imagen muestra tres pasos para reconectar con tu hijo.")

    propuesta = proponer(descriptor, png(), "image/png", "Tres pasos")
    infografia = con_propuesta(INFOGRAFIA, propuesta)

    assert propuesta.texto == "Tres pasos para reconectar con tu hijo."
    assert "Título de la infografía: Tres pasos" in descriptor.llamadas[0][2]
    assert infografia.alt_estado is EstadoAltText.PROPUESTO
    assert not infografia.alt_revisado  # nunca se publica sola


@pytest.mark.parametrize(
    ("imagen", "tipo"),
    [
        (b"<svg onload=alert(1)>", "image/png"),  # archivo disfrazado
        (b"GIF89a....", "image/gif"),
        (b"", "image/png"),
        (b"\x89PNG\r\n\x1a\n" + b"0" * 4_000_001, "image/png"),
        (b"RIFF0000WAVE", "image/webp"),
    ],
)
def test_imagenes_no_admitidas_no_salen_hacia_el_modelo(imagen, tipo):
    descriptor = DescriptorFalso("x")

    with pytest.raises(ImagenNoAdmitida):
        proponer(descriptor, imagen, tipo, "x")
    assert descriptor.llamadas == []


def test_validar_acepta_un_png_real():
    validar_imagen(png(), "image/png")


def test_normalizar_recorta_en_una_frase_y_quita_muletillas():
    largo = "Infografía de pasos. " + "Primera frase con contenido útil. " * 12

    texto = normalizar(f'  "{largo}"  ')

    assert len(texto) <= MAX_ALT_TEXT
    assert texto.startswith("Pasos.")
    assert texto.endswith(".")


def test_propuesta_vacia_obliga_a_escribirla_a_mano():
    with pytest.raises(PropuestaVacia):
        proponer(DescriptorFalso("   "), png(), "image/png", "x")


def test_revision_distingue_aprobado_de_corregido_y_mide_la_tasa():
    propuesta = con_propuesta(INFOGRAFIA, proponer(DescriptorFalso("Tres pasos."), png(), "image/png", "x"))

    aprobada = revisar(propuesta, "Tres  pasos.")  # espacios de más no cuentan como cambio
    corregida = revisar(propuesta, "Tres pasos para reconectar.")
    manual = revisar(INFOGRAFIA, "Escrita por una persona.")

    assert aprobada.alt_estado is EstadoAltText.APROBADO
    assert corregida.alt_estado is EstadoAltText.CORREGIDO
    assert manual.alt_estado is EstadoAltText.CORREGIDO
    assert tasa_aceptacion([aprobada, corregida, manual, propuesta]) == 0.5  # manual y sin revisar no cuentan
    assert tasa_aceptacion([]) is None


def test_el_prompt_pide_mensaje_y_no_inventar():
    assert "No inventes" in PROMPT_ALT_TEXT and "250" in PROMPT_ALT_TEXT


def test_adaptador_groq_envia_la_imagen_como_data_uri():
    class Cliente:
        def __init__(self):
            self.chat = self
            self.completions = self
            self.kwargs = None

        def create(self, **kwargs):
            self.kwargs = kwargs
            mensaje = type("M", (), {"content": "Tres pasos."})
            return type("R", (), {"choices": [type("C", (), {"message": mensaje})]})

    cliente = Cliente()
    descriptor = DescriptorGroq("clave-de-prueba", cliente=cliente)

    assert descriptor.describir(png(), "image/png", "instr") == "Tres pasos."
    contenido = cliente.kwargs["messages"][0]["content"]
    assert contenido[1]["image_url"]["url"].startswith("data:image/png;base64,iVBOR")
    assert cliente.kwargs["temperature"] == 0
    with pytest.raises(ValueError):
        DescriptorGroq("")
