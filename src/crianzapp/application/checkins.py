"""Contrato de check-ins del cuidador (RF-11, S7)."""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from re import fullmatch


class TipoCheckin(StrEnum):
    ESTRES = "estres"
    MODULO = "modulo"
    PRACTICA = "practica"


_REGLAS = {
    TipoCheckin.ESTRES: ("inicio_sesion", 1, 5),
    TipoCheckin.MODULO: ("fin_modulo", 1, 3),
    TipoCheckin.PRACTICA: ("semana", 0, 4),
}


@dataclass(frozen=True)
class RespuestaCheckin:
    tipo: TipoCheckin
    modulo: str | None
    valor: int | None
    comentario: str | None

    @classmethod
    def validar(cls, datos: object) -> "RespuestaCheckin":
        if not isinstance(datos, Mapping) or set(datos) - {
            "tipo",
            "momento",
            "modulo",
            "valor",
            "comentario",
            "omitido",
        }:
            raise ValueError("Cuerpo inválido")
        tipo_bruto = datos.get("tipo")
        if not isinstance(tipo_bruto, str):
            raise ValueError("Tipo inválido")
        tipo = TipoCheckin(tipo_bruto)
        momento, minimo, maximo = _REGLAS[tipo]
        if datos.get("momento") != momento:
            raise ValueError("Momento inválido")
        modulo = datos.get("modulo")
        if tipo is TipoCheckin.ESTRES:
            if "modulo" in datos:
                raise ValueError("El estrés diario no se asocia a un módulo")
        elif not isinstance(modulo, str) or len(modulo) > 80 or not fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", modulo):
            raise ValueError("Módulo inválido")
        valor = datos.get("valor")
        if "omitido" in datos:
            if datos["omitido"] is not True or "valor" in datos or "comentario" in datos:
                raise ValueError("Una omisión se registra sola")
        elif type(valor) is not int or not minimo <= valor <= maximo:
            raise ValueError("Valor fuera de rango")
        comentario = datos.get("comentario")
        if "comentario" in datos and (
            tipo is not TipoCheckin.MODULO or not isinstance(comentario, str) or not 1 <= len(comentario.strip()) <= 280
        ):
            raise ValueError("Comentario inválido")
        return cls(tipo, modulo, valor, comentario.strip() if comentario is not None else None)
