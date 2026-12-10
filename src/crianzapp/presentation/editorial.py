"""Flujo editorial (RF-17) y recursos subidos (S5).

Pantallas (privadas, `no-store`, solo con rol editorial):
- `GET /editorial`: ítems y versiones con su estado y las acciones del flujo.
- `GET /editorial/versiones/<id>`: vista previa con la plantilla del módulo, edición del borrador,
  revisión del alt-text y subida de recursos.
- `GET /editorial/archivos/<id>`: un recurso subido, para la vista previa.

API (`/api/v1/editorial`, JSON same-origin con CSRF):
- `POST /items` → crea ítem y borrador. `POST /items/<item>/versions` → nueva versión.
- `PUT /versions/<id>` → edita un borrador. `POST /versions/<id>/transitions` `{accion, nota?}`.
- `POST /versions/<id>/blocks/<i>/alt-text` `{texto}` → una persona aprueba o corrige.
- `POST /versions/<id>/blocks/<i>/alt-text/proposal` → pide la propuesta al modelo (si está inyectado).
- `POST /assets` (multipart, campo `archivo`) → `{id, recurso, tipo, bytes, sha256}`.

Los errores no revelan si un recurso existe a quien no tiene rol editorial (404 sin rol).
"""

from __future__ import annotations

import hashlib
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID

from flask import Blueprint, Flask, Response, abort, g, jsonify, make_response, render_template, request
from flask.typing import ResponseReturnValue

from crianzapp.application.content.archivos import MAX_PDF, AlmacenArchivos, ArchivoRechazado
from crianzapp.application.content.editorial import (
    Editorial,
    NoDisponible,
    NoEncontrado,
    NoPublicable,
    Recurso,
    VersionNoEditable,
    clave_de_recurso,
)
from crianzapp.domain.content.editorial import REGLAS, Accion, SinPermisoEditorial, TransicionInvalida
from crianzapp.domain.content.modelo import ContenidoInvalido, Estado, Video, bloque_a_dict
from crianzapp.presentation.auth import principal, principal_sesion
from crianzapp.presentation.seguridad import permitir_marcos
from crianzapp.presentation.trazabilidad import error_api, request_id

MAX_JSON = 300 * 1024  # el JSONB de una versión admite 256 KiB


