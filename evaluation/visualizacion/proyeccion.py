"""Proyección 2D de las consultas por principio TBRI y de los módulos (S14, para la tesis).

Vectores TF-IDF (el mismo tokenizador del índice) proyectados con PCA por iteración de
potencias, en Python puro: sin numpy ni umap en el runtime. Es determinista. UMAP
(no lineal) puede correrse en el entorno de evaluación aparte; PCA se prefirió porque
sus ejes son interpretables y el resultado no depende de una semilla.

    python evaluation/visualizacion/proyeccion.py   # escribe docs/ia/img/proyeccion-principios.svg
"""

from __future__ import annotations

import json
import math
import sys
from html import escape
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "src"))

from crianzapp.domain.content.modelo import Resumen, Texto  # noqa: E402
from crianzapp.infrastructure.knowledge.clasificador_principios import RUTA_DATOS  # noqa: E402
from crianzapp.infrastructure.knowledge.vectores import idf, tokenizar, vector  # noqa: E402
from crianzapp.sinteticos.contenido_ejemplo import MODULOS  # noqa: E402

SALIDA = RAIZ / "docs" / "ia" / "img" / "proyeccion-principios.svg"
COLORES = {"conexion": "#1F6FB5", "empoderamiento": "#B86200", "correccion": "#A2427F"}  # tokens de principio (claro)
NOMBRES = {"conexion": "Conexión", "empoderamiento": "Empoderamiento", "correccion": "Corrección"}


def _componente(
    filas: list[dict[str, float]], previas: list[dict[str, float]], iteraciones: int = 200
) -> dict[str, float]:
    terminos = sorted({t for f in filas for t in f})
    v = {t: 1.0 / (1 + i) for i, t in enumerate(terminos)}  # inicio determinista
    for _ in range(iteraciones):
        # w = Xᵀ X v, con X centrada; se ortogonaliza contra las componentes previas.
        proyecciones = [sum(f.get(t, 0.0) * x for t, x in v.items()) for f in filas]
        w: dict[str, float] = {}
        for f, p in zip(filas, proyecciones, strict=True):
            for t, x in f.items():
                w[t] = w.get(t, 0.0) + x * p
        for c in previas:
            producto = sum(w.get(t, 0.0) * x for t, x in c.items())
            for t, x in c.items():
                w[t] = w.get(t, 0.0) - producto * x
        norma = math.sqrt(sum(x * x for x in w.values())) or 1.0
        v = {t: x / norma for t, x in w.items()}
    return v


def proyectar(textos: list[str]) -> list[tuple[float, float]]:
    documentos = [tokenizar(t) for t in textos]
    pesos = idf(documentos)
    vectores = [vector(d, pesos) for d in documentos]
    media: dict[str, float] = {}
    for v in vectores:
        for t, x in v.items():
            media[t] = media.get(t, 0.0) + x / len(vectores)
    centradas = [{t: v.get(t, 0.0) - m for t, m in media.items()} for v in vectores]
    pc1 = _componente(centradas, [])
    pc2 = _componente(centradas, [pc1])
    return [(sum(f[t] * x for t, x in pc1.items()), sum(f[t] * x for t, x in pc2.items())) for f in centradas]


def _marca(forma: str, x: float, y: float, color: str, r: float = 5) -> str:
    if forma == "conexion":
        return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{color}" stroke="#FFFFFF" stroke-width="2"/>'
    if forma == "empoderamiento":
        return f'<rect x="{x - r:.1f}" y="{y - r:.1f}" width="{2 * r}" height="{2 * r}" fill="{color}" stroke="#FFFFFF" stroke-width="2"/>'  # noqa: E501
    return f'<path d="M{x:.1f} {y - r - 1:.1f} L{x + r + 1:.1f} {y + r:.1f} L{x - r - 1:.1f} {y + r:.1f} Z" fill="{color}" stroke="#FFFFFF" stroke-width="2"/>'  # noqa: E501


