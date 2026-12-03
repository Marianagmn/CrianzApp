"""Serialización CSV para descargas autorizadas."""

import csv
from collections.abc import Iterable
from decimal import Decimal
from io import StringIO

from flask import Response


def celda(valor: object) -> str:
    if valor is None:
        return ""
    if isinstance(valor, (int, float, Decimal)):
        return str(valor)
    texto = str(valor)
    if texto.startswith(("\t", "\r", "\n")) or texto.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + texto
    return texto


def descargar_csv(nombre: str, filas: Iterable[Iterable[object]]) -> Response:
    buffer = StringIO(newline="")
    escritor = csv.writer(buffer, quoting=csv.QUOTE_ALL)
    escritor.writerows(tuple(map(celda, fila)) for fila in filas)
    return Response(
        buffer.getvalue(),
        content_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f"attachment; filename={nombre}",
            "Cache-Control": "no-store",
            "Referrer-Policy": "no-referrer",
        },
    )
