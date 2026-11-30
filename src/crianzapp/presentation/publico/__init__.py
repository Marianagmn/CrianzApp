"""Páginas públicas, sin sesión: inicio, marco TBRI (RC-01) y transparencia de la IA (RC-04)."""

from flask import Blueprint, render_template

bp = Blueprint("publico", __name__)


@bp.get("/")
def inicio():
    return render_template("publico/inicio.html")


@bp.get("/marco-tbri")
def marco_tbri():
    return render_template("publico/marco_tbri.html")


@bp.get("/transparencia-ia")
def transparencia():
    return render_template("publico/transparencia.html")