def registrar(app: Flask, editorial: Editorial, almacen: AlmacenArchivos | None, recurso_de: Any) -> None:
    html = Blueprint("editorial", __name__)
    api = Blueprint("editorial_api", __name__, url_prefix="/api/v1/editorial")
    app.jinja_env.filters["bloque_json"] = bloque_a_dict

    def roles_o_404() -> frozenset[Any]:
        principal()
        try:
            return editorial.roles(principal_sesion())
        except SinPermisoEditorial:
            abort(404)

    @html.get("/editorial")
    def indice() -> ResponseReturnValue:
        roles = roles_o_404()
        versiones = editorial.listar(principal_sesion())
        return _privada("editorial/indice.html", versiones=versiones, roles=roles, reglas=REGLAS, Estado=Estado)

    @html.get("/editorial/versiones/<uuid:version>")
    def version(version: UUID) -> ResponseReturnValue:
        roles = roles_o_404()
        try:
            actual = editorial.ver(principal_sesion(), version)
        except NoEncontrado:
            abort(404)
        videos = {f"https://{urlsplit(b.url).hostname}" for b in actual.version.bloques if isinstance(b, Video)}
        if videos:
            permitir_marcos(*videos)
        return _privada(
            "editorial/version.html",
            actual=actual,
            version=actual.version,
            modulo=actual,
            roles=roles,
            reglas=REGLAS,
            Estado=Estado,
            problemas=actual.version.problemas_para_publicar(),
            vista_previa=True,
            subidas=almacen is not None,
        )

    @html.get("/editorial/archivos/<uuid:recurso>")
    def archivo(recurso: UUID) -> ResponseReturnValue:
        roles_o_404()
        encontrado = recurso_de(recurso)
        if encontrado is None or almacen is None:
            abort(404)
        return servir_recurso(almacen, encontrado[0])

    def manejar(funcion: Any) -> ResponseReturnValue:
        principal()
        try:
            return funcion()  # type: ignore[no-any-return]
        except SinPermisoEditorial:
            return error_api(403)
        except NoEncontrado:
            return error_api(404)
        except (TransicionInvalida, VersionNoEditable):
            return error_api(409, "invalid_state")
        except NoPublicable as error:
            mensaje = "La versión no cumple las condiciones para publicarse."
            cuerpo = {"code": "not_publishable", "message": mensaje, "request_id": request_id()}
            return jsonify(error={**cuerpo, "problems": error.problemas}), 409
        except ArchivoRechazado as error:
            return error_api(422, error.motivo)
        except ContenidoInvalido:
            return error_api(400, "invalid_content")
        except NoDisponible:
            return error_api(503)

    def cuerpo() -> dict[str, Any]:
        request.max_content_length = MAX_JSON
        datos = request.get_json(silent=True)
        if not isinstance(datos, dict):
            raise ContenidoInvalido("JSON inválido")
        return datos

    def rid() -> UUID:
        return UUID(request_id())

    @api.post("/items")
    def crear() -> ResponseReturnValue:
        def hacer() -> ResponseReturnValue:
            datos = cuerpo()
            slug, principio = datos.pop("slug", None), datos.pop("principio", None)
            if not isinstance(slug, str) or not isinstance(principio, str):
                raise ContenidoInvalido("slug y principio obligatorios")
            creada = editorial.crear(principal_sesion(), rid(), slug, principio, datos)
            return jsonify(version=str(creada.version.id), item=str(creada.item.id)), 201

        return manejar(hacer)

    @api.post("/items/<uuid:item>/versions")
    def nueva(item: UUID) -> ResponseReturnValue:
        def hacer() -> ResponseReturnValue:
            creada = editorial.nueva_version(principal_sesion(), rid(), item)
            return jsonify(version=str(creada.version.id), number=creada.version.numero), 201

        return manejar(hacer)

    @api.put("/versions/<uuid:version>")
    def editar(version: UUID) -> ResponseReturnValue:
        def hacer() -> ResponseReturnValue:
            editorial.editar(principal_sesion(), rid(), version, cuerpo())
            return "", 204

        return manejar(hacer)

    @api.post("/versions/<uuid:version>/transitions")
    def transicion(version: UUID) -> ResponseReturnValue:
        def hacer() -> ResponseReturnValue:
            datos = cuerpo()
            if set(datos) - {"accion", "nota"}:
                raise ContenidoInvalido("campos desconocidos")
            try:
                accion = Accion(str(datos.get("accion")))
            except ValueError as error:
                raise ContenidoInvalido("accion inválida") from error
            nota = datos.get("nota")
            if nota is not None and not isinstance(nota, str):
                raise ContenidoInvalido("nota inválida")
            estado = editorial.transicion(principal_sesion(), rid(), version, accion, nota or None)
            return jsonify(status=estado.value)

        return manejar(hacer)

    @api.post("/versions/<uuid:version>/blocks/<int:indice>/alt-text")
    def alt_text(version: UUID, indice: int) -> ResponseReturnValue:
        def hacer() -> ResponseReturnValue:
            datos = cuerpo()
            texto = datos.get("texto")
            if set(datos) != {"texto"} or not isinstance(texto, str):
                raise ContenidoInvalido("texto obligatorio")
            editorial.revisar_alt_text(principal_sesion(), rid(), version, indice, texto)
            return "", 204

        return manejar(hacer)

    @api.post("/versions/<uuid:version>/blocks/<int:indice>/alt-text/proposal")
    def proponer(version: UUID, indice: int) -> ResponseReturnValue:
        def hacer() -> ResponseReturnValue:
            texto = editorial.proponer_alt_text(principal_sesion(), rid(), version, indice)
            return jsonify(proposal=texto, status="propuesto")

        return manejar(hacer)

    @api.post("/assets")
    def subir() -> ResponseReturnValue:
        def hacer() -> ResponseReturnValue:
            request.max_content_length = MAX_PDF + 64 * 1024
            archivo = request.files.get("archivo")
            if archivo is None or set(request.files) != {"archivo"} or request.form:
                raise ContenidoInvalido("un solo campo «archivo»")
            datos = archivo.read(MAX_PDF + 1)
            subido = editorial.subir(principal_sesion(), rid(), datos, archivo.filename or "", archivo.mimetype or "")
            return (
                jsonify(
                    id=str(subido.id), recurso=clave_de_recurso(subido), tipo=subido.tipo,
                    bytes=subido.bytes, sha256=subido.sha256,
                ),
                201,
            )  # fmt: skip

        return manejar(hacer)

    app.register_blueprint(html)
    app.register_blueprint(api)


def servir_recurso(almacen: AlmacenArchivos, recurso: Recurso) -> Response:
    """Sirve un recurso comprobando su SHA-256, sin que el navegador pueda ejecutarlo."""
    datos = almacen.leer(recurso.clave)
    if hashlib.sha256(datos).hexdigest() != recurso.sha256:
        abort(500)  # integridad rota: no se entrega nada
    respuesta = make_response(datos)
    respuesta.headers["Content-Type"] = recurso.tipo
    disposicion = "attachment" if recurso.tipo == "application/pdf" else "inline"
    nombre = recurso.nombre.encode("ascii", "replace").decode().replace('"', "_")
    respuesta.headers["Content-Disposition"] = f'{disposicion}; filename="{nombre}"'
    respuesta.headers["X-Content-Type-Options"] = "nosniff"
    respuesta.headers["Cache-Control"] = "private, no-store"
    g.crianzapp_csp_recurso = True  # CSP propia: default-src 'none'; sandbox (seguridad.py)
    return respuesta


def _privada(plantilla: str, **contexto: Any) -> ResponseReturnValue:
    respuesta = make_response(render_template(plantilla, **contexto))
    respuesta.headers["Cache-Control"] = "no-store"
    return respuesta
