"""Límites y cuotas compartidos entre workers, sobre `identity_throttle` (S6).

Cada contador es una fila con clave `sha256(ámbito|sujeto)`: ni la cuenta ni la IP aparecen en
claro. El incremento es un único `INSERT … ON CONFLICT DO UPDATE … RETURNING`, atómico entre
procesos. La ventana se reinicia al vencer. La generación de conversación también vive aquí: así
«nueva conversación» invalida el historial en todos los workers, no solo en el que atendió.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256

from sqlalchemy import Engine, text

_INCREMENTAR = """
    INSERT INTO identity_throttle (scope, attempts, expires_at)
    VALUES (:clave, :n, clock_timestamp() + make_interval(secs => :ventana))
    ON CONFLICT (scope) DO UPDATE SET
        attempts = CASE WHEN identity_throttle.expires_at <= clock_timestamp()
                        THEN :n ELSE least(identity_throttle.attempts + :n, 1000000) END,
        expires_at = CASE WHEN identity_throttle.expires_at <= clock_timestamp()
                          THEN EXCLUDED.expires_at ELSE identity_throttle.expires_at END
    RETURNING attempts
"""


def clave(ambito: str, sujeto: object) -> str:
    return sha256(f"asistente|{ambito}|{sujeto}".encode()).hexdigest()


@dataclass(frozen=True)
class Limites:
    """Valores técnicos provisionales (docs/seguridad/asistente.md §Cuotas)."""

    por_minuto: int = 5
    por_dia: int = 40
    por_ip_minuto: int = 30
    llm_por_dia: int = 150
    turno_segundos: int = 60  # reserva de «un turno a la vez» por cuenta


class CuotasPostgres:
    def __init__(self, engine: Engine, limites: Limites | None = None) -> None:
        self.engine = engine
        self.limites = limites or Limites()

    def _sumar(self, ambito: str, sujeto: object, ventana: int, n: int = 1) -> int:
        with self.engine.begin() as conn:
            return int(
                conn.execute(
                    text(_INCREMENTAR), {"clave": clave(ambito, sujeto), "n": n, "ventana": ventana}
                ).scalar_one()
            )

    def admitir(self, account: object, ip: str) -> str | None:
        """Cuenta el intento; devuelve el límite superado (o None). Se cuenta aunque luego se rechace."""
        lim = self.limites
        if self._sumar("ip-min", ip, 60) > lim.por_ip_minuto:
            return "ip"
        if self._sumar("min", account, 60) > lim.por_minuto:
            return "minuto"
        if self._sumar("dia", account, 86_400) > lim.por_dia:
            return "dia"
        if self._leer("llm-dia", account) >= lim.llm_por_dia:
            return "presupuesto"
        return None

    def reservar_turno(self, account: object) -> datetime | None:
        """Un turno a la vez por cuenta (todas las pestañas y workers). Vence solo si algo falla."""
        with self.engine.begin() as conn:
            reserva: datetime | None = conn.execute(
                text("""
                    INSERT INTO identity_throttle (scope, attempts, expires_at)
                    VALUES (:clave, 1, clock_timestamp() + make_interval(secs => :ventana))
                    ON CONFLICT (scope) DO UPDATE SET expires_at = EXCLUDED.expires_at
                    WHERE identity_throttle.expires_at <= clock_timestamp()
                    RETURNING expires_at
                """),
                {"clave": clave("curso", account), "ventana": self.limites.turno_segundos},
            ).scalar_one_or_none()
            return reserva

    def liberar_turno(self, account: object, reserva: datetime) -> None:
        with self.engine.begin() as conn:
            conn.execute(
                text("DELETE FROM identity_throttle WHERE scope = :c AND expires_at = :reserva"),
                {"c": clave("curso", account), "reserva": reserva},
            )

    def consumir_llm(self, account: object) -> bool:
        """Reserva una llamada antes de salir a la red, incluso si el proveedor falla."""
        return self._sumar("llm-dia", account, 86_400) <= self.limites.llm_por_dia

    def generacion(self, digest: str) -> int:
        return self._leer("gen", digest)

    def nueva_generacion(self, digest: str) -> int:
        return self._sumar("gen", digest, 86_400)

    def _leer(self, ambito: str, sujeto: object) -> int:
        with self.engine.connect() as conn:
            valor = conn.execute(
                text("SELECT attempts FROM identity_throttle WHERE scope = :c AND expires_at > clock_timestamp()"),
                {"c": clave(ambito, sujeto)},
            ).scalar_one_or_none()
        return int(valor or 0)
