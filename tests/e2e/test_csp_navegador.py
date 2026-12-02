"""La CSP real no bloquea nada de la interfaz: el navegador no registra violaciones."""

import pytest

PAGINAS = ["/", "/marco-tbri", "/transparencia-ia", "/no-existe"]


@pytest.mark.parametrize("tema", ["light", "dark"])
@pytest.mark.parametrize("ruta", PAGINAS)
def test_sin_violaciones_de_csp_y_con_todos_los_recursos(navegador, servidor, ruta, tema):
    contexto = navegador.new_context(color_scheme=tema)
    pagina = contexto.new_page()
    violaciones, fallidas = [], []
    pagina.on("console", lambda m: violaciones.append(m.text) if "Content Security Policy" in m.text else None)
    pagina.on("requestfailed", lambda r: fallidas.append(r.url))
    pagina.add_init_script(
        "document.addEventListener('securitypolicyviolation', e => console.error("
        "'Content Security Policy: ' + e.violatedDirective + ' ' + e.blockedURI));"
    )

    respuesta = pagina.goto(servidor + ruta)
    pagina.evaluate("document.fonts.ready")
    fuentes = pagina.evaluate("[...document.fonts].filter(f => f.status === 'loaded').map(f => f.weight)")
    contexto.close()

    assert respuesta.status == (404 if ruta == "/no-existe" else 200)
    assert "content-security-policy" in respuesta.headers  # Playwright las da en minúscula
    assert violaciones == []
    assert fallidas == []
    assert fuentes  # la fuente autoalojada cargó bajo la CSP


def test_un_script_en_linea_inyectado_queda_bloqueado(navegador, servidor):
    """Control negativo: la CSP del navegador de pruebas es la real y sí bloquea."""
    pagina = navegador.new_page()
    pagina.goto(servidor + "/")

    with pytest.raises(Exception, match=r"Content Security Policy|Refused|violates"):
        pagina.add_script_tag(content="window.__inyectado = true")
    assert pagina.evaluate("window.__inyectado === undefined")
    pagina.close()
