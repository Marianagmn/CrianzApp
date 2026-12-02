"""Gunicorn arranca con un solo proceso mientras el historial del chat viva en memoria (ADR-010)."""

import runpy
from pathlib import Path

CONF = Path(__file__).resolve().parents[2] / "gunicorn.conf.py"


def _cargar(monkeypatch, **entorno):
    for nombre in ("WEB_CONCURRENCY", "GUNICORN_THREADS"):
        monkeypatch.delenv(nombre, raising=False)
    for nombre, valor in entorno.items():
        monkeypatch.setenv(nombre, valor)
    return runpy.run_path(str(CONF))


def test_por_defecto_un_proceso_con_hilos(monkeypatch):
    conf = _cargar(monkeypatch)

    assert conf["workers"] == 1  # HistorialTTL no se comparte entre procesos
    assert conf["threads"] >= 2


def test_se_puede_ajustar_por_entorno(monkeypatch):
    conf = _cargar(monkeypatch, WEB_CONCURRENCY="3", GUNICORN_THREADS="8")

    assert (conf["workers"], conf["threads"]) == (3, 8)
