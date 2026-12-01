"""Adaptador de Tavily para el puerto `BuscadorWeb` (migración M1).

Los dominios permitidos y el máximo de resultados los fija la herramienta
`buscar_en_web`, no este adaptador ni el LLM. La clave la entrega la
composición; el paquete `tavily-python` entra como dependencia en M2 (S6).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


class BuscadorTavily:
    def __init__(self, api_key: str, cliente: Any | None = None) -> None:
        if not api_key:
            raise ValueError("BuscadorTavily necesita una clave; sin clave, el agente trabaja sin web.")
        if cliente is None:
            from tavily import TavilyClient  # import diferido

            cliente = TavilyClient(api_key=api_key)
        self._cliente = cliente

    def search(self, query: str, *, include_domains: list[str], max_results: int) -> Mapping[str, Any]:
        return self._cliente.search(query=query, include_domains=include_domains, max_results=max_results)

    def __repr__(self) -> str:  # nunca muestra la clave
        return "BuscadorTavily()"
