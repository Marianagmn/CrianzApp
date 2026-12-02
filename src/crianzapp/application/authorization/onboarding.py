"""Validación de caracterización según el esquema aprobado para el entorno."""

import re
from collections.abc import Mapping
from dataclasses import dataclass

CAMPOS_SUP05 = frozenset(("rango_edad_cuidador", "relacion", "nivel_educativo", "rango_edad_nino"))
_VERSION = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,39}")
_CODIGO = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,39}")


class EsquemaNoDisponible(Exception):
    pass


class VersionOnboardingInvalida(Exception):
    pass


@dataclass(frozen=True)
class Esquema:
    version: str
    campos: Mapping[str, frozenset[str]]
    draft: bool
    required: frozenset[str] | None = None

    def __post_init__(self) -> None:
        if not _VERSION.fullmatch(self.version) or not self.campos or not self.campos.keys() <= CAMPOS_SUP05:
            raise ValueError("Esquema de caracterización inválido")
        if self.required is not None and not self.required <= self.campos.keys():
            raise ValueError("El esquema exige campos que no define")
        for opciones in self.campos.values():
            if not 1 <= len(opciones) <= 40 or any(not _CODIGO.fullmatch(opcion) for opcion in opciones):
                raise ValueError("Opciones de caracterización inválidas")

    def validar(self, version: str, answers: Mapping[str, object]) -> dict[str, str]:
        if version != self.version:
            raise VersionOnboardingInvalida
        required = self.campos.keys() if self.required is None else self.required
        if not required <= answers.keys() <= self.campos.keys():
            raise ValueError("Campos de caracterización inválidos")
        result: dict[str, str] = {}
        for campo, answer in answers.items():
            if not isinstance(answer, str) or answer not in self.campos[campo]:
                raise ValueError("Respuesta de caracterización inválida")
            result[campo] = answer
        return result


@dataclass(frozen=True)
class Respuestas:
    version: str
    answers: dict[str, str]
