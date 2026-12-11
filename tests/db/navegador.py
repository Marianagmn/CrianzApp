"""Chromium sobre la app real con PostgreSQL (pruebas e2e de tests/db).

Sirve la app en un puerto libre de 127.0.0.1 y entrega el navegador. axe-core se carga con
evaluate, como en tests/e2e: la CSP real no se debilita para probar.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from threading import Thread

import pytest
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

AXE = Path(__file__).resolve().parents[1] / "e2e" / "vendor" / "axe.min.js"


@contextmanager
def servido(app) -> Iterator[tuple[str, object]]:
    servidor = make_server("127.0.0.1", 0, app, threaded=True)
    hilo = Thread(target=servidor.serve_forever, daemon=True)
    hilo.start()
    try:
        with sync_playwright() as playwright:
            if not Path(playwright.chromium.executable_path).exists():
                motivo = "Falta Chromium de Playwright (python -m playwright install chromium)"
                if os.environ.get("CRIANZAPP_EXIGIR_E2E") == "1":
                    pytest.fail(motivo)
                pytest.skip(motivo)
            navegador = playwright.chromium.launch()
            try:
                yield f"http://127.0.0.1:{servidor.server_port}", navegador
            finally:
                navegador.close()
    finally:
        servidor.shutdown()


def ingresar(navegador, base: str, email: str, clave: str):
    """Un contexto nuevo (otra persona) que ingresa con el formulario real."""
    pagina = navegador.new_context().new_page()
    pagina.goto(base + "/ingresar")
    pagina.get_by_label("Correo electrónico").fill(email)
    pagina.get_by_label("Contraseña").fill(clave)
    pagina.get_by_role("button", name="Ingresar").click()
    pagina.wait_for_url("**/mi-cuenta")
    return pagina


def correr_axe(pagina) -> list[dict]:
    pagina.evaluate(AXE.read_text(encoding="utf-8"))
    resultado = pagina.evaluate(
        """() => axe.run(document, {
            runOnly: {type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']},
            resultTypes: ['violations'],
        })"""
    )
    return resultado["violations"]
