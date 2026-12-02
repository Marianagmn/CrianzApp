"""Alt-text de infografías asistido por visión, siempre con revisión humana (S5, WCAG 1.1.1).

El modelo **propone**; una persona del equipo editorial aprueba o corrige. Una
infografía con alt-text solo propuesto no se puede publicar
(`ContentVersion.problemas_para_publicar`). La tasa de aceptación (propuestas
aprobadas sin cambios / propuestas revisadas) mide qué tanto ayuda el modelo.
Detalle en docs/ia/alt-text-vision.md.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, replace
from typing import Protocol

from crianzapp.domain.content.modelo import MAX_ALT_TEXT, EstadoAltText, Infografia

TIPOS_IMAGEN = frozenset({"image/png", "image/jpeg", "image/webp"})
MAX_BYTES_IMAGEN = 4_000_000  # límite de imagen en base64 de la API de visión
_FIRMAS = {
    "image/png": (b"\x89PNG\r\n\x1a\n",),
    "image/jpeg": (b"\xff\xd8\xff",),
    "image/webp": (b"RIFF",),
}

PROMPT_ALT_TEXT = """Escribe el texto alternativo (alt) de una infografía para una plataforma de crianza \
en español de Colombia. Reglas:
- Una o dos frases, máximo 250 caracteres.
- Di qué comunica la imagen, no cómo se ve: el mensaje principal y los datos o pasos clave.
- Si la imagen tiene texto importante, inclúyelo en forma breve.
- No empieces con «Imagen de», «Infografía de» ni «La imagen muestra».
- No inventes información que no esté en la imagen. No describas personas reales.
Título de la infografía: {titulo}
Responde solo con el texto alternativo."""

_PREFIJOS = re.compile(r"^(?:la\s+)?(?:imagen|infograf[ií]a|gr[aá]fico)\s+(?:de|que\s+muestra|muestra)\s*:?\s*", re.I)


class ImagenNoAdmitida(ValueError):
    pass


class PropuestaVacia(ValueError):
    pass


class DescriptorImagenes(Protocol):
    modelo: str

    def describir(self, imagen: bytes, tipo_mime: str, instrucciones: str) -> str: ...


@dataclass(frozen=True)
class PropuestaAltText:
    texto: str
    modelo: str


def validar_imagen(imagen: bytes, tipo_mime: str) -> None:
    """Tipo real por firma (no por extensión) y tamaño, antes de enviar nada al modelo."""
    if tipo_mime not in TIPOS_IMAGEN:
        raise ImagenNoAdmitida("Solo PNG, JPEG o WebP.")
    if not 0 < len(imagen) <= MAX_BYTES_IMAGEN:
        raise ImagenNoAdmitida("La imagen está vacía o supera 4 MB.")
    if not imagen.startswith(_FIRMAS[tipo_mime]) or (tipo_mime == "image/webp" and imagen[8:12] != b"WEBP"):
        raise ImagenNoAdmitida("El contenido no corresponde al tipo declarado.")


def normalizar(texto: str) -> str:
    """Limpia la salida del modelo: una línea, sin comillas ni muletillas, y corta en una frase si es larga."""
    limpio = " ".join(texto.split()).strip().strip("\"'«»“”").strip()
    limpio = _PREFIJOS.sub("", limpio)
    if limpio:
        limpio = limpio[0].upper() + limpio[1:]
    if len(limpio) > MAX_ALT_TEXT:
        corte = limpio[:MAX_ALT_TEXT]
        fin = corte.rfind(". ")
        limpio = corte[: fin + 1] if fin > 40 else corte[: MAX_ALT_TEXT - 1].rstrip() + "…"
    return limpio


def proponer(descriptor: DescriptorImagenes, imagen: bytes, tipo_mime: str, titulo: str) -> PropuestaAltText:
    validar_imagen(imagen, tipo_mime)
    texto = normalizar(descriptor.describir(imagen, tipo_mime, PROMPT_ALT_TEXT.format(titulo=titulo.strip())))
    if not texto:
        raise PropuestaVacia("El modelo no devolvió una descripción; escríbela a mano.")
    return PropuestaAltText(texto=texto, modelo=descriptor.modelo)


def con_propuesta(infografia: Infografia, propuesta: PropuestaAltText) -> Infografia:
    return replace(
        infografia,
        alt_text=propuesta.texto,
        alt_propuesta=propuesta.texto,
        alt_modelo=propuesta.modelo,
        alt_estado=EstadoAltText.PROPUESTO,
    )


def revisar(infografia: Infografia, texto_final: str) -> Infografia:
    """La decisión humana: igual a la propuesta = aprobado; distinto (o sin propuesta) = corregido."""
    final = " ".join(texto_final.split())
    if not final:
        raise PropuestaVacia("El alt-text revisado no puede quedar vacío.")
    aprobado = infografia.alt_propuesta is not None and final == infografia.alt_propuesta
    return replace(
        infografia, alt_text=final, alt_estado=EstadoAltText.APROBADO if aprobado else EstadoAltText.CORREGIDO
    )


def tasa_aceptacion(infografias: Iterable[Infografia]) -> float | None:
    """Aprobadas sin cambios / revisadas, solo entre las que tuvieron propuesta del modelo."""
    revisadas = [i for i in infografias if i.alt_propuesta is not None and i.alt_revisado]
    if not revisadas:
        return None
    return sum(i.alt_estado is EstadoAltText.APROBADO for i in revisadas) / len(revisadas)