def main() -> int:
    items = json.loads(RUTA_DATOS.read_text(encoding="utf-8"))["items"]
    modulos = []
    for item, version in MODULOS:
        partes = [version.titulo, version.descripcion]
        for b in version.bloques:
            if isinstance(b, Texto):
                partes += list(b.parrafos)
            elif isinstance(b, Resumen):
                partes += list(b.puntos)
        modulos.append((item.principio.value, version.titulo, " ".join(partes)))
    puntos = proyectar([i["pregunta"] for i in items] + [m[2] for m in modulos])
    xs, ys = [p[0] for p in puntos], [p[1] for p in puntos]
    ancho, alto, margen = 780, 420, 50

    interno = 18  # que ningún punto quede sobre los ejes

    def escala(x: float, y: float) -> tuple[float, float]:
        return (
            margen + interno + (x - min(xs)) / ((max(xs) - min(xs)) or 1) * (ancho - 2 * margen - 250 - 2 * interno),
            margen + interno + (1 - (y - min(ys)) / ((max(ys) - min(ys)) or 1)) * (alto - 2 * margen - 2 * interno),
        )

    partes = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {ancho} {alto}" role="img" aria-labelledby="t d" font-family="sans-serif" font-size="12">',  # noqa: E501
        '<title id="t">Proyección PCA de consultas y módulos por principio TBRI</title>',
        '<desc id="d">60 preguntas etiquetadas (marcas pequeñas) y 3 módulos de ejemplo (marcas grandes con nombre), proyectados a dos dimensiones con PCA sobre TF-IDF. Forma y color indican el principio.</desc>',  # noqa: E501
        f'<rect width="{ancho}" height="{alto}" fill="#FFFFFF"/>',
        f'<line x1="{margen}" y1="{alto - margen}" x2="{ancho - margen - 250}" y2="{alto - margen}" stroke="#E4DED6"/>',
        f'<line x1="{margen}" y1="{margen}" x2="{margen}" y2="{alto - margen}" stroke="#E4DED6"/>',
        f'<text x="{(ancho - 250) / 2}" y="{alto - 15}" text-anchor="middle" fill="#5E564F">Componente 1</text>',
        f'<text x="15" y="{alto / 2}" transform="rotate(-90 15 {alto / 2})" text-anchor="middle" fill="#5E564F">Componente 2</text>',  # noqa: E501
    ]
    for item, (x, y) in zip(items, puntos[: len(items)], strict=True):
        sx, sy = escala(x, y)
        partes.append(_marca(item["principio"], sx, sy, COLORES[item["principio"]], 4))
    for numero, ((principio, _titulo, _), (x, y)) in enumerate(zip(modulos, puntos[len(items) :], strict=True), 1):
        sx, sy = escala(x, y)
        partes.append(_marca(principio, sx, sy, COLORES[principio], 10))
        partes.append(
            f'<text x="{sx:.1f}" y="{sy + 4:.1f}" text-anchor="middle" fill="#FFFFFF" font-weight="700">{numero}</text>'
        )
    for i, (clave, nombre) in enumerate(NOMBRES.items()):
        y = margen + 10 + i * 24
        partes.append(_marca(clave, ancho - 234, y, COLORES[clave], 6))
        partes.append(f'<text x="{ancho - 222}" y="{y + 4}" fill="#2B2622">{nombre}</text>')
    partes.append(f'<text x="{ancho - 240}" y="{margen + 90}" fill="#5E564F">Pequeña: pregunta</text>')
    partes.append(f'<text x="{ancho - 240}" y="{margen + 110}" fill="#5E564F">Grande y numerada: módulo</text>')
    for numero, (_, titulo, _) in enumerate(modulos, 1):
        y = margen + 130 + numero * 18
        partes.append(f'<text x="{ancho - 240}" y="{y}" fill="#2B2622">{numero}. {escape(titulo)}</text>')
    partes.append("</svg>")
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SALIDA.write_text("\n".join(partes) + "\n", encoding="utf-8")
    print(f"escrito {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
