"""El token del backlog solo viaja a https://api.github.com (hallazgo B310 de bandit).

Ninguna de estas pruebas usa la red: si algo intentara salir, el abridor falla.
"""

import importlib.util
import urllib.request
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location(
    "sincronizar_backlog_solicitudes", RAIZ / "scripts" / "github" / "sincronizar_backlog.py"
)
sb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sb)

# Valor sintético: no es una credencial y nunca sale de la prueba.
TOKEN = "token-sintetico-de-prueba"  # noqa: S105


@pytest.fixture
def sin_red(monkeypatch):
    def prohibido(*_args, **_kwargs):
        raise AssertionError("la prueba no debe llamar a la red")

    monkeypatch.setattr(sb._ABRIDOR, "open", prohibido)


def _peticion_con_token():
    # Solo se construye; ninguna prueba la envía (ver la fixture sin_red).
    peticion = urllib.request.Request(f"{sb.API}/repos/Marianagmn/CrianzApp/labels")  # noqa: S310
    peticion.add_header("Authorization", f"Bearer {TOKEN}")
    return peticion


@pytest.mark.parametrize(
    "url",
    [
        "http://api.github.com/repos/a/b",  # sin TLS
        "https://api.github.com.example.com/repos/a/b",  # host parecido
        "https://example.com/?u=https://api.github.com",
        "https://api.github.com:8443/repos/a/b",
        "file:///etc/passwd",
    ],
)
def test_no_se_envia_el_token_fuera_de_la_api(url, sin_red):
    with pytest.raises(sb.SolicitudBloqueada):
        sb.GitHub("Marianagmn/CrianzApp", TOKEN)._pedir("GET", url)


def test_redireccion_a_otro_host_se_bloquea():
    manejador = sb._RedireccionSoloALaApi()

    with pytest.raises(sb.SolicitudBloqueada):
        manejador.redirect_request(_peticion_con_token(), None, 302, "Found", {}, "https://otro-host.example/x")


def test_redireccion_dentro_de_la_api_se_sigue():
    # GitHub redirige así los repositorios renombrados o transferidos.
    destino = f"{sb.API}/repositories/123/labels"

    nueva = sb._RedireccionSoloALaApi().redirect_request(_peticion_con_token(), None, 301, "Moved", {}, destino)

    assert nueva.full_url == destino


def test_el_abridor_usa_el_manejador_que_bloquea():
    manejadores = [type(m) for m in sb._ABRIDOR.handlers]

    assert sb._RedireccionSoloALaApi in manejadores
    assert urllib.request.HTTPRedirectHandler not in manejadores


@pytest.mark.parametrize("repo", ["a/b/../../user", "a/..", "solo-nombre", "a/b?x=1", "-a/b", "a b/c"])
def test_repo_con_forma_invalida_se_rechaza(repo, monkeypatch, sin_red):
    monkeypatch.setenv("GITHUB_TOKEN", TOKEN)

    with pytest.raises(SystemExit) as salida:
        sb.main(["--aplicar", "--repo", repo])

    assert salida.value.code == 2  # error de argparse, antes de cualquier petición


@pytest.mark.parametrize("repo", ["Marianagmn/CrianzApp", "Criss190/AsistenteCrianza", "org-x/repo.name_1"])
def test_repo_valido_se_acepta(repo):
    assert sb.repo_valido(repo) == repo
