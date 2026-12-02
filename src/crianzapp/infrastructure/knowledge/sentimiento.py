"""Sentimiento del micro-feedback post-módulo (S10, RC-21.5): positivo, neutral o negativo.

Léxico en español con negación e intensificadores, sobre las raíces del tokenizador
del índice. Se eligió sobre un modelo transformer en español (p. ej. de la familia
RoBERTuito) porque esos modelos exigen torch (más de 1 GB) en el runtime y red para
descargarlos; con los comentarios cortos del micro-feedback el léxico es auditable y
corre en la CI. La interfaz `clasificar(texto)` permite cambiarlo si la evaluación
con datos reales lo justifica. En el tablero solo se muestran agregados (k = 5).
"""

from __future__ import annotations

import re
import unicodedata

POSITIVAS = {
    "ayudo",
    "ayuda",
    "util",
    "utiles",
    "sirvio",
    "sirve",
    "encanto",
    "gusto",
    "gustaron",
    "claro",
    "clara",
    "facil",
    "funciono",
    "funciona",
    "excelente",
    "bueno",
    "buena",
    "buenisimo",
    "bonito",
    "practico",
    "entendi",
    "aprendi",
    "tranquilidad",
    "recomendaria",
    "recomiendo",
    "gracias",
    "comprendida",
    "comprendido",
    "genial",
    "corto",
    "perfecto",
}
NEGATIVAS = {
    "confuso",
    "confusa",
    "aburrido",
    "aburrida",
    "dificil",
    "largo",
    "larga",
    "culpable",
    "pesimo",
    "malo",
    "mala",
    "frustro",
    "frustrada",
    "frustrado",
    "teorico",
    "complicado",
    "difícil",
    "inutil",
    "carga",
}
NEGADORES = {"no", "nunca", "nada", "tampoco", "ni"}
INTENSIFICADORES = {"muy", "mucho", "muchisimo", "demasiado", "super", "bastante"}
FRASES_NEGATIVAS = ("para nada", "demasiado texto", "no carga", "no esta bien", "no se entiende")
FRASES_NEUTRAS = ("mas o menos", "no se todavia", "regular")


def _normalizar(texto: str) -> list[str]:
    base = unicodedata.normalize("NFD", texto.lower())
    base = "".join(c for c in base if unicodedata.category(c) != "Mn")
    return re.findall(r"[a-z]+", base)


def puntaje(texto: str) -> float:
    palabras = _normalizar(texto)
    unido = " ".join(palabras)
    if any(frase in unido for frase in FRASES_NEUTRAS):
        return 0.0
    total = -1.5 * sum(frase in unido for frase in FRASES_NEGATIVAS)
    for i, palabra in enumerate(palabras):
        valor = 1.0 if palabra in POSITIVAS else -1.0 if palabra in NEGATIVAS else 0.0
        if not valor:
            continue
        previas = palabras[max(0, i - 3) : i]
        if any(p in NEGADORES for p in previas):
            valor = -valor
        if any(p in INTENSIFICADORES for p in previas):
            valor *= 1.5
        total += valor
    return total


def clasificar(texto: str) -> str:
    valor = puntaje(texto)
    return "positivo" if valor > 0 else "negativo" if valor < 0 else "neutral"
