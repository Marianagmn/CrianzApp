"""Capa de seguridad del asistente (S6) alrededor de los puertos de Mariana, sin cambiar el agente.

- **Redacción** de datos personales en todo lo que sale hacia el LLM y la búsqueda web. Se hace en
  salida y antes de guardar el historial: la detección de riesgo (antes del LLM) sigue viendo el texto
  original. Las expresiones regulares no detectan todos los
  datos personales (nombres propios, direcciones descritas, apodos): ver docs/seguridad/asistente.md.
- **Presupuesto por turno**: plazo total y número máximo de llamadas al LLM y a la web.
- **Circuit breaker** por proceso ante fallos seguidos del proveedor.
- **Errores sin texto**: lo que falla en un proveedor se convierte en `ServicioNoDisponible` sin
  conservar el mensaje del SDK (podría contener el prompt).
"""

from __future__ import annotations

import re
import threading
import time
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any

from crianzapp.application.assistant.puertos import AssistantPort, BuscadorWeb, ClienteLLM

# Orden: lo más específico primero (un correo contiene dígitos; una URL puede contener un correo).
_PATRONES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("CORREO", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", re.UNICODE)),
    ("URL", re.compile(r"\bhttps?://\S+", re.IGNORECASE)),
    (
        "DOCUMENTO",
        re.compile(
            r"\b(?:c\.?\s?c\.?|c[eé]dula|documento|t\.?\s?i\.?|tarjeta de identidad|pasaporte|nit|nuip|registro civil)"
            r"[^\d\n]{0,30}?\d[\d.\-\s]{4,14}\d",
            re.IGNORECASE,
        ),
    ),
    ("TELEFONO", re.compile(r"(?<!\d)(?:\+?57[\s.-]?)?(?:3\d{2}[\s.-]?\d{3}[\s.-]?\d{4}|60\d[\s.-]?\d{7})(?!\d)")),
    ("NUMERO_LARGO", re.compile(r"(?<!\d)\d(?:[\s.-]?\d){7,}(?!\d)")),  # 8+ dígitos: probable identificador
)


def redactar(texto: str) -> tuple[str, dict[str, int]]:
    """Reemplaza correos, URL, documentos, teléfonos y números largos por marcadores."""
    conteo: dict[str, int] = {}
    for etiqueta, patron in _PATRONES:
        texto, n = patron.subn(f"[{etiqueta}]", texto)
        if n:
            conteo[etiqueta] = conteo.get(etiqueta, 0) + n
    return texto, conteo


def _redactar_valor(valor: Any) -> Any:
    if isinstance(valor, str):
        return redactar(valor)[0]
    if isinstance(valor, Mapping):
        return {k: _redactar_valor(v) for k, v in valor.items()}
    if isinstance(valor, list):
        return [_redactar_valor(v) for v in valor]
    return valor


class ServicioNoDisponible(Exception):
    """El proveedor falló, venció el plazo, se agotó el presupuesto o el circuito está abierto."""


@dataclass
class Presupuesto:
    """Límite de un turno: plazo total y llamadas. Se crea uno por turno."""

    segundos: float
    max_llm: int
    max_web: int
    reloj: Callable[[], float] = time.monotonic
    inicio: float = field(default=0.0)
    llm: int = 0
    web: int = 0

    def __post_init__(self) -> None:
        self.inicio = self.reloj()

    def restante(self) -> float:
        return self.segundos - (self.reloj() - self.inicio)

    def consumir(self, tipo: str) -> float:
        """Cuenta una llamada y devuelve el tiempo que le queda; falla si no hay presupuesto."""
        if tipo == "llm":
            self.llm += 1
            agotado = self.llm > self.max_llm
        else:
            self.web += 1
            agotado = self.web > self.max_web
        restante = self.restante()
        if agotado or restante <= 0:
            raise ServicioNoDisponible
        return restante


class CircuitBreaker:
    """Por proceso: con N fallos seguidos se abre durante `pausa` segundos; luego deja probar una vez."""

    def __init__(self, fallos: int = 3, pausa: float = 60.0, reloj: Callable[[], float] = time.monotonic) -> None:
        self.fallos_max = fallos
        self.pausa = pausa
        self.reloj = reloj
        self._fallos = 0
        self._abierto_hasta = 0.0
        self._sondeando = False
        self._generacion = 0
        self._candado = threading.Lock()

    def permitir(self) -> int:
        with self._candado:
            if self._fallos < self.fallos_max:
                return self._generacion
            if self._sondeando or self.reloj() < self._abierto_hasta:
                raise ServicioNoDisponible
            self._sondeando = True
            return self._generacion

    def cancelar(self, generacion: int) -> None:
        with self._candado:
            if generacion == self._generacion:
                self._sondeando = False

    def exito(self, generacion: int) -> None:
        with self._candado:
            if generacion == self._generacion:
                self._fallos = 0
                self._sondeando = False

    def fallo(self, generacion: int) -> None:
        with self._candado:
            if generacion != self._generacion:
                return
            self._sondeando = False
            self._fallos += 1
            if self._fallos >= self.fallos_max:
                self._abierto_hasta = self.reloj() + self.pausa
                self._generacion += 1

    @property
    def abierto(self) -> bool:
        with self._candado:
            return self._sondeando or (self._fallos >= self.fallos_max and self.reloj() < self._abierto_hasta)


