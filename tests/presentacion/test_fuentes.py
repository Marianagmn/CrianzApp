"""La fuente autoalojada está completa, verificada y se sirve desde el propio dominio."""

import hashlib
import json
import re
from pathlib import Path

ESTATICOS = Path(__file__).resolve().parents[2] / "src" / "crianzapp" / "static"
FUENTE = ESTATICOS / "fonts" / "atkinson-hyperlegible"
MANIFEST = json.loads((FUENTE / "MANIFEST.json").read_text(encoding="utf-8"))
CSS = re.sub(r"/\*.*?\*/", "", (ESTATICOS / "css" / "fuentes.css").read_text(encoding="utf-8"), flags=re.S)


def test_archivos_coinciden_con_el_manifest():
    for entrada in MANIFEST["archivos"]:
        contenido = (FUENTE / entrada["archivo"]).read_bytes()
        assert contenido[:4] == b"wOF2", entrada["archivo"]
        assert hashlib.sha256(contenido).hexdigest() == entrada["sha256"], entrada["archivo"]


def test_la_licencia_ofl_viaja_con_la_fuente():
    licencia = (FUENTE / "OFL.txt").read_text(encoding="utf-8")

    assert "SIL Open Font License, Version 1.1" in licencia
    assert "Braille Institute" in licencia


def test_cada_font_face_apunta_a_un_archivo_local_que_existe():
    urls = re.findall(r'url\("([^"]+)"\)', CSS)

    assert len(urls) == len(MANIFEST["archivos"])
    for url in urls:
        assert not url.startswith(("http:", "https:", "//"))
        assert (ESTATICOS / "css" / url).resolve().is_file(), url


def test_texto_visible_mientras_carga():
    assert CSS.count("font-display: swap") == CSS.count("@font-face")


def test_el_layout_la_precarga_y_se_sirve(cliente):
    html = cliente.get("/no-existe").get_data(as_text=True)

    assert 'rel="preload"' in html
    assert "css/fuentes.css" in html
    respuesta = cliente.get("/static/fonts/atkinson-hyperlegible/atkinson-hyperlegible-400.woff2")
    assert respuesta.status_code == 200
    assert respuesta.data[:4] == b"wOF2"
