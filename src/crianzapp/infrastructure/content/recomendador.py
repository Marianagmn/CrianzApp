"""Recomienda micro-módulos **publicados** para una consulta (S7, RC-08, RC-09).

Solo puede devolver módulos que existen y están publicados: los toma del
repositorio de la biblioteca, nunca del texto del modelo. Se ordena por
similitud TF-IDF entre la consulta y el título, la descripción y el texto del
módulo; el principio de la conversación desempata.
"""

from __future__ import annotations

from collections.abc import Sequence

from crianzapp.application.content.biblioteca import RepositorioContenido
from crianzapp.application.content.recomendacion import Recomendacion
from crianzapp.domain.content.modelo import Modulo, Resumen, Texto
from crianzapp.infrastructure.knowledge.vectores import coseno, idf, tokenizar, vector

UMBRAL = 0.08  # por debajo, la coincidencia es casual y no se recomienda nada
BONO_PRINCIPIO = 0.05


def _texto(modulo: Modulo) -> str:
    partes = [modulo.version.titulo, modulo.version.titulo, modulo.version.descripcion]  # el título pesa doble
    for bloque in modulo.version.bloques:
        if isinstance(bloque, Texto):
            partes += [bloque.titulo, *bloque.parrafos]
        elif isinstance(bloque, Resumen):
            partes += list(bloque.puntos)
    return " ".join(partes)


class RecomendadorLexico:
    def __init__(self, repositorio: RepositorioContenido) -> None:
        self.repositorio = repositorio

    def recomendar(
        self, consulta: str, principio: str | None = None, excluir: frozenset[str] = frozenset(), limite: int = 2
    ) -> Sequence[Recomendacion]:
        modulos = [m for m in self.repositorio.publicados() if m.item.slug not in excluir]
        if not modulos or not consulta.strip():
            return []
        documentos = [tokenizar(_texto(m)) for m in modulos]
        pesos = idf(documentos)
        pregunta = vector(tokenizar(consulta), pesos)
        puntajes = []
        for modulo, terminos in zip(modulos, documentos, strict=True):
            similitud = coseno(pregunta, vector(terminos, pesos))
            if similitud < UMBRAL:
                continue
            if principio and modulo.item.principio.value == principio:
                similitud += BONO_PRINCIPIO
            puntajes.append((similitud, modulo))
        puntajes.sort(key=lambda par: (-par[0], par[1].item.slug))
        return [
            Recomendacion(
                slug=m.item.slug,
                titulo=m.version.titulo,
                principio=m.item.principio.value,
                minutos=m.version.minutos,
            )
            for _, m in puntajes[:limite]
        ]
