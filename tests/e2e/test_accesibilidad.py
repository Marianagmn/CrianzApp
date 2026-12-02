"""WCAG 2.2 AA en un navegador real: axe-core, ancho de celular, teclado y estabilidad visual.

Complementa al verificador estático de tests/presentacion: aquí sí se calcula
el contraste con los colores que pinta el navegador, en tema claro y oscuro,
y se prueba el foco con el teclado de verdad.
"""

import pytest
from conftest import correr_axe, describir

PAGINAS = [
    "/",
    "/marco-tbri",
    "/transparencia-ia",
    "/_muestrario",
    "/no-existe",
    # Identidad (S3): pantallas públicas y la página que pide ingresar
    "/registro",
    "/ingresar",
    "/recuperar-clave",
    "/verificar-correo",
    "/restablecer-clave",
    "/mi-cuenta",
    # Caracterización (S4): con JavaScript, un paso a la vez
    "/_caracterizacion",
    # Biblioteca (S5): índice por principio y un módulo con infografía
    "/biblioteca",
    "/_biblioteca",
    "/_modulo",
    # Chat (S6)
    "/asistente",
    "/_asistente",
    # Check-ins (S7)
    "/_checkin",
    # Tablero (S8)
    "/_tablero",
    # Cuestionarios (S10)
    "/_instrumento/sus",
    "/_instrumento/nps",
    # Simulador (S11)
    "/_practicar/correccion-golpe-hermano",
    # Gimnasio (S12)
    "/_gimnasio/reto/nc01",
    "/_gimnasio/reto/vf02",
    "/_gimnasio/progreso",
    # Muro (S13)
    "/_muro",
]
TEMAS = ["light", "dark"]


@pytest.mark.parametrize("tema", TEMAS)
@pytest.mark.parametrize("ruta", PAGINAS)
def test_axe_sin_violaciones_wcag_aa(navegador, servidor, ruta, tema):
    contexto = navegador.new_context(color_scheme=tema)
    pagina = contexto.new_page()
    respuesta = pagina.goto(servidor + ruta)
    assert respuesta.status < 500, f"{ruta} respondió {respuesta.status}: axe revisaría la página de error"
    pagina.evaluate("document.fonts.ready")

    violaciones = correr_axe(pagina)
    contexto.close()

    assert violaciones == [], describir(violaciones)


@pytest.mark.parametrize("ruta", PAGINAS)
def test_sin_scroll_horizontal_a_375_px(navegador, servidor, ruta):
    contexto = navegador.new_context(viewport={"width": 375, "height": 812}, is_mobile=True, has_touch=True)
    pagina = contexto.new_page()
    pagina.goto(servidor + ruta)

    ancho = pagina.evaluate("[document.documentElement.scrollWidth, window.innerWidth]")
    contexto.close()

    assert ancho[0] <= ancho[1]


@pytest.mark.parametrize("ruta", ["/", "/marco-tbri", "/transparencia-ia"])
def test_el_teclado_salta_al_contenido(navegador, servidor, ruta):
    pagina = navegador.new_page()
    pagina.goto(servidor + ruta)

    pagina.keyboard.press("Tab")
    primero = pagina.evaluate(
        "[document.activeElement.textContent.trim(), getComputedStyle(document.activeElement).outlineStyle]"
    )
    pagina.keyboard.press("Enter")
    destino = pagina.evaluate("document.activeElement.id")
    pagina.close()

    assert primero == ["Saltar al contenido", "solid"]  # primer foco y con anillo visible
    assert destino == "contenido"


# Con 0 ms se mide la carga habitual. Con 600 ms la fuente llega después del primer
# pintado, como en un runner cargado o una red lenta: antes, con font-display: swap,
# ese caso daba CLS ≈ 0,37–0,41 de forma intermitente (la navegación se recomponía
# con las métricas nuevas). El retraso fija ese escenario en lugar de depender del azar.
@pytest.mark.parametrize("retraso_fuente_ms", [0, 600])
@pytest.mark.parametrize("ruta", ["/", "/marco-tbri", "/transparencia-ia"])
def test_la_fuente_no_provoca_saltos_de_diseno(navegador, servidor, ruta, retraso_fuente_ms):
    pagina = navegador.new_page()  # contexto nuevo: caché fría en cada caso

    def entregar_fuente(route):
        if retraso_fuente_ms:
            pagina.wait_for_timeout(retraso_fuente_ms)
        route.continue_()

    pagina.route("**/*.woff2", entregar_fuente)
    pagina.add_init_script(
        """window.__cls = 0;
        new PerformanceObserver(lista => {
          for (const e of lista.getEntries()) if (!e.hadRecentInput) window.__cls += e.value;
        }).observe({type: 'layout-shift', buffered: true});"""
    )
    pagina.goto(servidor + ruta)
    pagina.evaluate("document.fonts.ready")
    pagina.wait_for_timeout(300)

    cls = pagina.evaluate("window.__cls")
    fuentes = pagina.evaluate("[...document.fonts].filter(f => f.status === 'loaded').map(f => f.weight)")
    pagina.close()

    assert cls < 0.1  # umbral «bueno» de Core Web Vitals
    assert "400" in fuentes  # la fuente autoalojada se cargó
