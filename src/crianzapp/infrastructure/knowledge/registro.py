"""Gobernanza del corpus (migración M3, S6): qué documentos pueden citarse.

Junto al corpus (fuera del repositorio, SUP-20) vive `registro.json`:

    {"version": 1, "documentos": [
      {"archivo": "tbri/conexion.pdf", "titulo": "...", "version": "2013",
       "sha256": "<64 hex>", "estado": "aprobado",
       "aprobado_por": "investigadora", "aprobado_en": "2026-01-20"}]}

Solo se indexa lo `aprobado` cuyo SHA-256 coincide con el archivo. Un archivo
sin registrar se ignora; un checksum que no coincide detiene la reconstrucción
(alguien cambió el documento sin volver a aprobarlo). Retirar un documento
(`estado: retirado`) y reconstruir hace que deje de recuperarse y de citarse.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from crianzapp.infrastructure.knowledge.base_local import (
    MODELO_EMBEDDINGS,
    SOLAPAMIENTO_FRAGMENTO,
    TAMANO_FRAGMENTO,
    VERSION_INDICE,
    BaseConocimientoLocal,
    _archivos_admitidos,
)

NOMBRE_REGISTRO = "registro.json"
NOMBRE_MANIFIESTO = "manifiesto_indice.json"
ESTADOS = frozenset({"aprobado", "pendiente", "retirado"})
_SHA256 = re.compile(r"[0-9a-f]{64}")
_FECHA = re.compile(r"\d{4}-\d{2}-\d{2}")


class RegistroInvalido(ValueError):
    pass


class CorpusAlterado(RuntimeError):
    """Un documento aprobado no coincide con su checksum: hay que revisarlo y aprobarlo de nuevo."""


@dataclass(frozen=True)
class Documento:
    archivo: str
    titulo: str
    version: str
    sha256: str
    estado: str
    aprobado_por: str | None = None
    aprobado_en: str | None = None


@dataclass
class Informe:
    aprobados: list[Documento] = field(default_factory=list)
    retirados: list[str] = field(default_factory=list)
    pendientes: list[str] = field(default_factory=list)
    alterados: list[str] = field(default_factory=list)
    faltantes: list[str] = field(default_factory=list)
    sin_registrar: list[str] = field(default_factory=list)

    @property
    def valido(self) -> bool:
        return not self.alterados and not self.faltantes


def sha256_de(archivo: Path) -> str:
    resumen = hashlib.sha256()
    with archivo.open("rb") as entrada:
        for bloque in iter(lambda: entrada.read(1 << 20), b""):
            resumen.update(bloque)
    return resumen.hexdigest()


def _documento(datos: Any) -> Documento:
    if not isinstance(datos, dict):
        raise RegistroInvalido("Cada documento debe ser un objeto.")
    try:
        documento = Documento(**datos)
    except TypeError as error:
        raise RegistroInvalido(f"Campos inválidos en el registro: {error}") from error
    archivo = Path(documento.archivo)
    if archivo.is_absolute() or ".." in archivo.parts or not documento.archivo.strip():
        raise RegistroInvalido(f"Ruta no permitida: {documento.archivo!r}")
    if not _SHA256.fullmatch(documento.sha256) or documento.estado not in ESTADOS:
        raise RegistroInvalido(f"Checksum o estado inválido en {documento.archivo}")
    if documento.estado == "aprobado" and not (
        documento.aprobado_por and documento.aprobado_en and _FECHA.fullmatch(documento.aprobado_en)
    ):
        raise RegistroInvalido(f"{documento.archivo}: un documento aprobado necesita quién y cuándo (AAAA-MM-DD).")
    return documento


def cargar_registro(corpus: Path) -> list[Documento]:
    ruta = corpus / NOMBRE_REGISTRO
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise RegistroInvalido(f"Falta {NOMBRE_REGISTRO} en el corpus.") from error
    except json.JSONDecodeError as error:
        raise RegistroInvalido(f"{NOMBRE_REGISTRO} no es JSON válido.") from error
    if not isinstance(datos, dict) or datos.get("version") != 1 or not isinstance(datos.get("documentos"), list):
        raise RegistroInvalido("Estructura de registro no admitida (se espera version 1 y una lista de documentos).")
    documentos = [_documento(d) for d in datos["documentos"]]
    archivos = [d.archivo for d in documentos]
    if len(archivos) != len(set(archivos)):
        raise RegistroInvalido("Hay archivos repetidos en el registro.")
    return documentos


def verificar(corpus: Path) -> Informe:
    corpus = corpus.resolve()
    informe = Informe()
    registrados = set()
    for documento in cargar_registro(corpus):
        registrados.add(documento.archivo)
        archivo = corpus / documento.archivo
        if documento.estado == "retirado":
            informe.retirados.append(documento.archivo)
        elif documento.estado == "pendiente":
            informe.pendientes.append(documento.archivo)
        elif not archivo.is_file():
            informe.faltantes.append(documento.archivo)
        elif sha256_de(archivo) != documento.sha256:
            informe.alterados.append(documento.archivo)
        else:
            informe.aprobados.append(documento)
    informe.sin_registrar = [
        a.relative_to(corpus).as_posix()
        for a in _archivos_admitidos(corpus)
        if a.relative_to(corpus).as_posix() not in registrados
    ]
    return informe


def reconstruir(
    corpus: Path,
    indice: Path | None,
    *,
    usar_vectores: bool = True,
    embedding_function: Any | None = None,
) -> tuple[BaseConocimientoLocal, dict[str, Any]]:
    """Verifica el registro y construye el índice solo con lo aprobado. Devuelve la base y su manifiesto.

    Es reproducible: con el mismo registro y los mismos archivos produce los mismos
    fragmentos y el mismo `huella`. El manifiesto queda junto al índice.
    """
    informe = verificar(corpus)
    if not informe.valido:
        raise CorpusAlterado(
            "Documentos aprobados que no coinciden o faltan: " + ", ".join(informe.alterados + informe.faltantes)
        )
    permitidos = frozenset(d.archivo for d in informe.aprobados)
    base = BaseConocimientoLocal.cargar(
        corpus, indice, usar_vectores=usar_vectores, embedding_function=embedding_function, permitidos=permitidos
    )
    documentos = sorted(
        ({"archivo": d.archivo, "version": d.version, "sha256": d.sha256} for d in informe.aprobados),
        key=lambda d: d["archivo"],
    )
    huella = hashlib.sha256(
        json.dumps(
            {
                "documentos": documentos,
                "indice": VERSION_INDICE,
                "fragmento": [TAMANO_FRAGMENTO, SOLAPAMIENTO_FRAGMENTO],
                "embeddings": MODELO_EMBEDDINGS,
            },
            sort_keys=True,
        ).encode()
    ).hexdigest()
    manifiesto = {
        "huella": huella,
        "construido_en": datetime.now(UTC).isoformat(timespec="seconds"),
        "version_indice": VERSION_INDICE,
        "documentos": documentos,
        "fragmentos": len(base.fragmentos),
        "vectores": base.vectores_disponibles,
        "excluidos": {
            "retirados": sorted(informe.retirados),
            "pendientes": sorted(informe.pendientes),
            "sin_registrar": sorted(informe.sin_registrar),
        },
    }
    if indice is not None:
        indice.mkdir(parents=True, exist_ok=True)
        (indice / NOMBRE_MANIFIESTO).write_text(json.dumps(manifiesto, ensure_ascii=False, indent=2), encoding="utf-8")
    return base, manifiesto