class _TurnoActual(threading.local):
    presupuesto: Presupuesto | None = None
    cobrar_llm: Callable[[], bool] | None = None


TURNO = _TurnoActual()  # el presupuesto del turno en curso en este hilo (lo fija AsistenteSeguro)


@contextmanager
def cuota_del_turno(cobrar_llm: Callable[[], bool]) -> Iterator[None]:
    anterior = TURNO.cobrar_llm
    TURNO.cobrar_llm = cobrar_llm
    try:
        yield
    finally:
        TURNO.cobrar_llm = anterior


def plazo_de_transporte(limite: float) -> float:
    presupuesto = TURNO.presupuesto
    restante = min(limite, presupuesto.restante()) if presupuesto is not None else limite
    if restante <= 0:
        raise ServicioNoDisponible
    return restante


def _llamar(breaker: CircuitBreaker, tipo: str, funcion: Callable[[], Any]) -> Any:
    if TURNO.presupuesto is not None:
        TURNO.presupuesto.consumir(tipo)
    generacion = breaker.permitir()
    try:
        if tipo == "llm" and TURNO.cobrar_llm is not None and not TURNO.cobrar_llm():
            raise ServicioNoDisponible
    except Exception:
        breaker.cancelar(generacion)
        raise
    try:
        resultado = funcion()
        if TURNO.presupuesto is not None:
            plazo_de_transporte(TURNO.presupuesto.segundos)
    except Exception:
        breaker.fallo(generacion)
        raise ServicioNoDisponible from None  # sin el mensaje del SDK: podría contener el prompt
    breaker.exito(generacion)
    return resultado


class LLMSeguro:
    """Decora `ClienteLLM`: redacta todos los mensajes salientes, aplica presupuesto y breaker."""

    def __init__(self, llm: ClienteLLM, breaker: CircuitBreaker) -> None:
        self.llm = llm
        self.breaker = breaker

    def completar(
        self, mensajes: list[dict[str, Any]], *, tools: list[dict[str, Any]] | None, forzar_json: bool
    ) -> Any:
        salientes = [_redactar_valor(m) for m in mensajes]
        return _llamar(self.breaker, "llm", lambda: self.llm.completar(salientes, tools=tools, forzar_json=forzar_json))


class BuscadorSeguro:
    """Decora `BuscadorWeb`: redacta la consulta, exige dominios de la lista blanca y limita resultados."""

    def __init__(
        self, buscador: BuscadorWeb, breaker: CircuitBreaker, dominios: frozenset[str], max_resultados: int = 3
    ):
        self.buscador = buscador
        self.breaker = breaker
        self.dominios = dominios
        self.max_resultados = max_resultados

    def search(self, query: str, *, include_domains: list[str], max_results: int) -> Mapping[str, Any]:
        dominios = [d for d in include_domains if d in self.dominios]
        if not dominios:
            raise ServicioNoDisponible  # sin dominios aprobados no se busca en toda la web
        consulta = redactar(query)[0][:400]
        limite = min(max_results, self.max_resultados)
        return _llamar(
            self.breaker,
            "web",
            lambda: self.buscador.search(consulta, include_domains=dominios, max_results=limite),
        )


class AsistenteSeguro:
    """Decora `AssistantPort`: cada turno con su presupuesto; un fallo del proveedor no filtra texto."""

    def __init__(self, asistente: AssistantPort, crear_presupuesto: Callable[[], Presupuesto]) -> None:
        self.asistente = asistente
        self.crear_presupuesto = crear_presupuesto

    def responder(self, mensaje: str, historial: Sequence[Mapping[str, Any]] | None = None) -> dict[str, Any]:
        TURNO.presupuesto = self.crear_presupuesto()
        try:
            resultado = self.asistente.responder(mensaje, historial)
            plazo_de_transporte(TURNO.presupuesto.segundos)
            return resultado
        except ServicioNoDisponible:
            raise
        except Exception:
            raise ServicioNoDisponible from None
        finally:
            TURNO.presupuesto = None
