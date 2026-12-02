"""Puertos del asistente (migración M1).

La aplicación habla con el mundo exterior solo a través de estas interfaces.
Así el agente no conoce Flask, la base de datos, Groq ni Tavily, y en las
pruebas y en la CI se reemplazan por dobles sin red (plan de migración,
principio 2).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol


class FragmentoRecuperado(Protocol):
    """Lo mínimo que la aplicación necesita de un fragmento del índice."""

    texto: str
    fuente: str
    titulo: str | None
    page: int | None
    section: str | None


class IndiceConocimiento(Protocol):
    """Búsqueda sobre el corpus aprobado (en infraestructura: BM25 + Chroma)."""

    def buscar(self, consulta: str, limite: int = 3) -> Sequence[FragmentoRecuperado]: ...


class ClienteLLM(Protocol):
    """Un modelo con tool calling. Devuelve un objeto con la forma de ChatCompletion
    de la API compatible con OpenAI (`choices[0].message`, `usage.total_tokens`)."""

    def completar(
        self,
        mensajes: list[dict[str, Any]],
        *,
        tools: list[dict[str, Any]] | None,
        forzar_json: bool,
    ) -> Any: ...


class BuscadorWeb(Protocol):
    """Búsqueda web acotada. Los dominios permitidos los fija la herramienta, no el adaptador."""

    def search(self, query: str, *, include_domains: list[str], max_results: int) -> Mapping[str, Any]: ...


@dataclass(frozen=True)
class EventoTurno:
    """Metadatos de un turno del asistente, SIN texto de la pregunta ni de la respuesta (ADR-005).

    Es lo que se puede registrar en logs o métricas, y la base de `AssistantTurn` (S6).
    """

    modo: str
    tools: tuple[str, ...] = field(default_factory=tuple)
    llamadas_llm: int = 0
    tokens: int = 0
    latencia_ms: float = 0.0
    principio: str | None = None  # conexion | empoderamiento | correccion, según las fuentes citadas
    abstencion: bool = False  # respondió que no hay evidencia suficiente
    escalado: bool = False  # señal de riesgo o derivación a un profesional


class AssistantPort(Protocol):
    """Lo que la presentación (el chat de S6) le pide al asistente."""

    def responder(self, mensaje: str, historial: Sequence[Mapping[str, Any]] | None = None) -> dict[str, Any]: ...
