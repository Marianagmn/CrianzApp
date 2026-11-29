"""Los artefactos generados no se desincronizan de los tokens."""

from design import generar


def test_artefactos_generados_estan_al_dia():
    assert generar.main(["--comprobar"]) == 0


def test_css_define_los_dos_temas_y_respeta_preferencias():
    css = generar.generar_css(generar.cargar_tokens())

    assert "--color-texto:" in css
    assert ':root[data-theme="oscuro"]' in css
    assert "prefers-color-scheme: dark" in css
    assert "prefers-reduced-motion: reduce" in css


def test_tabla_no_tiene_parejas_que_fallen():
    filas = generar.filas_contraste(generar.cargar_tokens())

    assert filas
    assert all(f["pasa"] for f in filas)
