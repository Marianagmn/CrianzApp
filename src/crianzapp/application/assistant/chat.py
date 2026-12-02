"""Chat del asistente dentro de la app (S6, RC-07, migración M2).

- El historial vive en el **servidor**, en memoria y con expiración (ADR-010):
  el navegador ya no lo envía, así que no puede inyectar turnos falsos.
- Ni la pregunta ni la respuesta se guardan en la base de datos ni en los logs.
  Lo único que persiste es `AssistantTurn`: metadatos sin texto (ADR-005) para el
  dashboard (RC-22).
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import Any, Protocol
from uuid import UUID

from crianzapp.application.assistant.puertos import AssistantPort
from crianzapp.application.assistant.seguridad import redactar
from crianzapp.application.content.recomendacion import Recomendador
from crianzapp.application.escalamiento import CATEGORIAS_RIESGO, SenalNoDisponible, aviso_escalamiento

MAX_CARACTERES_MENSAJE = 1000
TTL_SEGUNDOS = 30 * 60  # inactividad: después de 30 minutos el historial se olvida
MAX_TURNOS = 6  # pares pregunta-respuesta que se recuerdan (los mismos que usa el agente)
MAX_CONVERSACIONES = 5000  # tope de memoria por proceso; se descarta la más antigua
MODOS = frozenset({"agent", "no_evidence", "safety", "no_llm"})
_CAMPOS_FUENTE = ("fuente", "origen", "documento", "pagina", "seccion", "titulo", "url")


class MensajeInvalido(ValueError):
    pass


@dataclass(frozen=True)
class AssistantTurn:
    """Un turno del asistente sin texto: lo que necesita el dashboard (RC-22) y nada más."""

    modo: str
    tools: tuple[str, ...]
    principio: str | None
    abstencion: bool
    escalado: bool
    llamadas_llm: int
    tokens: int
    latencia_ms: int

    @classmethod
    def desde_resultado(cls, resultado: Mapping[str, Any]) -> AssistantTurn:
        modo = resultado.get("mode")
        return cls(
            modo=modo if modo in MODOS else "agent",
            tools=tuple(str(t.get("tool")) for t in resultado.get("tool_calls") or [] if isinstance(t, Mapping)),
            principio=resultado.get("principle"),
            abstencion=bool(resultado.get("abstained")),
            escalado=bool(resultado.get("escalated")),
            llamadas_llm=int(resultado.get("llm_calls") or 0),
            tokens=int(resultado.get("tokens") or 0),
            latencia_ms=round(float(resultado.get("latencia_ms") or 0)),
        )


class ClasificadorPrincipio(Protocol):
    def clasificar(self, texto: str) -> str | None: ...


class EmisorSenales(Protocol):
    """Puerto hacia la cola del facilitador (SafetySignal, RC-15, Julián S9).

    Recibe solo la cuenta, la categoría y el origen: **nunca** el texto del mensaje.
    """

    def emitir(self, account: UUID, categoria: str, origen: str) -> bool: ...


class RegistroTurnos(Protocol):
    def registrar(self, account: UUID, turno: AssistantTurn) -> None: ...


@dataclass
class _Conversacion:
    turnos: list[dict[str, str]] = field(default_factory=list)
    ultimo_uso: float = 0.0


class HistorialTTL:
    """Historial en memoria del proceso, por sesión, con expiración por inactividad.

    Con varios workers, cada uno tiene el suyo: si una petición cae en otro
    worker, ese turno empieza sin historial (degradación aceptada en ADR-010).
    """

    def __init__(
        self,
        ttl: float = TTL_SEGUNDOS,
        max_turnos: int = MAX_TURNOS,
        max_conversaciones: int = MAX_CONVERSACIONES,
        reloj: Callable[[], float] = time.monotonic,
    ) -> None:
        self.ttl = ttl
        self.max_turnos = max_turnos
        self.max_conversaciones = max_conversaciones
        self._reloj = reloj
        self._datos: dict[str, _Conversacion] = {}
        self._candado = threading.Lock()

    def _purgar(self, ahora: float) -> None:
        for clave in [c for c, conv in self._datos.items() if ahora - conv.ultimo_uso > self.ttl]:
            del self._datos[clave]

    def obtener(self, clave: str) -> list[dict[str, str]]:
        with self._candado:
            self._purgar(self._reloj())
            conversacion = self._datos.get(clave)
            return list(conversacion.turnos) if conversacion else []

    def agregar(self, clave: str, pregunta: str, respuesta: str) -> None:
        with self._candado:
            ahora = self._reloj()
            self._purgar(ahora)
            conversacion = self._datos.setdefault(clave, _Conversacion())
            conversacion.turnos += [{"role": "user", "content": pregunta}, {"role": "assistant", "content": respuesta}]
            conversacion.turnos = conversacion.turnos[-2 * self.max_turnos :]
            conversacion.ultimo_uso = ahora
            while len(self._datos) > self.max_conversaciones:
                del self._datos[min(self._datos, key=lambda c: self._datos[c].ultimo_uso)]

    def olvidar(self, clave: str) -> None:
        with self._candado:
            self._datos.pop(clave, None)

    def __len__(self) -> int:
        with self._candado:
            return len(self._datos)


@dataclass(frozen=True)
class RespuestaChat:
    texto: str
    fuentes: Sequence[Mapping[str, Any]]
    modo: str
    aviso: str | None
    recomendaciones: Sequence[Mapping[str, Any]] = ()


class Chat:
    def __init__(
        self,
        asistente: AssistantPort,
        historial: HistorialTTL,
        registro: RegistroTurnos,
        recomendador: Recomendador | None = None,
        clasificador: ClasificadorPrincipio | None = None,
        vistos: Callable[[UUID], frozenset[str]] | None = None,
        senales: EmisorSenales | None = None,
    ) -> None:
        self.asistente = asistente
        self.historial = historial
        self.registro = registro
        self.recomendador = recomendador
        self.clasificador = clasificador
        self.vistos = vistos
        self.senales = senales

    def conversar(self, account: UUID, clave: str, mensaje: str) -> RespuestaChat:
        texto = mensaje.strip() if isinstance(mensaje, str) else ""
        if not texto or len(texto) > MAX_CARACTERES_MENSAJE:
            raise MensajeInvalido(f"El mensaje debe tener entre 1 y {MAX_CARACTERES_MENSAJE} caracteres.")
        resultado = self.asistente.responder(texto, self.historial.obtener(clave))
        respuesta = str(resultado.get("answer") or "")
        turno = AssistantTurn.desde_resultado(resultado)
        if turno.principio is None and self.clasificador is not None and turno.modo != "safety":
            # Sin fuentes citadas, el principio sale del clasificador; solo se guarda la etiqueta (RC-22.1).
            turno = replace(turno, principio=self.clasificador.clasificar(texto))
        aviso = resultado.get("notice")
        categoria = resultado.get("risk_category")
        if self.senales is not None and turno.modo == "safety" and categoria in CATEGORIAS_RIESGO:
            try:
                registrada = bool(self.senales.emitir(account, categoria, "chat"))
            except SenalNoDisponible:
                registrada = False
            aviso = " ".join(filter(None, (aviso, aviso_escalamiento(registrada, datetime.now(UTC)))))
            turno = replace(turno, escalado=registrada)
        self.registro.registrar(account, turno)
        if resultado.get("mode") != "safety":  # un mensaje de riesgo no se reinyecta en el contexto
            self.historial.agregar(clave, redactar(texto)[0], redactar(respuesta)[0])
        fuentes = [
            {k: f.get(k) for k in _CAMPOS_FUENTE if f.get(k) is not None}
            for f in resultado.get("sources") or []
            if isinstance(f, Mapping) and f.get("citada")
        ]
        recomendaciones: list[dict[str, Any]] = []
        if self.recomendador is not None and resultado.get("mode") == "agent":
            # Paso determinista (no una tool del LLM): solo módulos publicados, nunca inventados (RC-08, RC-09).
            excluir = self.vistos(account) if self.vistos is not None else frozenset()
            recomendaciones = [
                {"slug": r.slug, "titulo": r.titulo, "principio": r.principio, "minutos": r.minutos, "url": r.url}
                for r in self.recomendador.recomendar(texto, turno.principio, excluir)
            ]
        return RespuestaChat(
            respuesta,
            fuentes,
            str(resultado.get("mode")),
            aviso,
            tuple(recomendaciones),
        )

    def nueva_conversacion(self, clave: str) -> None:
        self.historial.olvidar(clave)
