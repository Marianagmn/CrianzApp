"""Datos mínimos de una solicitud voluntaria de apoyo (RF-13)."""

from dataclasses import dataclass
from enum import StrEnum


class Categoria(StrEnum):
    PROGRAMA = "programa"
    PRACTICA = "practica"
    OTRO = "otro"


class Horario(StrEnum):
    MANANA = "manana"
    TARDE = "tarde"
    SIN_PREFERENCIA = "sin_preferencia"


class Canal(StrEnum):
    PLATAFORMA = "plataforma"
    LLAMADA = "llamada"


class Gestion(StrEnum):
    ASIGNAR = "asignar"
    CERRAR = "cerrar"


@dataclass(frozen=True)
class Preferencias:
    categoria: Categoria
    horario: Horario
    canal: Canal
