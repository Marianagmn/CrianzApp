"""Geometría de las gráficas del tablero, calculada en el servidor (S8).

Las plantillas (`templates/tablero/_graficas.html`) solo pintan lo que se calcula
aquí, como SVG en línea: sin librerías externas ni JavaScript, compatible con la
CSP estricta. Reglas de la guía de visualización: un solo eje, marcas finas
(líneas de 2 px, marcadores de 8 px con anillo), barras de 24 px como máximo con
extremo redondeado, leyenda siempre que hay dos series, y una tabla alternativa
en cada gráfica. La identidad nunca depende solo del color: cada serie tiene
además su forma de marcador y su etiqueta directa.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from crianzapp.application.dashboard.metricas import Barra, Calor, Escalon, PuntoSemana

ANCHO, ALTO = 640, 280
MARGEN_IZQ, MARGEN_DER, MARGEN_SUP, MARGEN_INF = 44, 120, 16, 36


@dataclass(frozen=True)
class Punto:
    x: float
    y: float
    valor: float
    semana: int


def lineas(puntos: Sequence[PuntoSemana]) -> dict[str, object]:
    """Serie semanal de RC-19.2a y RC-19.1 en porcentaje: ambas 0-100, un solo eje."""
    semanas = len(puntos) or 1
    ancho_util = ANCHO - MARGEN_IZQ - MARGEN_DER
    alto_util = ALTO - MARGEN_SUP - MARGEN_INF

    def x(semana: int) -> float:
        return round(MARGEN_IZQ + (semana - 1) * ancho_util / max(semanas - 1, 1), 1)

    def y(valor: float) -> float:
        return round(MARGEN_SUP + alto_util * (1 - valor / 100), 1)

    series = []
    for clave, nombre, campo in (
        ("serie-1", "Días activos", "dias_activos_pct"),
        ("serie-2", "Respuesta a check-ins", "respuesta_checkin_pct"),
    ):
        validos = [Punto(x(p.semana), y(v), v, p.semana) for p in puntos if (v := getattr(p, campo)) is not None]
        # Una semana oculta (supresión k = 5) corta la línea: unirla por encima del hueco
        # sugeriría un dato que no se publica.
        ruta = " ".join(
            f"{'L' if i and pt.semana == validos[i - 1].semana + 1 else 'M'}{pt.x},{pt.y}"
            for i, pt in enumerate(validos)
        )
        series.append(
            {
                "clave": clave,
                "nombre": nombre,
                "puntos": validos,
                "ruta": ruta,
                "ultimo": validos[-1] if validos else None,
            }
        )
    return {
        "ancho": ANCHO,
        "alto": ALTO,
        "series": series,
        "rejilla": [{"y": y(v), "etiqueta": f"{v} %"} for v in (0, 25, 50, 75, 100)],
        "ejes_x": [{"x": x(p.semana), "etiqueta": f"S{p.semana}"} for p in puntos],
        "base": y(0),
        "x0": MARGEN_IZQ,
        "x1": ANCHO - MARGEN_DER,
        # Oculta si no queda ningún valor publicable (por la regla k o por supresión complementaria).
        "suprimido": bool(puntos) and not any(s["puntos"] for s in series),
    }


def barras(
    items: Sequence[Escalon | Barra], ancho: int = ANCHO, *, texto_oculto: str = "Oculto: menos de 5 personas"
) -> dict[str, object]:
    """Barras horizontales de magnitud (un solo tono). Las suprimidas se rotulan, no se dibujan."""
    etiqueta_ancho, alto_barra, paso = 190, 20, 34
    maximo = max([_cuenta(i) or 0 for i in items] + [1])
    util = ancho - etiqueta_ancho - 90
    filas = []
    for indice, item in enumerate(items):
        cuenta = _cuenta(item)
        largo = round(util * cuenta / maximo, 1) if cuenta else 0
        filas.append(
            {
                "y": indice * paso + 8,
                "alto": alto_barra,
                "etiqueta": item.etiqueta,
                "x": etiqueta_ancho,
                "largo": largo,
                "cuenta": cuenta,
                "texto": _texto(item, texto_oculto),
            }
        )
    return {"ancho": ancho, "alto": len(items) * paso + 12, "filas": filas, "x0": etiqueta_ancho}


def _cuenta(item: Escalon | Barra) -> int | None:
    return item.personas if isinstance(item, Escalon) else item.cuenta


def _texto(item: Escalon | Barra, texto_oculto: str) -> str:
    cuenta = _cuenta(item)
    if cuenta is None:
        return texto_oculto
    if isinstance(item, Escalon) and item.pct is not None:
        return f"{cuenta} ({item.pct:.0f} %)".replace(".", ",")
    return str(cuenta)


def calor(mapa: Calor) -> dict[str, object]:
    """Mapa de calor seudónimo por día: 5 tonos de un solo color (0, 1, 2, 3, 4 o más eventos)."""
    celda, separacion, etiqueta_ancho = 16, 2, 70
    filas = []
    for indice, (seudonimo, valores) in enumerate(mapa.filas):
        filas.append(
            {
                "y": indice * (celda + separacion) + 20,
                "seudonimo": seudonimo,
                "celdas": [
                    {
                        "x": etiqueta_ancho + j * (celda + separacion),
                        "nivel": min(v, 4),
                        "valor": v,
                        "dia": mapa.dias[j].strftime("%d/%m"),
                    }
                    for j, v in enumerate(valores)
                ],
            }
        )
    semanas = [
        {"x": etiqueta_ancho + j * (celda + separacion), "etiqueta": d.strftime("%d/%m")}
        for j, d in enumerate(mapa.dias)
        if j % 7 == 0
    ]
    return {
        "ancho": etiqueta_ancho + len(mapa.dias) * (celda + separacion),
        "alto": len(mapa.filas) * (celda + separacion) + 24,
        "celda": celda,
        "filas": filas,
        "semanas": semanas,
        "dias": [d.strftime("%d/%m") for d in mapa.dias],
    }
