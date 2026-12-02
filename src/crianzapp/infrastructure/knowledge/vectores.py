"""Vectores TF-IDF sobre las raíces del tokenizador del índice (sin modelos externos).

Lo comparten el recomendador de módulos y el clasificador de principios. Se
eligió TF-IDF y no embeddings neuronales porque el modelo de embeddings por
defecto es inglés y el corpus es español (ver base_local.py), y porque así
corre sin red en la CI; la interfaz permite cambiarlo por embeddings después.
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence

from crianzapp.infrastructure.knowledge.base_local import tokenizar

Vector = Mapping[str, float]


def idf(documentos: Sequence[Sequence[str]]) -> dict[str, float]:
    n = len(documentos)
    frecuencia = Counter(t for doc in documentos for t in set(doc))
    return {t: math.log((1 + n) / (1 + f)) + 1 for t, f in frecuencia.items()}


def vector(terminos: Iterable[str], pesos: Mapping[str, float]) -> dict[str, float]:
    conteo = Counter(t for t in terminos if t in pesos)
    crudo = {t: c * pesos[t] for t, c in conteo.items()}
    norma = math.sqrt(sum(v * v for v in crudo.values())) or 1.0
    return {t: v / norma for t, v in crudo.items()}


def coseno(a: Vector, b: Vector) -> float:
    if len(a) > len(b):
        a, b = b, a
    return sum(v * b.get(t, 0.0) for t, v in a.items())


def centroide(vectores: Sequence[Vector]) -> dict[str, float]:
    suma: Counter[str] = Counter()
    for v in vectores:
        suma.update(v)
    norma = math.sqrt(sum(x * x for x in suma.values())) or 1.0
    return {t: x / norma for t, x in suma.items()}


__all__ = ["centroide", "coseno", "idf", "tokenizar", "vector"]
