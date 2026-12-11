"""Reglas del flujo editorial (RF-17) y validación de archivos subidos, sin base de datos."""

import struct
import zlib
from pathlib import Path
from uuid import uuid4

import pytest

from crianzapp.application.content.archivos import ArchivoRechazado, detectar, validar
from crianzapp.domain.authorization.modelo import Rol
from crianzapp.domain.content.editorial import Accion, SinPermisoEditorial, TransicionInvalida, autorizar
from crianzapp.domain.content.modelo import Estado
from crianzapp.infrastructure.archivos import AlmacenLocal

AUTOR, REVISOR = uuid4(), uuid4()
TODOS = frozenset({Rol.CONTENT_EDITOR, Rol.CONTENT_REVIEWER, Rol.CONTENT_PUBLISHER})


def png(ancho=1, alto=1):
    def trozo(tipo, datos):
        return struct.pack(">I", len(datos)) + tipo + datos + struct.pack(">I", zlib.crc32(tipo + datos))

    ihdr = struct.pack(">IIBBBBB", ancho, alto, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + trozo(b"IHDR", ihdr)
        + trozo(b"IDAT", zlib.compress(b"\x00\x00\x00\x00"))
        + trozo(b"IEND", b"")
    )


PDF = b"%PDF-1.4\n1 0 obj<</Type/Catalog>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF\n"


@pytest.mark.parametrize(
    ("accion", "desde", "rol"),
    [
        (Accion.ENVIAR, Estado.BORRADOR, Rol.CONTENT_EDITOR),
        (Accion.SOLICITAR_CAMBIOS, Estado.EN_REVISION, Rol.CONTENT_REVIEWER),
        (Accion.APROBAR, Estado.EN_REVISION, Rol.CONTENT_REVIEWER),
        (Accion.PUBLICAR, Estado.APROBADA, Rol.CONTENT_PUBLISHER),
        (Accion.RETIRAR, Estado.PUBLICADA, Rol.CONTENT_PUBLISHER),
    ],
)
def test_cada_accion_exige_su_rol_y_su_estado(accion, desde, rol):
    assert autorizar(accion, desde, frozenset({rol}), REVISOR, AUTOR).rol is rol
    with pytest.raises(SinPermisoEditorial):
        autorizar(accion, desde, TODOS - {rol}, REVISOR, AUTOR)
    for otro in set(Estado) - {desde}:
        with pytest.raises(TransicionInvalida):
            autorizar(accion, otro, TODOS, REVISOR, AUTOR)


@pytest.mark.parametrize("accion", [Accion.APROBAR, Accion.SOLICITAR_CAMBIOS])
def test_el_autor_no_revisa_lo_suyo_aunque_tenga_todos_los_roles(accion):
    with pytest.raises(SinPermisoEditorial):
        autorizar(accion, Estado.EN_REVISION, TODOS, AUTOR, AUTOR)


def test_formatos_admitidos_por_contenido():
    assert validar(png(), "info.png", "image/png").tipo == "image/png"
    assert validar(PDF, "guia.pdf", "application/pdf").extension == "pdf"
    assert detectar(b"\xff\xd8\xff\xe0" + b"\x00" * 20 + b"\xff\xd9") == "image/jpeg"
    assert detectar(b"RIFF\x00\x00\x00\x00WEBPVP8 ") == "image/webp"


@pytest.mark.parametrize(
    ("datos", "nombre", "tipo", "motivo"),
    [
        (b"", "x.png", "image/png", "vacio"),
        (
            b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>',
            "x.svg",
            "image/svg+xml",
            "tipo_no_admitido",
        ),
        (b"<html><script>alert(1)</script></html>", "x.png", "image/png", "tipo_no_admitido"),
        (png(), "x.png", "image/jpeg", "tipo_no_coincide"),  # el navegador declara otra cosa
        (png(), "x.pdf", "image/png", "extension_no_coincide"),  # disfrazado por extensión
        (png(), "x", "image/png", "extension_no_coincide"),
        (
            PDF.replace(b"/Type/Catalog", b"/Type/Catalog/OpenAction<</JS(app.alert(1))>>"),
            "x.pdf",
            "application/pdf",
            "pdf_activo",
        ),
        (b"%PDF-1.4\nsin fin", "x.pdf", "application/pdf", "tipo_no_admitido"),  # malformado
        (png() + b"\x00" * (5 * 1024 * 1024), "x.png", "image/png", "demasiado_grande"),
    ],
)
def test_rechazos(datos, nombre, tipo, motivo):
    with pytest.raises(ArchivoRechazado) as error:
        validar(datos, nombre, tipo)
    assert error.value.motivo == motivo


def test_el_nombre_se_sanea_y_no_es_una_ruta():
    validado = validar(png(), "../../etc/<script>pass wd.png", "image/png")
    assert validado.nombre == "_script_pass wd.png"
    assert "/" not in validado.nombre


def test_almacen_local_atomico_y_sin_recorridos(tmp_path):
    almacen = AlmacenLocal(tmp_path / "archivos")
    clave = "0" * 32
    almacen.guardar(clave, b"datos")

    assert almacen.leer(clave) == b"datos"
    assert oct((tmp_path / "archivos" / clave).stat().st_mode & 0o777) == "0o600"
    assert oct((tmp_path / "archivos").stat().st_mode & 0o777) == "0o700"
    assert not [p for p in (tmp_path / "archivos").iterdir() if p.name.startswith(".subida-")]
    for mala in ("../x", "/etc/passwd", "A" * 32, "0" * 31 + "/"):
        with pytest.raises(ValueError):
            almacen.leer(mala)
    almacen.borrar(clave)
    assert not Path(tmp_path / "archivos" / clave).exists()
