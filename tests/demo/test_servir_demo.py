"""El servidor de demo no puede apuntarse a una base remota ni correr como staging/producción."""

import importlib.util
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("servir_demo", RAIZ / "scripts/demo/servir_demo.py")
servir_demo = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = servir_demo  # @dataclass lo necesita
_spec.loader.exec_module(servir_demo)


@pytest.mark.parametrize(
    "url",
    [
        "postgresql+psycopg://u:sintetica@127.0.0.1:5432/crianzapp_demo_prueba",
        "postgresql://u:sintetica@localhost/crianzapp_demo_prueba",
        "postgresql://u:sintetica@[::1]:5432/crianzapp_demo_prueba",
    ],
)
def test_acepta_una_base_local(monkeypatch, url):
    monkeypatch.delenv("CRIANZAPP_ENTORNO", raising=False)
    servir_demo.comprobar_base_local(url)


@pytest.mark.parametrize(
    "url",
    [
        "postgresql://u:sintetica@db.ejemplo.invalid:5432/crianzapp_prueba",
        "postgresql://u:sintetica@10.0.0.5/crianzapp_prueba",
        "postgresql://u:sintetica@127.0.0.1.ejemplo.invalid/crianzapp_prueba",
        "postgresql:///crianzapp_prueba",  # socket: no se puede comprobar el host
        "no es una url",
    ],
)
def test_rechaza_bases_que_no_son_locales(monkeypatch, url):
    monkeypatch.delenv("CRIANZAPP_ENTORNO", raising=False)
    with pytest.raises(SystemExit, match="esta máquina"):
        servir_demo.comprobar_base_local(url)


@pytest.mark.parametrize("entorno", ["staging", "produccion", "PRODUCCION"])
def test_rechaza_entornos_reales(monkeypatch, entorno):
    monkeypatch.setenv("CRIANZAPP_ENTORNO", entorno)
    with pytest.raises(SystemExit, match="no se ejecuta"):
        servir_demo.comprobar_base_local("postgresql://u:sintetica@127.0.0.1/crianzapp_prueba")


def test_main_comprueba_antes_de_migrar(monkeypatch):
    monkeypatch.delenv("CRIANZAPP_ENTORNO", raising=False)
    with pytest.raises(SystemExit, match="esta máquina"):
        servir_demo.main(["--servidor", "postgresql://u:sintetica@db.ejemplo.invalid/crianzapp_prueba"])
