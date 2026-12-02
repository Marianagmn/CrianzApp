"""base.css solo usa el sistema de diseño: ningún color a mano y ninguna variable inexistente."""

import re
from pathlib import Path

CSS = Path(__file__).resolve().parents[2] / "src" / "crianzapp" / "static" / "css"
BASE = (CSS / "base.css").read_text(encoding="utf-8")
TOKENS = (CSS / "tokens.css").read_text(encoding="utf-8")
SIN_COMENTARIOS = re.sub(r"/\*.*?\*/", "", BASE, flags=re.S)


def test_base_css_no_tiene_colores_escritos_a_mano():
    colores = re.findall(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(", SIN_COMENTARIOS)

    assert colores == []


def test_toda_variable_usada_existe_en_tokens():
    usadas = set(re.findall(r"var\((--[a-z0-9-]+)\)", SIN_COMENTARIOS))
    # Tokens del sistema y variables locales de componente declaradas en base.css (p. ej. --insignia-color),
    # que a su vez solo pueden tomar valores de tokens (lo verifica la prueba de colores escritos a mano).
    definidas = set(re.findall(r"(--[a-z0-9-]+):", TOKENS)) | set(re.findall(r"(--[a-z0-9-]+):", SIN_COMENTARIOS))

    assert usadas
    assert usadas <= definidas, usadas - definidas


def test_hay_foco_visible_y_respeta_movimiento_reducido():
    assert ":focus-visible" in SIN_COMENTARIOS
    assert "outline: none" not in SIN_COMENTARIOS.replace("main:focus {\n  outline: none;", "")
    assert "prefers-reduced-motion: reduce" in SIN_COMENTARIOS


def test_objetivo_tactil_en_navegacion_y_botones():
    for selector in (".navegacion a {", ".boton {", ".marca {"):
        bloque = SIN_COMENTARIOS[SIN_COMENTARIOS.index(selector) :].split("}", 1)[0]
        assert "min-height: var(--interaccion-objetivo-tactil)" in bloque, selector
