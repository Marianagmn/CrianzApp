"""Firma local de enlaces de recordatorios. El token lleva un identificador aleatorio de envío."""

import base64
import hmac
import json
import re
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from uuid import UUID

from crianzapp.application.booster import DestinoBooster

VIGENCIA_MAXIMA = 7 * 86400
_SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_KID = re.compile(r"[A-Za-z0-9_-]{1,16}")
_B64 = re.compile(r"[A-Za-z0-9_-]+")


@dataclass(frozen=True)
class ClaveBooster:
    clave: bytes = field(repr=False)
    hasta: int | None = None

    def __post_init__(self) -> None:
        if len(self.clave) < 32:
            raise ValueError("Una clave de booster requiere al menos 32 bytes")


def _b64(datos: bytes) -> str:
    return base64.urlsafe_b64encode(datos).rstrip(b"=").decode("ascii")


def _decodificar(segmento: str) -> bytes:
    if not _B64.fullmatch(segmento):
        raise ValueError("Segmento inválido")
    datos = base64.urlsafe_b64decode(segmento + "=" * (-len(segmento) % 4))
    if _b64(datos) != segmento:
        raise ValueError("Codificación no canónica")
    return datos


class EnlacesBooster:
    def __init__(self, actual: str, claves: Mapping[str, ClaveBooster], reloj: Callable[[], float] = time.time) -> None:
        if actual not in claves or any(not _KID.fullmatch(k) for k in claves):
            raise ValueError("Versiones de claves inválidas")
        if claves[actual].hasta is not None or any(c.hasta is None for k, c in claves.items() if k != actual):
            raise ValueError("Las claves retiradas necesitan un vencimiento")
        self.actual = actual
        self.claves = dict(claves)
        self.reloj = reloj

    def firmar(self, envio: UUID, slug: str, vence: int) -> str:
        ahora = int(self.reloj())
        if not _SLUG.fullmatch(slug) or len(slug) > 80 or not ahora < vence <= ahora + VIGENCIA_MAXIMA:
            raise ValueError("Módulo o vigencia inválidos")
        payload = _b64(
            json.dumps(
                {"kid": self.actual, "id": envio.hex, "m": slug, "exp": vence},
                separators=(",", ":"),
                sort_keys=True,
            ).encode("ascii")
        )
        firma = _b64(hmac.digest(self.claves[self.actual].clave, payload.encode("ascii"), "sha256"))
        return f"{payload}.{firma}"

    def verificar(self, token: str) -> DestinoBooster | None:
        if len(token) > 360 or token.count(".") != 1:
            return None
        try:
            payload, firma = token.split(".")
            datos = json.loads(_decodificar(payload))
            if not isinstance(datos, dict) or set(datos) != {"kid", "id", "m", "exp"}:
                return None
            version = datos["kid"]
            clave = self.claves.get(version) if isinstance(version, str) else None
            ahora = int(self.reloj())
            if clave is None or (clave.hasta is not None and ahora >= clave.hasta):
                return None
            esperado = hmac.digest(clave.clave, payload.encode("ascii"), "sha256")
            if not hmac.compare_digest(_decodificar(firma), esperado):
                return None
            uid = datos["id"]
            modulo = datos["m"]
            exp = datos["exp"]
            if not isinstance(uid, str) or UUID(hex=uid).hex != uid:
                return None
            if not isinstance(modulo, str) or len(modulo) > 80 or not _SLUG.fullmatch(modulo):
                return None
            if type(exp) is not int or not ahora < exp <= ahora + VIGENCIA_MAXIMA:
                return None
            return DestinoBooster(str(UUID(hex=uid)), modulo)
        except (ValueError, UnicodeError):
            return None


class WhatsAppSimulado:
    def __init__(self) -> None:
        self.mensajes: list[str] = []

    def entregar(self, token: str) -> None:
        self.mensajes.append(f"Tu módulo te espera en CrianzApp. Abre /b/{token}")
