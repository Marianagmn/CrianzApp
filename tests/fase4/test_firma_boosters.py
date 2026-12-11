"""Formato, rotación y redacción de enlaces con el formateador real de Gunicorn."""

import logging
import runpy
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

from gunicorn.glogging import SafeAtoms

from crianzapp.infrastructure.booster import ClaveBooster, EnlacesBooster


def test_firma_expiracion_rotacion_y_destino_opaco():
    instante = [1000]
    anterior = ClaveBooster(b"a" * 32)
    nuevo = ClaveBooster(b"b" * 32)
    envio = uuid4()
    previo = EnlacesBooster("v1", {"v1": anterior}, lambda: instante[0])
    enlace = previo.firmar(envio, "acercarnos-con-calma", 1050)
    firma = EnlacesBooster("v2", {"v2": nuevo, "v1": ClaveBooster(anterior.clave, 1020)}, lambda: instante[0])
    assert firma.verificar(enlace).booster_id == str(envio)
    assert firma.verificar(enlace[:-4] + "AAAA") is None
    instante[0] = 1020
    assert firma.verificar(enlace) is None
    actual = firma.firmar(envio, "acercarnos-con-calma", 1030)
    instante[0] = 1030
    assert firma.verificar(actual) is None


def test_configuracion_de_gunicorn_oculta_ruta_referer_y_error():
    configuracion = runpy.run_path(str(Path(__file__).resolve().parents[2] / "gunicorn.conf.py"))
    tipo = configuracion["logger_class"]
    registro = tipo.__new__(tipo)
    marcador = "token-sintetico-abcd"
    entorno = {
        "REQUEST_METHOD": "GET",
        "RAW_URI": f"/b/{marcador}",
        "PATH_INFO": f"/b/{marcador}",
        "SERVER_PROTOCOL": "HTTP/1.1",
        "QUERY_STRING": "",
        "HTTP_REFERER": f"http://localhost/b/{marcador}",
    }
    entrada = SimpleNamespace(headers=[])
    salida = SimpleNamespace(status="303 See Other", sent=0, headers=[])
    atomos = SafeAtoms(registro.atoms(salida, entrada, entorno, timedelta(seconds=1)))
    linea = configuracion["access_log_format"] % atomos
    assert "/b/[redactado]" in linea and marcador not in linea
    assert marcador not in atomos["f"] and marcador not in atomos["r"]
    formato = configuracion["_FormatoPrivado"]("%(message)s")
    error = logging.LogRecord("gunicorn.error", logging.ERROR, "", 0, "Error handling /b/%s", (marcador,), None)
    assert "/b/[redactado]" in formato.format(error) and marcador not in formato.format(error)
