"""Períodos civiles del estudio derivados de instantes con zona."""

from datetime import UTC, date, datetime, time, timedelta, tzinfo


def dia_local(instante: datetime, zona: tzinfo) -> date:
    return instante.astimezone(zona).date()


def lunes_local(instante: datetime, zona: tzinfo) -> date:
    dia = dia_local(instante, zona)
    return dia - timedelta(days=dia.weekday())


def inicio_dia(dia: date, zona: tzinfo) -> datetime:
    return datetime.combine(dia, time.min, tzinfo=zona).astimezone(UTC)


def instante_utc(instante: datetime, zona: tzinfo) -> datetime:
    if instante.tzinfo is None:
        primero = instante.replace(tzinfo=zona)
        segundo = instante.replace(tzinfo=zona, fold=1)
        if primero.utcoffset() != segundo.utcoffset():
            raise ValueError("Hora local ambigua o inexistente. Indica el desfase horario.")
        instante = primero
    return instante.astimezone(UTC)
