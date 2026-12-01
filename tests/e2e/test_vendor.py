"""axe-core se usa tal como se publicó: si alguien edita el archivo, esta prueba falla."""

import hashlib
import json
from pathlib import Path

VENDOR = Path(__file__).parent / "vendor"
MANIFEST = json.loads((VENDOR / "MANIFEST.json").read_text(encoding="utf-8"))


def test_axe_coincide_con_el_manifest():
    for entrada in MANIFEST["archivos"]:
        contenido = (VENDOR / entrada["archivo"]).read_bytes()
        assert hashlib.sha256(contenido).hexdigest() == entrada["sha256"]
        assert contenido.startswith(b"/*! axe v" + MANIFEST["paquete"].split("@")[1].encode())


def test_la_licencia_viaja_con_axe():
    assert "Mozilla Public License" in (VENDOR / "LICENSE").read_text(encoding="utf-8")
