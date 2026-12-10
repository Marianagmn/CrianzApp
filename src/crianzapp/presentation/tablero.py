"""Tablero del equipo facilitador (S8, RC-14, RC-19, RC-20, RF-14).

Se registra solo si `create_app(tablero=...)` recibe una fuente. Hoy la única es
la sintética (demo y desarrollo), y la pantalla lo dice. Faltan dos piezas de
Julián antes de conectarla a datos reales: la autorización por rol y cohorte
(el facilitador solo ve su cohorte; el admin técnico, solo agregados) y la
auditoría de cada acceso a la vista individual.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, tzinfo

from flask import Blueprint, Flask, abort, make_response, render_template, request
from flask.typing import ResponseReturnValue

from crianzapp.application.dashboard import metricas
from crianzapp.application.dashboard.metricas import FuenteTablero
from crianzapp.calendario import dia_local
from crianzapp.config import ZONA_POR_DEFECTO, resolver_zona
from crianzapp.presentation import graficas
from crianzapp.presentation.auth import principal


def hoy_en(zona: tzinfo, ahora: datetime | None = None) -> date:
    """El día de hoy en la zona del estudio. `ahora` debe tener zona; por defecto, el reloj."""
    return dia_local(ahora or datetime.now(UTC), zona)


def registrar(
    app: Flask,
    fuente: FuenteTablero,
    hasta: date | None = None,
    sintetico: bool = True,
    zona: tzinfo | None = None,
) -> None:
    # «Hoy» es el día en la zona del estudio, no en la del servidor (UTC en el contenedor):
    # si no, de 19:00 a 24:00 en Colombia una semana se daría por completa un día antes.
    zona = zona or resolver_zona(ZONA_POR_DEFECTO)
    bp = Blueprint("tablero", __name__)

    @bp.get("/equipo/tablero")
    def tablero() -> ResponseReturnValue:
        principal()  # 401 sin sesión; el permiso por rol y cohorte es de Julián (S8)
        cohortes = list(fuente.cohortes())
        if not cohortes:
            abort(404)
        elegida = request.args.get("cohorte", cohortes[0])
        if elegida not in cohortes:
            abort(404)
        corte = hasta or hoy_en(zona)
        datos = fuente.datos(elegida, corte)
        puntos = metricas.serie_semanal(datos, hasta=corte)
        respuesta = make_response(
            render_template(
                "tablero/tablero.html",
                cohortes=cohortes,
                elegida=elegida,
                corte=corte,
                sintetico=sintetico,
                resumen=metricas.resumen(datos),
                puntos=puntos,
                serie=graficas.lineas(puntos),
                embudo=graficas.barras(metricas.embudo_completitud(datos)),
                estres=graficas.barras(metricas.distribucion_estres(datos)),
                calor=graficas.calor(metricas.mapa_de_calor(datos, corte)),
                motor=(motor := metricas.motor_ia(datos)),
                principios=graficas.barras(motor.por_principio),
                sentimiento=graficas.barras(metricas.distribucion_sentimiento(datos)),
                k=metricas.K_MINIMO,
            )
        )
        respuesta.headers["Cache-Control"] = "no-store"
        return respuesta

    app.register_blueprint(bp)
