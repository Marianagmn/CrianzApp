"""Pruebas en un navegador real (Chromium con Playwright) contra la app servida en local.

Se omiten, con el motivo visible en el resumen de pytest, si Chromium no está
instalado. Para correrlas: `python -m playwright install chromium`.
"""

import sys
import threading
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "src"))

from flask import Flask, render_template  # noqa: E402
from jinja2 import ChoiceLoader, FileSystemLoader  # noqa: E402
from werkzeug.serving import make_server  # noqa: E402

from crianzapp.presentation import registrar  # noqa: E402

AXE = Path(__file__).parent / "vendor" / "axe.min.js"


def pytest_collection_modifyitems(items):
    for item in items:
        if Path(item.fspath).is_relative_to(Path(__file__).parent):
            item.add_marker(pytest.mark.e2e)


def _chromium_disponible() -> bool:
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            return Path(p.chromium.executable_path).exists()
    except Exception:  # sin Playwright o sin navegador: las pruebas se omiten
        return False


@pytest.fixture(scope="session")
def servidor():
    """La capa de presentación servida en un puerto libre de 127.0.0.1, en un hilo."""
    app = Flask("crianzapp")
    app.config.update(SECRET_KEY="solo-para-pruebas")  # noqa: S106 (clave de prueba, no es un secreto)
    registrar(app)
    app.jinja_loader = ChoiceLoader(
        [app.jinja_loader, FileSystemLoader(str(RAIZ / "tests" / "presentacion" / "plantillas"))]
    )

    @app.get("/_muestrario")
    def muestrario():
        return render_template("muestrario.html")

    http = make_server("127.0.0.1", 0, app, threaded=True)
    hilo = threading.Thread(target=http.serve_forever, daemon=True)
    hilo.start()
    yield f"http://127.0.0.1:{http.server_port}"
    http.shutdown()


@pytest.fixture(scope="session")
def navegador():
    if not _chromium_disponible():
        pytest.skip("Chromium de Playwright no está instalado (python -m playwright install chromium)")
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        chromium = p.chromium.launch()
        yield chromium
        chromium.close()


def correr_axe(pagina) -> list[dict]:
    """Ejecuta axe-core con las reglas de WCAG 2.0, 2.1 y 2.2 nivel A y AA; devuelve las violaciones."""
    pagina.add_script_tag(path=str(AXE))
    resultado = pagina.evaluate(
        """() => axe.run(document, {
            runOnly: {type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']},
            resultTypes: ['violations'],
        })"""
    )
    return resultado["violations"]


def describir(violaciones: list[dict]) -> str:
    lineas = []
    for v in violaciones:
        nodos = "; ".join(n["target"][0] if n["target"] else "?" for n in v["nodes"][:3])
        lineas.append(f"{v['id']} ({v['impact']}): {v['help']} → {nodos}")
    return "\n".join(lineas)
