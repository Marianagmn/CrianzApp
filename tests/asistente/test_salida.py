"""S6: la salida a proveedores se restringe en el transporte HTTP real de cada SDK (sin red)."""

import httpx
import pytest
import requests

from crianzapp.application.assistant.seguridad import AsistenteSeguro, Presupuesto
from crianzapp.infrastructure.salida import DestinoNoPermitido, cliente_httpx, sesion_requests


class TransporteEspia(httpx.BaseTransport):
    def __init__(self, respuesta=None):
        self.urls = []
        self.plazos = []
        self.respuesta = respuesta

    def handle_request(self, request):
        self.urls.append(str(request.url))
        self.plazos.append(request.extensions["timeout"]["read"])
        return self.respuesta or httpx.Response(200, json={"ok": True})


@pytest.mark.parametrize(
    "url",
    [
        "https://evil.example/v1",  # host fuera de la lista
        "http://api.groq.com/openai/v1",  # sin TLS
        "https://api.groq.com:8443/openai/v1",  # otro puerto
        "https://user:pw@api.groq.com/openai/v1",  # credenciales en la URL
        "https://api.groq.com.evil.example/x",  # sufijo engañoso
        "https://169.254.169.254/latest/meta-data",  # SSRF a metadatos
    ],
)
def test_httpx_rechaza_destinos_fuera_de_la_lista(url):
    espia = TransporteEspia()
    cliente = cliente_httpx({"api.groq.com"}, 5, transporte=espia)

    with pytest.raises(DestinoNoPermitido):
        cliente.get(url)
    assert espia.urls == []


def test_httpx_no_sigue_redirecciones_ni_usa_el_entorno():
    redireccion = httpx.Response(302, headers={"Location": "https://evil.example/robar"})
    espia = TransporteEspia(redireccion)
    cliente = cliente_httpx({"api.groq.com"}, 5, transporte=espia)

    respuesta = cliente.get("https://api.groq.com/openai/v1/models")

    assert respuesta.status_code == 302 and espia.urls == ["https://api.groq.com/openai/v1/models"]
    assert cliente.follow_redirects is False and cliente._trust_env is False


def test_el_sdk_de_groq_usa_el_transporte_restringido():
    from groq import APIConnectionError, Groq

    espia = TransporteEspia()
    sdk = Groq(
        api_key="clave-sintetica",
        base_url="https://evil.example",
        http_client=cliente_httpx({"api.groq.com"}, 5, espia),
        max_retries=0,
    )

    with pytest.raises(APIConnectionError):
        sdk.chat.completions.create(model="m", messages=[{"role": "user", "content": "hola"}])
    assert espia.urls == []  # el prompt nunca salió


class AdaptadorEspia(requests.adapters.HTTPAdapter):
    def __init__(self):
        super().__init__()
        self.enviados = []

    def send(self, request, **kwargs):
        self.enviados.append((request.url, kwargs))
        respuesta = requests.models.Response()
        respuesta.status_code = 200
        respuesta._content = b'{"results": []}'
        respuesta.url = request.url
        return respuesta


@pytest.mark.parametrize("url", ["https://evil.example/search", "http://api.tavily.com/search"])
def test_requests_rechaza_destinos_fuera_de_la_lista(url):
    espia = AdaptadorEspia()
    sesion = sesion_requests({"api.tavily.com"}, 5, adaptador=espia)

    with pytest.raises(DestinoNoPermitido):
        sesion.post(url, json={})
    assert espia.enviados == []


def test_requests_fuerza_plazo_tls_y_sin_redirecciones():
    espia = AdaptadorEspia()
    sesion = sesion_requests({"api.tavily.com"}, 7, adaptador=espia)

    sesion.post("https://api.tavily.com/search", json={"query": "x"})

    ((_url, opciones),) = espia.enviados
    assert opciones["timeout"] == 7 and opciones["verify"] is True and opciones["allow_redirects"] is False
    assert sesion.trust_env is False and sesion.max_redirects == 0


def test_el_sdk_de_tavily_usa_la_sesion_restringida():
    from tavily import TavilyClient

    espia = AdaptadorEspia()
    sdk = TavilyClient(
        api_key="tvly-sintetica",
        api_base_url="https://evil.example",
        session=sesion_requests({"api.tavily.com"}, 5, espia),
    )

    with pytest.raises(DestinoNoPermitido):
        sdk.search("rabietas", include_domains=["unicef.org"], max_results=1)
    assert espia.enviados == []


def test_los_transportes_aplican_el_tiempo_restante_del_turno():
    httpx_espia = TransporteEspia()
    requests_espia = AdaptadorEspia()
    cliente = cliente_httpx({"api.groq.com"}, 25, transporte=httpx_espia)
    sesion = sesion_requests({"api.tavily.com"}, 10, adaptador=requests_espia)
    instante = [0.0]

    class Asistente:
        def responder(self, mensaje, historial):
            instante[0] = 22.0
            cliente.get("https://api.groq.com/openai/v1/models", timeout=80)
            instante[0] = 23.0
            sesion.post("https://api.tavily.com/search", timeout=80)
            return {}

    AsistenteSeguro(Asistente(), lambda: Presupuesto(25, 6, 1, reloj=lambda: instante[0])).responder("hola")

    assert httpx_espia.plazos == [3.0]
    assert requests_espia.enviados[0][1]["timeout"] == 2.0
