"""Modelo de la biblioteca: `ContentItem`, `ContentVersion` y sus bloques por formato.

Un micro-módulo (`ContentItem`) pertenece a un principio TBRI y tiene versiones
numeradas (`ContentVersion`). Cada versión es una secuencia de bloques en los
formatos de RC-06: texto estructurado, infografía, video, resumen y descargable.

Todo el texto es **texto plano**: la plantilla lo escapa al mostrarlo. Si más
adelante entra contenido enriquecido, pasa antes por la sanitización de Julián.
Las transiciones editoriales (autor → revisor → publicador, RF-17) son de
Julián; aquí solo vive la regla de qué puede publicarse.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from enum import StrEnum
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID


class Principio(StrEnum):
    CONEXION = "conexion"
    EMPODERAMIENTO = "empoderamiento"
    CORRECCION = "correccion"


# Orden de la biblioteca: Conexión, Empoderamiento y Corrección (como en el marco TBRI).
ORDEN_PRINCIPIOS = (Principio.CONEXION, Principio.EMPODERAMIENTO, Principio.CORRECCION)


class Formato(StrEnum):
    TEXTO = "texto"
    INFOGRAFIA = "infografia"
    VIDEO = "video"
    RESUMEN = "resumen"
    DESCARGABLE = "descargable"


class Estado(StrEnum):
    BORRADOR = "borrador"
    EN_REVISION = "en_revision"
    APROBADA = "aprobada"  # revisada por otra persona; la publica el publicador (RF-17)
    PUBLICADA = "publicada"
    RETIRADA = "retirada"


class EstadoAltText(StrEnum):
    PENDIENTE = "pendiente"  # sin descripción todavía
    PROPUESTO = "propuesto"  # la propuso el modelo de visión; nadie la revisó
    APROBADO = "aprobado"  # una persona la aceptó sin cambios
    CORREGIDO = "corregido"  # una persona la reescribió


# Solo estos dos estados cuentan como revisados por una persona (WCAG 1.1.1).
ALT_TEXT_REVISADO = frozenset({EstadoAltText.APROBADO, EstadoAltText.CORREGIDO})

# Dominio de video aprobado (RC-01). La CSP de Julián permite exactamente estos.
DOMINIOS_VIDEO = frozenset({"www.youtube-nocookie.com"})
TIPOS_DESCARGABLES = frozenset({"application/pdf"})
MINUTOS = range(10, 16)  # micro-módulos de 10 a 15 minutos (RC-05)
MAX_ALT_TEXT = 250
_SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_RECURSO = re.compile(r"[a-z0-9][a-z0-9_-]{0,62}(?:/[a-z0-9][a-z0-9_-]{0,62})*\.(?:png|jpg|webp|svg|pdf)")


class ContenidoInvalido(ValueError):
    pass


def _texto(valor: object, nombre: str, maximo: int) -> str:
    if not isinstance(valor, str) or not valor.strip() or len(valor) > maximo:
        raise ContenidoInvalido(f"{nombre}: texto obligatorio de hasta {maximo} caracteres")
    return valor.strip()


def _recurso(valor: object) -> str:
    # Clave relativa del almacén de recursos: sin rutas absolutas, «..» ni esquemas.
    if not isinstance(valor, str) or not _RECURSO.fullmatch(valor):
        raise ContenidoInvalido("recurso: clave inválida")
    return valor


@dataclass(frozen=True)
class Texto:
    titulo: str
    parrafos: tuple[str, ...]
    formato: Formato = field(default=Formato.TEXTO, init=False)

    def __post_init__(self) -> None:
        _texto(self.titulo, "titulo", 120)
        if not self.parrafos:
            raise ContenidoInvalido("texto: al menos un párrafo")
        for parrafo in self.parrafos:
            _texto(parrafo, "parrafo", 1500)


@dataclass(frozen=True)
class Infografia:
    recurso: str
    titulo: str
    alt_text: str | None = None
    alt_estado: EstadoAltText = EstadoAltText.PENDIENTE
    alt_propuesta: str | None = None  # lo que propuso el modelo, para medir la tasa de aceptación
    alt_modelo: str | None = None
    formato: Formato = field(default=Formato.INFOGRAFIA, init=False)

    def __post_init__(self) -> None:
        _recurso(self.recurso)
        _texto(self.titulo, "titulo", 120)
        if self.alt_text is not None:
            _texto(self.alt_text, "alt_text", MAX_ALT_TEXT)
        if self.alt_estado is not EstadoAltText.PENDIENTE and self.alt_text is None:
            raise ContenidoInvalido("alt_text: falta la descripción")

    @property
    def alt_revisado(self) -> bool:
        return self.alt_estado in ALT_TEXT_REVISADO


@dataclass(frozen=True)
class Video:
    url: str
    titulo: str
    transcripcion: str  # alternativa textual obligatoria (WCAG 1.2)
    formato: Formato = field(default=Formato.VIDEO, init=False)

    def __post_init__(self) -> None:
        partes = urlsplit(self.url)
        if partes.scheme != "https" or partes.hostname not in DOMINIOS_VIDEO or partes.username or partes.port:
            raise ContenidoInvalido("video: solo https y dominios aprobados")
        _texto(self.titulo, "titulo", 120)
        _texto(self.transcripcion, "transcripcion", 20_000)


@dataclass(frozen=True)
class Resumen:
    puntos: tuple[str, ...]
    formato: Formato = field(default=Formato.RESUMEN, init=False)

    def __post_init__(self) -> None:
        if not 1 <= len(self.puntos) <= 7:
            raise ContenidoInvalido("resumen: de 1 a 7 puntos")
        for punto in self.puntos:
            _texto(punto, "punto", 300)


@dataclass(frozen=True)
class Descargable:
    recurso: str
    nombre: str
    tipo: str
    bytes: int
    formato: Formato = field(default=Formato.DESCARGABLE, init=False)

    def __post_init__(self) -> None:
        _recurso(self.recurso)
        _texto(self.nombre, "nombre", 120)
        if self.tipo not in TIPOS_DESCARGABLES or not 0 < self.bytes <= 10_000_000:
            raise ContenidoInvalido("descargable: tipo o tamaño no permitido")


Bloque = Texto | Infografia | Video | Resumen | Descargable
_CLASES: Mapping[Formato, type[Any]] = {
    Formato.TEXTO: Texto,
    Formato.INFOGRAFIA: Infografia,
    Formato.VIDEO: Video,
    Formato.RESUMEN: Resumen,
    Formato.DESCARGABLE: Descargable,
}
_LISTAS = {"parrafos", "puntos"}


def bloque_desde_dict(datos: Mapping[str, Any]) -> Bloque:
    """Reconstruye un bloque desde JSONB; rechaza formatos y claves desconocidos."""
    try:
        clase = _CLASES[Formato(datos["formato"])]
    except (KeyError, ValueError) as error:
        raise ContenidoInvalido("bloque: formato desconocido") from error
    campos = {k: v for k, v in datos.items() if k != "formato"}
    for nombre in _LISTAS & campos.keys():
        if not isinstance(campos[nombre], list):
            raise ContenidoInvalido(f"{nombre}: debe ser una lista")
        campos[nombre] = tuple(campos[nombre])
    if "alt_estado" in campos:
        campos["alt_estado"] = EstadoAltText(campos["alt_estado"])
    try:
        return clase(**campos)  # type: ignore[no-any-return]
    except TypeError as error:
        raise ContenidoInvalido("bloque: campos inválidos") from error


def bloque_a_dict(bloque: Bloque) -> dict[str, Any]:
    datos: dict[str, Any] = {"formato": bloque.formato.value}
    for nombre, valor in vars(bloque).items():
        if nombre == "formato":
            continue
        datos[nombre] = list(valor) if isinstance(valor, tuple) else valor
    return datos


@dataclass(frozen=True)
class ContentItem:
    id: UUID
    slug: str
    principio: Principio
    orden: int

    def __post_init__(self) -> None:
        if not _SLUG.fullmatch(self.slug) or len(self.slug) > 80:
            raise ContenidoInvalido("slug inválido")


@dataclass(frozen=True)
class ContentVersion:
    id: UUID
    item_id: UUID
    numero: int
    estado: Estado
    titulo: str
    descripcion: str
    minutos: int
    bloques: tuple[Bloque, ...]
    publicada_en: datetime | None = None

    def __post_init__(self) -> None:
        _texto(self.titulo, "titulo", 120)
        _texto(self.descripcion, "descripcion", 300)
        if self.numero < 1:
            raise ContenidoInvalido("numero: desde 1")

    def problemas_para_publicar(self) -> list[str]:
        """Lo que impide publicar esta versión. Vacío = publicable (lo consulta el flujo editorial)."""
        problemas = []
        if self.minutos not in MINUTOS:
            problemas.append("La duración debe estar entre 10 y 15 minutos.")
        if not self.bloques:
            problemas.append("La versión no tiene contenido.")
        if not any(isinstance(b, Texto) for b in self.bloques):
            problemas.append("Falta al menos un bloque de texto estructurado.")
        for bloque in self.bloques:
            if isinstance(bloque, Infografia) and not bloque.alt_revisado:
                problemas.append(f"La infografía «{bloque.titulo}» no tiene un alt-text revisado por una persona.")
        return problemas

    def formatos(self) -> list[Formato]:
        vistos: list[Formato] = []
        for bloque in self.bloques:
            if bloque.formato not in vistos:
                vistos.append(bloque.formato)
        return vistos


@dataclass(frozen=True)
class Modulo:
    """Lo que ve el cuidador: el ítem con su versión publicada."""

    item: ContentItem
    version: ContentVersion


def con_bloques(version: ContentVersion, bloques: Sequence[Bloque]) -> ContentVersion:
    return replace(version, bloques=tuple(bloques))
