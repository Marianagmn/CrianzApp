"""Tablero en Chromium: las etiquetas de las gráficas no se tapan entre sí, en claro y oscuro.

Con CRIANZAPP_CAPTURAS=<carpeta> guarda capturas para revisarlas a ojo (paso final de la
guía de visualización). La comparación es geométrica, no por píxeles, para no romperse
con cambios de fuente del sistema.
"""

import os
from pathlib import Path

import pytest

SOLAPES = """
() => {
  const textos = [...document.querySelectorAll('.grafica__svg text')].map(t => t.getBoundingClientRect());
  const solapes = [];
  for (let i = 0; i < textos.length; i++) for (let j = i + 1; j < textos.length; j++) {
    const a = textos[i], b = textos[j];
    const x = Math.min(a.right, b.right) - Math.max(a.left, b.left);
    const y = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
    if (x > 1 && y > 1) solapes.push([i, j]);
  }
  return solapes.length;
}
"""


@pytest.mark.parametrize("tema", ["light", "dark"])
def test_etiquetas_sin_solaparse_y_captura(navegador, servidor, tema):
    contexto = navegador.new_context(color_scheme=tema, viewport={"width": 1100, "height": 900})
    pagina = contexto.new_page()
    pagina.goto(servidor + "/_tablero")
    pagina.evaluate("document.fonts.ready")

    solapes = pagina.evaluate(SOLAPES)
    if carpeta := os.environ.get("CRIANZAPP_CAPTURAS"):
        pagina.screenshot(path=str(Path(carpeta) / f"tablero-{tema}.png"), full_page=True)
    contexto.close()

    assert solapes == 0


def test_cada_grafica_tiene_su_tabla_y_no_depende_solo_del_color(navegador, servidor):
    pagina = navegador.new_page()
    pagina.goto(servidor + "/_tablero")

    figuras = pagina.locator("figure.grafica").count()
    tablas = pagina.locator("figure.grafica details table").count()
    formas = {
        pagina.locator(".grafica__marca--serie-1").first.evaluate("e => e.tagName"),
        pagina.locator(".grafica__marca--serie-2").first.evaluate("e => e.tagName"),
    }
    pagina.close()

    assert figuras == tablas == 6
    assert formas == {"circle", "rect"}  # cada serie con su forma, además del color y la leyenda
