"""Subida segura de recursos editoriales (S5): validación por contenido y puerto de almacenamiento.

Lista blanca: PNG, JPEG y WebP para infografías; PDF para descargables. Se decide por la firma
de los primeros bytes; el nombre y el tipo que declara el navegador solo se aceptan si coinciden.
No se admiten SVG, HTML ni nada que el navegador pueda ejecutar. Un PDF con acciones activas
(JavaScript, Launch, archivos incrustados) se rechaza: la heurística no garantiza que un PDF sea
inocuo, por eso además se sirve como descarga con `sandbox` en la CSP.

El archivo se guarda con una clave aleatoria (nunca con el nombre recibido), fuera de la raíz
web, y su SHA-256 queda en la base para comprobar la integridad al servirlo.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import Protocol

MAX_IMAGEN = 5 * 1024 * 1024
MAX_PDF = 10 * 1024 * 1024
MAX_NOMBRE = 120

# tipo → (extensiones aceptadas, tamaño máximo)
TIPOS: dict[str, tuple[frozenset[str], int]] = {
    "image/png": (frozenset({"png"}), MAX_IMAGEN),
    "image/jpeg": (frozenset({"jpg", "jpeg"}), MAX_IMAGEN),
    "image/webp": (frozenset({"webp"}), MAX_IMAGEN),
    "application/pdf": (frozenset({"pdf"}), MAX_PDF),
}
EXTENSION_CANONICA = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp", "application/pdf": "pdf"}
_PDF_ACTIVO = re.compile(rb"/(?:JavaScript|JS|Launch|EmbeddedFile|OpenAction|AA|RichMedia|XFA)\b")
_NOMBRE_SEGURO = re.compile(r"[^\w .()-]", re.UNICODE)


class ArchivoRechazado(ValueError):
    def __init__(self, motivo: str) -> None:
        self.motivo = motivo
        super().__init__(motivo)


def detectar(datos: bytes) -> str | None:
    if datos.startswith(b"\x89PNG\r\n\x1a\n") and len(datos) > 24 and datos[12:16] == b"IHDR":
        return "image/png"
    if datos.startswith(b"\xff\xd8\xff") and datos.rstrip(b"\x00").endswith(b"\xff\xd9"):
        return "image/jpeg"
    if len(datos) > 12 and datos[:4] == b"RIFF" and datos[8:12] == b"WEBP":
        return "image/webp"
    if datos.startswith(b"%PDF-") and b"%%EOF" in datos[-1024:]:
        return "application/pdf"
    return None


@dataclass(frozen=True)
class ArchivoValidado:
    tipo: str
    extension: str
    bytes: int
    sha256: str
    nombre: str  # nombre para mostrar y descargar, ya saneado; no se usa como ruta


def validar(datos: bytes, nombre: str, tipo_declarado: str) -> ArchivoValidado:
    if not datos:
        raise ArchivoRechazado("vacio")
    tipo = detectar(datos)
    if tipo is None:
        raise ArchivoRechazado("tipo_no_admitido")
    extensiones, maximo = TIPOS[tipo]
    if len(datos) > maximo:
        raise ArchivoRechazado("demasiado_grande")
    declarado = tipo_declarado.split(";", 1)[0].strip().lower()
    if declarado != tipo:
        raise ArchivoRechazado("tipo_no_coincide")
    base = nombre.replace("\\", "/").rsplit("/", 1)[-1]
    extension = base.rsplit(".", 1)[-1].lower() if "." in base else ""
    if extension not in extensiones:
        raise ArchivoRechazado("extension_no_coincide")
    if tipo == "application/pdf" and _PDF_ACTIVO.search(datos):
        raise ArchivoRechazado("pdf_activo")
    limpio = _NOMBRE_SEGURO.sub("_", base).strip(" .")[:MAX_NOMBRE] or f"archivo.{EXTENSION_CANONICA[tipo]}"
    return ArchivoValidado(tipo, EXTENSION_CANONICA[tipo], len(datos), hashlib.sha256(datos).hexdigest(), limpio)


class AlmacenArchivos(Protocol):
    """Volumen local en desarrollo y pruebas; un servicio aprobado después (sin contratar ninguno)."""

    def guardar(self, clave: str, datos: bytes) -> None: ...
    def leer(self, clave: str) -> bytes: ...
    def borrar(self, clave: str) -> None: ...
