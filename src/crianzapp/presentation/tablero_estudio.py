"""Tablero PostgreSQL para el equipo, con el mismo corte en HTML y CSV."""

import csv
from collections.abc import Iterable, Iterator
from functools import partial
from io import StringIO
from typing import Any
from uuid import UUID

from flask import Blueprint, Flask, Response, abort, make_response, render_template, request
from flask.typing import ResponseReturnValue
from sqlalchemy.exc import SQLAlchemyError

from crianzapp.application.dashboard import metricas as m
from crianzapp.infrastructure.db.tablero import TableroPostgres, VistaTablero
from crianzapp.presentation import graficas
from crianzapp.presentation.auth import entrada, principal_sesion
from crianzapp.presentation.trazabilidad import error_api, request_id


def _celda(valor: object) -> str:
    if valor is None:
        return ""
    texto = str(valor)
    if texto.startswith(("\t", "\r", "\n")) or texto.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + texto
    return texto


def _filas(codigo: str, datos: dict[str, Any]) -> Iterator[Iterable[object]]:
    yield ("Cohorte", "Indicador", "Periodo o categoría", "Resultado")
    for indicador, valor in sorted(datos["resumen"].items()):
        yield (codigo, indicador, "", valor)
    for punto in datos["puntos"]:
        for indicador in ("dias_activos_pct", "respuesta_checkin_pct"):
            yield (codigo, indicador, punto["semana"], punto[indicador])
    for indicador in ("embudo", "estres", "sentimiento"):
        for dato in datos[indicador]:
            yield (codigo, indicador, dato["etiqueta"], dato.get("personas", dato.get("cuenta")))
    for indicador in ("turnos", "escalamiento_pct", "autonomia_pct"):
        yield (codigo, indicador, "", datos["motor"][indicador])
    for banda in datos["motor"]["por_principio"]:
        yield (codigo, "principio", banda["etiqueta"], banda["cuenta"])


def registrar(app: Flask, fuente: TableroPostgres) -> None:
    bp = Blueprint("tablero", __name__)
    api = Blueprint("tablero_api", __name__, url_prefix="/api/v1/team")

    def _vista(exportar: bool = False) -> VistaTablero:
        sesion = principal_sesion()
        permitidos = {"cohorte"} if exportar else {"cohorte", "participante"}
        if set(request.args) - permitidos or any(len(request.args.getlist(k)) != 1 for k in request.args):
            abort(400)
        try:
            objetivo = UUID(request.args["participante"]) if "participante" in request.args else None
        except ValueError:
            abort(404)
        try:
            codigo, vista = fuente.vista(sesion, request.args.get("cohorte"), objetivo, UUID(request_id()), exportar)
        except SQLAlchemyError as error:
            app.logger.error("tablero_bd request_id=%s error=%s", request_id(), type(error).__name__)
            abort(503)
        if vista is None:
            abort(codigo)
        return vista

    @bp.get("/equipo/tablero")
    def tablero() -> ResponseReturnValue:
        vista = _vista()
        datos = _para_plantilla(vista.informe) if vista.informe is not None else {}
        respuesta = make_response(
            render_template(
                "tablero/estudio.html",
                vista=vista,
                k=m.K_MINIMO,
                calor=graficas.calor(vista.calor) if vista.calor is not None else None,
                **datos,
            )
        )
        respuesta.headers["Cache-Control"] = "no-store"
        respuesta.headers["Referrer-Policy"] = "no-referrer"
        return respuesta

    @bp.get("/equipo/tablero/exportar")
    def exportar() -> ResponseReturnValue:
        vista = _vista(exportar=True)
        if vista.informe is None:
            abort(404)
        buffer = StringIO(newline="")
        escritor = csv.writer(buffer, quoting=csv.QUOTE_ALL)
        escritor.writerows(tuple(map(_celda, fila)) for fila in _filas(vista.codigo, vista.informe))
        return Response(
            buffer.getvalue(),
            content_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": "attachment; filename=tablero.csv",
                "Cache-Control": "no-store",
                "Referrer-Policy": "no-referrer",
            },
        )

    @api.post("/attendance")
    def asistencia() -> ResponseReturnValue:
        sesion = principal_sesion()
        datos = entrada("sesion", "participante", "estado")
        clave, persona, estado = datos["sesion"], datos["participante"], datos["estado"]
        if not isinstance(clave, str) or not isinstance(persona, str) or estado not in ("presente", "ausente"):
            return error_api(400)
        try:
            encuentro, participante = UUID(clave), UUID(persona)
        except ValueError:
            return error_api(400)
        try:
            resultado = fuente.marcar(sesion, encuentro, participante, estado == "presente", UUID(request_id()))
        except SQLAlchemyError as error:
            app.logger.error("asistencia_bd request_id=%s error=%s", request_id(), type(error).__name__)
            return error_api(503)
        return ("", 204) if resultado == 204 else error_api(resultado)

    app.register_blueprint(bp)
    app.register_blueprint(api)


def _para_plantilla(datos: dict[str, Any]) -> dict[str, Any]:
    puntos = [m.PuntoSemana(**p) for p in datos["puntos"]]
    motor = datos["motor"]
    barras = partial(graficas.barras, texto_oculto="Oculto por privacidad")
    return {
        "resumen": datos["resumen"],
        "puntos": puntos,
        "serie": graficas.lineas(puntos),
        "embudo": barras([m.Escalon(**e) for e in datos["embudo"]]),
        "estres": barras([m.Barra(**b) for b in datos["estres"]]),
        "sentimiento": barras([m.Barra(**b) for b in datos["sentimiento"]]),
        "motor": motor,
        "principios": barras([m.Barra(**b) for b in motor["por_principio"]]),
    }
