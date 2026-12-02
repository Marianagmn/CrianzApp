"""Salida a proveedores externos restringida en el transporte HTTP (S6).

Groq usa httpx y Tavily usa requests; ambos SDK aceptan un cliente propio. Aquí se construyen
clientes que **solo** permiten HTTPS hacia los hosts de la lista blanca, verifican certificados,
no siguen redirecciones, ignoran proxies del entorno y tienen plazos. Es un control en el código
del proceso, **no** un cortafuegos: la restricción de red de staging depende de la plataforma
(docs/seguridad/asistente.md §Red).

Los SDK se importan dentro de las funciones: crear la app no los carga (tests/app/test_factory).
"""

from __future__ import annotations

import logging
from collections.abc import Iterable
from typing import Any
from urllib.parse import urlsplit

from crianzapp.application.assistant.seguridad import plazo_de_transporte

HOST_GROQ = "api.groq.com"
HOST_TAVILY = "api.tavily.com"
DESTINOS = frozenset({HOST_GROQ, HOST_TAVILY})


class DestinoNoPermitido(Exception):
    """Se intentó salir a un host, esquema o puerto fuera de la lista blanca."""


def _validar(url: str, hosts: frozenset[str]) -> None:
    try:
        partes = urlsplit(url)
        permitido = (
            partes.scheme == "https"
            and partes.hostname in hosts
            and partes.port in (None, 443)
            and partes.username is None
            and partes.password is None
        )
    except ValueError:
        permitido = False
    if not permitido:
        raise DestinoNoPermitido


def cliente_httpx(hosts: Iterable[str], timeout: float, transporte: Any | None = None) -> Any:
    """`httpx.Client` que solo habla HTTPS con `hosts`; `transporte` permite un doble en pruebas."""
    import httpx

    permitidos = frozenset(hosts)
    interno = transporte or httpx.HTTPTransport(verify=True, retries=0)

    class TransporteRestringido(httpx.BaseTransport):
        def handle_request(self, request: httpx.Request) -> httpx.Response:
            _validar(str(request.url), permitidos)
            plazo = plazo_de_transporte(timeout)
            request.extensions["timeout"] = httpx.Timeout(plazo, connect=min(5.0, plazo)).as_dict()
            return interno.handle_request(request)  # type: ignore[no-any-return]

        def close(self) -> None:
            interno.close()

    return httpx.Client(
        transport=TransporteRestringido(),
        follow_redirects=False,
        timeout=httpx.Timeout(timeout, connect=min(5.0, timeout)),
        trust_env=False,
        verify=True,
    )


def sesion_requests(hosts: Iterable[str], timeout: float, adaptador: Any | None = None) -> Any:
    """`requests.Session` con la misma política; `adaptador` permite un doble en pruebas."""
    import requests
    from requests.adapters import HTTPAdapter

    permitidos = frozenset(hosts)
    interno = adaptador or HTTPAdapter(max_retries=0)

    class AdaptadorRestringido(HTTPAdapter):
        def send(self, request: Any, **kwargs: Any) -> Any:
            _validar(request.url, permitidos)
            kwargs["timeout"] = plazo_de_transporte(timeout)
            kwargs["verify"] = True
            kwargs["allow_redirects"] = False
            kwargs["proxies"] = {}
            return interno.send(request, **kwargs)

    sesion = requests.Session()
    sesion.trust_env = False  # sin proxies ni .netrc del entorno
    sesion.max_redirects = 0
    sesion.mount("https://", AdaptadorRestringido())
    sesion.mount("http://", AdaptadorRestringido())  # rechaza: el esquema no es https
    return sesion


def construir_asistente_seguro(
    indice: Any,
    groq_api_key: str,
    tavily_api_key: str | None,
    *,
    segundos_turno: float = 25.0,
    max_llm: int = 6,
    max_web: int = 1,
) -> Any:
    """Composición del agente real con todos los controles de S6. **No se usa todavía**: el asistente
    real sigue bloqueado hasta S9 (señales) y las aprobaciones (`PENDIENTES_DE_CONTROLES`)."""
    from groq import Groq

    from crianzapp.application.assistant.agente.agente import AgenteCrianza
    from crianzapp.application.assistant.herramientas import DOMINIOS_PERMITIDOS_WEB
    from crianzapp.application.assistant.seguridad import (
        AsistenteSeguro,
        BuscadorSeguro,
        CircuitBreaker,
        LLMSeguro,
        Presupuesto,
    )
    from crianzapp.infrastructure.llm.groq import TIMEOUT_SEGUNDOS, ClienteGroq

    # El SDK puede escribir el cuerpo íntegro en DEBUG, incluso con GROQ_LOG=debug.
    logging.getLogger("groq._base_client").setLevel(logging.WARNING)
    groq = Groq(
        api_key=groq_api_key,
        base_url=f"https://{HOST_GROQ}",
        http_client=cliente_httpx({HOST_GROQ}, min(TIMEOUT_SEGUNDOS, segundos_turno)),
        max_retries=0,
    )
    llm = LLMSeguro(ClienteGroq(groq_api_key, cliente=groq), CircuitBreaker())
    buscador = None
    if tavily_api_key:
        from tavily import TavilyClient

        from crianzapp.infrastructure.web.tavily import BuscadorTavily

        tavily = TavilyClient(api_key=tavily_api_key, session=sesion_requests({HOST_TAVILY}, 10.0))
        buscador = BuscadorSeguro(
            BuscadorTavily(tavily_api_key, cliente=tavily), CircuitBreaker(), frozenset(DOMINIOS_PERMITIDOS_WEB)
        )
    agente = AgenteCrianza(indice, llm, buscador)
    return AsistenteSeguro(agente, lambda: Presupuesto(segundos_turno, max_llm, max_web))
